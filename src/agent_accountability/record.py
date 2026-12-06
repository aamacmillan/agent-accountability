"""Decorator and payload builder for one decision record."""

from __future__ import annotations

import contextvars
import functools
import inspect
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TypeVar

from agent_accountability.canonical import digest_json
from agent_accountability.hashchain import DecisionLog

SCHEMA_VERSION = "1.0.0"
OUTCOMES = frozenset({"allow", "deny", "error", "completed", "abstain"})

_approver: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "agent_accountability_human_approver",
    default=None,
)

F = TypeVar("F", bound=Callable[..., Any])


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def human_approval(name: str) -> Iterator[None]:
    """Record ``name`` as the human approver for decisions made in the block."""

    if not name:
        raise ValueError("human approver name is empty")
    token = _approver.set(name)
    try:
        yield
    finally:
        _approver.reset(token)


def build_payload(
    *,
    agent: str,
    model_id: str,
    inputs: Any,
    outputs: Any,
    tool: str | None,
    policy_ref: str | None,
    human_approver: str | None,
    started_at: str,
    completed_at: str,
    outcome: str,
    agent_version: str | None = None,
    call_site: str | None = None,
    record_id: str | None = None,
    digest_key: bytes | None = None,
) -> dict[str, Any]:
    if outcome not in OUTCOMES:
        raise ValueError(f"outcome must be one of {sorted(OUTCOMES)}")
    agent_obj: dict[str, Any] = {"name": agent}
    if agent_version:
        agent_obj["version"] = agent_version
    tool_obj: dict[str, Any] | None
    if tool is None:
        tool_obj = None
    else:
        tool_obj = {"name": tool}
        if call_site:
            tool_obj["call_site"] = call_site
    return {
        "schema_version": SCHEMA_VERSION,
        "record_id": record_id or str(uuid.uuid4()),
        "agent": agent_obj,
        "model_id": model_id,
        "inputs_digest": digest_json(inputs, key=digest_key),
        "outputs_digest": digest_json(outputs, key=digest_key),
        "tool": tool_obj,
        "policy_ref": policy_ref,
        "human_approver": human_approver,
        "timestamps": {"started_at": started_at, "completed_at": completed_at},
        "outcome": outcome,
    }


def decision_record(
    *,
    agent: str,
    model_id: str,
    log_path: str | Path,
    tool: str | None = None,
    policy_ref: str | None = None,
    human_approver: str | None = None,
    agent_version: str | None = None,
    call_site: str | None = None,
    outcome_ok: str = "completed",
    outcome_from: Callable[[Any], str] | None = None,
    clock: Callable[[], str] | None = None,
    id_factory: Callable[[], str] | None = None,
    digest_key: bytes | str | None = None,
) -> Callable[[F], F]:
    """Write one hash-chained record each time the wrapped function returns or raises.

    Inputs and outputs are stored as SHA-256 digests. The clear text stays in
    the process that already held it and is not written to the log. ``seq`` is
    assigned when the line is appended.
    """

    if outcome_ok not in OUTCOMES:
        raise ValueError(f"outcome_ok must be one of {sorted(OUTCOMES)}")
    key_bytes = digest_key.encode("utf-8") if isinstance(digest_key, str) else digest_key

    def decorate(fn: F) -> F:
        tool_name = tool if tool is not None else fn.__name__
        site = call_site or f"{fn.__module__}.{fn.__qualname__}"

        def stamp() -> str:
            return clock() if clock is not None else utc_now()

        def new_id() -> str:
            return id_factory() if id_factory is not None else str(uuid.uuid4())

        def approver() -> str | None:
            if human_approver is not None:
                return human_approver
            return _approver.get()

        def write(
            started: str,
            args: tuple[Any, ...],
            kwargs: dict[str, Any],
            outcome: str,
            output: Any,
        ) -> None:
            payload = build_payload(
                agent=agent,
                model_id=model_id,
                inputs={"args": list(args), "kwargs": kwargs},
                outputs=output,
                tool=tool_name,
                policy_ref=policy_ref,
                human_approver=approver(),
                started_at=started,
                completed_at=stamp(),
                outcome=outcome,
                agent_version=agent_version,
                call_site=site,
                record_id=new_id(),
                digest_key=key_bytes,
            )
            DecisionLog(log_path).append(payload)

        if inspect.iscoroutinefunction(fn):

            @functools.wraps(fn)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                started = stamp()
                try:
                    result = await fn(*args, **kwargs)
                except Exception as exc:
                    try:
                        write(
                            started,
                            args,
                            kwargs,
                            "error",
                            {"error_type": type(exc).__name__, "error_message": str(exc)},
                        )
                    except Exception as log_exc:
                        raise log_exc from exc
                    raise
                outcome = outcome_from(result) if outcome_from is not None else outcome_ok
                write(started, args, kwargs, outcome, {"value": result})
                return result

            return async_wrapper  # type: ignore[return-value]

        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            started = stamp()
            try:
                result = fn(*args, **kwargs)
            except Exception as exc:
                try:
                    write(
                        started,
                        args,
                        kwargs,
                        "error",
                        {"error_type": type(exc).__name__, "error_message": str(exc)},
                    )
                except Exception as log_exc:
                    raise log_exc from exc
                raise
            outcome = outcome_from(result) if outcome_from is not None else outcome_ok
            write(started, args, kwargs, outcome, {"value": result})
            return result

        return wrapper  # type: ignore[return-value]

    return decorate
