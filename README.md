# crypto-price-alert

Multi-exchange crypto price alerts in pure Python (standard library only,
Python >= 3.10, no API keys). Polls public ticker endpoints, aggregates
prices across venues by median, evaluates threshold and indicator signal
rules, and notifies through pluggable channels.

Originally a 19-line BTC/ETH threshold script; the legacy config format
and `python3 alert.py --config config.json` entry point still work.

## Features

- **Exchanges** (`exchanges/`): Binance, Coinbase, Kraken, OKX public
  endpoints — ticker + candles, symbol format conversion (`BTCUSDT` ->
  `BTC-USD` / `XBTUSD` / `BTC-USDT`), pure parsers with injectable
  transport so tests run offline. One venue failing never stops the rest;
  cross-venue spread beyond `spread_warn_pct` is logged and published.
- **Aggregation**: median across venues. With only two venues the median
  is their mean — use three or more if one bad feed must not move the
  aggregate.
- **Indicators** (`indicators/`): SMA, EMA, Wilder RSI, MACD, Bollinger
  Bands, ATR, pct-change. Pure functions, warm-up as `None`.
- **Signals** (`signals/`): `threshold` (crossing-only, re-arms inside
  the band), `pct_move`, `ema_cross`, `rsi` (oversold/overbought entry),
  `macd_cross`, `bollinger_breakout`, and `composite` (all/any). Rules
  are edge-triggered: they fire on the crossing, not every poll.
- **Notifications** (`notify/`): `console`, `file` (JSONL audit trail),
  `webhook` (JSON + `text` field), `telegram`. Secrets come from env
  vars (`url_env`, `TELEGRAM_BOT_TOKEN`), never from the config file.
- **Engine**: per-symbol/per-rule cooldowns, event bus (`tick`, `signal`,
  `signal.suppressed`, `spread.warning`, `exchange.error`, ...), plugin
  registries for exchanges/signals/notifiers. See
  [docs/architecture.md](docs/architecture.md) and
  [docs/plugins.md](docs/plugins.md).

## Quick start

Legacy format (unchanged from the original script):

```bash
python3 alert.py --config config.json
# {"interval": 300, "thresholds": {"BTCUSDT": [48000, 50000], "ETHUSDT": [1500, 1600]}}
```

Full format (see [examples/config.json](examples/config.json)):

```bash
PYTHONPATH=src python3 -m crypto_price_alert run --config examples/config.json
PYTHONPATH=src python3 -m crypto_price_alert once --config examples/config.json
PYTHONPATH=src python3 -m crypto_price_alert price --exchange okx --symbol BTCUSDT
PYTHONPATH=src python3 -m crypto_price_alert plugins
```

`rules` may be a list (applies to every symbol) or a per-symbol object
(`"*"` = all symbols). Indicator rules fetch candles from the first venue
that provides them; threshold/pct rules use polled price history.

## Library use

```python
from crypto_price_alert import Engine, load_config
engine = Engine(load_config("examples/config.json"))
engine.bus.subscribe("signal", lambda e: print(e.payload))
fired = engine.poll_once()
```

## Limitations

- Polling, not websockets: latency is bounded by `interval` and venue
  rate limits. Keep intervals sane (>= 30 s for several symbols/venues).
- Public endpoints only; venue payload shapes can change — parsers raise
  `AlertError` with the venue name instead of crashing the loop.
- Signals are alerting heuristics, not trading advice; indicator values
  depend on the candle interval and venue chosen.

## Development

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v   # 10 tests, offline
```

## License

MIT — see [LICENSE](LICENSE).

## Support

Tips are welcome:

- TRC20 (USDT): `TTdkQmdTAsDrD5cFfNEP3iV3W8T7P7sphG`
