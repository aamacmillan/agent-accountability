"""Shared decision-record payloads for tests."""

from __future__ import annotations

from typing import Any


def valid_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema_version": "1.0.0",
        "record_id": "00000000-0000-4000-8000-000000000001",
        "seq": 1,
        "agent": {"name": "support-agent", "version": "0.1.0"},
        "model_id": "example-model-1",
        "inputs_digest": "sha256:" + ("a" * 64),
        "outputs_digest": "sha256:" + ("b" * 64),
        "tool": {"name": "lookup_order", "call_site": "agent.lookup_order"},
        "policy_ref": "examples/support_agent/policy.md",
        "human_approver": None,
        "timestamps": {
            "started_at": "2026-12-06T17:08:00Z",
            "completed_at": "2026-12-06T17:08:01Z",
        },
        "outcome": "completed",
    }
    payload.update(overrides)
    return payload
