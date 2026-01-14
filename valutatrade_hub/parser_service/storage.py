"""Storage helpers for Parser Service.

Writes:
- `data/exchange_rates.json` (history / journal)
- `data/rates.json` (latest snapshot for Core)
"""

from __future__ import annotations

from pathlib import Path

from valutatrade_hub.core.utils import parse_dt, project_root, read_json, write_json


def _abs(path_str: str) -> Path:
    return project_root() / path_str


def read_history(history_path: str) -> list[dict]:
    """Read exchange rates history list."""
    path = _abs(history_path)
    data = read_json(path)
    return data or []


def append_history(history_path: str, records: list[dict]) -> int:
    """Append unique records to history file.

    A record is considered unique by its `id` field.

    Args:
        history_path: Path to history file (relative to project root).
        records: List of record dicts.

    Returns:
        int: Number of new records appended.
    """
    path = _abs(history_path)
    history = read_json(path) or []
    seen = {r.get("id") for r in history if isinstance(r, dict)}

    added = 0
    for r in records:
        rid = r.get("id")
        if rid and rid not in seen:
            history.append(r)
            seen.add(rid)
            added += 1

    write_json(path, history)
    return added


def read_rates_snapshot(rates_path: str) -> dict:
    """Read latest rates snapshot."""
    path = _abs(rates_path)
    data = read_json(path)
    return data or {"pairs": {}, "last_refresh": None}


def write_rates_snapshot(rates_path: str, pairs: dict[str, dict], last_refresh_iso: str) -> None:
    """Write latest rates snapshot in expected format.

    Args:
        rates_path: Path to rates snapshot (relative to project root).
        pairs: Mapping like {"BTC_USD": {"rate": 123, "updated_at": "...", "source": "..."}}.
        last_refresh_iso: ISO timestamp for last_refresh.
    """
    path = _abs(rates_path)
    write_json(path, {"pairs": pairs, "last_refresh": last_refresh_iso})


def merge_pairs(existing: dict[str, dict], updates: dict[str, dict]) -> dict[str, dict]:
    """Merge pairs dict by updated_at freshness.

    For each pair, the newer updated_at wins.
    """
    merged = dict(existing)
    for k, v in updates.items():
        cur = merged.get(k)
        if not cur:
            merged[k] = v
            continue
        try:
            cur_dt = parse_dt(cur["updated_at"])
            new_dt = parse_dt(v["updated_at"])
        except Exception:
            merged[k] = v
            continue
        if new_dt >= cur_dt:
            merged[k] = v
    return merged


