"""Project settings loader (Singleton).

Singleton is implemented via `__new__`:
- simple and explicit
- avoids extra dependencies
- safe for repeated imports (returns same instance)
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any, Optional

from valutatrade_hub.core.utils import project_root


class SettingsLoader:
    """Load and cache project configuration.

    Settings are loaded from `pyproject.toml` section `[tool.valutatrade]`.
    The instance is a singleton within the process.
    """

    _instance: Optional["SettingsLoader"] = None

    def __new__(cls) -> "SettingsLoader":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._data = {}
            cls._instance.reload()
        return cls._instance

    def reload(self) -> None:
        """Reload settings from pyproject.toml."""
        pyproject = project_root() / "pyproject.toml"
        if not pyproject.exists():
            self._data = {}
            return

        raw = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        tool = raw.get("tool", {})
        self._data = tool.get("valutatrade", {}) or {}

    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value.

        Args:
            key: Config key.
            default: Default value if key is missing.

        Returns:
            Any: Config value or default.
        """
        return self._data.get(key, default)

    def data_dir(self) -> Path:
        """Return configured data directory."""
        return project_root() / str(self.get("data_dir", "data"))

    def logs_dir(self) -> Path:
        """Return configured logs directory."""
        return project_root() / str(self.get("logs_dir", "logs"))

    def rates_ttl_seconds(self) -> int:
        """Return TTL for cached rates."""
        return int(self.get("rates_ttl_seconds", 300))

    def default_base_currency(self) -> str:
        """Return default base currency."""
        return str(self.get("default_base_currency", "USD")).upper()

    def initial_usd_balance(self) -> float:
        """Return initial virtual USD balance for new portfolios."""
        return float(self.get("initial_usd_balance", 10_000.0))


