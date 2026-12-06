"""Rendering, command line, skill lint, and house style."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from tests.payloads import valid_payload

from agent_accountability.cli import inventory_main, main, verify_main
from agent_accountability.hashchain import DecisionLog
from agent_accountability.render import render_accountability
from agent_accountability.skill_lint import lint_skill

ROOT = Path(__file__).resolve().parents[1]


def test_render_with_and_without_a_log(tmp_path: Path) -> None:
    root = ROOT / "tests" / "fixtures"
    missing = tmp_path / "missing.jsonl"
    output = tmp_path / "ACCOUNTABILITY.md"
    render_accountability(
        root=root,
        log_path=missing,
        system_name="fixture-agent",
        output=output,
        generated_at="2026-12-06T17:08:00Z",
        anchor_note="No external tip is configured for this test.",
    )
    text = output.read_text(encoding="utf-8")
    assert "fixture-agent" in text
    assert "2026-12-06T17:08:00Z" in text
    assert "not present yet" in text
    assert "No external tip is configured for this test." in text
    assert "{{" not in text
    assert "not legal advice" in text

    log = tmp_path / "decisions.jsonl"
    DecisionLog(log).append(valid_payload())
    render_accountability(
        root=FIXTURE_FILE,
        log_path=log,
        system_name="fixture-agent",
        output=output,
        generated_at="2026-12-06T17:08:00Z",
    )
    clean = output.read_text(encoding="utf-8")
    assert "reports ok" in clean

    tampered = log.read_text(encoding="utf-8").replace("support-agent", "support-agext", 1)
    log.write_text(tampered, encoding="utf-8")
    render_accountability(
        root=root,
        log_path=log,
        system_name="fixture-agent",
        output=output,
        generated_at="2026-12-06T17:08:00Z",
    )
    dirty = output.read_text(encoding="utf-8")
    assert "edit" in dirty


FIXTURE_FILE = ROOT / "tests" / "fixtures" / "definitions.py"


def test_cli_inventory_verify_and_anchor(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert inventory_main([str(FIXTURE_FILE), "--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["files_scanned"] == 1
    assert payload["proposals"]

    log = tmp_path / "decisions.jsonl"
    DecisionLog(log).append(valid_payload())
    assert verify_main([str(log)]) == 0
    assert "ok records=1" in capsys.readouterr().out
    assert main(["verify", str(log), "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True

    code = main(
        [
            "render",
            "--root",
            str(FIXTURE_FILE),
            "--log",
            str(log),
            "--output",
            str(tmp_path / "out.md"),
            "--system-name",
            "fixture-agent",
        ]
    )
    assert code == 0
    assert "wrote" in capsys.readouterr().out

    store = tmp_path / "tip.json"
    assert main(["anchor", "--log", str(log), "--adapter", "local-fake", "--store", str(store)]) == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["adapter"] == "local-fake"
    assert store.is_file()

    assert main(["inventory", str(tmp_path / "missing")]) == 2
    assert main(["verify", str(tmp_path / "missing.jsonl")]) == 2
    assert main(["anchor", "--log", str(log), "--adapter", "missing-adapter"]) == 2


def test_cli_agent_audit_anchor_stand_in(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import tests.vendor.agent_audit_anchor as pinned

    monkeypatch.setitem(__import__("sys").modules, "agent_audit_anchor", pinned)
    log = tmp_path / "decisions.jsonl"
    DecisionLog(log).append(valid_payload())
    store = tmp_path / "anchor.jsonl"
    code = main(
        ["anchor", "--log", str(log), "--adapter", "agent-audit-anchor", "--store", str(store)]
    )
    assert code == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["adapter"] == "agent-audit-anchor"
    assert receipt["ref"] == "batch-1"
    assert "BatchManifest" not in receipt["ref"]
    assert store.is_file()


def test_cli_refuses_empty_and_dirty_anchor(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    assert main(["anchor", "--log", str(empty), "--adapter", "local-fake"]) == 1
    assert "empty" in capsys.readouterr().err
    dirty = tmp_path / "dirty.jsonl"
    dirty.write_text("not-json\n", encoding="utf-8")
    assert main(["anchor", "--log", str(dirty), "--adapter", "local-fake"]) == 1
    assert "refusing" in capsys.readouterr().err
    assert main(["verify", str(dirty)]) == 1


def test_skill_frontmatter_and_lint_script() -> None:
    skill = ROOT / "skills" / "agent-accountability" / "SKILL.md"
    assert lint_skill(skill) == []
    completed = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "lint_skill_frontmatter.py")],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0
    assert "ok" in completed.stdout


def test_skill_lint_rejects_bad_frontmatter(tmp_path: Path) -> None:
    skill_dir = tmp_path / "bad skill"
    skill_dir.mkdir()
    skill = skill_dir / "SKILL.md"
    skill.write_text("hello\n", encoding="utf-8")
    assert lint_skill(skill)

    skill.write_text("---\n[\n---\n", encoding="utf-8")
    assert lint_skill(skill)

    skill.write_text("---\nname: Bad\ndescription: text\n---\n", encoding="utf-8")
    errors = lint_skill(skill)
    assert any("lowercase" in error or "parent" in error for error in errors)

    long_name = "a" * 65
    skill.write_text(
        f"---\nname: {long_name}\ndescription: text\n---\n",
        encoding="utf-8",
    )
    assert any("64" in error for error in lint_skill(skill))

    folder = tmp_path / "ok-skill"
    folder.mkdir()
    target = folder / "SKILL.md"
    target.write_text(
        "---\nname: ok-skill\ndescription: " + ("x" * 1025) + "\n---\n",
        encoding="utf-8",
    )
    assert any("1024" in error for error in lint_skill(target))

    target.write_text(
        "---\nname: ok-skill\ndescription: does a thing\ncompatibility: " + ("y" * 501) + "\n---\n",
        encoding="utf-8",
    )
    assert any("compatibility" in error for error in lint_skill(target))

    target.write_text(
        "---\nname: ok-skill\ndescription: does a thing\nmetadata:\n  author: 1\n---\n",
        encoding="utf-8",
    )
    assert any("metadata" in error for error in lint_skill(target))

    target.write_text("---\n- just-a-list\n---\n", encoding="utf-8")
    assert any("mapping" in error for error in lint_skill(target))

    no_close = tmp_path / "no-close"
    no_close.mkdir()
    (no_close / "SKILL.md").write_text("---\nname: no-close\n", encoding="utf-8")
    assert any("close" in error for error in lint_skill(no_close / "SKILL.md"))


def test_no_em_or_en_dash() -> None:
    banned = ("\u2014", "\u2013")
    suffixes = {".py", ".md", ".json", ".yml", ".yaml", ".toml", ".txt", ".ts", ".sh"}
    offenders: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in suffixes:
            continue
        if any(part in {".git", ".venv", "__pycache__"} for part in path.parts):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if any(mark in text for mark in banned):
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []


def test_gitleaks_installer_pins_a_checksum() -> None:
    script = (ROOT / "scripts" / "install_gitleaks.sh").read_text(encoding="utf-8")
    assert "sha256sum -c" in script
    assert "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb" in script


def test_module_entrypoint() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "agent_accountability", "--help"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0
    assert "inventory" in completed.stdout
