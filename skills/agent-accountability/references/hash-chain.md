# Hash chain

Each line is one JSON object:

```json
{"hash":"<64 hex>","payload":{ },"prev_hash":"<64 hex>"}
```

`hash` is SHA-256 over the canonical JSON of `{"payload": <payload>, "prev_hash": <prev_hash>}`. The first `prev_hash` is 64 zero digits. Later lines store the previous line's `hash`. Each stored line must itself be that canonical JSON encoding, one LF, and no CR. The writer takes an exclusive lock, verifies the whole file, assigns `seq`, validates the new payload, appends one line, and `fsync`s. It refuses to append when verification of the current file reports any finding.

## What `verify_log.py` reports

| Kind | Condition |
| --- | --- |
| `edit` | The stored hash does not match the canonical payload and `prev_hash`, or this line's `prev_hash` matches the recomputed hash of the previous payload after that stored hash was changed. |
| `deletion` | `prev_hash` points at a hash that is not in the file, or `seq` jumps forward, or `--expect-count` is greater than the number of records. |
| `reorder` | `prev_hash` equals some other line's hash, or `seq` moves backward. |
| `truncated` | The file has no trailing newline, or the last line is not JSON. |
| `invalid` | A line is blank, not an object, repeats a key, or is missing `prev_hash`, `payload`, or `hash`. |
| `noncanonical` | The line is not the canonical encoding, or the file contains CR. |
| `schema` | The payload does not match `schema/decision-record.schema.json`. |
| `tip_mismatch` | `--expect-tip` differs from the last stored hash. |
| `count_mismatch` | The file has more records than `--expect-count`. |

Exit 0 is an empty finding list. Exit 1 is any finding. Exit 2 is a missing path or a log the tool could not use.

## What a clean exit does not show

Deleting the last record leaves the prefix. The prefix is a valid chain. Pass the previous tip with `--expect-tip`, or the previous length with `--expect-count`.

Rewriting every hash after a deletion or a reorder also produces a valid chain. The same flags catch it when the retained tip or count differs.

Deleting the file, or replacing the file together with every retained tip, is outside what this verifier can see. `references/limits.md` states that limit in the form the project uses for readers.
