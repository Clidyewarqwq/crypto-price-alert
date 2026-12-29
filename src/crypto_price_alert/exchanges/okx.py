from __future__ import annotations

from typing import Any

from ..models import AlertError, Candle
from .base import Exchange, split_symbol


class OkxExchange(Exchange):
    name = "okx"

    def venue_symbol(self, symbol: str) -> str:
        base, quote = split_symbol(symbol)
        return f"{base}-{quote}"

    def ticker_url(self, symbol: str) -> str:
        return (f"https://www.okx.com/api/v5/market/ticker?"
                f"instId={self.venue_symbol(symbol)}")

    def _data(self, payload: Any) -> list:
        if str(payload.get("code")) != "0" or not payload.get("data"):
            raise AlertError(f"okx error: {payload.get('msg') or payload}")
        return payload["data"]

    def parse_ticker(self, payload: Any, symbol: str) -> float:
        return float(self._data(payload)[0]["last"])

    def candles_url(self, symbol: str, interval: str, limit: int) -> str:
        bar = {"1h": "1H", "4h": "4H", "1d": "1D"}.get(interval, interval)
        return (f"https://www.okx.com/api/v5/market/candles?"
                f"instId={self.venue_symbol(symbol)}&bar={bar}&limit={limit}")

    def parse_candles(self, payload: Any) -> list[Candle]:
        # rows: [ts_ms, open, high, low, close, volume, ...], newest first
        return [Candle(ts=float(r[0]) / 1000.0, open=float(r[1]),
                       high=float(r[2]), low=float(r[3]), close=float(r[4]),
                       volume=float(r[5])) for r in self._data(payload)]
