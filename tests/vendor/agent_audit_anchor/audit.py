"""AuditLog methods used by AgentAuditAnchorAdapter."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import store


@dataclass(frozen=True)
class BatchManifest:
    batch_id: str


class AuditLog:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def append(
        self,
        *,
        actor: str,
        action: str,
        input: Any = None,
        output: Any = None,
        input_digest: str | None = None,
        output_digest: str | None = None,
        metadata: dict[str, Any] | None = None,
        ts: str | None = None,
    ) -> None:
        store.append_record(
            self.path,
            {
                "actor": actor,
                "action": action,
                "input": input,
                "output": output,
                "input_digest": input_digest,
                "output_digest": output_digest,
                "metadata": dict(metadata or {}),
                "ts": ts,
            },
        )

    def seal_batch(self) -> BatchManifest:
        return BatchManifest(store.seal(self.path))

    def stamp(
        self,
        batch_id: str | None = None,
        *,
        offline: bool = False,
        calendars: Any = None,
        client: Any = None,
        timeout: float = 20.0,
    ) -> None:
        if not isinstance(batch_id, str):
            raise RuntimeError(f"unknown batch {batch_id!r}")
        del calendars, client, timeout
        store.stamp(self.path, batch_id, offline=offline)
