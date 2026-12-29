"""Exchange adapter base. Parsers are pure; fetch uses an injectable opener
so tests never touch the network. All venues here use public, key-free
endpoints."""
from __future__ import annotations

import json
import urllib.request
from typing import Any, Callable

from ..models import AlertError, Candle, Tick

Opener = Callable[[str], Any]  # url -> parsed JSON
QUOTES = ("USDT", "USDC", "USD", "BTC", "ETH")


def split_symbol(symbol: str) -> tuple[str, str]:
    """BTCUSDT -> (BTC, USDT); BTC-USDT / BTC/USD also accepted."""
    s = symbol.upper().replace("-", "").replace("/", "").replace("_", "")
    for quote in QUOTES:
        if s.endswith(quote) and len(s) > len(quote):
            return s[: -len(quote)], quote
    raise AlertError(f"cannot split symbol {symbol!r} into base/quote")


def canonical(symbol: str) -> str:
    base, quote = split_symbol(symbol)
    return base + quote


def default_opener(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "crypto-price-alert/0.2"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


class Exchange:
    name = "base"

    def __init__(self, opener: Opener | None = None):
        self._opener = opener or default_opener

    # venue specifics -----------------------------------------------------
    def venue_symbol(self, symbol: str) -> str:
        return canonical(symbol)

    def ticker_url(self, symbol: str) -> str:  # pragma: no cover
        raise NotImplementedError

    def parse_ticker(self, payload: Any, symbol: str) -> float:  # pragma: no cover
        raise NotImplementedError

    def candles_url(self, symbol: str, interval: str, limit: int) -> str:
        raise AlertError(f"{self.name}: candles not supported")

    def parse_candles(self, payload: Any) -> list[Candle]:
        raise AlertError(f"{self.name}: candles not supported")

    # shared ---------------------------------------------------------------
    def fetch_price(self, symbol: str) -> Tick:
        symbol = canonical(symbol)
        try:
            payload = self._opener(self.ticker_url(symbol))
            price = self.parse_ticker(payload, symbol)
        except AlertError:
            raise
        except Exception as exc:
            raise AlertError(f"{self.name} ticker for {symbol} failed: {exc}") from exc
        if price <= 0:
            raise AlertError(f"{self.name} returned non-positive price {price}")
        return Tick(exchange=self.name, symbol=symbol, price=float(price))

    def fetch_candles(self, symbol: str, interval: str = "1h",
                      limit: int = 100) -> list[Candle]:
        symbol = canonical(symbol)
        try:
            payload = self._opener(self.candles_url(symbol, interval, limit))
            candles = self.parse_candles(payload)
        except AlertError:
            raise
        except Exception as exc:
            raise AlertError(f"{self.name} candles for {symbol} failed: {exc}") from exc
        return sorted(candles, key=lambda c: c.ts)[-limit:]
