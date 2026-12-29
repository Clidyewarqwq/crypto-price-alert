# Plugins

Three registries, same contract: register by name, duplicates raise,
unknown names list what is available.

```python
from crypto_price_alert.exchanges import exchange_registry
from crypto_price_alert.signals import signal_registry, Rule
from crypto_price_alert.notify import notify_registry, Notifier

class MyRule(Rule):
    name = "my_rule"
    def evaluate(self, symbol, prices, candles=None):
        ...

signal_registry.register("my_rule", MyRule)   # then {"type": "my_rule"} in config
```

Exchanges implement `ticker_url`/`parse_ticker` (pure) and optionally
candles; fetching goes through an injectable `opener(url) -> JSON`, which
is how the test suite runs fully offline. Notifier secrets come from env
vars (`url_env`, `TELEGRAM_BOT_TOKEN`), never from the config file.
