# Decision record

The schema file is `schema/decision-record.schema.json` at the root of this repository. Draft 2020-12. `additionalProperties` is false. The appender rejects a payload that does not validate, and it does not write the line.

| Field | Content |
| --- | --- |
| `schema_version` | `1.0.0` |
| `record_id` | UUID |
| `seq` | Positive integer assigned at append time, starting at 1 |
| `agent.name` | Caller-supplied agent name |
| `agent.version` | Optional caller-supplied version |
| `model_id` | Caller-supplied model identifier |
| `inputs_digest` | `sha256:` or `hmac-sha256:` plus 64 hex digits |
| `outputs_digest` | `sha256:` or `hmac-sha256:` plus 64 hex digits |
| `tool` | `null`, or `{name, call_site?}` |
| `policy_ref` | Caller-supplied reference, or `null` |
| `human_approver` | Caller-supplied identifier, or `null` |
| `timestamps.started_at` | UTC `YYYY-MM-DDTHH:MM:SSZ` |
| `timestamps.completed_at` | UTC `YYYY-MM-DDTHH:MM:SSZ` |
| `outcome` | `allow`, `deny`, `error`, `completed`, or `abstain` |

## Digests

The decorator digests `{"args": [...], "kwargs": {...}}`. On success it digests `{"value": <return value>}`. On an exception it digests `{"error_type", "error_message"}` and stores outcome `error`, then reraises.

Encoding is UTF-8 JSON with sorted keys and no insignificant whitespace. A value that cannot be encoded is digested as `{"unserializable": "<repr>"}`. `repr` of a custom object includes its id, so that digest changes between processes.

The default digest is unsalted SHA-256. Pass `digest_key` to `decision_record` to use HMAC-SHA256. The key is not a field in the record.

The clear text of the arguments is not written. A digest of a low-entropy input can be checked by someone who can guess the input. Treat the log as sensitive when the inputs are.

## Approver

`human_approval("person-id")` sets a context variable for the block. The decorator argument `human_approver=` is used when it is not null, including inside that block. When both are null, the field is JSON `null`.

## Outcome of a returned value

`outcome_ok` defaults to `completed`. `outcome_from` may map a return value to `allow` or `deny`. An outcome outside the enum fails validation and the line is not written.
