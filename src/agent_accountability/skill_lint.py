"""Lint SKILL.md frontmatter against the Agent Skills specification.

Checked constraints, from https://agentskills.io/specification :

- frontmatter is YAML between opening and closing ``---`` lines
- ``name`` is required, 1 to 64 characters, lowercase letters, digits,
  and single hyphens, and matches the parent directory
- ``description`` is required and at most 1024 characters
- ``compatibility``, when present, is 1 to 500 characters
- ``metadata``, when present, is a map of strings to strings
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def lint_skill(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return ["frontmatter must start with --- on the first line"]
    end = text.find("\n---\n", 4)
    if end == -1:
        return ["frontmatter must close with a line containing only ---"]
    raw = text[4:end]
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        return [f"frontmatter is not valid YAML: {exc}"]
    if not isinstance(data, dict):
        return ["frontmatter must be a mapping"]
    errors: list[str] = []
    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        errors.append("name is required")
    else:
        if len(name) > 64:
            errors.append(f"name exceeds 64 characters ({len(name)})")
        if not _NAME.match(name):
            errors.append(
                "name must be lowercase letters, digits, and single hyphens, "
                "and must not start or end with a hyphen"
            )
        if name != path.parent.name:
            errors.append(
                f"name {name!r} does not match the parent directory {path.parent.name!r}"
            )
    description = data.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append("description is required")
    elif len(description) > 1024:
        errors.append(f"description exceeds 1024 characters ({len(description)})")
    compatibility = data.get("compatibility")
    if compatibility is not None:
        if (
            not isinstance(compatibility, str)
            or not compatibility.strip()
            or len(compatibility) > 500
        ):
            errors.append("compatibility must be 1 to 500 characters when it is present")
    metadata = data.get("metadata")
    if metadata is not None:
        if not isinstance(metadata, dict) or any(
            not isinstance(key, str) or not isinstance(value, str) for key, value in metadata.items()
        ):
            errors.append("metadata must be a map of strings to strings")
    return errors


def lint_skill_dir(root: Path) -> list[str]:
    path = root / "SKILL.md"
    if not path.is_file():
        return [f"{path} does not exist"]
    return [f"{path}: {error}" for error in lint_skill(path)]
