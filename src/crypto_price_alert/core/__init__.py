"""Core: event bus + plugin registry. Leaf packages depend on core only."""
from .events import Event, EventBus
from .plugins import PluginRegistry, RegistryError

__all__ = ["Event", "EventBus", "PluginRegistry", "RegistryError"]
