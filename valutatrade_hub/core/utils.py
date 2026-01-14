"""Utility helpers for ValutaTrade Hub.

This module contains:
- JSON file helpers for the simple local storage
- input validators used across the project
- password hashing helpers (pseudo one-way hash per assignment spec)
- datetime helpers and rate cache helpers
"""

from __future__ import annotations

import json
import os
import secrets
import string
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any


DATA_DIR_NAME = "data"


def project_root() -> Path:
    """Return project root directory.

    Returns:
        Path: Absolute path to the project root.
    """
    return Path(__file__).resolve().parents[2]


def data_dir() -> Path:
    """Return path to the data directory.

    Returns:
        Path: Absolute path to the `data/` directory.
    """
    return project_root() / DATA_DIR_NAME


def ensure_data_files_exist() -> None:
    """Create `data/` and default JSON files if they don't exist."""
    data_dir().mkdir(parents=True, exist_ok=True)
    for name, default in (
        ("users.json", []),
        ("portfolios.json", []),
        (
            "rates.json",
            {
                "source": "Stub",
                "last_refresh": datetime.now(UTC).isoformat(),
            },
        ),
    ):
        path = data_dir() / name
        if not path.exists():
            write_json(path, default)


def read_json(path: Path) -> Any:
    """Read JSON from file.

    Args:
        path: File path.

    Returns:
        Parsed JSON data or None if file does not exist.
    """
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, data: Any) -> None:
    """Write JSON to file atomically.

    Args:
        path: File path.
        data: JSON-serializable data.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp_path, path)


def now_utc() -> datetime:
    """Return current UTC datetime.

    Returns:
        datetime: Current time with UTC tzinfo.
    """
    return datetime.now(UTC)


def parse_dt(value: str) -> datetime:
    """Parse ISO-8601 datetime string into UTC datetime.

    Args:
        value: Datetime string (ISO 8601). Can be naive or timezone-aware.

    Returns:
        datetime: Parsed datetime normalized to UTC.

    Raises:
        ValueError: If the value cannot be parsed.
    """
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def format_dt(dt: datetime) -> str:
    """Format datetime as ISO-8601 string in UTC.

    Args:
        dt: Datetime (naive treated as UTC).

    Returns:
        str: ISO-8601 formatted datetime string in UTC.
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).isoformat()


def validate_username(username: str) -> str:
    """Validate username.

    Args:
        username: Raw username.

    Returns:
        str: Stripped username.

    Raises:
        ValueError: If username is empty.
    """
    if not isinstance(username, str) or not username.strip():
        raise ValueError("Имя не может быть пустым")
    return username.strip()


def validate_password(password: str) -> str:
    """Validate password.

    Args:
        password: Raw password.

    Returns:
        str: Password value as-is.

    Raises:
        ValueError: If password is shorter than 4 characters.
    """
    if not isinstance(password, str) or len(password) < 4:
        raise ValueError("Пароль должен быть не короче 4 символов")
    return password


def validate_currency_code(code: str) -> str:
    """Validate currency code.

    Args:
        code: Raw currency code.

    Returns:
        str: Normalized currency code (uppercased).

    Raises:
        ValueError: If code is empty or not a string.
    """
    if not isinstance(code, str) or not code.strip():
        raise ValueError("currency_code должен быть непустой строкой")
    code = code.strip().upper()
    if " " in code:
        raise ValueError("currency_code не должен содержать пробелы")
    if not (2 <= len(code) <= 5):
        raise ValueError("currency_code должен быть длиной 2–5 символов")
    if not code.isalnum():
        raise ValueError("currency_code должен содержать только буквы/цифры")
    return code


def validate_amount(amount: Any) -> float:
    """Validate and normalize trade amount.

    Args:
        amount: Input amount.

    Returns:
        float: Normalized amount.

    Raises:
        ValueError: If amount is not a positive number.
    """
    if not isinstance(amount, (int, float)) or isinstance(amount, bool):
        raise ValueError("'amount' должен быть положительным числом")
    amount = float(amount)
    if amount <= 0:
        raise ValueError("'amount' должен быть положительным числом")
    return amount


def generate_salt(length: int = 8) -> str:
    """Generate random salt string.

    Args:
        length: Salt length.

    Returns:
        str: Random salt.
    """
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def pseudo_hash_password(password: str, salt: str) -> str:
    """Return pseudo one-way password hash.

    Per assignment spec, the hash is computed as: sha256(password + salt).

    Args:
        password: Plain password.
        salt: User-specific salt.

    Returns:
        str: Hex digest.
    """
    raw = (password + salt).encode("utf-8")
    return sha256(raw).hexdigest()


@dataclass(frozen=True)
class RateInfo:
    """Rate information container.

    Attributes:
        rate: Conversion rate.
        updated_at: UTC datetime when the rate was updated.
    """

    rate: float
    updated_at: datetime


def is_rate_fresh(updated_at: datetime, max_age: timedelta = timedelta(minutes=5)) -> bool:
    """Check whether cached rate is fresh.

    Args:
        updated_at: Cached timestamp (UTC).
        max_age: Allowed age for the cached rate.

    Returns:
        bool: True if the rate is not older than max_age.
    """
    return now_utc() - updated_at <= max_age



