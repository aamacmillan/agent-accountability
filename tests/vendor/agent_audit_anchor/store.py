"""File state for the pinned agent-audit-anchor stand-in."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def _empty() -> dict[str, Any]:
    return {"records": [], "batch_id": None, "offline": None, "chain": None}


def _load(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    if not isinstance(loaded, dict) or not isinstance(loaded.get("records"), list):
        return None
    return loaded


def _chain(records: list[dict[str, Any]]) -> str:
    raw = json.dumps(records, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _write(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, sort_keys=True) + "\n", encoding="utf-8")


def append_record(path: Path, record: dict[str, Any]) -> None:
    data = _load(path) or _empty()
    data["records"].append(record)
    data["chain"] = None
    _write(path, data)


def seal(path: Path) -> str:
    data = _load(path) or _empty()
    batch_id = f"batch-{len(data['records'])}"
    data["batch_id"] = batch_id
    _write(path, data)
    return batch_id


def stamp(path: Path, batch_id: str, *, offline: bool) -> None:
    data = _load(path) or _empty()
    if data.get("batch_id") != batch_id:
        raise RuntimeError(f"unknown batch {batch_id}")
    data["offline"] = offline
    data["chain"] = _chain(data["records"])
    _write(path, data)


def verify(path: Path) -> tuple[bool, int, int]:
    data = _load(path)
    if data is None:
        return False, 0, 0
    records = data["records"]
    ok = data.get("chain") == _chain(records) and data.get("batch_id") is not None
    batches = 1 if data.get("chain") else 0
    return ok, len(records), batches


def records(path: Path) -> list[dict[str, Any]]:
    data = _load(path)
    if data is None:
        return []
    return list(data["records"])
