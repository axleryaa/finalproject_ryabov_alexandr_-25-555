"""Command line interface for ValutaTrade Hub.

This module is a thin adapter: it parses CLI arguments and calls core use-cases.
Business logic must live in `valutatrade_hub.core.usecases`.
"""

from __future__ import annotations

import argparse
import sys

from valutatrade_hub.core import usecases
from valutatrade_hub.core.currencies import get_supported_currency_codes
from valutatrade_hub.core.exceptions import ApiRequestError, CurrencyNotFoundError, InsufficientFundsError
from valutatrade_hub.logging_config import setup_logging


def _format_trade(action: str, trade: usecases.TradeResult) -> str:
    """Format TradeResult into a CLI-friendly message."""
    est_label = "Оценочная стоимость" if action == "BUY" else "Оценочная выручка"
    return "\n".join(
        [
            f"{'Покупка' if action == 'BUY' else 'Продажа'} выполнена: {trade.amount:.4f} {trade.currency} "
            f"по курсу {trade.rate:,.2f} {trade.base_currency}/{trade.currency}".replace(",", " "),
            "Изменения в портфеле:",
            f"- {trade.currency}: было {trade.wallet_before:.4f} -> стало {trade.wallet_after:.4f}",
            f"{est_label}: {trade.estimated_base_value:,.2f} {trade.base_currency}".replace(",", " "),
        ]
    )


def _build_parser() -> argparse.ArgumentParser:
    """Create and configure argument parser.

    Returns:
        argparse.ArgumentParser: Configured parser.
    """
    parser = argparse.ArgumentParser(prog="project", description="ValutaTrade Hub CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_register = sub.add_parser("register", help="Зарегистрировать пользователя")
    p_register.add_argument("--username", required=True, type=str)
    p_register.add_argument("--password", required=True, type=str)

    p_login = sub.add_parser("login", help="Войти в систему")
    p_login.add_argument("--username", required=True, type=str)
    p_login.add_argument("--password", required=True, type=str)

    p_show = sub.add_parser("show-portfolio", help="Показать портфель")
    p_show.add_argument("--base", required=False, default="USD", type=str)

    p_buy = sub.add_parser("buy", help="Купить валюту")
    p_buy.add_argument("--currency", required=True, type=str)
    p_buy.add_argument("--amount", required=True, type=float)

    p_sell = sub.add_parser("sell", help="Продать валюту")
    p_sell.add_argument("--currency", required=True, type=str)
    p_sell.add_argument("--amount", required=True, type=float)

    p_rate = sub.add_parser("get-rate", help="Получить курс валюты")
    p_rate.add_argument("--from", dest="from_currency", required=True, type=str)
    p_rate.add_argument("--to", dest="to_currency", required=True, type=str)

    return parser


def main(argv: list[str] | None = None) -> None:
    """CLI entry point.

    Args:
        argv: Optional argument list (defaults to sys.argv).

    Raises:
        SystemExit: On invalid input or on business-level validation errors.
    """
    setup_logging()
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "register":
            print(usecases.register(args.username, args.password))
            return
        if args.command == "login":
            print(usecases.login(args.username, args.password))
            return
        if args.command == "show-portfolio":
            print(usecases.show_portfolio(args.base))
            return
        if args.command == "buy":
            trade = usecases.buy(args.currency, args.amount)
            print(_format_trade("BUY", trade))
            return
        if args.command == "sell":
            trade = usecases.sell(args.currency, args.amount)
            print(_format_trade("SELL", trade))
            return
        if args.command == "get-rate":
            print(usecases.get_rate_text(args.from_currency, args.to_currency))
            return

        raise RuntimeError("Неизвестная команда")
    except InsufficientFundsError as e:
        print(str(e), file=sys.stderr)
        raise SystemExit(1) from e
    except CurrencyNotFoundError as e:
        codes = ", ".join(get_supported_currency_codes())
        print(str(e), file=sys.stderr)
        print(f"Поддерживаемые коды: {codes}", file=sys.stderr)
        print("Подсказка: project get-rate --help", file=sys.stderr)
        raise SystemExit(1) from e
    except ApiRequestError as e:
        print(str(e), file=sys.stderr)
        print("Повторите попытку позже или проверьте сеть/доступность Parser Service.", file=sys.stderr)
        raise SystemExit(1) from e
    except ValueError as e:
        print(str(e), file=sys.stderr)
        raise SystemExit(1) from e


if __name__ == "__main__":
    main()


