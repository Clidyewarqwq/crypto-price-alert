"""Shared data models."""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Any


class AlertError(ValueError):
    """Invalid config or unparseable exchange payload (user-facing)."""


@dataclass(frozen=True)
class Tick:
    exchange: str
    symbol: str          # canonical, e.g. BTCUSDT
    price: float
    ts: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Candle:
    ts: float            # open time, epoch seconds
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0


@dataclass(frozen=True)
class SignalEvent:
    rule: str
    symbol: str
    direction: str       # up | down | info
    price: float
    message: str
    ts: float = field(default_factory=time.time)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def format(self) -> str:
        arrow = {"up": "▲", "down": "▼"}.get(self.direction, "•")
        return f"{arrow} {self.symbol} {self.price:g} [{self.rule}] {self.message}"
