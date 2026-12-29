"""Exchange adapters: one module per venue, pure parsers + thin fetch."""
from .base import Exchange, split_symbol
from .binance import BinanceExchange
from .coinbase import CoinbaseExchange
from .kraken import KrakenExchange
from .okx import OkxExchange
from ..core.plugins import PluginRegistry

exchange_registry: PluginRegistry[type[Exchange]] = PluginRegistry("exchange")
for _cls in (BinanceExchange, CoinbaseExchange, KrakenExchange, OkxExchange):
    exchange_registry.register(_cls.name, _cls)


def build_exchange(name: str, **kw) -> Exchange:
    return exchange_registry.get(name)(**kw)


__all__ = ["BinanceExchange", "CoinbaseExchange", "Exchange", "KrakenExchange",
           "OkxExchange", "build_exchange", "exchange_registry", "split_symbol"]
