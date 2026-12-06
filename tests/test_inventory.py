"""Static inventory fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_accountability.inventory import inventory_path
from agent_accountability.propose import propose

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"


def test_definition_corpus() -> None:
    inventory = inventory_path(FIXTURES / "definitions.py")
    found = {(item.kind, item.name) for item in inventory.items}
    assert found == {
        ("langchain_style_tool", "search_docs"),
        ("langchain_style_tool", "order_lookup"),
        ("langchain_style_tool", "kw_tool"),
        ("mcp_tool", "read_policy"),
        ("mcp_tool", "named_mcp"),
        ("mcp_handler", "handle"),
        ("mcp_tool", "ping"),
        ("tool_class", "web_search"),
        ("tool_class", "annotated_tool"),
        ("tool_class", "Weird"),
        ("tool_constructor", "calculator"),
        ("tool_constructor", "structured_search"),
        ("openai_tool", "get_weather"),
        ("anthropic_tool", "get_time"),
        ("tool_handler", "get_weather"),
        ("call_site", "search_docs"),
        ("call_site", "lookup"),
    }
    lookup = next(item for item in inventory.items if item.name == "order_lookup")
    assert lookup.callable_name == "lookup"
    proposals = propose(inventory.items)
    refund_like = [item for item in proposals if item.name == "ping"]
    assert refund_like
    assert all(item.human_approver is False for item in refund_like)
    weather_calls = [
        item for item in proposals if item.kind == "call_site" and item.name == "search_docs"
    ]
    assert weather_calls[0].record_at == "definition"
    lookup_calls = [item for item in proposals if item.kind == "call_site" and item.name == "lookup"]
    assert lookup_calls[0].record_at == "definition"


def test_typescript_dynamic_and_syntax() -> None:
    typescript = inventory_path(FIXTURES / "tools.ts")
    assert {(item.kind, item.name) for item in typescript.items} == {
        ("typescript_tool", "draft_reply"),
        ("typescript_tool", "escalate"),
        ("typescript_tool", "registered_tool"),
    }
    assert propose(typescript.items)[0].kind == "typescript_tool"
    dynamic = inventory_path(FIXTURES / "dynamic_registry.py")
    assert dynamic.items == []
    assert dynamic.files_scanned == 1
    assert any("runtime" in note for note in dynamic.notes)
    broken = inventory_path(FIXTURES / "syntax_error.py")
    assert broken.items == []
    assert any("syntax error" in note for note in broken.notes)


def test_edges(tmp_path: Path) -> None:
    binary = tmp_path / "bad.py"
    binary.write_bytes(b"\xff")
    notes = inventory_path(binary).notes
    assert any("utf-8" in note for note in notes)
    binary_ts = tmp_path / "bad.ts"
    binary_ts.write_bytes(b"\xff")
    assert any("utf-8" in note for note in inventory_path(binary_ts).notes)
    text = tmp_path / "notes.txt"
    text.write_text("hello", encoding="utf-8")
    assert inventory_path(text).files_scanned == 0
    empty = tmp_path / "empty"
    empty.mkdir()
    assert inventory_path(empty).files_scanned == 0
    positional = tmp_path / "pos.py"
    positional.write_text('value = Tool("positional_tool")\nobj.run(1)\n', encoding="utf-8")
    found = {(item.kind, item.name) for item in inventory_path(positional).items}
    assert ("tool_constructor", "positional_tool") in found
    assert ("call_site", "obj") in found
    with pytest.raises(FileNotFoundError):
        inventory_path(tmp_path / "missing")


def test_additional_patterns() -> None:
    inventory = inventory_path(FIXTURES / "more_patterns.py")
    found = {(item.kind, item.name) for item in inventory.items}
    assert ("function_tool", "get_balance") in found
    assert ("mcp_tool", "charge_card") in found
    assert ("langchain_style_tool", "charge_card") not in found
    assert ("openai_tool", "flat_fn") in found
    assert ("anthropic_tool", "expr_schema") in found
    assert ("tool_constructor", "web_query") in found
    assert ("tool_constructor", "listed_tool") in found
    assert ("tool_handler", "from_match") in found
    assert ("tool_handler", "from_attr") in found
    assert ("tool_handler", "from_name_attr") in found


def test_sensitive_proposal(tmp_path: Path) -> None:
    path = tmp_path / "refund.py"
    path.write_text(
        "def tool(fn):\n    return fn\n\n@tool\ndef issue_refund():\n    return None\n",
        encoding="utf-8",
    )
    proposals = propose(inventory_path(path).items)
    assert proposals[0].human_approver is True
    assert proposals[0].granularity == "per_invocation"
