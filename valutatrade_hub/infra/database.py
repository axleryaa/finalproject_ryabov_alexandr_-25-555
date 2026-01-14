"""Database abstraction over JSON storage (Singleton).

Implements a minimal JSON-based storage manager with safe write operations.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

from valutatrade_hub.core.utils import read_json, write_json
from valutatrade_hub.infra.settings import SettingsLoader

T = TypeVar("T")


class DatabaseManager:
    """Singleton manager for JSON storage."""

    _instance: DatabaseManager | None = None

    def __new__(cls) -> DatabaseManager:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._settings = SettingsLoader()
        return cls._instance

    def _path(self, filename: str) -> Path:
        data_dir = self._settings.data_dir()
        data_dir.mkdir(parents=True, exist_ok=True)
        return data_dir / filename

    def read(self, filename: str, default: Any) -> Any:
        """Read JSON file with default if missing.

        Args:
            filename: JSON filename under data directory.
            default: Default value if file doesn't exist.

        Returns:
            Any: Parsed JSON or default.
        """
        path = self._path(filename)
        data = read_json(path)
        return default if data is None else data

    def write(self, filename: str, data: Any) -> None:
        """Write JSON file atomically.

        Args:
            filename: JSON filename under data directory.
            data: JSON-serializable data.
        """
        write_json(self._path(filename), data)

    def update(self, filename: str, default: T, updater: Callable[[T], T]) -> T:
        """Read-modify-write helper.

        Args:
            filename: JSON filename under data directory.
            default: Default value if file doesn't exist.
            updater: Function that receives current value and returns updated value.

        Returns:
            T: Updated value that was written.
        """
        current = self.read(filename, default)
        updated = updater(current)
        self.write(filename, updated)
        return updated


