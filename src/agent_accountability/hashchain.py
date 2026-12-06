"""Append-only hash-chained JSONL and verification.

Each line is a JSON object with ``prev_hash``, ``payload``, and ``hash``.
``hash`` is the SHA-256 of the canonical encoding of ``prev_hash`` and
``payload``. The first record uses a genesis previous hash of 64 zero
hex digits. Sequence numbers start at 1 and increase by one.

Verification of a file on its own detects a changed line, a missing
middle line, and a reordered line. Removing the tail, or rewriting every
affected hash so the file is consistent again, leaves a chain that
verifies until the caller passes a retained tip or an expected count.
"""

from __future__ import annotations

import fcntl
import json
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from agent_accountability.canonical import canonical_bytes, canonical_dumps, sha256_hex
from agent_accountability.schema_loader import RecordValidationError, validate_record

GENESIS = "0" * 64


class LogIntegrityError(ValueError):
    """The log cannot be extended because the current file is not a clean chain."""


@dataclass(frozen=True)
class Finding:
    kind: str
    line: int
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "line": self.line, "detail": self.detail}


@dataclass
class VerifyResult:
    ok: bool
    records: int
    tip_hash: str
    findings: list[Finding] = field(default_factory=list)
    payloads: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "records": self.records,
            "tip_hash": self.tip_hash,
            "findings": [item.to_dict() for item in self.findings],
        }


def link_hash(prev_hash: str, payload: Mapping[str, Any]) -> str:
    return sha256_hex(canonical_bytes({"payload": dict(payload), "prev_hash": prev_hash}))


class DuplicateKeyError(ValueError):
    """A JSON object repeats a key. The line is rejected."""

    def __init__(self, key: str) -> None:
        super().__init__(key)
        self.key = key


def _object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKeyError(key)
        result[key] = value
    return result


def _parse_line(line: str) -> dict[str, Any]:
    value = json.loads(line, object_pairs_hook=_object_pairs)
    if not isinstance(value, dict):
        raise json.JSONDecodeError("line is not an object", line, 0)
    return value


def tip_from_text(text: str) -> tuple[str, int]:
    """Return the next hash link and sequence after a fully verified log."""

    if text == "":
        return GENESIS, 1
    result = verify_text(text)
    if not result.ok:
        details = "; ".join(
            f"line {item.line} {item.kind}: {item.detail}" for item in result.findings
        )
        raise LogIntegrityError(details or "log failed verification; refusing to append")
    if result.records == 0:
        return GENESIS, 1
    seq = result.payloads[-1].get("seq")
    if not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
        raise LogIntegrityError("last log line has no sequence number; refusing to append")
    return result.tip_hash, seq + 1


class DecisionLog:
    """Append one canonical JSON line at a time under an exclusive file lock."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def append(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            os.lseek(fd, 0, os.SEEK_SET)
            chunks: list[bytes] = []
            while True:
                block = os.read(fd, 65536)
                if not block:
                    break
                chunks.append(block)
            try:
                text = b"".join(chunks).decode("utf-8")
            except UnicodeDecodeError as exc:
                raise LogIntegrityError("log is not UTF-8; refusing to append") from exc
            prev_hash, seq = tip_from_text(text)
            body = dict(payload)
            body["seq"] = seq
            validate_record(body)
            digest = link_hash(prev_hash, body)
            record = {"hash": digest, "payload": body, "prev_hash": prev_hash}
            encoded = (canonical_dumps(record) + "\n").encode("utf-8")
            os.lseek(fd, 0, os.SEEK_END)
            written = os.write(fd, encoded)
            if written != len(encoded):
                raise LogIntegrityError("short write while appending a decision record")
            os.fsync(fd)
            return record
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)


def _known_hashes(records: list[dict[str, Any] | None]) -> set[str]:
    found: set[str] = set()
    for record in records:
        if record is None:
            continue
        stored = record.get("hash")
        if isinstance(stored, str):
            found.add(stored)
    return found


def verify_log(
    path: str | Path,
    *,
    expect_tip: str | None = None,
    expect_count: int | None = None,
) -> VerifyResult:
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(file_path)
    raw = file_path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return VerifyResult(
            ok=False,
            records=0,
            tip_hash=GENESIS,
            findings=[Finding("invalid", 1, "log is not UTF-8")],
        )
    result = verify_text(text)
    _apply_expectations(result, expect_tip, expect_count)
    return result


def verify_text(text: str) -> VerifyResult:
    """Verify a log held in memory. Used before an append, under the file lock."""

    findings: list[Finding] = []
    if text == "":
        return VerifyResult(ok=True, records=0, tip_hash=GENESIS)
    if "\r" in text:
        findings.append(Finding("noncanonical", 1, "log contains CR; canonical lines use LF only"))
    if not text.endswith("\n"):
        findings.append(Finding("truncated", _line_count(text), "log does not end with a newline"))

    logical_lines = text.splitlines()
    parsed: list[dict[str, Any] | None] = []
    for index, line in enumerate(logical_lines, start=1):
        if line == "":
            findings.append(Finding("invalid", index, "blank line"))
            parsed.append(None)
            continue
        try:
            record = _parse_line(line)
        except DuplicateKeyError as exc:
            findings.append(Finding("invalid", index, f"duplicate key {exc.key!r}"))
            parsed.append(None)
            continue
        except json.JSONDecodeError:
            kind = "truncated" if index == len(logical_lines) and not text.endswith("\n") else "invalid"
            findings.append(Finding(kind, index, "line is not a JSON object"))
            parsed.append(None)
            continue
        if line != canonical_dumps(record):
            findings.append(Finding("noncanonical", index, "line is not canonical JSON"))
        parsed.append(record)

    hashes = _known_hashes(parsed)
    expected_prev = GENESIS
    expected_seq = 1
    payloads: list[dict[str, Any]] = []
    tip = GENESIS
    counted = 0
    previous_recomputed: str | None = None

    for index, record in enumerate(parsed, start=1):
        if record is None:
            expected_seq += 1
            previous_recomputed = None
            continue
        payload = record.get("payload")
        prev_hash = record.get("prev_hash")
        stored = record.get("hash")
        if not isinstance(payload, dict) or not isinstance(prev_hash, str) or not isinstance(stored, str):
            findings.append(Finding("invalid", index, "line is missing prev_hash, payload, or hash"))
            expected_seq += 1
            previous_recomputed = None
            continue
        try:
            validate_record(payload)
        except RecordValidationError as exc:
            findings.append(Finding("schema", index, str(exc)))
        recomputed = link_hash(prev_hash, payload)
        if stored != recomputed:
            findings.append(
                Finding("edit", index, "stored hash does not match the canonical payload and prev_hash")
            )
        seq = payload.get("seq")
        seq_int = seq if isinstance(seq, int) and not isinstance(seq, bool) else None
        link_kind = _classify_link(
            prev_hash=prev_hash,
            expected_prev=expected_prev,
            seq=seq_int,
            expected_seq=expected_seq,
            known_hashes=hashes,
            previous_recomputed=previous_recomputed,
        )
        if link_kind == "reorder":
            findings.append(
                Finding("reorder", index, "prev_hash or sequence does not follow the previous line")
            )
        elif link_kind == "deletion":
            findings.append(
                Finding("deletion", index, "a predecessor is missing, or the sequence jumps forward")
            )
        elif link_kind == "edit":
            findings.append(
                Finding("edit", index, "prev_hash matches the recomputed hash of the previous payload")
            )
        if seq_int is None:
            findings.append(Finding("invalid", index, "payload.seq is not a positive integer"))
        payloads.append(payload)
        counted += 1
        tip = stored
        expected_prev = stored
        expected_seq += 1
        previous_recomputed = recomputed

    result = VerifyResult(
        ok=not findings,
        records=counted,
        tip_hash=tip,
        findings=findings,
        payloads=payloads,
    )
    return result


def _line_count(text: str) -> int:
    return max(1, len(text.splitlines()))


def _classify_link(
    *,
    prev_hash: str,
    expected_prev: str,
    seq: int | None,
    expected_seq: int,
    known_hashes: set[str],
    previous_recomputed: str | None,
) -> str | None:
    link_ok = prev_hash == expected_prev
    seq_ok = seq == expected_seq
    if link_ok and (seq_ok or seq is None):
        return None
    if not link_ok and previous_recomputed is not None and prev_hash == previous_recomputed:
        return "edit"
    if not link_ok and prev_hash in known_hashes and prev_hash != expected_prev:
        return "reorder"
    if seq is not None and seq > expected_seq:
        return "deletion"
    if not link_ok and prev_hash not in known_hashes:
        return "deletion"
    if seq is not None and seq < expected_seq:
        return "reorder"
    if not link_ok:
        return "deletion"
    return "reorder"


def _apply_expectations(
    result: VerifyResult,
    expect_tip: str | None,
    expect_count: int | None,
) -> None:
    if expect_tip is not None and result.tip_hash != expect_tip:
        result.findings.append(
            Finding(
                "tip_mismatch",
                result.records,
                f"tip is {result.tip_hash}; expected {expect_tip}",
            )
        )
    if expect_count is not None and result.records != expect_count:
        kind = "deletion" if result.records < expect_count else "count_mismatch"
        result.findings.append(
            Finding(
                kind,
                result.records,
                f"log has {result.records} records; expected {expect_count}",
            )
        )
    result.ok = not result.findings


def read_records(path: str | Path) -> list[dict[str, Any]]:
    result = verify_log(path)
    if not result.ok:
        details = "; ".join(f"line {item.line} {item.kind}: {item.detail}" for item in result.findings)
        raise LogIntegrityError(details)
    return result.payloads


# Re-export for callers that catch validation failures from DecisionLog.append.
__all__ = [
    "GENESIS",
    "DecisionLog",
    "Finding",
    "LogIntegrityError",
    "RecordValidationError",
    "VerifyResult",
    "link_hash",
    "read_records",
    "tip_from_text",
    "verify_log",
]
