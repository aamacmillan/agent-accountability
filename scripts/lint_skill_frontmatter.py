#!/usr/bin/env python3
"""Lint SKILL.md frontmatter. Defaults to the skill in this repository."""

from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[1] / "src"
if _SRC.is_dir():
    sys.path.insert(0, str(_SRC))

try:
    from agent_accountability.skill_lint import lint_skill
except ImportError:
    sys.stderr.write(
        "agent_accountability is not importable. "
        "From the repository root, run: pip install -e '.[dev]'\n"
    )
    raise SystemExit(2)


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parents[1]
    paths = [Path(arg) for arg in argv] if argv else [root / "skills" / "agent-accountability" / "SKILL.md"]
    failed = False
    for path in paths:
        if not path.is_file():
            sys.stderr.write(f"{path}: not a file\n")
            failed = True
            continue
        errors = lint_skill(path)
        if errors:
            failed = True
            for error in errors:
                sys.stderr.write(f"{path}: {error}\n")
        else:
            sys.stdout.write(f"{path}: ok\n")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
