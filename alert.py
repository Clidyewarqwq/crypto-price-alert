"""Backward-compatible entry point (original single-file script).

The implementation now lives in src/crypto_price_alert/ (exchanges /
indicators / signals / notify packages). This shim keeps
``python3 alert.py --config config.json`` working with the legacy
{"interval":..., "thresholds": {...}} config format.
"""
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from crypto_price_alert.cli import main as _main  # noqa: E402
from crypto_price_alert.signals import zone  # noqa: E402,F401  (legacy import)


def price(sym):  # legacy helper kept for importers of the old script
    from crypto_price_alert.exchanges import build_exchange
    return build_exchange("binance").fetch_price(sym).price


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.json")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    raise SystemExit(_main(["run", "--config", args.config]))


if __name__ == "__main__":
    main()
