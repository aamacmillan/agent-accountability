"""Support agent with one decision record per tool call and per refund decision.

Run from a checkout after ``pip install -e .``. The log is
``decisions.jsonl`` beside this file. Remove that file before a clean run.
The rule matches ``examples/support_agent/policy.md``. No model API is called.
``model_id`` is a fixed label so the record has a model field.
"""

from __future__ import annotations

from pathlib import Path

from agent_accountability import decision_record

LOG = Path(__file__).resolve().parent / "decisions.jsonl"
POLICY = "examples/support_agent/policy.md"


@decision_record(
    agent="support-agent",
    agent_version="0.1.0",
    model_id="example-model-1",
    tool="lookup_order",
    policy_ref=POLICY,
    log_path=LOG,
)
def lookup_order(order_id: str) -> dict:
    catalog = {
        "A100": {"order_id": "A100", "total_cents": 2400, "status": "delivered"},
    }
    if order_id not in catalog:
        raise KeyError(order_id)
    return catalog[order_id]


@decision_record(
    agent="support-agent",
    agent_version="0.1.0",
    model_id="example-model-1",
    tool="issue_refund",
    policy_ref=POLICY,
    log_path=LOG,
)
def issue_refund(order_id: str, amount_cents: int) -> dict:
    return {
        "order_id": order_id,
        "refunded_cents": amount_cents,
        "status": "refunded",
    }


@decision_record(
    agent="support-agent",
    agent_version="0.1.0",
    model_id="example-model-1",
    tool="notify_customer",
    policy_ref=POLICY,
    log_path=LOG,
)
def notify_customer(order_id: str) -> dict:
    return {"notified": order_id}


def _refund_outcome(result: str) -> str:
    if result in {"allow", "deny"}:
        return result
    return "completed"


@decision_record(
    agent="support-agent",
    agent_version="0.1.0",
    model_id="example-model-1",
    tool="decide_refund",
    policy_ref=POLICY,
    log_path=LOG,
    outcome_from=_refund_outcome,
)
def decide_refund(order_id: str, requested_cents: int) -> str:
    order = lookup_order(order_id)
    if requested_cents > order["total_cents"]:
        return "deny"
    issue_refund(order_id, requested_cents)
    notify_customer(order_id)
    return "allow"


def main() -> None:
    print(decide_refund("A100", 1000))
    print(decide_refund("A100", 99999))


if __name__ == "__main__":
    main()
