"""Support agent before decision records.

The refund rule is local and deterministic. This file does not call a model
API. ``model_id`` is not present yet. The decorators and tool objects exist
so a static inventory has something to list.
"""

from __future__ import annotations


def tool(fn=None, name=None):
    def deco(func):
        func.tool_name = name or func.__name__
        return func

    if callable(fn):
        return deco(fn)
    return deco


class mcp:
    def tool(self, fn=None):
        def deco(func):
            return func

        if callable(fn):
            return deco(fn)
        return deco


mcp = mcp()


class BaseTool:
    def invoke(self, payload: dict) -> dict:
        raise NotImplementedError


@tool
def lookup_order(order_id: str) -> dict:
    catalog = {
        "A100": {"order_id": "A100", "total_cents": 2400, "status": "delivered"},
    }
    if order_id not in catalog:
        raise KeyError(order_id)
    return catalog[order_id]


@mcp.tool()
def issue_refund(order_id: str, amount_cents: int) -> dict:
    return {
        "order_id": order_id,
        "refunded_cents": amount_cents,
        "status": "refunded",
    }


class NotifyTool(BaseTool):
    name = "notify_customer"

    def invoke(self, payload: dict) -> dict:
        return {"notified": payload["order_id"]}


OPENAI_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "lookup_order",
            "description": "Look up an order by id.",
            "parameters": {
                "type": "object",
                "properties": {"order_id": {"type": "string"}},
            },
        },
    }
]

ANTHROPIC_TOOLS = [
    {
        "name": "issue_refund",
        "description": "Refund part of an order.",
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string"},
                "amount_cents": {"type": "integer"},
            },
            "required": ["order_id", "amount_cents"],
        },
    }
]


def decide_refund(order_id: str, requested_cents: int) -> str:
    order = lookup_order(order_id)
    if requested_cents > order["total_cents"]:
        return "deny"
    issue_refund(order_id, requested_cents)
    NotifyTool().invoke({"order_id": order_id})
    return "allow"


def main() -> None:
    print(decide_refund("A100", 1000))
    print(decide_refund("A100", 99999))


if __name__ == "__main__":
    main()
