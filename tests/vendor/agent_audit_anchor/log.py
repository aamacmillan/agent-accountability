"""Module-level verify_log and read_records."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import store


@dataclass(frozen=True)
class VerifyReport:
    ok: bool
    records: int
    batches: int


@dataclass(frozen=True)
class Record:
    input_digest: str
    metadata: dict[str, Any]


def verify_log(path: str | Path) -> VerifyReport:
    ok, count, batches = store.verify(Path(path))
    return VerifyReport(ok=ok, records=count, batches=batches)


def read_records(path: str | Path) -> list[Record]:
    return [
        Record(input_digest=item["input_digest"], metadata=dict(item["metadata"]))
        for item in store.records(Path(path))
    ]
