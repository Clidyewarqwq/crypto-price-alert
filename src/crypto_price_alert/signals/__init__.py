"""Signal rules. A rule sees (symbol, price history, candles) and returns
a SignalEvent or None. Stateful rules (threshold/EMA cross) fire only on
the crossing bar, not on every poll inside the zone — the original
alert.py semantics, generalised.
"""
from __future__ import annotations

from typing import Any, Callable, Sequence

from .. import indicators as ind
from ..core.plugins import PluginRegistry
from ..models import AlertError, Candle, SignalEvent


class Rule:
    name = "rule"

    def evaluate(self, symbol: str, prices: list[float],
                 candles: list[Candle] | None = None) -> SignalEvent | None:
        raise NotImplementedError


def zone(price: float, low: float, high: float) -> str:
    return "low" if price < low else "high" if price > high else "in"


class ThresholdCrossRule(Rule):
    """Fire when price crosses out of [low, high]; re-arm inside the band."""

    name = "threshold"

    def __init__(self, low: float, high: float):
        if low >= high:
            raise AlertError(f"threshold low must be < high, got {low} >= {high}")
        self.low, self.high = float(low), float(high)
        self._state: dict[str, str] = {}

    def evaluate(self, symbol, prices, candles=None):
        if not prices:
            return None
        price = prices[-1]
        current = zone(price, self.low, self.high)
        previous = self._state.get(symbol)
        self._state[symbol] = current
        if previous is None or previous == current or current == "in":
            return None
        direction = "up" if current == "high" else "down"
        bound = self.high if current == "high" else self.low
        return SignalEvent(self.name, symbol, direction, price,
                           f"crossed {'above' if direction == 'up' else 'below'} "
                           f"{bound:g} (band {self.low:g}-{self.high:g})",
                           metadata={"low": self.low, "high": self.high})


class PctMoveRule(Rule):
    """Fire on a >= pct move over the last `lookback` polls (edge-triggered)."""

    name = "pct_move"

    def __init__(self, pct: float, lookback: int = 1):
        if pct <= 0 or lookback <= 0:
            raise AlertError("pct_move needs pct > 0 and lookback > 0")
        self.pct, self.lookback = float(pct), int(lookback)
        self._armed: dict[str, bool] = {}

    def evaluate(self, symbol, prices, candles=None):
        if len(prices) <= self.lookback:
            return None
        move = ind.pct_change(prices, self.lookback)
        firing = abs(move) >= self.pct
        was = self._armed.get(symbol, False)
        self._armed[symbol] = firing
        if not firing or was:
            return None
        return SignalEvent(self.name, symbol,
                           "up" if move > 0 else "down", prices[-1],
                           f"moved {move:+.2f}% over {self.lookback} polls",
                           metadata={"pct_change": round(move, 4)})


def _crossed(a: list, b: list) -> int:
    """+1 if a crossed above b on the last bar, -1 below, else 0."""
    pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    if len(pairs) < 2:
        return 0
    (a0, b0), (a1, b1) = pairs[-2], pairs[-1]
    if a0 <= b0 and a1 > b1:
        return 1
    if a0 >= b0 and a1 < b1:
        return -1
    return 0


class EmaCrossRule(Rule):
    name = "ema_cross"

    def __init__(self, fast: int = 9, slow: int = 21):
        if fast >= slow:
            raise AlertError("ema_cross fast must be < slow")
        self.fast, self.slow = int(fast), int(slow)

    def evaluate(self, symbol, prices, candles=None):
        closes = [c.close for c in candles] if candles else prices
        if len(closes) < self.slow + 1:
            return None
        cross = _crossed(ind.ema(closes, self.fast), ind.ema(closes, self.slow))
        if not cross:
            return None
        return SignalEvent(self.name, symbol, "up" if cross > 0 else "down",
                           closes[-1],
                           f"EMA{self.fast} crossed "
                           f"{'above' if cross > 0 else 'below'} EMA{self.slow}",
                           metadata={"fast": self.fast, "slow": self.slow})


class RsiRule(Rule):
    """Fire when RSI enters oversold/overbought territory (edge-triggered)."""

    name = "rsi"

    def __init__(self, period: int = 14, oversold: float = 30,
                 overbought: float = 70):
        if not 0 < oversold < overbought < 100:
            raise AlertError("rsi needs 0 < oversold < overbought < 100")
        self.period, self.oversold, self.overbought = period, oversold, overbought
        self._state: dict[str, str] = {}

    def evaluate(self, symbol, prices, candles=None):
        closes = [c.close for c in candles] if candles else prices
        if len(closes) < self.period + 2:
            return None
        value = ind.latest(ind.rsi(closes, self.period))
        if value is None:
            return None
        state = ("oversold" if value <= self.oversold
                 else "overbought" if value >= self.overbought else "neutral")
        previous = self._state.get(symbol)
        self._state[symbol] = state
        if state == "neutral" or previous == state:
            return None
        return SignalEvent(self.name, symbol,
                           "up" if state == "oversold" else "down",
                           closes[-1], f"RSI{self.period}={value:.1f} ({state})",
                           metadata={"rsi": round(value, 2), "state": state})


class MacdCrossRule(Rule):
    name = "macd_cross"

    def __init__(self, fast: int = 12, slow: int = 26, signal: int = 9):
        self.fast, self.slow, self.signal = fast, slow, signal

    def evaluate(self, symbol, prices, candles=None):
        closes = [c.close for c in candles] if candles else prices
        if len(closes) < self.slow + self.signal + 1:
            return None
        line, signal_line, _ = ind.macd(closes, self.fast, self.slow, self.signal)
        cross = _crossed(line, signal_line)
        if not cross:
            return None
        return SignalEvent(self.name, symbol, "up" if cross > 0 else "down",
                           closes[-1],
                           f"MACD crossed {'above' if cross > 0 else 'below'} signal",
                           metadata={"macd": ind.latest(line)})


class BollingerBreakoutRule(Rule):
    name = "bollinger_breakout"

    def __init__(self, period: int = 20, num_std: float = 2.0):
        self.period, self.num_std = period, num_std
        self._state: dict[str, str] = {}

    def evaluate(self, symbol, prices, candles=None):
        closes = [c.close for c in candles] if candles else prices
        if len(closes) < self.period:
            return None
        upper, _, lower = ind.bollinger(closes, self.period, self.num_std)
        price = closes[-1]
        state = ("above" if upper[-1] is not None and price > upper[-1]
                 else "below" if lower[-1] is not None and price < lower[-1]
                 else "inside")
        previous = self._state.get(symbol)
        self._state[symbol] = state
        if state == "inside" or previous == state:
            return None
        return SignalEvent(self.name, symbol,
                           "up" if state == "above" else "down", price,
                           f"closed {state} Bollinger band "
                           f"({self.period},{self.num_std:g})",
                           metadata={"upper": upper[-1], "lower": lower[-1]})


class CompositeRule(Rule):
    """Combine rules: mode=all fires when every child fired this poll for
    the same symbol; mode=any forwards the first child signal."""

    name = "composite"

    def __init__(self, rules: list[Rule], mode: str = "all"):
        if not rules or mode not in ("all", "any"):
            raise AlertError("composite needs rules and mode all|any")
        self.rules, self.mode = rules, mode

    def evaluate(self, symbol, prices, candles=None):
        fired = [r.evaluate(symbol, prices, candles) for r in self.rules]
        fired = [f for f in fired if f is not None]
        if self.mode == "any":
            return fired[0] if fired else None
        if len(fired) != len(self.rules):
            return None
        directions = {f.direction for f in fired}
        return SignalEvent(
            self.name, symbol,
            directions.pop() if len(directions) == 1 else "info",
            prices[-1] if prices else 0.0,
            " + ".join(f"{f.rule}: {f.message}" for f in fired),
            metadata={"children": [f.rule for f in fired]})


signal_registry: PluginRegistry[Callable[..., Rule]] = PluginRegistry("signal")
for _cls in (ThresholdCrossRule, PctMoveRule, EmaCrossRule, RsiRule,
             MacdCrossRule, BollingerBreakoutRule):
    signal_registry.register(_cls.name, _cls)


def build_rule(cfg: dict[str, Any]) -> Rule:
    if not isinstance(cfg, dict) or "type" not in cfg:
        raise AlertError(f"rule config needs a 'type': {cfg!r}")
    kind = str(cfg["type"])
    if kind == "composite":
        return CompositeRule([build_rule(c) for c in cfg.get("rules", [])],
                             mode=str(cfg.get("mode", "all")))
    cls = signal_registry.get(kind) if kind in signal_registry else None
    if cls is None:
        raise AlertError(f"unknown rule type {kind!r}; available: "
                         f"{', '.join(signal_registry.names())}, composite")
    kwargs = {k: v for k, v in cfg.items() if k != "type"}
    try:
        return cls(**kwargs)
    except TypeError as exc:
        raise AlertError(f"bad options for rule {kind!r}: {exc}") from exc


__all__ = ["BollingerBreakoutRule", "CompositeRule", "EmaCrossRule",
           "MacdCrossRule", "PctMoveRule", "RsiRule", "Rule",
           "ThresholdCrossRule", "build_rule", "signal_registry", "zone"]
