#!/usr/bin/env python3
"""Detect edits, deletions, and reorders in a hash-chained decision log."""

from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[3] / "src"
if _SRC.is_dir():
    sys.path.insert(0, str(_SRC))

try:
    from agent_accountability.cli import verify_main
except ImportError:
    sys.stderr.write(
        "agent_accountability is not importable. "
        "From the plugin root, run: pip install -e .\n"
    )
    raise SystemExit(2)

if __name__ == "__main__":
    raise SystemExit(verify_main())
