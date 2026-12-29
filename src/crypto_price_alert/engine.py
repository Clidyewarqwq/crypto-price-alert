"""Polling engine: fetch -> aggregate -> evaluate rules -> notify.

Prices from several exchanges are aggregated by median (one bad venue
cannot trigger an alert alone); a cross-venue spread beyond
``spread_warn_pct`` is published as an event. Indicator rules receive
candles from the first exchange that can provide them; threshold/pct rules
work off the polled price history alone.
"""
from __future__ import annotations

import logging
import statistics
import time
from collections import defaultdict, deque
from typing import Callable

from .config import AlertConfig
from .core.events import EventBus
from .exchanges.base import Exchange
from .models import AlertError, Candle, SignalEvent, Tick

log = logging.getLogger("crypto-price-alert")
INDICATOR_RULES = {"ema_cross", "rsi", "macd_cross", "bollinger_breakout"}


def aggregate(ticks: list[Tick]) -> float:
    if not ticks:
        raise AlertError("no ticks to aggregate")
    return float(statistics.median(t.price for t in ticks))


class Engine:
    def __init__(self, cfg: AlertConfig, exchanges: list[Exchange] | None = None,
                 bus: EventBus | None = None,
                 clock: Callable[[], float] = time.time,
                 sleep: Callable[[float], None] = time.sleep):
        self.cfg = cfg
        self.exchanges = exchanges if exchanges is not None else cfg.build_exchanges()
        self.bus = bus or EventBus()
        self.clock, self.sleep = clock, sleep
        self.history: dict[str, deque[float]] = defaultdict(
            lambda: deque(maxlen=cfg.history))
        self._last_fired: dict[tuple[str, str], float] = {}
        self._candles: dict[str, list[Candle]] = {}

    def _fetch_ticks(self, symbol: str) -> list[Tick]:
        ticks = []
        for exchange in self.exchanges:
            try:
                tick = exchange.fetch_price(symbol)
            except AlertError as exc:
                log.warning("%s", exc)
                self.bus.publish("exchange.error", exchange=exchange.name,
                                 symbol=symbol, error=str(exc))
                continue
            ticks.append(tick)
            self.bus.publish("tick", **tick.to_dict())
        return ticks

    def _fetch_candles(self, symbol: str) -> list[Candle] | None:
        for exchange in self.exchanges:
            try:
                candles = exchange.fetch_candles(
                    symbol, self.cfg.candle_interval, self.cfg.history)
            except AlertError as exc:
                log.warning("%s", exc)
                continue
            if candles:
                return candles
        return None

    def _cooldown_ok(self, event: SignalEvent) -> bool:
        if self.cfg.cooldown_s <= 0:
            return True
        key = (event.rule, event.symbol)
        now = self.clock()
        if now - self._last_fired.get(key, -1e18) < self.cfg.cooldown_s:
            self.bus.publish("signal.suppressed", **event.to_dict())
            return False
        self._last_fired[key] = now
        return True

    def poll_once(self) -> list[SignalEvent]:
        fired: list[SignalEvent] = []
        for symbol in self.cfg.symbols:
            ticks = self._fetch_ticks(symbol)
            if not ticks:
                continue
            price = aggregate(ticks)
            prices = [t.price for t in ticks]
            spread_pct = (max(prices) - min(prices)) / price * 100 if price else 0
            if len(ticks) > 1 and spread_pct > self.cfg.spread_warn_pct:
                self.bus.publish("spread.warning", symbol=symbol,
                                 spread_pct=round(spread_pct, 4),
                                 venues={t.exchange: t.price for t in ticks})
                log.warning("%s cross-exchange spread %.2f%%: %s",
                            symbol, spread_pct,
                            {t.exchange: t.price for t in ticks})
            self.history[symbol].append(price)
            rules = self.cfg.rules_for(symbol)
            candles = None
            if any(getattr(r, "name", "") in INDICATOR_RULES for r in rules):
                candles = self._fetch_candles(symbol)
            for rule in rules:
                try:
                    event = rule.evaluate(symbol, list(self.history[symbol]),
                                          candles)
                except AlertError as exc:
                    log.warning("rule %s on %s: %s", rule.name, symbol, exc)
                    continue
                if event is None or not self._cooldown_ok(event):
                    continue
                fired.append(event)
                self.bus.publish("signal", **event.to_dict())
                for notifier in self.cfg.notifiers:
                    try:
                        notifier.send(event)
                    except Exception as exc:  # one bad notifier, others continue
                        log.warning("notifier %s failed: %s",
                                    notifier.name, exc)
                        self.bus.publish("notify.error",
                                         notifier=notifier.name, error=str(exc))
        return fired

    def run(self, max_iterations: int | None = None) -> int:
        """Poll forever (or max_iterations times). Returns signals fired."""
        total = 0
        iteration = 0
        self.bus.publish("engine.started", symbols=self.cfg.symbols,
                         exchanges=[e.name for e in self.exchanges])
        while max_iterations is None or iteration < max_iterations:
            iteration += 1
            total += len(self.poll_once())
            if max_iterations is None or iteration < max_iterations:
                self.sleep(self.cfg.interval)
        self.bus.publish("engine.stopped", iterations=iteration, signals=total)
        return total
