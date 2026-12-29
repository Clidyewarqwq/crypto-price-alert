# Changelog

## 0.2.0 - 2026-12-29

- Restructured from a single 19-line script into packages
  (`core`/`exchanges`/`indicators`/`signals`/`notify`) with an event bus
  and plugin registries; `alert.py` remains as a compatibility shim and
  the legacy `{"thresholds": ...}` config still works.
- Exchanges: Binance, Coinbase, Kraken, OKX (public ticker + candles,
  symbol conversion, median aggregation, spread warnings).
- Indicators: SMA, EMA, RSI, MACD, Bollinger, ATR, pct-change.
- Signals: threshold crossing, pct move, EMA cross, RSI zones, MACD
  cross, Bollinger breakout, composite all/any; cooldowns.
- Notifiers: console, JSONL file, webhook, Telegram (env-var secrets).
- CLI `run`/`once`/`price`/`plugins`, pyproject, CI, docs, offline tests.

## 0.1.0

- BTC/ETH threshold alerts via Binance public API, crossing-only.
