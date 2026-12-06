#!/usr/bin/env python3
"""Inventory tool definitions and call sites from a checkout of this repository."""

from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[1] / "src"
if _SRC.is_dir():
    sys.path.insert(0, str(_SRC))

try:
    from agent_accountability.cli import inventory_main
except ImportError:
    sys.stderr.write(
        "agent_accountability is not importable. "
        "From the repository root, run: pip install -e .\n"
    )
    raise SystemExit(2)

if __name__ == "__main__":
    raise SystemExit(inventory_main())
