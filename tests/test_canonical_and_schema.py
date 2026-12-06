"""Canonical encoding and JSON Schema checks."""

from __future__ import annotations

from importlib.resources import files
from pathlib import Path

import pytest
from tests.payloads import valid_payload

from agent_accountability.canonical import canonical_dumps, digest_json
from agent_accountability.schema_loader import RecordValidationError, load_schema, validate_record


def test_digest_is_stable_and_prefixed() -> None:
    first = digest_json({"b": 1, "a": [1, 2]})
    second = digest_json({"a": [1, 2], "b": 1})
    assert first == second
    assert first.startswith("sha256:")
    assert len(first) == len("sha256:") + 64


def test_unserializable_value_still_digests() -> None:
    digest = digest_json({"value": object()})
    assert digest.startswith("sha256:")


def test_nan_uses_the_unserializable_envelope() -> None:
    digest = digest_json({"value": float("nan")})
    assert digest.startswith("sha256:")
    with pytest.raises(ValueError):
        canonical_dumps({"value": float("nan")})


def test_schema_loads_and_names_required_fields() -> None:
    schema = load_schema()
    assert schema["title"] == "DecisionRecord"
    required = set(schema["required"])
    assert required == {
        "schema_version",
        "record_id",
        "seq",
        "agent",
        "model_id",
        "inputs_digest",
        "outputs_digest",
        "tool",
        "policy_ref",
        "human_approver",
        "timestamps",
        "outcome",
    }


def test_valid_payload_and_null_tool() -> None:
    validate_record(valid_payload())
    validate_record(valid_payload(tool=None, human_approver=None, policy_ref=None))
    validate_record(valid_payload(inputs_digest="hmac-sha256:" + ("c" * 64)))


def test_hmac_digest_differs_from_unsalted_sha256() -> None:
    plain = digest_json({"order": "A100"})
    keyed = digest_json({"order": "A100"}, key=b"secret")
    assert plain.startswith("sha256:")
    assert keyed.startswith("hmac-sha256:")
    assert plain != keyed


def test_rejects_extra_field_bad_digest_and_bad_time() -> None:
    with pytest.raises(RecordValidationError):
        validate_record(valid_payload(plaintext="secret"))
    with pytest.raises(RecordValidationError):
        validate_record(valid_payload(inputs_digest="sha256:abcd"))
    with pytest.raises(RecordValidationError):
        validate_record(
            valid_payload(timestamps={"started_at": "yesterday", "completed_at": "today"})
        )
    with pytest.raises(RecordValidationError):
        validate_record(valid_payload(human_approver=""))
    with pytest.raises(RecordValidationError):
        validate_record(valid_payload(record_id="not-a-uuid"))


def test_packaged_copies_match_the_repository(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    data = files("agent_accountability").joinpath("data")
    packaged_schema = data.joinpath("decision-record.schema.json").read_bytes()
    packaged_template = data.joinpath("ACCOUNTABILITY.template.md").read_bytes()
    assert packaged_schema == (root / "schema" / "decision-record.schema.json").read_bytes()
    template = root / "skills" / "agent-accountability" / "assets" / "ACCOUNTABILITY.template.md"
    assert packaged_template == template.read_bytes()
    monkeypatch.chdir(tmp_path)
    assert load_schema()["title"] == "DecisionRecord"
