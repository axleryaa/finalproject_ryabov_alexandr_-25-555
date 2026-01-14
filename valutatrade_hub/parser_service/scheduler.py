"""Simple periodic scheduler for Parser Service.

This is a lightweight scheduler based on sleep loop.
"""

from __future__ import annotations

import logging
import time

from valutatrade_hub.parser_service.updater import RatesUpdater


def run_periodic(updater: RatesUpdater, interval_seconds: int, source: str | None = None) -> None:
    """Run updater periodically in the current thread.

    Args:
        updater: RatesUpdater instance.
        interval_seconds: Interval between updates.
        source: Optional source filter.
    """
    logger = logging.getLogger("valutatrade.parser")
    interval_seconds = max(1, int(interval_seconds))
    logger.info("Starting periodic updates every %d seconds", interval_seconds)
    while True:
        updater.run_update(source=source)
        time.sleep(interval_seconds)


