from __future__ import annotations

from typing import Any

from ..models import Candle
from .base import Exchange, split_symbol

_GRANULARITY = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "6h": 21600,
                "1d": 86400}


class CoinbaseExchange(Exchange):
    name = "coinbase"

    def venue_symbol(self, symbol: str) -> str:
        base, quote = split_symbol(symbol)
        return f"{base}-{'USD' if quote in ('USDT', 'USDC') else quote}"

    def ticker_url(self, symbol: str) -> str:
        return f"https://api.coinbase.com/v2/prices/{self.venue_symbol(symbol)}/spot"

    def parse_ticker(self, payload: Any, symbol: str) -> float:
        return float(payload["data"]["amount"])

    def candles_url(self, symbol: str, interval: str, limit: int) -> str:
        gran = _GRANULARITY.get(interval, 3600)
        return (f"https://api.exchange.coinbase.com/products/"
                f"{self.venue_symbol(symbol)}/candles?granularity={gran}")

    def parse_candles(self, payload: Any) -> list[Candle]:
        # rows: [time, low, high, open, close, volume], newest first
        return [Candle(ts=float(r[0]), open=float(r[3]), high=float(r[2]),
                       low=float(r[1]), close=float(r[4]), volume=float(r[5]))
                for r in payload]
