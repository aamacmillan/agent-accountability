"""Pinned stand-in for the agent-audit-anchor call surface.

This is not the library. It exists so CI can run the adapter against the
shapes the real package exposes: ``AuditLog.seal_batch`` returns an object
with ``batch_id``, ``stamp`` takes that id as a string, ``verify_log`` is a
module function returning an object with ``ok``, and records are read with
``log.read_records``.
"""

from __future__ import annotations

from . import log
from .audit import AuditLog
from .log import VerifyReport, read_records, verify_log

__all__ = ["AuditLog", "VerifyReport", "log", "read_records", "verify_log"]
