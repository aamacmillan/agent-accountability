# Accountability record

System: {{SYSTEM_NAME}}

Generated: {{GENERATED_AT}}

Log: `{{LOG_PATH}}`

Files scanned: {{FILES_SCANNED}}

This file is a mapping aid for the system named above. It records what the inventory found and what the log stores. It is not legal advice. It is not a certification of compliance with any law or standard.

## Notes from the inventory

{{NOTES}}

## Inventory

{{INVENTORY}}

## Proposed records

{{PROPOSALS}}

`human approver suggested = yes` means the tool name matched a sensitive pattern. A `null` approver in the log means the caller did not supply a person. Say which of those is true for this system in the paragraph under Verification.

## Fields in each decision record

The schema is `decision-record.schema.json` version 1.0.0 in the agent-accountability repository. Digests are SHA-256 with a `sha256:` prefix. The clear text of inputs and outputs is not a field.

| Field | What the running process stores |
| --- | --- |
| `agent` | Name and optional version supplied by the caller |
| `model_id` | Model identifier supplied by the caller |
| `inputs_digest` | Digest of the argument envelope |
| `outputs_digest` | Digest of the return envelope, or of the error type and message |
| `tool` | Tool name and optional call site, or null |
| `policy_ref` | Reference supplied by the caller, or null |
| `human_approver` | Identifier supplied by the caller, or null |
| `timestamps` | `started_at` and `completed_at` in UTC |
| `outcome` | `allow`, `deny`, `error`, `completed`, or `abstain` |
| `seq` | Position assigned when the line is appended |
| `record_id` | UUID assigned when the line is appended |

A field-by-field discussion of Regulation (EU) 2024/1689 Articles 12, 19, and 26, and of the public ISO/IEC 42001:2023 catalogue page, is in `docs/explainer.md` of the agent-accountability repository. That document quotes the passages it relies on and states the limits of the mapping.

## Verification

{{VERIFY}}

Re-check the file with:

```bash
python skills/agent-accountability/scripts/verify_log.py {{LOG_PATH}}
```

Keep a copy of the printed tip if you need later runs to notice a missing tail or a rewritten chain:

```bash
python skills/agent-accountability/scripts/verify_log.py {{LOG_PATH}} --expect-tip <tip>
```

## External tip

{{ANCHOR}}

## Limits

- The log does not establish that a decision was correct, fair, or ethical.
- Deleting the log file, or controlling the host that stores it, removes the evidence this design can check.
- This file does not establish compliance with any law or standard. It is not legal advice and it is not a certification.
- The static inventory misses tools that the program registers only at runtime.
