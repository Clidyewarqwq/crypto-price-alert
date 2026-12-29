# Architecture

Go-monorepo style: small packages, one `core`, no upward imports.
`alert.py` at the repo root is a compatibility shim for the original
single-file script and its legacy config format.

```text
src/crypto_price_alert/
  core/        events.py (EventBus) + plugins.py (PluginRegistry)
  models.py    Tick / Candle / SignalEvent / AlertError
  exchanges/   base.py + binance.py coinbase.py kraken.py okx.py
  indicators/  SMA EMA RSI MACD Bollinger ATR pct_change (pure functions)
  signals/     threshold / pct_move / ema_cross / rsi / macd_cross /
               bollinger_breakout / composite rules
  notify/      console / file(JSONL) / webhook / telegram plugins
  config.py    legacy + full config formats
  engine.py    fetch -> median aggregate -> rules -> notify, cooldowns
  cli.py       run / once / price / plugins
docs/ examples/ tests/
```

Events published on the bus: `tick`, `exchange.error`, `spread.warning`,
`signal`, `signal.suppressed` (cooldown), `notify.error`,
`engine.started/stopped`. A failing exchange, rule or notifier never
stops the others.

Price aggregation is the median across venues — with only two venues the
median is their mean, so use three or more venues if one bad feed must
not be able to move the aggregate. Cross-venue spread beyond
`spread_warn_pct` is logged and published either way.
