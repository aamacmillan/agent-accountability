"""Decorator, envelopes, and approver context."""

from __future__ import annotations

import asyncio

import pytest

from agent_accountability.canonical import digest_json
from agent_accountability.hashchain import LogIntegrityError, verify_log
from agent_accountability.record import (
    build_payload,
    decision_record,
    human_approval,
    utc_now,
)

STAMP = "2026-12-06T17:08:00Z"


def _ids():
    values = [
        "00000000-0000-4000-8000-000000000001",
        "00000000-0000-4000-8000-000000000002",
        "00000000-0000-4000-8000-000000000003",
    ]
    iterator = iter(values)
    return lambda: next(iterator)


def test_success_digest_and_context_approver(tmp_path) -> None:
    path = tmp_path / "log.jsonl"

    @decision_record(
        agent="support-agent",
        agent_version="0.1.0",
        model_id="example-model-1",
        log_path=path,
        policy_ref="policy.md",
        clock=lambda: STAMP,
        id_factory=_ids(),
    )
    def add(value: int, scale: int = 1) -> int:
        return value + scale

    with human_approval("sam"):
        assert add(1, scale=2) == 3
    result = verify_log(path)
    payload = result.payloads[0]
    assert payload["outcome"] == "completed"
    assert payload["human_approver"] == "sam"
    assert payload["tool"]["name"] == "add"
    assert payload["inputs_digest"] == digest_json({"args": [1], "kwargs": {"scale": 2}})
    assert payload["outputs_digest"] == digest_json({"value": 3})
    assert payload["timestamps"]["started_at"] == STAMP
    assert payload["agent"]["version"] == "0.1.0"


def test_explicit_approver_wins_and_errors_are_recorded(tmp_path) -> None:
    path = tmp_path / "log.jsonl"

    @decision_record(
        agent="support-agent",
        model_id="example-model-1",
        log_path=path,
        human_approver="fixed",
        tool=None,
        clock=lambda: STAMP,
        id_factory=_ids(),
    )
    def boom() -> None:
        raise RuntimeError("nope")

    with human_approval("other"):
        with pytest.raises(RuntimeError, match="nope"):
            boom()
    payload = verify_log(path).payloads[0]
    assert payload["human_approver"] == "fixed"
    assert payload["outcome"] == "error"
    assert payload["tool"]["name"] == "boom"
    assert "version" not in payload["agent"]
    assert payload["outputs_digest"] == digest_json(
        {"error_type": "RuntimeError", "error_message": "nope"}
    )


def test_outcome_from_and_invalid_outcome(tmp_path) -> None:
    path = tmp_path / "log.jsonl"

    @decision_record(
        agent="support-agent",
        model_id="example-model-1",
        log_path=path,
        outcome_from=lambda result: result,
        clock=lambda: STAMP,
        id_factory=_ids(),
    )
    def decide(allowed: bool) -> str:
        return "allow" if allowed else "deny"

    assert decide(True) == "allow"
    assert verify_log(path).payloads[0]["outcome"] == "allow"

    @decision_record(
        agent="support-agent",
        model_id="example-model-1",
        log_path=path,
        outcome_from=lambda result: "nope",
        clock=lambda: STAMP,
        id_factory=_ids(),
    )
    def bad() -> str:
        return "x"

    with pytest.raises(ValueError, match="outcome must be one of"):
        bad()


def test_async_function(tmp_path) -> None:
    path = tmp_path / "log.jsonl"

    @decision_record(
        agent="support-agent",
        model_id="example-model-1",
        log_path=path,
        clock=lambda: STAMP,
        id_factory=_ids(),
    )
    async def work(value: int) -> int:
        return value + 1

    assert asyncio.run(work(1)) == 2
    assert verify_log(path).records == 1

    @decision_record(
        agent="support-agent",
        model_id="example-model-1",
        log_path=path,
        clock=lambda: STAMP,
        id_factory=_ids(),
    )
    async def fail() -> None:
        raise ValueError("async")

    with pytest.raises(ValueError):
        asyncio.run(fail())
    assert verify_log(path).records == 2
    assert verify_log(path).payloads[1]["outcome"] == "error"


def test_side_effect_is_not_rolled_back_when_the_write_fails(tmp_path) -> None:
    path = tmp_path / "log.jsonl"
    path.write_text("not-json\n", encoding="utf-8")
    seen: list[str] = []

    @decision_record(
        agent="support-agent",
        model_id="example-model-1",
        log_path=path,
        clock=lambda: STAMP,
        id_factory=_ids(),
    )
    def pay() -> str:
        seen.append("paid")
        return "ok"

    with pytest.raises(LogIntegrityError):
        pay()
    assert seen == ["paid"]
    assert path.read_text(encoding="utf-8") == "not-json\n"


def test_digest_key_is_recorded_as_hmac(tmp_path) -> None:
    path = tmp_path / "log.jsonl"

    @decision_record(
        agent="support-agent",
        model_id="example-model-1",
        log_path=path,
        digest_key="secret",
        clock=lambda: STAMP,
        id_factory=_ids(),
    )
    def add(value: int) -> int:
        return value + 1

    assert add(1) == 2
    payload = verify_log(path).payloads[0]
    assert payload["inputs_digest"].startswith("hmac-sha256:")
    assert payload["outputs_digest"].startswith("hmac-sha256:")


def test_unserializable_argument_and_builders(tmp_path) -> None:
    path = tmp_path / "log.jsonl"

    @decision_record(
        agent="support-agent",
        model_id="example-model-1",
        log_path=path,
        clock=lambda: STAMP,
        id_factory=_ids(),
    )
    def take(value: object) -> str:
        return "ok"

    assert take(object()) == "ok"
    assert verify_log(path).ok
    with pytest.raises(ValueError):
        build_payload(
            agent="a",
            model_id="m",
            inputs={},
            outputs={},
            tool=None,
            policy_ref=None,
            human_approver=None,
            started_at=STAMP,
            completed_at=STAMP,
            outcome="nope",
        )
    payload = build_payload(
        agent="a",
        model_id="m",
        inputs={"n": 1},
        outputs={"value": None},
        tool=None,
        policy_ref=None,
        human_approver=None,
        started_at=STAMP,
        completed_at=STAMP,
        outcome="abstain",
    )
    assert payload["tool"] is None
    with pytest.raises(ValueError):
        decision_record(agent="a", model_id="m", log_path=path, outcome_ok="nope")
    with pytest.raises(ValueError):
        with human_approval(""):
            pass
    assert utc_now().endswith("Z")
