#!/usr/bin/env python3
"""One decorated call against an installed wheel, outside the source tree.

Run this with the interpreter from a fresh virtualenv after
``pip install dist/*.whl``, and with the working directory outside the
checkout. The schema and template must load from package data.
"""

from __future__ import annotations

import sys
from pathlib import Path

from agent_accountability import decision_record, verify_log


def main() -> int:
    path = Path("/tmp/agent-accountability-wheel-smoke.jsonl")
    if path.exists():
        path.unlink()

    @decision_record(
        agent="wheel-smoke",
        model_id="example-model-1",
        tool="ping",
        log_path=path,
    )
    def ping(value: int) -> int:
        return value + 1

    if ping(1) != 2:
        sys.stderr.write("decorated call returned an unexpected value\n")
        return 1
    result = verify_log(path)
    if not result.ok or result.records != 1:
        sys.stderr.write("wheel smoke log did not verify\n")
        return 1
    path.unlink()
    sys.stdout.write("wheel smoke ok\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
