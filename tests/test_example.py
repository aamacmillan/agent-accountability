"""The checked-in support agent, before and after instrumentation."""

from __future__ import annotations

import runpy
from pathlib import Path

from agent_accountability.hashchain import verify_log
from agent_accountability.inventory import inventory_path

ROOT = Path(__file__).resolve().parents[1]
BEFORE = ROOT / "examples" / "support_agent" / "before"
AFTER = ROOT / "examples" / "support_agent" / "after" / "agent.py"
LOG = ROOT / "examples" / "support_agent" / "after" / "decisions.jsonl"


def test_before_inventory_lists_static_tools() -> None:
    inventory = inventory_path(BEFORE)
    found = {(item.kind, item.name) for item in inventory.items}
    assert ("langchain_style_tool", "lookup_order") in found
    assert ("mcp_tool", "issue_refund") in found
    assert ("openai_tool", "lookup_order") in found
    assert ("anthropic_tool", "issue_refund") in found
    assert ("tool_class", "notify_customer") in found
    assert ("call_site", "lookup_order") in found
    assert ("call_site", "issue_refund") in found
    assert ("typescript_tool", "draft_reply") in found
    assert ("typescript_tool", "escalate") in found
    assert any("runtime" in note for note in inventory.notes)


def test_after_agent_writes_a_chain() -> None:
    if LOG.exists():
        LOG.unlink()
    try:
        runpy.run_path(str(AFTER), run_name="__main__")
        result = verify_log(LOG)
        assert result.ok
        assert result.records == 6
        outcomes = [payload["outcome"] for payload in result.payloads]
        assert outcomes == [
            "completed",
            "completed",
            "completed",
            "allow",
            "completed",
            "deny",
        ]
        tools = [payload["tool"]["name"] for payload in result.payloads]
        assert tools == [
            "lookup_order",
            "issue_refund",
            "notify_customer",
            "decide_refund",
            "lookup_order",
            "decide_refund",
        ]
    finally:
        if LOG.exists():
            LOG.unlink()
