"""Decorators used across the project."""

from __future__ import annotations

import functools
import inspect
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, TypeVar, cast

from valutatrade_hub.core.models import TradeResult
from valutatrade_hub.infra.database import DatabaseManager
from valutatrade_hub.logging_config import LOGGER_NAME

F = TypeVar("F", bound=Callable[..., Any])


def _iso_now() -> str:
    return datetime.now(UTC).isoformat()


def _session_user_label() -> str:
    session = DatabaseManager().read("session.json", default={}) or {}
    username = session.get("username")
    user_id = session.get("user_id")
    if username:
        return f"user='{username}'"
    if user_id is not None:
        return f"user_id={user_id}"
    return "user=?"


def log_action(action: str, verbose: bool = False) -> Callable[[F], F]:
    """Log a domain action with result OK/ERROR.

    The decorator does not swallow exceptions: it logs and re-raises.

    Args:
        action: Action label (e.g. BUY/SELL/REGISTER/LOGIN).
        verbose: If True, logs extra fields (wallet before/after, estimated value).

    Returns:
        Callable: Decorated function.
    """

    def decorator(func: F) -> F:
        sig = inspect.signature(func)
        logger = logging.getLogger(LOGGER_NAME)

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            bound = sig.bind_partial(*args, **kwargs)
            bound.apply_defaults()

            currency_code = bound.arguments.get("currency")
            amount = bound.arguments.get("amount")
            base = bound.arguments.get("base_currency")

            prefix = f"{_iso_now()} {action} {_session_user_label()}"

            try:
                result = func(*args, **kwargs)

                if isinstance(result, TradeResult):
                    msg = (
                        f"{prefix} currency='{result.currency}' amount={result.amount:.4f} "
                        f"rate={result.rate:.2f} base='{result.base_currency}' result=OK"
                    )
                    if verbose:
                        msg += (
                            f" wallet={result.wallet_before:.4f}->{result.wallet_after:.4f} "
                            f"est={result.estimated_base_value:.2f}"
                        )
                    logger.info(msg)
                else:
                    # Fallback when a function does not return TradeResult.
                    parts = [prefix]
                    if currency_code is not None:
                        parts.append(f"currency='{currency_code}'")
                    if amount is not None:
                        try:
                            parts.append(f"amount={float(amount):.4f}")
                        except Exception:
                            parts.append(f"amount={amount!r}")
                    if base is not None:
                        parts.append(f"base='{base}'")
                    parts.append("result=OK")
                    logger.info(" ".join(parts))

                return result
            except Exception as e:
                parts = [prefix]
                if currency_code is not None:
                    parts.append(f"currency='{currency_code}'")
                if amount is not None:
                    try:
                        parts.append(f"amount={float(amount):.4f}")
                    except Exception:
                        parts.append(f"amount={amount!r}")
                if base is not None:
                    parts.append(f"base='{base}'")
                parts.append("result=ERROR")
                parts.append(f"error_type={type(e).__name__}")
                parts.append(f"error_message={str(e)!r}")
                logger.info(" ".join(parts))
                raise

        return cast(F, wrapper)

    return decorator


