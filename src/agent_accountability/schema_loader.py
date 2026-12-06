"""Load and validate decision records against the published JSON Schema."""

from __future__ import annotations

import json
import re
from datetime import datetime
from importlib.resources import files
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

_SCHEMA_NAME = "decision-record.schema.json"


class RecordValidationError(ValueError):
    """A payload does not match schema/decision-record.schema.json."""


_UUID = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


def schema_text() -> str:
    """Return the schema packaged next to this module."""

    resource = files("agent_accountability").joinpath("data", _SCHEMA_NAME)
    return resource.read_text(encoding="utf-8")


def load_schema() -> dict[str, Any]:
    schema = json.loads(schema_text())
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        raise RecordValidationError(f"decision record schema is invalid: {exc.message}") from exc
    return schema


def _timestamp_ok(value: Any) -> bool:
    if not isinstance(value, str) or not value:
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def validate_record(payload: dict[str, Any]) -> None:
    schema = load_schema()
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(payload), key=lambda err: list(err.absolute_path))
    messages = [err.message for err in errors]
    record_id = payload.get("record_id") if isinstance(payload, dict) else None
    if isinstance(record_id, str) and not _UUID.match(record_id):
        messages.append("record_id is not a UUID")
    timestamps = payload.get("timestamps") if isinstance(payload, dict) else None
    if isinstance(timestamps, dict):
        for key in ("started_at", "completed_at"):
            if key in timestamps and not _timestamp_ok(timestamps[key]):
                messages.append(f"timestamps.{key} is not an ISO-8601 date-time")
    if messages:
        raise RecordValidationError("; ".join(messages))
