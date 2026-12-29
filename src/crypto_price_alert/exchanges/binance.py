from __future__ import annotations

from typing import Any

from ..models import Candle
from .base import Exchange, canonical


class BinanceExchange(Exchange):
    name = "binance"
    base_url = "https://data-api.binance.vision"

    def ticker_url(self, symbol: str) -> str:
        return f"{self.base_url}/api/v3/ticker/price?symbol={canonical(symbol)}"

    def parse_ticker(self, payload: Any, symbol: str) -> float:
        return float(payload["price"])

    def candles_url(self, symbol: str, interval: str, limit: int) -> str:
        return (f"{self.base_url}/api/v3/klines?symbol={canonical(symbol)}"
                f"&interval={interval}&limit={limit}")

    def parse_candles(self, payload: Any) -> list[Candle]:
        return [Candle(ts=row[0] / 1000.0, open=float(row[1]), high=float(row[2]),
                       low=float(row[3]), close=float(row[4]),
                       volume=float(row[5])) for row in payload]
