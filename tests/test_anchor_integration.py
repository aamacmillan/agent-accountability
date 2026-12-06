"""Runs against the real library when it is installed, and checks the pin otherwise."""

from __future__ import annotations

import inspect

import pytest
from tests.vendor.agent_audit_anchor import AuditLog as PinnedLog
from tests.vendor.agent_audit_anchor import verify_log as pinned_verify_log
from tests.vendor.agent_audit_anchor.log import read_records as pinned_read_records


def _param_names(func) -> list[str]:
    return [name for name in inspect.signature(func).parameters if name != "self"]


def test_pinned_signatures_match_installed_library() -> None:
    real = pytest.importorskip("agent_audit_anchor")
    assert not hasattr(real.AuditLog, "verify_log")
    assert _param_names(real.AuditLog.append) == _param_names(PinnedLog.append)
    assert _param_names(real.AuditLog.seal_batch) == _param_names(PinnedLog.seal_batch)
    assert _param_names(real.AuditLog.stamp) == _param_names(PinnedLog.stamp)
    assert _param_names(real.verify_log) == _param_names(pinned_verify_log)
    assert _param_names(real.log.read_records) == _param_names(pinned_read_records)


def test_installed_agent_audit_anchor(tmp_path) -> None:
    pytest.importorskip("agent_audit_anchor")
    from agent_accountability.anchor import AgentAuditAnchorAdapter

    tip = "cd" * 32
    path = tmp_path / "anchor-log.jsonl"
    adapter = AgentAuditAnchorAdapter(path, offline=True, decision_log=tmp_path / "decisions.jsonl")
    receipt = adapter.anchor(tip_hash=tip, seq=1)
    assert isinstance(receipt.ref, str)
    assert "BatchManifest" not in receipt.ref
    assert adapter.verify(tip_hash=tip, seq=1) is True
    assert adapter.verify(tip_hash=tip, seq=2) is False
    assert adapter.verify(tip_hash="ab" * 32, seq=1) is False
    path.write_bytes(path.read_bytes() + b"\nedited")
    assert adapter.verify(tip_hash=tip, seq=1) is False
