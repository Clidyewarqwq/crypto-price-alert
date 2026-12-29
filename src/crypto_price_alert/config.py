"""Config loading. The original flat format still works:

    {"interval": 300, "thresholds": {"BTCUSDT": [48000, 50000]}}

and is upgraded in-memory to the full format:

    {"interval": 60, "exchanges": ["binance", "okx"],
     "symbols": ["BTCUSDT"],
     "rules": [{"type": "threshold", "low": 48000, "high": 50000},
               {"type": "rsi", "period": 14}],
     "notifiers": [{"type": "console"}, {"type": "file", "path": "alerts.jsonl"}],
     "cooldown_s": 900, "candle_interval": "1h", "history": 200}
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .exchanges import build_exchange, exchange_registry
from .exchanges.base import canonical
from .models import AlertError
from .notify import Notifier, build_notifier
from .signals import Rule, ThresholdCrossRule, build_rule


@dataclass
class AlertConfig:
    interval: float = 300.0
    exchanges: list[str] = field(default_factory=lambda: ["binance"])
    symbols: list[str] = field(default_factory=lambda: ["BTCUSDT"])
    # symbol -> rules; "*" rules apply to every symbol
    rules: dict[str, list[Rule]] = field(default_factory=dict)
    notifiers: list[Notifier] = field(default_factory=list)
    cooldown_s: float = 0.0
    candle_interval: str = "1h"
    history: int = 200
    spread_warn_pct: float = 1.0

    def rules_for(self, symbol: str) -> list[Rule]:
        return self.rules.get(symbol, []) + self.rules.get("*", [])

    def build_exchanges(self, opener=None):
        return [build_exchange(name, opener=opener) for name in self.exchanges]


def _validate(cfg: AlertConfig) -> AlertConfig:
    if cfg.interval <= 0:
        raise AlertError("interval must be > 0")
    if not cfg.exchanges:
        raise AlertError("at least one exchange is required")
    for name in cfg.exchanges:
        if name not in exchange_registry:
            raise AlertError(f"unknown exchange {name!r}; available: "
                             f"{', '.join(exchange_registry.names())}")
    if not cfg.symbols:
        raise AlertError("at least one symbol is required")
    cfg.symbols = [canonical(s) for s in cfg.symbols]
    if cfg.cooldown_s < 0 or cfg.history < 2:
        raise AlertError("cooldown_s must be >= 0 and history >= 2")
    if not cfg.notifiers:
        from .notify import ConsoleNotifier
        cfg.notifiers = [ConsoleNotifier()]
    return cfg


def config_from_dict(obj: Any) -> AlertConfig:
    if not isinstance(obj, dict):
        raise AlertError("config must be a JSON object")
    if "thresholds" in obj and "rules" not in obj:
        # legacy format from the original alert.py
        thresholds = obj["thresholds"]
        if not isinstance(thresholds, dict) or not thresholds:
            raise AlertError("thresholds must be a non-empty object")
        rules: dict[str, list[Rule]] = {}
        for symbol, band in thresholds.items():
            if not (isinstance(band, (list, tuple)) and len(band) == 2):
                raise AlertError(f"thresholds[{symbol!r}] must be [low, high]")
            rules[canonical(symbol)] = [ThresholdCrossRule(float(band[0]),
                                                           float(band[1]))]
        return _validate(AlertConfig(
            interval=float(obj.get("interval", 300)),
            exchanges=list(obj.get("exchanges", ["binance"])),
            symbols=list(thresholds.keys()), rules=rules,
            cooldown_s=float(obj.get("cooldown_s", 0))))
    raw_rules = obj.get("rules", [])
    rules = {}
    if isinstance(raw_rules, dict):  # per-symbol mapping
        for symbol, specs in raw_rules.items():
            key = "*" if symbol == "*" else canonical(symbol)
            rules[key] = [build_rule(s) for s in specs]
    elif isinstance(raw_rules, list):  # applies to all symbols
        rules["*"] = [build_rule(s) for s in raw_rules]
    else:
        raise AlertError("rules must be a list or per-symbol object")
    return _validate(AlertConfig(
        interval=float(obj.get("interval", 300)),
        exchanges=list(obj.get("exchanges", ["binance"])),
        symbols=list(obj.get("symbols", ["BTCUSDT"])),
        rules=rules,
        notifiers=[build_notifier(n) for n in obj.get("notifiers", [])],
        cooldown_s=float(obj.get("cooldown_s", 0)),
        candle_interval=str(obj.get("candle_interval", "1h")),
        history=int(obj.get("history", 200)),
        spread_warn_pct=float(obj.get("spread_warn_pct", 1.0))))


def load_config(path: str | Path) -> AlertConfig:
    p = Path(path)
    if not p.is_file():
        raise AlertError(f"config not found: {p}")
    try:
        return config_from_dict(json.loads(p.read_text(encoding="utf-8")))
    except json.JSONDecodeError as exc:
        raise AlertError(f"{p}: invalid JSON: {exc.msg}") from exc
