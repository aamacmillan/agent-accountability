"""Anchor adapter, including the absent optional library."""

from __future__ import annotations

import sys
import types

import pytest

from agent_accountability.anchor import (
    AgentAuditAnchorAdapter,
    AnchorUnavailable,
    LocalFakeAnchor,
    load_optional_anchor,
)


def test_local_fake_memory_and_file(tmp_path) -> None:
    memory = LocalFakeAnchor()
    receipt = memory.anchor(tip_hash="abc", seq=2)
    assert receipt.adapter == "local-fake"
    assert memory.verify(tip_hash="abc", seq=2)
    assert memory.verify(tip_hash="other", seq=2) is False
    assert LocalFakeAnchor().verify(tip_hash="abc", seq=2) is False

    path = tmp_path / "tip.json"
    stored = LocalFakeAnchor(path)
    stored.anchor(tip_hash="abc", seq=2)
    again = LocalFakeAnchor(path)
    assert again.verify(tip_hash="abc", seq=2)
    assert load_optional_anchor("fake", path=path).verify(tip_hash="abc", seq=2)


def test_local_fake_rejects_bad_input(tmp_path) -> None:
    with pytest.raises(AnchorUnavailable):
        LocalFakeAnchor().anchor(tip_hash="", seq=1)
    with pytest.raises(AnchorUnavailable):
        LocalFakeAnchor().anchor(tip_hash="abc", seq=-1)
    path = tmp_path / "bad.json"
    path.write_text("[]\n", encoding="utf-8")
    with pytest.raises(AnchorUnavailable):
        LocalFakeAnchor(path).verify(tip_hash="abc", seq=1)
    with pytest.raises(AnchorUnavailable):
        load_optional_anchor("no-such-adapter")


def test_optional_library_is_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "agent_audit_anchor", None)
    with pytest.raises(AnchorUnavailable, match="not installed"):
        load_optional_anchor("agent-audit-anchor", path="anchor.jsonl")


def _install_pinned(monkeypatch: pytest.MonkeyPatch):
    import tests.vendor.agent_audit_anchor as pinned

    monkeypatch.setitem(sys.modules, "agent_audit_anchor", pinned)
    return pinned


def test_pinned_interface_shape(tmp_path) -> None:
    import inspect

    from tests.vendor.agent_audit_anchor import AuditLog, verify_log
    from tests.vendor.agent_audit_anchor.audit import BatchManifest
    from tests.vendor.agent_audit_anchor.log import read_records

    assert not hasattr(AuditLog, "verify_log")
    stamp = inspect.signature(AuditLog.stamp)
    assert list(stamp.parameters) == [
        "self",
        "batch_id",
        "offline",
        "calendars",
        "client",
        "timeout",
    ]
    assert stamp.parameters["offline"].kind is inspect.Parameter.KEYWORD_ONLY
    assert stamp.parameters["offline"].default is False
    assert stamp.parameters["timeout"].default == 20.0
    assert list(inspect.signature(verify_log).parameters) == ["path"]
    assert list(inspect.signature(read_records).parameters) == ["path"]
    assert list(inspect.signature(AuditLog.append).parameters) == [
        "self",
        "actor",
        "action",
        "input",
        "output",
        "input_digest",
        "output_digest",
        "metadata",
        "ts",
    ]
    assert inspect.signature(AuditLog.append).parameters["actor"].kind is inspect.Parameter.KEYWORD_ONLY
    log = AuditLog(tmp_path / "shape.jsonl")
    batch = log.seal_batch()
    assert isinstance(batch, BatchManifest)
    assert isinstance(batch.batch_id, str)


def test_stand_in_anchor_and_verify(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    _install_pinned(monkeypatch)
    tip = "ab" * 32
    store = tmp_path / "anchor-log.json"
    adapter = load_optional_anchor(
        "agent-audit-anchor",
        path=store,
        decision_log=tmp_path / "decisions.jsonl",
        offline=True,
    )
    receipt = adapter.anchor(tip_hash=tip, seq=4)
    assert receipt.ref == "batch-1"
    assert isinstance(receipt.ref, str)
    assert adapter.verify(tip_hash=tip, seq=4) is True
    assert adapter.verify(tip_hash=tip, seq=5) is False
    assert adapter.verify(tip_hash="cd" * 32, seq=4) is False
    assert AgentAuditAnchorAdapter(tmp_path / "missing.jsonl").verify(tip_hash=tip, seq=4) is False
    store.write_text(store.read_text(encoding="utf-8") + "edited\n", encoding="utf-8")
    assert adapter.verify(tip_hash=tip, seq=4) is False

    bare = types.ModuleType("agent_audit_anchor")
    monkeypatch.setitem(sys.modules, "agent_audit_anchor", bare)
    with pytest.raises(AnchorUnavailable, match="AuditLog"):
        load_optional_anchor("agent-audit-anchor", path=store)

    present = types.ModuleType("agent_audit_anchor")
    present.AuditLog = object
    monkeypatch.setitem(sys.modules, "agent_audit_anchor", present)
    with pytest.raises(AnchorUnavailable, match="anchor log path"):
        load_optional_anchor("agent-audit-anchor")
