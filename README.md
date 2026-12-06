# agent-accountability

An Agent Skills plugin and a Python package that inventory tool definitions and call sites in an existing agent, append hash-chained decision records, check the log, and write `ACCOUNTABILITY.md`.

Owner: Anna A. MacMillan. Original work. Licence: Apache-2.0.

## What this does not do

- It does not prove a decision was correct, fair, or ethical.
- It does not prevent deletion of the entire log, or a compromised host that rewrites the log and any tip stored with it.
- It does not make a system compliant with any law or standard. It is not legal advice and it is not a certification.
- The static inventory misses tools that the program registers only at runtime.
- The file lock uses POSIX `fcntl`. This package does not run on Windows.
- The decision record is written after the wrapped function returns or raises. If that function has already performed a side effect, a failed append does not undo it. The caller then receives the log error, and does not receive the function's return value. When the function itself raised and the error record cannot be written, the log error is raised from the original exception.
- Default digests are unsalted SHA-256. A reader who can guess an input can test that guess against `inputs_digest`. Pass `digest_key` to `decision_record` to store HMAC-SHA256 instead. The key is not written to the log.

`docs/explainer.md` is a mapping aid for Regulation (EU) 2024/1689 Articles 12, 19, and 26, and for the public ISO/IEC 42001:2023 catalogue page. It quotes the passages it uses. It is not a conformance claim.

## Install

Python 3.10 or newer. From a checkout:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Claude Code, Cursor, and other `SKILL.md` readers: `docs/install.md`.

## Quickstart

The example is `examples/support_agent`. The refund rule is in code and in `examples/support_agent/policy.md`. No model API is called. `model_id` in the instrumented agent is the label `example-model-1`.

`examples/support_agent/before/agent.py` has no decision log. `examples/support_agent/after/agent.py` writes `decisions.jsonl` beside itself. Remove that file before a clean run. A second run appends six more records. Record ids, timestamps, and the tip hash change on every run. The transcript below is from one run on 6 December 2026.

Before instrumentation:

```text
$ python examples/support_agent/before/agent.py
allow
deny
```

Inventory of the uninstrumented tree. The tool writes tab-separated columns. The block below uses spaces so the lines stay readable. The names, paths, and line numbers are the stdout of that command:

```text
$ python skills/agent-accountability/scripts/inventory.py examples/support_agent/before
files_scanned 2
langchain_style_tool    lookup_order    examples/support_agent/before/agent.py:40    decorator on function lookup_order
mcp_tool                issue_refund    examples/support_agent/before/agent.py:50    decorator on function issue_refund
tool_class              notify_customer examples/support_agent/before/agent.py:58    class NotifyTool subclasses a tool base
openai_tool             lookup_order    examples/support_agent/before/agent.py:66    tool object literal
anthropic_tool          issue_refund    examples/support_agent/before/agent.py:80    tool object literal
call_site               lookup_order    examples/support_agent/before/agent.py:96    call to lookup_order
call_site               issue_refund    examples/support_agent/before/agent.py:99    call to issue_refund
call_site               NotifyTool      examples/support_agent/before/agent.py:100   attribute call named invoke; static scan cannot confirm the receiver is a tool
call_site               NotifyTool      examples/support_agent/before/agent.py:100   call to NotifyTool
typescript_tool         draft_reply     examples/support_agent/before/tools.ts:1     server.tool or mcp.tool string literal
typescript_tool         escalate        examples/support_agent/before/tools.ts:8     name field within eight lines of inputSchema
```

Line 100 is listed twice: once for constructing `NotifyTool`, and once for the `.invoke` call. The proposal marks `issue_refund` with `human_approver=yes` because the name matches the refund pattern. The example still stores `human_approver` as null, because no person approves the sample refund.

After instrumentation:

```text
$ python examples/support_agent/after/agent.py
allow
deny

$ python skills/agent-accountability/scripts/verify_log.py examples/support_agent/after/decisions.jsonl
ok records=6 tip=dd96d640064cbd4066f6bcebe417b6254715368280232beb646263bbddf50659
```

The test for this agent asserts six records in this order: `lookup_order`, `issue_refund`, `notify_customer`, `decide_refund` with outcome `allow`, `lookup_order`, `decide_refund` with outcome `deny`. Each inner tool returns before the outer decision record is appended.

Changing `allow` to `deny` in a copy of that file, without recomputing the hash, produced:

```text
$ python skills/agent-accountability/scripts/verify_log.py /tmp/aa-tampered.jsonl
findings=1 records=6 tip=dd96d640064cbd4066f6bcebe417b6254715368280232beb646263bbddf50659
line 4	edit	stored hash does not match the canonical payload and prev_hash
```

The process exit code was 1. The printed tip is the last line's stored hash. Line 4 was the edited line, so the tip string did not change. The finding is the failed hash on line 4.

`verify_log.py` exits 0 when the retained file is internally linked. Removing the tail, or rewriting every affected hash, leaves a file that still exits 0 until you pass a tip or a count you kept outside the file. `skills/agent-accountability/references/hash-chain.md` lists each finding kind.

Render `ACCOUNTABILITY.md` from the template:

```bash
python skills/agent-accountability/scripts/render_accountability.py \
  --root examples/support_agent/after \
  --log examples/support_agent/after/decisions.jsonl \
  --output ACCOUNTABILITY.md \
  --system-name support-agent
```

One run wrote the file and began:

```text
# Accountability record

System: support-agent

Generated: 2026-12-06T17:25:53Z

Log: `examples/support_agent/after/decisions.jsonl`

Files scanned: 1
```

The generated file repeats the limits in this README and points at `docs/explainer.md` for the article mapping.

## Layout

| Path | Role |
| --- | --- |
| `.claude-plugin/` | Claude Code plugin and marketplace manifests |
| `skills/agent-accountability/` | Skill instructions, references, scripts, and the accountability template |
| `src/agent_accountability/` | Importable helper: inventory, records, hash chain, anchor adapter, renderer |
| `schema/decision-record.schema.json` | JSON Schema for one decision record |
| `examples/support_agent/` | Deterministic agent before and after instrumentation |
| `docs/explainer.md` | Mapping aid. Not legal advice |
| `docs/install.md` | Claude Code, Cursor, and other SKILL.md readers |

## Development

```bash
ruff check .
python scripts/lint_skill_frontmatter.py
pytest
bash scripts/install_gitleaks.sh .gitleaks-bin
.gitleaks-bin/gitleaks detect --source . --redact --verbose --config .gitleaks.toml
```

CI runs the tests on Python 3.10 and 3.12 with an 85 percent coverage gate, the skill frontmatter lint, and gitleaks 8.30.1 after `sha256sum` checks the release archive.

## Licence

Apache-2.0. Copyright 2026 Anna A. MacMillan. See `LICENSE`.
