"""Currency hierarchy and registry.

Implements:
- Currency (ABC)
- FiatCurrency / CryptoCurrency
- get_currency(code) factory with a registry
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from .exceptions import CurrencyNotFoundError
from .utils import validate_currency_code


@dataclass(frozen=True)
class Currency(ABC):
    """Abstract currency.

    Attributes:
        name: Human-readable name (e.g. "US Dollar").
        code: ISO/ticker code (e.g. "USD", "BTC").
    """

    name: str
    code: str

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("name должен быть непустой строкой")
        object.__setattr__(self, "code", validate_currency_code(self.code))

    @abstractmethod
    def get_display_info(self) -> str:
        """Return human-readable representation for UI/logs."""


@dataclass(frozen=True)
class FiatCurrency(Currency):
    """Fiat currency.

    Attributes:
        issuing_country: Issuing country/zone (e.g. "United States").
    """

    issuing_country: str

    def __post_init__(self) -> None:
        super().__post_init__()
        if not isinstance(self.issuing_country, str) or not self.issuing_country.strip():
            raise ValueError("issuing_country должен быть непустой строкой")

    def get_display_info(self) -> str:
        """Return display info in expected format."""
        return f"[FIAT] {self.code} — {self.name} (Issuing: {self.issuing_country})"


@dataclass(frozen=True)
class CryptoCurrency(Currency):
    """Crypto currency.

    Attributes:
        algorithm: Consensus/mining algorithm (e.g. "SHA-256").
        market_cap: Last known market cap.
    """

    algorithm: str
    market_cap: float

    def __post_init__(self) -> None:
        super().__post_init__()
        if not isinstance(self.algorithm, str) or not self.algorithm.strip():
            raise ValueError("algorithm должен быть непустой строкой")
        object.__setattr__(self, "market_cap", float(self.market_cap))
        if self.market_cap < 0:
            raise ValueError("market_cap не может быть отрицательным")

    def get_display_info(self) -> str:
        """Return display info in expected format."""
        return (
            f"[CRYPTO] {self.code} — {self.name} "
            f"(Algo: {self.algorithm}, MCAP: {self.market_cap:.2e})"
        )


_REGISTRY: dict[str, Currency] = {
    "USD": FiatCurrency(name="US Dollar", code="USD", issuing_country="United States"),
    "EUR": FiatCurrency(name="Euro", code="EUR", issuing_country="Eurozone"),
    "RUB": FiatCurrency(name="Russian Ruble", code="RUB", issuing_country="Russia"),
    "BTC": CryptoCurrency(name="Bitcoin", code="BTC", algorithm="SHA-256", market_cap=1.12e12),
    "ETH": CryptoCurrency(name="Ethereum", code="ETH", algorithm="Ethash", market_cap=4.50e11),
}


def get_supported_currency_codes() -> list[str]:
    """Return sorted list of supported currency codes."""
    return sorted(_REGISTRY.keys())


def get_currency(code: str) -> Currency:
    """Get currency instance by code.

    Args:
        code: Currency code.

    Returns:
        Currency: Currency instance from registry.

    Raises:
        CurrencyNotFoundError: If currency is not registered.
    """
    normalized = validate_currency_code(code)
    cur = _REGISTRY.get(normalized)
    if cur is None:
        raise CurrencyNotFoundError(normalized)
    return cur


