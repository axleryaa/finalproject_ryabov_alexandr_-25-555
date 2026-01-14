"""Logging configuration for ValutaTrade Hub."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from valutatrade_hub.infra.settings import SettingsLoader

LOGGER_NAME = "valutatrade.actions"
PARSER_LOGGER_NAME = "valutatrade.parser"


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
        is_target_file = getattr(h, "baseFilename", "") == str(log_path)
        if isinstance(h, RotatingFileHandler) and is_target_file:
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

    # Parser service logger
    parser_logger = logging.getLogger(PARSER_LOGGER_NAME)
    parser_logger.setLevel(level)
    parser_logger.propagate = False

    parser_path = logs_dir / "parser.log"
    for h in parser_logger.handlers:
        is_target_file = getattr(h, "baseFilename", "") == str(parser_path)
        if isinstance(h, RotatingFileHandler) and is_target_file:
            return

    parser_handler = RotatingFileHandler(
        filename=str(parser_path),
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    parser_handler.setLevel(level)
    parser_handler.setFormatter(logging.Formatter(fmt="%(levelname)s %(message)s"))
    parser_logger.addHandler(parser_handler)


