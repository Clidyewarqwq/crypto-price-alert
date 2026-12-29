"""Pure indicator functions over close-price series (oldest first).

Every function validates its period and returns either a float (latest
value) or a same-length list with ``None`` during warm-up, so signal rules
can detect crosses without reimplementing alignment.
"""
from __future__ import annotations

import math
from typing import Sequence

from ..models import AlertError, Candle

Series = list[float | None]


def _check(values: Sequence[float], period: int) -> None:
    if period <= 0:
        raise AlertError(f"period must be > 0, got {period}")
    if len(values) < period:
        raise AlertError(f"need at least {period} points, got {len(values)}")
    if any(v is None or math.isnan(v) for v in values):  # type: ignore[arg-type]
        raise AlertError("series contains NaN/None")


def sma(values: Sequence[float], period: int) -> Series:
    _check(values, period)
    out: Series = [None] * len(values)
    window = sum(values[:period])
    out[period - 1] = window / period
    for i in range(period, len(values)):
        window += values[i] - values[i - period]
        out[i] = window / period
    return out


def ema(values: Sequence[float], period: int) -> Series:
    _check(values, period)
    k = 2.0 / (period + 1)
    out: Series = [None] * len(values)
    prev = sum(values[:period]) / period  # SMA seed
    out[period - 1] = prev
    for i in range(period, len(values)):
        prev = values[i] * k + prev * (1 - k)
        out[i] = prev
    return out


def rsi(values: Sequence[float], period: int = 14) -> Series:
    """Wilder's RSI."""
    _check(values, period + 1)
    out: Series = [None] * len(values)
    gains = losses = 0.0
    for i in range(1, period + 1):
        diff = values[i] - values[i - 1]
        gains += max(diff, 0.0)
        losses += max(-diff, 0.0)
    avg_gain, avg_loss = gains / period, losses / period

    def _value(g: float, l: float) -> float:
        return 100.0 if l == 0 else 100.0 - 100.0 / (1.0 + g / l)

    out[period] = _value(avg_gain, avg_loss)
    for i in range(period + 1, len(values)):
        diff = values[i] - values[i - 1]
        avg_gain = (avg_gain * (period - 1) + max(diff, 0.0)) / period
        avg_loss = (avg_loss * (period - 1) + max(-diff, 0.0)) / period
        out[i] = _value(avg_gain, avg_loss)
    return out


def macd(values: Sequence[float], fast: int = 12, slow: int = 26,
         signal: int = 9) -> tuple[Series, Series, Series]:
    """Return (macd_line, signal_line, histogram), warm-up as None."""
    if fast >= slow:
        raise AlertError("macd fast period must be < slow period")
    _check(values, slow + signal)
    fast_ema, slow_ema = ema(values, fast), ema(values, slow)
    line: Series = [None] * len(values)
    for i in range(len(values)):
        if fast_ema[i] is not None and slow_ema[i] is not None:
            line[i] = fast_ema[i] - slow_ema[i]  # type: ignore[operator]
    defined = [v for v in line if v is not None]
    sig_defined = ema(defined, signal)  # type: ignore[arg-type]
    signal_line: Series = [None] * len(values)
    hist: Series = [None] * len(values)
    offset = len(values) - len(defined)
    for j, v in enumerate(sig_defined):
        if v is not None:
            signal_line[offset + j] = v
            hist[offset + j] = defined[j] - v
    return line, signal_line, hist


def bollinger(values: Sequence[float], period: int = 20,
              num_std: float = 2.0) -> tuple[Series, Series, Series]:
    """Return (upper, middle, lower) bands, population std-dev."""
    _check(values, period)
    middle = sma(values, period)
    upper: Series = [None] * len(values)
    lower: Series = [None] * len(values)
    for i in range(period - 1, len(values)):
        window = values[i - period + 1: i + 1]
        mean = middle[i] or 0.0
        var = sum((v - mean) ** 2 for v in window) / period
        sd = math.sqrt(var)
        upper[i] = mean + num_std * sd
        lower[i] = mean - num_std * sd
    return upper, middle, lower


def atr(candles: Sequence[Candle], period: int = 14) -> Series:
    """Wilder's average true range."""
    if len(candles) < period + 1:
        raise AlertError(f"need at least {period + 1} candles, got {len(candles)}")
    trs: list[float] = []
    for i in range(1, len(candles)):
        c, prev_close = candles[i], candles[i - 1].close
        trs.append(max(c.high - c.low, abs(c.high - prev_close),
                       abs(c.low - prev_close)))
    out: Series = [None] * len(candles)
    value = sum(trs[:period]) / period
    out[period] = value
    for i in range(period, len(trs)):
        value = (value * (period - 1) + trs[i]) / period
        out[i + 1] = value
    return out


def pct_change(values: Sequence[float], lookback: int = 1) -> float:
    _check(values, lookback + 1)
    base = values[-lookback - 1]
    if base == 0:
        raise AlertError("pct_change base is zero")
    return (values[-1] - base) / base * 100.0


def latest(series: Series) -> float | None:
    for v in reversed(series):
        if v is not None:
            return v
    return None


__all__ = ["atr", "bollinger", "ema", "latest", "macd", "pct_change", "rsi",
           "sma"]
