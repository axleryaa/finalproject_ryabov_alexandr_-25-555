"""Parser Service configuration.

ExchangeRate-API key is loaded from:
- `.env` via pydantic-settings (preferred)
- process environment variables (fallback)
"""

from __future__ import annotations

from dataclasses import dataclass, field

from pydantic_settings import BaseSettings, SettingsConfigDict


class ParserEnv(BaseSettings):
    """Environment-backed settings for Parser Service."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    EXCHANGERATE_API_KEY: str | None = None


@dataclass(frozen=True)
class ParserConfig:
    """Configuration for Parser Service."""

    exchangerate_api_key: str | None = field(
        default_factory=lambda: ParserEnv().EXCHANGERATE_API_KEY
    )

    coingecko_url: str = "https://api.coingecko.com/api/v3/simple/price"
    exchangerate_api_url: str = "https://v6.exchangerate-api.com/v6"

    base_currency: str = "USD"
    fiat_currencies: tuple[str, ...] = ("EUR", "GBP", "RUB")
    crypto_currencies: tuple[str, ...] = ("BTC", "ETH", "SOL")

    crypto_id_map: dict[str, str] = field(
        default_factory=lambda: {"BTC": "bitcoin", "ETH": "ethereum", "SOL": "solana"}
    )

    request_timeout: int = 10

    rates_file_path: str = "data/rates.json"
    history_file_path: str = "data/exchange_rates.json"


