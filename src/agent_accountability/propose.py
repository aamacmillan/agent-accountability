"""Propose a recording granularity for each inventoried tool."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from agent_accountability.inventory import Item

_SENSITIVE = re.compile(
    r"(approve|refund|payment|payout|delete|transfer|grant|deny|email|charge)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Proposal:
    name: str
    path: str
    line: int
    kind: str
    granularity: str
    record_at: str
    human_approver: bool
    rationale: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "path": self.path,
            "line": self.line,
            "kind": self.kind,
            "granularity": self.granularity,
            "record_at": self.record_at,
            "human_approver": self.human_approver,
            "rationale": self.rationale,
        }


def _sensitive(name: str) -> bool:
    return _SENSITIVE.search(name) is not None


def propose(items: list[Item]) -> list[Proposal]:
    defined: set[str] = set()
    for item in items:
        if item.kind == "call_site":
            continue
        defined.add(item.name)
        if item.callable_name:
            defined.add(item.callable_name)
    proposals: list[Proposal] = []
    for item in items:
        needs_person = _sensitive(item.name)
        if item.kind == "call_site" and item.name in defined:
            proposals.append(
                Proposal(
                    name=item.name,
                    path=item.path,
                    line=item.line,
                    kind=item.kind,
                    granularity="per_invocation",
                    record_at="definition",
                    human_approver=needs_person,
                    rationale=(
                        "The callee is in the inventory. Record the invocation on the callee. "
                        "Recording this call site as well would store a second record "
                        "for the same invocation."
                    ),
                )
            )
            continue
        if item.kind == "call_site":
            proposals.append(
                Proposal(
                    name=item.name,
                    path=item.path,
                    line=item.line,
                    kind=item.kind,
                    granularity="per_call_site",
                    record_at="call_site",
                    human_approver=needs_person,
                    rationale=(
                        "The inventory has this call and no definition of the name in the scanned files. "
                        "Record at this call site. Attribute calls named invoke, ainvoke, run, or arun "
                        "are reported even when the receiver's type is unknown."
                    ),
                )
            )
            continue
        if item.kind == "mcp_handler":
            rationale = (
                "This function receives tool calls for more than one name. "
                "Record once per invocation and set the tool name from the branch that ran."
            )
        elif item.kind == "typescript_tool":
            rationale = (
                "The TypeScript scan matched a textual pattern. Confirm the symbol before instrumenting it. "
                "Record one decision per invocation after that confirmation."
            )
        else:
            rationale = (
                "The tool has a static name. Record one decision each time it runs, "
                "including the model id and the digests of the inputs and outputs."
            )
        proposals.append(
            Proposal(
                name=item.name,
                path=item.path,
                line=item.line,
                kind=item.kind,
                granularity="per_invocation",
                record_at="definition",
                human_approver=needs_person,
                rationale=rationale,
            )
        )
    return proposals
