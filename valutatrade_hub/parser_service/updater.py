"""Rates updater for Parser Service."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from valutatrade_hub.core.utils import format_dt, validate_currency_code
from valutatrade_hub.parser_service.api_clients import BaseApiClient
from valutatrade_hub.parser_service.storage import (
    append_history,
    merge_pairs,
    read_rates_snapshot,
    write_rates_snapshot,
)

PARSER_LOGGER_NAME = "valutatrade.parser"


@dataclass(frozen=True)
class UpdateStats:
    """Summary of update process."""

    total_rates: int
    history_appended: int
    last_refresh: str
    errors: list[str]


class RatesUpdater:
    """Coordinates fetching, merging and persisting currency rates."""

    def __init__(
        self,
        clients: list[BaseApiClient],
        rates_path: str,
        history_path: str,
        logger: logging.Logger | None = None,
    ) -> None:
        self._clients = clients
        self._rates_path = rates_path
        self._history_path = history_path
        self._logger = logger or logging.getLogger(PARSER_LOGGER_NAME)

    def run_update(self, source: str | None = None) -> UpdateStats:
        """Run rates update.

        Args:
            source: Optional source filter ("coingecko" or "exchangerate").

        Returns:
            UpdateStats: Update summary.
        """
        start_dt = datetime.now(UTC)
        last_refresh = format_dt(start_dt)
        errors: list[str] = []

        updates_pairs: dict[str, dict] = {}
        history_records: list[dict] = []

        self._logger.info("Starting rates update...")

        for client in self._clients:
            cname = type(client).__name__
            if source:
                s = source.lower().strip()
                if s == "coingecko" and "CoinGecko" not in cname:
                    continue
                if s == "exchangerate" and "ExchangeRate" not in cname:
                    continue

            self._logger.info("Fetching from %s...", cname)
            try:
                rates, meta = client.fetch_rates()
                self._logger.info("Fetching from %s... OK (%d rates)", cname, len(rates))
            except Exception as e:
                msg = f"Failed to fetch from {cname}: {e}"
                self._logger.error(msg)
                errors.append(msg)
                continue

            updated_at = last_refresh
            src = meta.get("source", cname)

            for pair, rate in rates.items():
                pair = pair.strip().upper()
                if "_" not in pair:
                    continue
                frm, to = pair.split("_", 1)
                try:
                    frm = validate_currency_code(frm)
                    to = validate_currency_code(to)
                    rate_f = float(rate)
                except Exception:
                    continue

                updates_pairs[f"{frm}_{to}"] = {
                    "rate": rate_f,
                    "updated_at": updated_at,
                    "source": src,
                }

                rid = f"{frm}_{to}_{updated_at}"
                history_records.append(
                    {
                        "id": rid,
                        "from_currency": frm,
                        "to_currency": to,
                        "rate": rate_f,
                        "timestamp": updated_at,
                        "source": src,
                        "meta": meta,
                    }
                )

        snapshot = read_rates_snapshot(self._rates_path)
        existing_pairs = snapshot.get("pairs", {}) if isinstance(snapshot, dict) else {}
        merged_pairs = merge_pairs(existing_pairs, updates_pairs)

        self._logger.info("Writing %d rates to %s...", len(merged_pairs), self._rates_path)
        write_rates_snapshot(self._rates_path, merged_pairs, last_refresh)
        history_added = append_history(self._history_path, history_records)

        if errors:
            self._logger.info("Update completed with errors.")
        else:
            self._logger.info("Update successful.")

        return UpdateStats(
            total_rates=len(updates_pairs),
            history_appended=history_added,
            last_refresh=last_refresh,
            errors=errors,
        )


