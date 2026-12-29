import json
import tempfile
import unittest
from pathlib import Path

from crypto_price_alert import (Engine, config_from_dict, zone)
from crypto_price_alert import indicators as ind
from crypto_price_alert.exchanges import build_exchange
from crypto_price_alert.exchanges.base import split_symbol
from crypto_price_alert.models import AlertError, Candle, SignalEvent
from crypto_price_alert.notify import (FileNotifier, TelegramNotifier,
                                       WebhookNotifier, build_notifier)
from crypto_price_alert.signals import build_rule


class ExchangeTests(unittest.TestCase):
    def test_symbol_splitting_and_venue_formats(self):
        self.assertEqual(split_symbol("BTCUSDT"), ("BTC", "USDT"))
        self.assertEqual(split_symbol("eth-usd"), ("ETH", "USD"))
        self.assertEqual(build_exchange("coinbase").venue_symbol("BTCUSDT"),
                         "BTC-USD")
        self.assertEqual(build_exchange("kraken").venue_symbol("BTCUSDT"),
                         "XBTUSD")
        self.assertEqual(build_exchange("okx").venue_symbol("BTCUSDT"),
                         "BTC-USDT")
        with self.assertRaises(AlertError):
            split_symbol("BTC")

    def test_parsers_with_injected_opener(self):
        cases = {
            "binance": {"price": "100.5"},
            "coinbase": {"data": {"amount": "100.5"}},
            "kraken": {"error": [], "result": {"XXBTZUSD": {"c": ["100.5"]}}},
            "okx": {"code": "0", "data": [{"last": "100.5"}]},
        }
        for name, payload in cases.items():
            tick = build_exchange(name, opener=lambda url, p=payload: p
                                  ).fetch_price("BTCUSDT")
            self.assertEqual((tick.exchange, tick.price), (name, 100.5))

    def test_candle_parsers(self):
        binance = build_exchange("binance", opener=lambda url: [
            [1700000000000, "1", "3", "0.5", "2", "10"]])
        candle = binance.fetch_candles("BTCUSDT")[0]
        self.assertEqual((candle.open, candle.close, candle.volume),
                         (1.0, 2.0, 10.0))
        okx = build_exchange("okx", opener=lambda url: {
            "code": "0", "data": [["1700000000000", "1", "3", "0.5", "2", "10"]]})
        self.assertEqual(okx.fetch_candles("BTCUSDT")[0].high, 3.0)
        bad = build_exchange("okx", opener=lambda url: {"code": "1",
                                                        "msg": "nope"})
        with self.assertRaises(AlertError):
            bad.fetch_price("BTCUSDT")


class IndicatorTests(unittest.TestCase):
    def test_sma_ema_rsi(self):
        self.assertEqual(ind.sma([1, 2, 3, 4], 2), [None, 1.5, 2.5, 3.5])
        self.assertAlmostEqual(ind.latest(ind.ema([1, 2, 3, 4, 5], 3)), 4.0)
        rising = list(range(1, 40))
        self.assertEqual(ind.latest(ind.rsi(rising, 14)), 100.0)
        falling = list(range(40, 1, -1))
        self.assertLess(ind.latest(ind.rsi(falling, 14)), 1.0)

    def test_macd_bollinger_atr(self):
        closes = [100 + (i % 7) for i in range(60)]
        line, signal, hist = ind.macd(closes)
        self.assertIsNotNone(ind.latest(hist))
        upper, middle, lower = ind.bollinger([10.0] * 25, 20, 2.0)
        self.assertEqual((upper[-1], middle[-1], lower[-1]), (10.0, 10.0, 10.0))
        candles = [Candle(ts=i, open=10, high=12, low=9, close=11)
                   for i in range(20)]
        self.assertAlmostEqual(ind.latest(ind.atr(candles, 14)), 3.0)
        with self.assertRaises(AlertError):
            ind.sma([1], 5)


class SignalTests(unittest.TestCase):
    def test_threshold_crossing_only(self):
        rule = build_rule({"type": "threshold", "low": 90, "high": 110})
        self.assertIsNone(rule.evaluate("BTCUSDT", [100]))       # first sight
        self.assertIsNone(rule.evaluate("BTCUSDT", [100, 105]))  # inside
        event = rule.evaluate("BTCUSDT", [100, 105, 115])
        self.assertEqual(event.direction, "up")
        self.assertIsNone(rule.evaluate("BTCUSDT", [115, 120]))  # stays high
        self.assertIsNone(rule.evaluate("BTCUSDT", [120, 100]))  # re-arm
        self.assertEqual(rule.evaluate("BTCUSDT", [100, 80]).direction, "down")
        self.assertEqual(zone(50, 90, 110), "low")

    def test_rsi_and_ema_and_composite(self):
        closes = [100.0] * 30 + [90.0 - i for i in range(20)]
        candles = [Candle(ts=i, open=c, high=c, low=c, close=c)
                   for i, c in enumerate(closes)]
        rsi_rule = build_rule({"type": "rsi", "period": 14})
        event = rsi_rule.evaluate("ETHUSDT", closes, candles)
        self.assertIsNotNone(event)
        self.assertEqual(event.metadata["state"], "oversold")
        rising = [float(i) for i in range(1, 60)]
        ema_rule = build_rule({"type": "ema_cross", "fast": 3, "slow": 10})
        self.assertIsNone(ema_rule.evaluate("BTCUSDT", rising))  # no cross
        composite = build_rule({"type": "composite", "mode": "any", "rules": [
            {"type": "pct_move", "pct": 5, "lookback": 1}]})
        self.assertIsNotNone(composite.evaluate("BTCUSDT", [100, 110]))
        with self.assertRaises(AlertError):
            build_rule({"type": "nope"})


class NotifyConfigEngineTests(unittest.TestCase):
    def test_notifiers(self):
        event = SignalEvent("threshold", "BTCUSDT", "up", 115.0, "crossed")
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "alerts.jsonl"
            FileNotifier(str(path)).send(event)
            row = json.loads(path.read_text().strip())
            self.assertEqual(row["symbol"], "BTCUSDT")
        sent = []
        WebhookNotifier(url="https://example.invalid/hook",
                        sender=lambda u, p: sent.append((u, p))).send(event)
        self.assertIn("BTCUSDT", sent[0][1]["text"])
        TelegramNotifier(chat_id="42",
                         sender=lambda u, p: sent.append((u, p))).send(event)
        self.assertEqual(sent[1][1]["chat_id"], "42")
        with self.assertRaises(AlertError):
            build_notifier({"type": "webhook"})  # no url configured

    def test_legacy_config_upgraded(self):
        cfg = config_from_dict({"interval": 300, "thresholds":
                                {"BTCUSDT": [48000, 50000]}})
        self.assertEqual(cfg.symbols, ["BTCUSDT"])
        self.assertEqual(cfg.rules_for("BTCUSDT")[0].name, "threshold")
        self.assertEqual(cfg.notifiers[0].name, "console")

    def test_engine_median_cooldown_and_events(self):
        cfg = config_from_dict({
            "interval": 1, "exchanges": ["binance", "okx"],
            "symbols": ["BTCUSDT"], "cooldown_s": 1000,
            "rules": [{"type": "threshold", "low": 90, "high": 110}],
            "notifiers": [{"type": "console"}]})
        prices = {"binance": iter([100.0, 120.0, 100.0, 130.0]),
                  "okx": iter([100.0, 999.0, 100.0, 130.0])}  # okx outlier
        exchanges = [
            build_exchange("binance", opener=lambda url: {
                "price": str(next(prices["binance"]))}),
            build_exchange("okx", opener=lambda url: {
                "code": "0", "data": [{"last": str(next(prices["okx"]))}]})]
        now = [0.0]
        engine = Engine(cfg, exchanges=exchanges, clock=lambda: now[0],
                        sleep=lambda s: None)
        self.assertEqual(engine.poll_once(), [])          # inside band
        fired = engine.poll_once()                        # median(120,999)=559
        self.assertEqual(len(fired), 1)
        self.assertEqual(engine.poll_once(), [])          # re-arm
        self.assertEqual(engine.poll_once(), [])          # cooldown suppresses
        names = [e.name for e in engine.bus.history]
        self.assertIn("spread.warning", names)
        self.assertIn("signal.suppressed", names)


if __name__ == "__main__":
    unittest.main()
