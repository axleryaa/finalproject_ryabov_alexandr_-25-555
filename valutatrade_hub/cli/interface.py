"""Command line interface for ValutaTrade Hub.

This module is a thin adapter: it parses CLI arguments and calls core use-cases.
Business logic must live in `valutatrade_hub.core.usecases`.
"""

from __future__ import annotations

import argparse
import sys

from valutatrade_hub.core import usecases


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
            print(usecases.buy(args.currency, args.amount))
            return
        if args.command == "sell":
            print(usecases.sell(args.currency, args.amount))
            return
        if args.command == "get-rate":
            print(usecases.get_rate_text(args.from_currency, args.to_currency))
            return

        raise RuntimeError("Неизвестная команда")
    except ValueError as e:
        print(str(e), file=sys.stderr)
        raise SystemExit(1) from e


if __name__ == "__main__":
    main()


