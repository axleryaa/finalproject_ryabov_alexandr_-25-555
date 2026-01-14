## ValutaTrade Hub (CLI)

Учебная платформа для регистрации пользователей, управления виртуальным портфелем и симуляции покупки/продажи валют через консоль.

![demo](demo.gif)

### Быстрый старт (Poetry)

- **Установка**:

```bash
poetry install
```

- **Команды Makefile**:

```bash
make install
make lint
make project
```

- **Запуск CLI** (команда по `Makefile`: `project`):

```bash
poetry run project --help
```

### Примеры команд

```bash
poetry run project register --username alice --password 1234
poetry run project login --username alice --password 1234
poetry run project show-portfolio
poetry run project buy --currency BTC --amount 0.05
poetry run project sell --currency BTC --amount 0.01
poetry run project get-rate --from USD --to BTC
poetry run project update-rates
poetry run project show-rates --top 5
```

### Данные

- `data/users.json` — список пользователей
- `data/portfolios.json` — портфели пользователей
- `data/rates.json` — кеш курсов

TTL кеша задаётся в `pyproject.toml` → `[tool.valutatrade].rates_ttl_seconds`.

### Parser Service (обновление курсов)

- **CoinGecko** работает без ключа (но требует интернет).
- **ExchangeRate-API** требует ключ: положите его в `.env` как `EXCHANGERATE_API_KEY=...`
  (или задайте переменную окружения вручную).

### show-rates (фильтры)

```bash
poetry run project show-rates --top 5
poetry run project show-rates --currency EUR
poetry run project show-rates --base USD
```



