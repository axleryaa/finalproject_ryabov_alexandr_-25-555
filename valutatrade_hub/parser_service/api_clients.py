"""External API clients for Parser Service."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any

import requests

from valutatrade_hub.core.exceptions import ApiRequestError
from valutatrade_hub.core.utils import validate_currency_code
from valutatrade_hub.parser_service.config import ParserConfig


class BaseApiClient(ABC):
    """Base API client abstraction."""

    @abstractmethod
    def fetch_rates(self) -> tuple[dict[str, float], dict[str, Any]]:
        """Fetch rates.

        Returns:
            (rates, meta):
                rates: Mapping like {"BTC_USD": 59337.21}
                meta:  Extra metadata for logging/history.

        Raises:
            ApiRequestError: On network/API failure.
        """


class CoinGeckoClient(BaseApiClient):
    """Client for CoinGecko rates (crypto -> USD)."""

    def __init__(self, config: ParserConfig) -> None:
        self._cfg = config

    def fetch_rates(self) -> tuple[dict[str, float], dict[str, Any]]:
        ids = [self._cfg.crypto_id_map.get(c) for c in self._cfg.crypto_currencies]
        ids = [i for i in ids if i]
        if not ids:
            return {}, {"source": "CoinGecko", "note": "no crypto ids configured"}

        params = {"ids": ",".join(ids), "vs_currencies": self._cfg.base_currency.lower()}
        url = self._cfg.coingecko_url
        start = time.perf_counter()
        try:
            resp = requests.get(url, params=params, timeout=self._cfg.request_timeout)
        except requests.exceptions.RequestException as e:
            raise ApiRequestError(f"CoinGecko: {e}") from e
        ms = int((time.perf_counter() - start) * 1000)

        if resp.status_code != 200:
            raise ApiRequestError(f"CoinGecko: HTTP {resp.status_code}")

        try:
            data = resp.json()
        except Exception as e:
            raise ApiRequestError("CoinGecko: invalid JSON") from e

        rates: dict[str, float] = {}
        vs = self._cfg.base_currency.lower()
        # reverse map id -> code
        inv = {v: k for k, v in self._cfg.crypto_id_map.items()}
        for coin_id, payload in data.items():
            code = inv.get(coin_id)
            if not code:
                continue
            code = validate_currency_code(code)
            try:
                rate = float(payload[vs])
            except Exception:
                continue
            pair = f"{code}_{validate_currency_code(self._cfg.base_currency)}"
            rates[pair] = rate

        meta = {
            "source": "CoinGecko",
            "request_ms": ms,
            "status_code": resp.status_code,
            "etag": resp.headers.get("ETag"),
        }
        return rates, meta


class ExchangeRateApiClient(BaseApiClient):
    """Client for ExchangeRate-API (fiat rates with base currency)."""

    def __init__(self, config: ParserConfig) -> None:
        self._cfg = config

    def fetch_rates(self) -> tuple[dict[str, float], dict[str, Any]]:
        if not self._cfg.exchangerate_api_key:
            raise ApiRequestError("ExchangeRate-API: missing EXCHANGERATE_API_KEY")

        base = validate_currency_code(self._cfg.base_currency)
        url = f"{self._cfg.exchangerate_api_url}/{self._cfg.exchangerate_api_key}/latest/{base}"

        start = time.perf_counter()
        try:
            resp = requests.get(url, timeout=self._cfg.request_timeout)
        except requests.exceptions.RequestException as e:
            raise ApiRequestError(f"ExchangeRate-API: {e}") from e
        ms = int((time.perf_counter() - start) * 1000)

        if resp.status_code == 429:
            raise ApiRequestError("ExchangeRate-API: HTTP 429 Too Many Requests")
        if resp.status_code != 200:
            raise ApiRequestError(f"ExchangeRate-API: HTTP {resp.status_code}")

        try:
            data = resp.json()
        except Exception as e:
            raise ApiRequestError("ExchangeRate-API: invalid JSON") from e

        if data.get("result") != "success":
            raise ApiRequestError(f"ExchangeRate-API: result={data.get('result')!r}")

        # API can return either "rates" (per assignment example)
        # or "conversion_rates" (common v6 format).
        rates_dict = data.get("rates") or data.get("conversion_rates") or {}
        rates: dict[str, float] = {}

        # For each fiat currency: response contains BASE->CUR. We store both directions.
        for code in self._cfg.fiat_currencies:
            code = validate_currency_code(code)
            if code not in rates_dict:
                continue
            try:
                base_to_code = float(rates_dict[code])
            except Exception:
                continue
            # BASE_CODE (USD)->CODE (EUR)
            rates[f"{base}_{code}"] = base_to_code
            if base_to_code != 0:
                # CODE->BASE (EUR->USD)
                rates[f"{code}_{base}"] = 1.0 / base_to_code

        meta = {
            "source": "ExchangeRate-API",
            "request_ms": ms,
            "status_code": resp.status_code,
            "time_last_update_utc": data.get("time_last_update_utc"),
        }
        return rates, meta


