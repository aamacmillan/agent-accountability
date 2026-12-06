"""Optional adapter for an external copy of the log tip.

``agent-audit-anchor`` is a separate library. This repository does not
install it. When it is installed, ``AgentAuditAnchorAdapter`` calls
``AuditLog.append``, ``seal_batch``, and ``stamp(batch.batch_id, offline=)``.
Verification uses ``agent_audit_anchor.verify_log(path)`` and
``agent_audit_anchor.log.read_records(path)``.
``LocalFakeAnchor`` is the stand-in used when that library is absent.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Protocol

from agent_accountability.record import utc_now


class AnchorUnavailable(RuntimeError):
    """The requested anchor adapter cannot be constructed."""


@dataclass(frozen=True)
class AnchorReceipt:
    adapter: str
    tip_hash: str
    seq: int
    anchored_at: str
    ref: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class AnchorAdapter(Protocol):
    name: str

    def anchor(self, *, tip_hash: str, seq: int) -> AnchorReceipt:
        """Store the tip outside the log file and return a receipt."""

    def verify(self, *, tip_hash: str, seq: int) -> bool:
        """Return whether this tip matches the stored receipt."""


class LocalFakeAnchor:
    """In-memory or single-file stand-in used by tests and local trials.

    The fake stores one tip. It is not a substitute for a copy held on
    another host.
    """

    name = "local-fake"

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else None
        self._memory: dict[str, Any] | None = None

    def anchor(self, *, tip_hash: str, seq: int) -> AnchorReceipt:
        if not tip_hash or seq < 0:
            raise AnchorUnavailable("tip hash and sequence are required")
        receipt = AnchorReceipt(
            adapter=self.name,
            tip_hash=tip_hash,
            seq=seq,
            anchored_at=utc_now(),
            ref=str(self.path) if self.path is not None else "memory",
        )
        self._save(receipt.to_dict())
        return receipt

    def verify(self, *, tip_hash: str, seq: int) -> bool:
        stored = self._load()
        if stored is None:
            return False
        return stored.get("tip_hash") == tip_hash and stored.get("seq") == seq

    def _load(self) -> dict[str, Any] | None:
        if self.path is None:
            return self._memory
        if not self.path.is_file():
            return None
        loaded = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise AnchorUnavailable("anchor file is not a JSON object")
        return loaded

    def _save(self, data: dict[str, Any]) -> None:
        if self.path is None:
            self._memory = data
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, sort_keys=True) + "\n", encoding="utf-8")


_HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")


def _tip_digest(tip_hash: str) -> str:
    text = tip_hash.removeprefix("sha256:")
    if not _HEX64.fullmatch(text):
        raise AnchorUnavailable("tip hash must be 64 hex digits")
    return text.lower()


class AgentAuditAnchorAdapter:
    """Store a log tip with ``agent_audit_anchor.AuditLog``.

    ``anchor`` appends ``actor="agent-accountability"``, ``action="log-tip"``,
    the 64-hex tip as ``input_digest``, and ``metadata={"seq", "log"}``.
    ``seal_batch`` returns a manifest. ``stamp`` receives ``batch.batch_id``.
    The receipt ``ref`` is that batch id.

    ``verify`` returns false when the anchor file is missing or
    ``agent_audit_anchor.verify_log(path).ok`` is false. Otherwise it
    scans ``agent_audit_anchor.log.read_records(path)`` for ``input_digest``
    and ``metadata["seq"]``.
    """

    name = "agent-audit-anchor"

    def __init__(
        self,
        anchor_log_path: str | Path,
        *,
        offline: bool = True,
        decision_log: str | Path | None = None,
    ) -> None:
        self.anchor_log_path = Path(anchor_log_path)
        self.offline = offline
        self.decision_log = None if decision_log is None else str(decision_log)

    def _audit_log(self) -> Any:
        import agent_audit_anchor

        audit_log = getattr(agent_audit_anchor, "AuditLog", None)
        if audit_log is None:
            raise AnchorUnavailable("agent-audit-anchor is installed and does not expose AuditLog.")
        return audit_log(self.anchor_log_path)

    def anchor(self, *, tip_hash: str, seq: int) -> AnchorReceipt:
        digest = _tip_digest(tip_hash)
        log = self._audit_log()
        log.append(
            actor="agent-accountability",
            action="log-tip",
            input_digest=digest,
            metadata={"seq": seq, "log": self.decision_log or ""},
        )
        batch = log.seal_batch()
        log.stamp(batch.batch_id, offline=self.offline)
        return AnchorReceipt(
            adapter=self.name,
            tip_hash=digest,
            seq=seq,
            anchored_at=utc_now(),
            ref=str(batch.batch_id),
        )

    def verify(self, *, tip_hash: str, seq: int) -> bool:
        if not self.anchor_log_path.is_file():
            return False
        digest = _tip_digest(tip_hash)
        import agent_audit_anchor

        if not agent_audit_anchor.verify_log(self.anchor_log_path).ok:
            return False
        for record in agent_audit_anchor.log.read_records(self.anchor_log_path):
            metadata = record.metadata
            if record.input_digest == digest and isinstance(metadata, dict) and metadata.get("seq") == seq:
                return True
        return False


def load_optional_anchor(
    spec: str,
    *,
    path: str | Path | None = None,
    decision_log: str | Path | None = None,
    offline: bool = True,
) -> AnchorAdapter:
    if spec in {"local-fake", "fake"}:
        return LocalFakeAnchor(path)
    if spec == "agent-audit-anchor":
        try:
            import agent_audit_anchor
        except ImportError as exc:
            raise AnchorUnavailable(
                "agent-audit-anchor is not installed. "
                "The hash chain works without it. The library is an optional extra."
            ) from exc
        if not hasattr(agent_audit_anchor, "AuditLog"):
            raise AnchorUnavailable("agent-audit-anchor is installed and does not expose AuditLog.")
        if path is None:
            raise AnchorUnavailable("agent-audit-anchor requires an anchor log path.")
        return AgentAuditAnchorAdapter(path, offline=offline, decision_log=decision_log)
    raise AnchorUnavailable(f"unknown anchor adapter: {spec}")
