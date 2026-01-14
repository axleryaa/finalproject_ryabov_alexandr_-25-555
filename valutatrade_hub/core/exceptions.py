"""Custom exceptions used by ValutaTrade Hub."""

from __future__ import annotations


class ValutaTradeError(Exception):
    """Base exception for domain/application errors."""


class InsufficientFundsError(ValutaTradeError):
    """Raised when wallet has not enough funds."""

    def __init__(self, available: float, required: float, code: str) -> None:
        message = (
            f"Недостаточно средств: доступно {available:.4f} {code}, "
            f"требуется {required:.4f} {code}"
        )
        super().__init__(message)
        self.available = float(available)
        self.required = float(required)
        self.code = code


class CurrencyNotFoundError(ValutaTradeError):
    """Raised when an unknown currency code is requested."""

    def __init__(self, code: str) -> None:
        message = f"Неизвестная валюта '{code}'"
        super().__init__(message)
        self.code = code


class ApiRequestError(ValutaTradeError):
    """Raised when a rate provider (stub/parser/external API) fails."""

    def __init__(self, reason: str) -> None:
        message = f"Ошибка при обращении к внешнему API: {reason}"
        super().__init__(message)
        self.reason = reason


