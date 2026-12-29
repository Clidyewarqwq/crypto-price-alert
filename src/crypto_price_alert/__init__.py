"""crypto-price-alert: multi-exchange price alerts with indicator signals."""
from .config import AlertConfig, config_from_dict, load_config
from .core import Event, EventBus, PluginRegistry
from .engine import Engine, aggregate
from .exchanges import build_exchange, exchange_registry
from .models import AlertError, Candle, SignalEvent, Tick
from .notify import build_notifier, notify_registry
from .signals import build_rule, signal_registry, zone

__version__ = "0.2.0"
__all__ = ["AlertConfig", "AlertError", "Candle", "Engine", "Event",
           "EventBus", "PluginRegistry", "SignalEvent", "Tick", "aggregate",
           "build_exchange", "build_notifier", "build_rule", "config_from_dict",
           "exchange_registry", "load_config", "notify_registry",
           "signal_registry", "zone", "__version__"]
