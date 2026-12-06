---
name: agent-accountability
description: Inventories tool definitions and call sites in a Python agent, with a heuristic pass over TypeScript. Proposes which decisions need records and at what granularity, adds hash-chained JSONL decision records, checks the log for edits, deletions, and reorders, and writes ACCOUNTABILITY.md. Use when adding record-keeping to an existing agent, reviewing tool calls, or drafting a record-keeping map.
license: Apache-2.0
compatibility: Requires Python 3.10 or newer and the agent_accountability package from this repository. The TypeScript inventory is a text heuristic and does not execute the program.
metadata:
  author: Anna A. MacMillan
  version: "0.1.0"
---

# Agent accountability

Add decision records to an existing agent codebase. The record stores who the caller says the agent is, the model id the caller supplies, digests of inputs and outputs, the tool, a policy reference, a human approver when one is supplied, timestamps, and an outcome. The log is append-only JSONL with a hash chain. Read `references/limits.md` before describing what the log shows.

Install the package from the plugin root with `pip install -e .` before running the scripts. In Claude Code the plugin root is `${CLAUDE_PLUGIN_ROOT}`.

## 1. Inventory

Run:

```bash
python skills/agent-accountability/scripts/inventory.py <target-root>
```

Use `--format json` when the target tree is large. The text form lists each hit as `kind`, `name`, `path:line`, and a short detail, then a proposal line per hit.

Patterns and the TypeScript limit are in `references/inventory-patterns.md`.

## 2. Propose granularity

Read the proposal section before editing.

- `per_invocation` and `record_at=definition`: put `@decision_record` on the callee. One record per run of that function.
- `per_call_site`: the scan found a call and no definition of that name. Instrument the call.
- `human_approver=yes`: the name matches a sensitive pattern (refund, delete, payment, and the others listed in the proposal code). Ask the operator who approves that action before wiring `human_approval(...)`. Leave the field null when no person approves it, and say so in `ACCOUNTABILITY.md`.

A call site whose callee is already in the inventory should not get a second decorator. The proposal says `record_at=definition` for that case.

## 3. Instrument

Schema: `schema/decision-record.schema.json`. Field rules: `references/decision-record.md`.

```python
from agent_accountability import decision_record, human_approval

@decision_record(
    agent="support-agent",
    agent_version="0.1.0",
    model_id="example-model-1",
    tool="issue_refund",
    policy_ref="policy/refunds.md",
    log_path="decisions.jsonl",
)
def issue_refund(order_id: str, amount_cents: int) -> dict:
    ...
```

`model_id` is whatever the process actually called. A fixed rule with no model API still needs a label, and the accountability file should say that the label is not a provider model id.

Wrap a human gate:

```python
with human_approval("person-id"):
    issue_refund("A100", 1000)
```

The decorator's `human_approver=` argument wins over the context when both are set.

## 4. Verify

Run the target project's tests. Then:

```bash
python skills/agent-accountability/scripts/verify_log.py decisions.jsonl
```

Exit 0 means the file's chain is internally consistent. Exit 1 means at least one finding. Exit 2 means the path or the log could not be read. Keep a copy of the tip (`--expect-tip`) when you need to detect a missing tail or a rewritten chain. Details: `references/hash-chain.md`.

## 5. Write ACCOUNTABILITY.md

```bash
python skills/agent-accountability/scripts/render_accountability.py \
  --root <target-root> \
  --log decisions.jsonl \
  --output ACCOUNTABILITY.md \
  --system-name <system-name>
```

The template is `assets/ACCOUNTABILITY.template.md`. The generated file is a mapping aid. It is not legal advice and it is not a certification. The source-backed discussion is `docs/explainer.md` in this repository.

## 6. Optional external tip

`agent-audit-anchor` is a separate package and an optional extra. This plugin does not install it. `AgentAuditAnchorAdapter` calls `AuditLog.append` with `actor="agent-accountability"`, `action="log-tip"`, the tip hash as `input_digest`, and `metadata` holding `seq` and the decision-log path. `seal_batch` returns a manifest. `stamp` is called with `batch.batch_id` and `offline=True`. The receipt `ref` is `batch.batch_id`. `verify` uses `agent_audit_anchor.verify_log(path)` and then `agent_audit_anchor.log.read_records(path)`.

```bash
python -m agent_accountability anchor \
  --adapter agent-audit-anchor \
  --log decisions.jsonl \
  --store anchor-log.jsonl
```

Without that package, `local-fake` writes one JSON receipt on the same machine:

```bash
python -m agent_accountability anchor \
  --adapter local-fake \
  --log decisions.jsonl \
  --store tip.json
```

## Report back

State the files changed, the verify line (`ok` or the findings), and the limits in `references/limits.md`. Quote a log line only if the operator asked to see one. Digests are not the inputs.
