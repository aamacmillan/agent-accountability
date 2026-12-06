# Security

## Reporting

Report a vulnerability privately to the repository owner, Anna A. MacMillan. Use a private GitHub security advisory on `aamacmillan/agent-accountability` when that feature is available for the repository. Do not open a public issue for an unfixed vulnerability.

## What the log protects, and what it does not

The writer appends one hash-chained line under a POSIX `fcntl` lock. Before the append it verifies the whole file, including earlier lines, canonical encoding, duplicate keys, and the decision-record schema. It refuses to extend a file that verification would reject. `verify_log.py` reports edits, missing middle lines, and reorders in a retained file. The lock is not available on Windows.

Deleting the file, truncating it to a valid prefix, or rewriting the chain and every retained tip, is outside that check. A person who can write the host can do those things. The design assumes the host and the log path are part of the trust decision.

## Digests

Inputs and outputs are stored as digests. The default is unsalted SHA-256, so a low-entropy value can be tested by guessing. `digest_key` on `decision_record` switches the digest to HMAC-SHA256. The key is not written to the log. The helper does not write the clear text. Treat the log as sensitive when the inputs are sensitive. Do not put secrets in `agent`, `model_id`, `policy_ref`, `human_approver`, or `tool` fields: those are stored as text.

## Optional anchor

`agent-audit-anchor` is a separate library and an optional extra. This repository does not vendor it and CI does not install it. `AgentAuditAnchorAdapter` calls `AuditLog.append`, `seal_batch`, and `stamp(batch.batch_id, offline=True)`. Verification calls `agent_audit_anchor.verify_log(path)` and `agent_audit_anchor.log.read_records(path)`. `LocalFakeAnchor` is a test double. Do not treat a fake receipt as an off-host copy of the tip.

## Dependencies

Runtime dependencies are declared in `pyproject.toml`. The gitleaks job downloads a pinned release archive and checks it with `sha256sum` against the checksum in `scripts/install_gitleaks.sh` before running it.
