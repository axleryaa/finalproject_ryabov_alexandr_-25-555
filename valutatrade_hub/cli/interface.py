"""Command line interface for ValutaTrade Hub.

This module is a thin adapter: it parses CLI arguments and calls core use-cases.
Business logic must live in `valutatrade_hub.core.usecases`.
"""

from __future__ import annotations

import argparse
import sys

from prettytable import PrettyTable

from valutatrade_hub.core import usecases
from valutatrade_hub.core.currencies import get_supported_currency_codes
from valutatrade_hub.core.exceptions import (
    ApiRequestError,
    CurrencyNotFoundError,
    InsufficientFundsError,
)
from valutatrade_hub.core.utils import project_root, read_json, validate_currency_code
from valutatrade_hub.logging_config import setup_logging
from valutatrade_hub.parser_service.api_clients import CoinGeckoClient, ExchangeRateApiClient
from valutatrade_hub.parser_service.config import ParserConfig
from valutatrade_hub.parser_service.updater import RatesUpdater


def _format_trade(action: str, trade: usecases.TradeResult) -> str:
    """Format TradeResult into a CLI-friendly message."""
    action_text = "Покупка" if action == "BUY" else "Продажа"
    est_label = "Оценочная стоимость" if action == "BUY" else "Оценочная выручка"
    title = (
        f"{action_text} выполнена: {trade.amount:.4f} {trade.currency} "
        f"по курсу {trade.rate:,.2f} {trade.base_currency}/{trade.currency}"
    ).replace(",", " ")
    est_line = f"{est_label}: {trade.estimated_base_value:,.2f} {trade.base_currency}".replace(
        ",",
        " ",
    )
    return "\n".join(
        [
            title,
            "Изменения в портфеле:",
            f"- {trade.currency}: было {trade.wallet_before:.4f} -> стало {trade.wallet_after:.4f}",
            est_line,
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

    p_update = sub.add_parser("update-rates", help="Обновить курсы через Parser Service")
    p_update.add_argument(
        "--source",
        required=False,
        choices=["coingecko", "exchangerate"],
        help="Обновить только выбранный источник",
    )

    p_show_rates = sub.add_parser("show-rates", help="Показать курсы из локального кеша")
    p_show_rates.add_argument(
        "--currency",
        required=False,
        type=str,
        help="Фильтр по валюте (например BTC)",
    )
    p_show_rates.add_argument(
        "--top",
        required=False,
        type=int,
        help="Показать N самых дорогих (по rate)",
    )
    p_show_rates.add_argument(
        "--base",
        required=False,
        type=str,
        help="Фильтр по базовой валюте (например USD)",
    )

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
        if args.command == "update-rates":
            cfg = ParserConfig()
            clients = [CoinGeckoClient(cfg), ExchangeRateApiClient(cfg)]
            updater = RatesUpdater(
                clients=clients,
                rates_path=cfg.rates_file_path,
                history_path=cfg.history_file_path,
            )
            print("INFO: Starting rates update...")
            stats = updater.run_update(source=args.source)
            if stats.errors:
                for e in stats.errors:
                    print(f"ERROR: {e}")
                print("Update completed with errors. Check logs/parser.log for details.")
            else:
                print("Update successful.")
            print(
                f"Total rates updated: {stats.total_rates}. Last refresh: {stats.last_refresh}"
            )
            return
        if args.command == "show-rates":
            path = project_root() / "data" / "rates.json"
            raw = read_json(path)
            if not raw:
                print(
                    "Локальный кеш курсов пуст. Выполните 'update-rates', чтобы загрузить данные."
                )
                return
            pairs = raw.get("pairs") if isinstance(raw, dict) else None
            if not isinstance(pairs, dict) or not pairs:
                print(
                    "Локальный кеш курсов пуст. Выполните 'update-rates', чтобы загрузить данные."
                )
                return

            currency_filter = validate_currency_code(args.currency) if args.currency else None
            base_filter = validate_currency_code(args.base) if args.base else None

            items: list[tuple[str, float, str, str]] = []
            for pair, info in pairs.items():
                if not isinstance(info, dict):
                    continue
                if "_" not in pair:
                    continue
                frm, to = pair.split("_", 1)
                if currency_filter and frm != currency_filter and to != currency_filter:
                    continue
                if base_filter and to != base_filter:
                    continue
                try:
                    rate = float(info["rate"])
                    updated_at = str(info.get("updated_at", ""))
                    source = str(info.get("source", ""))
                except Exception:
                    continue
                items.append((pair, rate, updated_at, source))

            if not items:
                if currency_filter:
                    print(f"Курс для '{currency_filter}' не найден в кеше.")
                else:
                    print("Нет подходящих данных в кеше.")
                return

            if args.top:
                items.sort(key=lambda x: x[1], reverse=True)
                items = items[: max(1, int(args.top))]
            else:
                items.sort(key=lambda x: x[0])

            last_refresh = raw.get("last_refresh") if isinstance(raw, dict) else None
            if last_refresh:
                print(f"Rates from cache (updated at {last_refresh}):")
            else:
                print("Rates from cache:")

            table = PrettyTable()
            table.field_names = ["Pair", "Rate", "Updated at", "Source"]
            table.align = "l"
            table.align["Rate"] = "r"
            for pair, rate, updated_at, source in items:
                table.add_row([pair, rate, updated_at, source])
            print(table.get_string())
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
        print(
            "Повторите попытку позже или проверьте сеть/доступность Parser Service.",
            file=sys.stderr,
        )
        raise SystemExit(1) from e
    except ValueError as e:
        print(str(e), file=sys.stderr)
        raise SystemExit(1) from e


if __name__ == "__main__":
    main()


