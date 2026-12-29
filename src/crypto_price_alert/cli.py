"""CLI: run / once / price / plugins."""
from __future__ import annotations

import argparse
import json
import logging
import sys

from .config import load_config
from .engine import Engine
from .exchanges import build_exchange, exchange_registry
from .models import AlertError
from .notify import notify_registry
from .signals import signal_registry


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="crypto-price-alert",
        description="Multi-exchange crypto price alerts: threshold and "
                    "indicator signals, pluggable notifications.")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="poll forever")
    run.add_argument("--config", default="config.json")
    run.add_argument("--iterations", type=int, default=None,
                     help="stop after N polls (default: forever)")
    once = sub.add_parser("once", help="single poll, print fired signals as JSON")
    once.add_argument("--config", default="config.json")
    price = sub.add_parser("price", help="fetch one price and exit")
    price.add_argument("--exchange", default="binance",
                       choices=exchange_registry.names())
    price.add_argument("--symbol", default="BTCUSDT")
    sub.add_parser("plugins", help="list registered exchanges/signals/notifiers")
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    args = build_parser().parse_args(argv)
    try:
        if args.command == "plugins":
            print(json.dumps({
                "exchanges": exchange_registry.names(),
                "signals": signal_registry.names() + ["composite"],
                "notifiers": notify_registry.names()}, indent=2))
            return 0
        if args.command == "price":
            tick = build_exchange(args.exchange).fetch_price(args.symbol)
            print(json.dumps(tick.to_dict(), indent=2))
            return 0
        cfg = load_config(args.config)
        engine = Engine(cfg)
        if args.command == "once":
            fired = engine.poll_once()
            print(json.dumps([e.to_dict() for e in fired], indent=2))
            return 0
        engine.run(max_iterations=args.iterations)
        return 0
    except AlertError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:  # pragma: no cover
        return 130


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
