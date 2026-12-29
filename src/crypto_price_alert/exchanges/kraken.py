from __future__ import annotations

from typing import Any

from ..models import AlertError, Candle
from .base import Exchange, split_symbol

_INTERVAL_MIN = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440}
_BASE_ALIAS = {"BTC": "XBT"}


class KrakenExchange(Exchange):
    name = "kraken"

    def venue_symbol(self, symbol: str) -> str:
        base, quote = split_symbol(symbol)
        return _BASE_ALIAS.get(base, base) + ("USD" if quote in ("USDT", "USDC") else quote)

    def ticker_url(self, symbol: str) -> str:
        return f"https://api.kraken.com/0/public/Ticker?pair={self.venue_symbol(symbol)}"

    def _result(self, payload: Any) -> dict:
        if payload.get("error"):
            raise AlertError(f"kraken error: {payload['error']}")
        result = payload.get("result") or {}
        if not result:
            raise AlertError("kraken returned empty result")
        return next(iter(result.values()))

    def parse_ticker(self, payload: Any, symbol: str) -> float:
        return float(self._result(payload)["c"][0])  # last trade close

    def candles_url(self, symbol: str, interval: str, limit: int) -> str:
        minutes = _INTERVAL_MIN.get(interval, 60)
        return (f"https://api.kraken.com/0/public/OHLC?"
                f"pair={self.venue_symbol(symbol)}&interval={minutes}")

    def parse_candles(self, payload: Any) -> list[Candle]:
        rows = self._result(payload)
        return [Candle(ts=float(r[0]), open=float(r[1]), high=float(r[2]),
                       low=float(r[3]), close=float(r[4]), volume=float(r[6]))
                for r in rows]
