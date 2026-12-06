"""Hash-chain append and tamper detection."""

from __future__ import annotations

import json

import pytest
from tests.payloads import valid_payload

from agent_accountability.canonical import canonical_dumps
from agent_accountability.hashchain import (
    GENESIS,
    DecisionLog,
    LogIntegrityError,
    link_hash,
    read_records,
    tip_from_text,
    verify_log,
)


def _append_many(path, count: int) -> None:
    log = DecisionLog(path)
    for index in range(count):
        log.append(valid_payload(outcome="completed" if index % 2 == 0 else "allow"))


def test_append_chains_and_is_stable(tmp_path) -> None:
    path = tmp_path / "decisions.jsonl"
    _append_many(path, 2)
    first = path.read_text(encoding="utf-8").splitlines()[0]
    _append_many(path, 1)
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == first
    result = verify_log(path)
    assert result.ok
    assert result.records == 3
    assert result.payloads[0]["seq"] == 1
    assert result.payloads[2]["seq"] == 3
    assert result.payloads[0]["agent"]["name"] == "support-agent"
    assert lines[0].startswith("{")
    parsed = json.loads(lines[0])
    assert parsed["prev_hash"] == GENESIS
    assert parsed["hash"] == link_hash(GENESIS, parsed["payload"])
    assert verify_log(path, expect_tip=result.tip_hash, expect_count=3).ok
    assert read_records(path)[1]["seq"] == 2


def test_unicode_agent_round_trip(tmp_path) -> None:
    path = tmp_path / "unicode.jsonl"
    DecisionLog(path).append(valid_payload(agent={"name": "agenté", "version": "0.1.0"}))
    result = verify_log(path)
    assert result.ok
    assert result.payloads[0]["agent"]["name"] == "agenté"


def test_edit_is_detected(tmp_path) -> None:
    path = tmp_path / "decisions.jsonl"
    _append_many(path, 2)
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("support-agent", "support-agext", 1), encoding="utf-8")
    result = verify_log(path)
    assert not result.ok
    assert any(item.kind == "edit" for item in result.findings)
    with pytest.raises(LogIntegrityError):
        read_records(path)


def test_middle_deletion_and_reorder(tmp_path) -> None:
    path = tmp_path / "decisions.jsonl"
    _append_many(path, 3)
    lines = path.read_text(encoding="utf-8").splitlines()
    deleted = tmp_path / "deleted.jsonl"
    deleted.write_text("\n".join([lines[0], lines[2]]) + "\n", encoding="utf-8")
    deletion = verify_log(deleted)
    assert any(item.kind == "deletion" for item in deletion.findings)

    swapped = tmp_path / "swapped.jsonl"
    swapped.write_text("\n".join([lines[1], lines[0], lines[2]]) + "\n", encoding="utf-8")
    reorder = verify_log(swapped)
    assert any(item.kind == "reorder" for item in reorder.findings)


def test_tail_deletion_needs_an_expectation(tmp_path) -> None:
    path = tmp_path / "decisions.jsonl"
    _append_many(path, 3)
    original = verify_log(path)
    lines = path.read_text(encoding="utf-8").splitlines()
    short = tmp_path / "short.jsonl"
    short.write_text(lines[0] + "\n" + lines[1] + "\n", encoding="utf-8")
    alone = verify_log(short)
    assert alone.ok
    assert alone.records == 2
    counted = verify_log(short, expect_count=3)
    assert any(item.kind == "deletion" for item in counted.findings)
    tipped = verify_log(short, expect_tip=original.tip_hash)
    assert any(item.kind == "tip_mismatch" for item in tipped.findings)
    extra = verify_log(path, expect_count=1)
    assert any(item.kind == "count_mismatch" for item in extra.findings)


def test_rewritten_chain_verifies_until_the_tip_is_checked(tmp_path) -> None:
    path = tmp_path / "decisions.jsonl"
    _append_many(path, 3)
    original = verify_log(path)
    kept = [original.payloads[0], original.payloads[2]]
    prev = GENESIS
    lines = []
    for index, payload in enumerate(kept, start=1):
        body = dict(payload)
        body["seq"] = index
        digest = link_hash(prev, body)
        lines.append(canonical_dumps({"hash": digest, "payload": body, "prev_hash": prev}))
        prev = digest
    rewritten = tmp_path / "rewritten.jsonl"
    rewritten.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert verify_log(rewritten).ok
    mismatch = verify_log(rewritten, expect_tip=original.tip_hash)
    assert any(item.kind == "tip_mismatch" for item in mismatch.findings)


def test_truncated_invalid_and_non_utf8(tmp_path) -> None:
    truncated = tmp_path / "truncated.jsonl"
    truncated.write_text("{", encoding="utf-8")
    result = verify_log(truncated)
    assert any(item.kind == "truncated" for item in result.findings)

    invalid = tmp_path / "invalid.jsonl"
    invalid.write_text('{"hash":"aa"}\n[]\n\n', encoding="utf-8")
    result = verify_log(invalid)
    kinds = {item.kind for item in result.findings}
    assert "invalid" in kinds

    binary = tmp_path / "binary.jsonl"
    binary.write_bytes(b"\xff\xfe")
    result = verify_log(binary)
    assert result.findings[0].kind == "invalid"


def test_append_refuses_a_broken_tail(tmp_path) -> None:
    path = tmp_path / "broken.jsonl"
    path.write_text(canonical_dumps({"hash": "aa", "payload": {}, "prev_hash": GENESIS}) + "\n")
    with pytest.raises(LogIntegrityError):
        DecisionLog(path).append(valid_payload())
    bare = tmp_path / "nonewline.jsonl"
    DecisionLog(bare).append(valid_payload())
    bare.write_text(bare.read_text(encoding="utf-8").rstrip("\n"), encoding="utf-8")
    with pytest.raises(LogIntegrityError):
        DecisionLog(bare).append(valid_payload())


def test_empty_log_and_missing_file(tmp_path) -> None:
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    result = verify_log(empty)
    assert result.ok
    assert result.records == 0
    assert result.tip_hash == GENESIS
    assert tip_from_text("") == (GENESIS, 1)
    with pytest.raises(FileNotFoundError):
        verify_log(tmp_path / "missing.jsonl")


def test_duplicate_keys_noncanonical_schema_crlf_and_earlier_lines(tmp_path) -> None:
    duplicate = tmp_path / "dup.jsonl"
    duplicate.write_text(
        '{"hash":"' + ("ab" * 32) + '","hash":"' + ("cd" * 32) + '","payload":{},"prev_hash":"'
        + GENESIS
        + '"}\n',
        encoding="utf-8",
    )
    found = verify_log(duplicate)
    assert any(item.kind == "invalid" and "duplicate key" in item.detail for item in found.findings)

    nested = tmp_path / "nested.jsonl"
    nested.write_text(
        '{"hash":"' + ("ab" * 32) + '","payload":{"seq":1,"seq":2},"prev_hash":"' + GENESIS + '"}\n',
        encoding="utf-8",
    )
    found = verify_log(nested)
    assert any(item.kind == "invalid" and "duplicate key" in item.detail for item in found.findings)

    spaced = tmp_path / "spaced.jsonl"
    DecisionLog(spaced).append(valid_payload())
    spaced.write_text(spaced.read_text(encoding="utf-8").replace(",", ", ", 1), encoding="utf-8")
    found = verify_log(spaced)
    assert any(item.kind == "noncanonical" for item in found.findings)

    payload = valid_payload(outcome="nope")
    digest = link_hash(GENESIS, payload)
    rehashed = tmp_path / "rehashed.jsonl"
    line = canonical_dumps({"hash": digest, "payload": payload, "prev_hash": GENESIS})
    rehashed.write_text(line + "\n", encoding="utf-8")
    found = verify_log(rehashed)
    assert any(item.kind == "schema" for item in found.findings)
    assert not any(item.kind == "edit" for item in found.findings)
    with pytest.raises(LogIntegrityError):
        DecisionLog(rehashed).append(valid_payload())

    good = tmp_path / "lf.jsonl"
    DecisionLog(good).append(valid_payload())
    crlf = tmp_path / "crlf.jsonl"
    crlf.write_bytes(good.read_bytes().replace(b"\n", b"\r\n"))
    found = verify_log(crlf)
    assert any(item.kind == "noncanonical" and "CR" in item.detail for item in found.findings)

    chain = tmp_path / "chain.jsonl"
    _append_many(chain, 3)
    lines = chain.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    first["hash"] = "0" * 64
    lines[0] = canonical_dumps(first)
    chain.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(LogIntegrityError):
        DecisionLog(chain).append(valid_payload())


def test_bool_seq_is_invalid(tmp_path) -> None:
    path = tmp_path / "bool.jsonl"
    payload = valid_payload(seq=True)
    digest = link_hash(GENESIS, payload)
    line = canonical_dumps({"hash": digest, "payload": payload, "prev_hash": GENESIS})
    path.write_text(line + "\n", encoding="utf-8")
    result = verify_log(path)
    assert any(item.kind == "invalid" and "seq" in item.detail for item in result.findings)
