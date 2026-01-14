"""Logging configuration for ValutaTrade Hub."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from valutatrade_hub.infra.settings import SettingsLoader


LOGGER_NAME = "valutatrade.actions"


def setup_logging() -> None:
    """Configure application logging.

    Sets up a rotating file handler at `logs/actions.log`.
    The function is idempotent (safe to call multiple times).
    """
    settings = SettingsLoader()
    logs_dir = settings.logs_dir()
    logs_dir.mkdir(parents=True, exist_ok=True)

    log_path = logs_dir / "actions.log"
    max_bytes = int(settings.get("log_max_bytes", 1_048_576))
    backup_count = int(settings.get("log_backup_count", 5))
    level_name = str(settings.get("log_level", "INFO")).upper()
    level = getattr(logging, level_name, logging.INFO)

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    logger.propagate = False

    # Avoid duplicate handlers on repeated setup calls.
    for h in logger.handlers:
        if isinstance(h, RotatingFileHandler) and getattr(h, "baseFilename", "") == str(log_path):
            return

    handler = RotatingFileHandler(
        filename=str(log_path),
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    handler.setLevel(level)
    handler.setFormatter(logging.Formatter(fmt="%(levelname)s %(message)s"))
    logger.addHandler(handler)


