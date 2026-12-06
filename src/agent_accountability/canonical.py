"""Canonical JSON and SHA-256 digests.

The hash chain and the input and output digests all use this encoding:
UTF-8, object keys sorted, no insignificant whitespace, and no NaN or
Infinity. A value that cannot be encoded is replaced with a one-key
object holding ``repr`` of the value, so a record can still be written.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any


def canonical_dumps(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def canonical_bytes(value: Any) -> bytes:
    return canonical_dumps(value).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digest_json(value: Any, *, key: bytes | None = None) -> str:
    """Digest ``value``. ``key`` selects HMAC-SHA256. The default is unsalted SHA-256."""

    try:
        raw = canonical_bytes(value)
    except (TypeError, ValueError):
        raw = canonical_bytes({"unserializable": repr(value)})
    if key is None:
        return "sha256:" + sha256_hex(raw)
    return "hmac-sha256:" + hmac.new(key, raw, hashlib.sha256).hexdigest()
