"""Notification plugins. Secrets (webhook URLs with tokens, Telegram bot
token) come from named env vars, never from the config file."""
from __future__ import annotations

import json
import logging
import os
import urllib.request
from pathlib import Path
from typing import Any, Callable

from ..core.plugins import PluginRegistry
from ..models import AlertError, SignalEvent

log = logging.getLogger("crypto-price-alert")
Sender = Callable[[str, dict[str, Any]], None]


class Notifier:
    name = "notifier"

    def send(self, event: SignalEvent) -> None:  # pragma: no cover
        raise NotImplementedError


class ConsoleNotifier(Notifier):
    name = "console"

    def send(self, event: SignalEvent) -> None:
        log.info("ALERT %s", event.format())


class FileNotifier(Notifier):
    """Append one JSON object per line (JSONL audit trail)."""

    name = "file"

    def __init__(self, path: str):
        self.path = Path(path)

    def send(self, event: SignalEvent) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event.to_dict(), ensure_ascii=False) + "\n")


def _post_json(url: str, payload: dict[str, Any]) -> None:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        resp.read()


class WebhookNotifier(Notifier):
    """Generic JSON webhook; payload includes ``text`` for Slack/Discord-
    style receivers plus the full structured event."""

    name = "webhook"

    def __init__(self, url: str = "", url_env: str = "",
                 sender: Sender | None = None):
        self.url = url or (os.environ.get(url_env, "") if url_env else "")
        if not self.url.startswith(("https://", "http://")):
            raise AlertError("webhook notifier needs url or url_env pointing "
                             "to an http(s) endpoint")
        self._sender = sender or _post_json

    def send(self, event: SignalEvent) -> None:
        self._sender(self.url, {"text": event.format(),
                                "event": event.to_dict()})


class TelegramNotifier(Notifier):
    name = "telegram"

    def __init__(self, chat_id: str = "", token_env: str = "TELEGRAM_BOT_TOKEN",
                 sender: Sender | None = None):
        self.chat_id = chat_id or os.environ.get("TELEGRAM_CHAT_ID", "")
        self._token = os.environ.get(token_env, "")
        if not self.chat_id:
            raise AlertError("telegram notifier needs chat_id "
                             "(or TELEGRAM_CHAT_ID env)")
        if not self._token and sender is None:
            raise AlertError(f"telegram token env var {token_env} is not set")
        self._sender = sender or _post_json

    def send(self, event: SignalEvent) -> None:
        url = f"https://api.telegram.org/bot{self._token}/sendMessage"
        self._sender(url, {"chat_id": self.chat_id, "text": event.format()})


notify_registry: PluginRegistry[type[Notifier]] = PluginRegistry("notifier")
for _cls in (ConsoleNotifier, FileNotifier, WebhookNotifier, TelegramNotifier):
    notify_registry.register(_cls.name, _cls)


def build_notifier(cfg: dict[str, Any]) -> Notifier:
    if not isinstance(cfg, dict) or "type" not in cfg:
        raise AlertError(f"notifier config needs a 'type': {cfg!r}")
    kind = str(cfg["type"])
    cls = notify_registry.get(kind) if kind in notify_registry else None
    if cls is None:
        raise AlertError(f"unknown notifier type {kind!r}; available: "
                         f"{', '.join(notify_registry.names())}")
    kwargs = {k: v for k, v in cfg.items() if k != "type"}
    try:
        return cls(**kwargs)  # type: ignore[arg-type]
    except TypeError as exc:
        raise AlertError(f"bad options for notifier {kind!r}: {exc}") from exc


__all__ = ["ConsoleNotifier", "FileNotifier", "Notifier", "TelegramNotifier",
           "WebhookNotifier", "build_notifier", "notify_registry"]
