# Contributing

This repository is original work by Anna A. MacMillan, licensed Apache-2.0. See `LICENSE`.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Python 3.10 and 3.12 are the versions CI runs.

## Checks

```bash
ruff check .
python scripts/lint_skill_frontmatter.py
pytest
bash scripts/install_gitleaks.sh .gitleaks-bin
.gitleaks-bin/gitleaks detect --source . --redact --verbose
```

Coverage fails under 85 percent for the `agent_accountability` package. The quickstart in `README.md` should still run after a change to the example agent or the log format.

## Style

Write measured, precise prose. State what the software does and the evidence for a limit.

Do not use em dashes or en dashes. Hyphens in compound words are fine.

Write a limit as its own sentence. The README uses this form: "The log does not establish that a decision was correct."

Do not describe the optional anchor with a payment network, a token, or a chain-of-blocks product. The anchor interface stores a tip hash and a sequence number.

## Tests

Add a test for a new tamper case, inventory pattern, or schema field. Fixtures under `tests/fixtures/` are parsed by the inventory and are not imported as a library.
