"""Fill ACCOUNTABILITY.md from the skill template and a live inventory."""

from __future__ import annotations

from datetime import datetime, timezone
from importlib.resources import files
from pathlib import Path

from agent_accountability.hashchain import verify_log
from agent_accountability.inventory import Inventory, inventory_path
from agent_accountability.propose import Proposal, propose


def template_text() -> str:
    """Return the accountability template packaged next to this module."""

    resource = files("agent_accountability").joinpath("data", "ACCOUNTABILITY.template.md")
    return resource.read_text(encoding="utf-8")


def _table(headers: list[str], rows: list[list[str]]) -> str:
    head = "| " + " | ".join(headers) + " |"
    rule = "| " + " | ".join("---" for _ in headers) + " |"
    if not rows:
        blank = "| " + " | ".join("" for _ in headers) + " |"
        return "\n".join([head, rule, blank])
    body = ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join([head, rule, *body])


def _cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def render_accountability(
    *,
    root: str | Path,
    log_path: str | Path,
    system_name: str,
    output: str | Path,
    anchor_note: str | None = None,
    generated_at: str | None = None,
) -> Path:
    inventory = inventory_path(root)
    proposals = propose(inventory.items)
    text = _render_text(
        inventory=inventory,
        proposals=proposals,
        log_path=Path(log_path),
        system_name=system_name,
        anchor_note=anchor_note,
        generated_at=generated_at,
    )
    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding="utf-8")
    return destination


def _render_text(
    *,
    inventory: Inventory,
    proposals: list[Proposal],
    log_path: Path,
    system_name: str,
    anchor_note: str | None,
    generated_at: str | None,
) -> str:
    template = template_text()
    stamp = generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    inventory_rows = [
        [
            _cell(item.kind),
            _cell(item.name),
            _cell(f"{item.path}:{item.line}"),
            _cell(item.detail),
        ]
        for item in inventory.items
    ]
    proposal_rows = [
        [
            _cell(item.name),
            _cell(item.granularity),
            _cell(item.record_at),
            "yes" if item.human_approver else "no",
            _cell(f"{item.path}:{item.line}"),
            _cell(item.rationale),
        ]
        for item in proposals
    ]
    if log_path.is_file():
        result = verify_log(log_path)
        if result.ok:
            verify_text = (
                f"verify_log.py reports ok for `{log_path.as_posix()}` "
                f"({result.records} records, tip `{result.tip_hash}`)."
            )
        else:
            lines = [
                f"verify_log.py reports findings for `{log_path.as_posix()}` "
                f"({result.records} records, tip `{result.tip_hash}`)."
            ]
            for finding in result.findings:
                lines.append(f"- line {finding.line} {finding.kind}: {finding.detail}")
            verify_text = "\n".join(lines)
    else:
        verify_text = f"`{log_path.as_posix()}` is not present yet."
    anchor = anchor_note or (
        "No external tip is configured. A missing tail, or a full rewrite of the "
        "hash chain, still verifies on its own. Pass the retained tip to "
        "`verify_log.py --expect-tip`. The optional `agent-audit-anchor` adapter "
        "is the interface for storing that tip outside this file."
    )
    notes = "\n".join(f"- {note}" for note in inventory.notes)
    replacements = {
        "{{SYSTEM_NAME}}": system_name,
        "{{GENERATED_AT}}": stamp,
        "{{LOG_PATH}}": log_path.as_posix(),
        "{{FILES_SCANNED}}": str(inventory.files_scanned),
        "{{NOTES}}": notes,
        "{{INVENTORY}}": _table(["Kind", "Name", "Location", "Detail"], inventory_rows),
        "{{PROPOSALS}}": _table(
            ["Name", "Granularity", "Record at", "Human approver suggested", "Location", "Rationale"],
            proposal_rows,
        ),
        "{{VERIFY}}": verify_text,
        "{{ANCHOR}}": anchor,
    }
    text = template
    for key, value in replacements.items():
        text = text.replace(key, value)
    if "{{" in text:
        raise RuntimeError("accountability template still contains a placeholder")
    return text
