"""Static inventory of tool definitions and call sites.

Python files are parsed with ``ast``. TypeScript files are scanned with
regular expressions. Names that the program builds only at runtime do
not appear. The inventory notes that limit on every run.
"""

from __future__ import annotations

import ast
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SKIP_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".venv",
        "__pycache__",
        "build",
        "dist",
        "htmlcov",
        "node_modules",
        "venv",
    }
)
PY_SUFFIXES = frozenset({".py"})
TS_SUFFIXES = frozenset({".ts", ".tsx"})
_INVOKE_ATTRS = frozenset({"invoke", "ainvoke", "run", "arun"})
_PLAIN_DECORATORS = frozenset(
    {"decision_point", "agent_tool", "register_tool", "decision_record"}
)
_NAME_IDS = frozenset({"name", "tool_name", "tool"})
_SERVER_TOOL = re.compile(
    r"""(?:server|mcp)\.tool\(\s*['"]([A-Za-z_][\w.-]*)['"]"""
)
_REGISTER_TOOL = re.compile(
    r"""(?:server|mcp)\.registerTool\(\s*['"]([A-Za-z_][\w.-]*)['"]"""
)
_BUILTIN_MCP_OWNERS = frozenset({"mcp", "server", "app"})
_NAME_FIELD = re.compile(r"""\bname\s*:\s*['"]([A-Za-z_][\w.-]*)['"]""")
_RUNTIME_NOTE = (
    "Static inventory misses tools that the program registers only at runtime."
)


@dataclass(frozen=True)
class Item:
    language: str
    kind: str
    name: str
    path: str
    line: int
    detail: str
    callable_name: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "language": self.language,
            "kind": self.kind,
            "name": self.name,
            "path": self.path,
            "line": self.line,
            "detail": self.detail,
            "callable_name": self.callable_name,
        }


@dataclass
class Inventory:
    items: list[Item]
    files_scanned: int
    notes: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "files_scanned": self.files_scanned,
            "notes": list(self.notes),
            "items": [item.to_dict() for item in self.items],
        }


def inventory_path(root: str | Path) -> Inventory:
    target = Path(root)
    if not target.exists():
        raise FileNotFoundError(target)
    files = _files(target)
    notes = [_RUNTIME_NOTE]
    items: list[Item] = []
    trees: list[tuple[Path, ast.AST]] = []
    for path in files:
        label = _label(path)
        if path.suffix in TS_SUFFIXES:
            items.extend(_scan_typescript(path, label, notes))
            continue
        tree = _parse_python(path, label, notes)
        if tree is None:
            continue
        items.extend(_definitions(tree, label, _fastmcp_names(tree)))
        trees.append((path, tree))
    defined = {item.name for item in items if item.kind != "call_site"}
    defined.update(item.callable_name for item in items if item.callable_name)
    for path, tree in trees:
        items.extend(_call_sites(tree, _label(path), defined))
    items.sort(key=lambda item: (item.path, item.line, item.kind, item.name))
    return Inventory(items=items, files_scanned=len(files), notes=notes)


def _files(root: Path) -> list[Path]:
    if root.is_file():
        if root.suffix in PY_SUFFIXES or root.suffix in TS_SUFFIXES:
            return [root]
        return []
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            name
            for name in dirnames
            if name not in SKIP_DIRS and not name.endswith(".egg-info")
        )
        for name in sorted(filenames):
            path = Path(dirpath) / name
            if path.suffix in PY_SUFFIXES or path.suffix in TS_SUFFIXES:
                found.append(path)
    return found


def _label(path: Path) -> str:
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _parse_python(path: Path, label: str, notes: list[str]) -> ast.AST | None:
    try:
        source = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        notes.append(f"{label}: could not decode as utf-8; file skipped")
        return None
    try:
        return ast.parse(source, filename=label)
    except SyntaxError as exc:
        line = exc.lineno or 1
        notes.append(f"{label}:{line}: syntax error; file skipped")
        return None


def _const_str(node: ast.AST | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value:
        return node.value
    return None


def _pairs(node: ast.Dict) -> dict[str, ast.AST]:
    mapping: dict[str, ast.AST] = {}
    for key, value in zip(node.keys, node.values):
        text = _const_str(key)
        if text is not None and value is not None:
            mapping[text] = value
    return mapping


def _keyword(node: ast.Call, name: str) -> str | None:
    for keyword in node.keywords:
        if keyword.arg == name:
            return _const_str(keyword.value)
    return None


def _explicit_name(node: ast.Call) -> str | None:
    named = _keyword(node, "name")
    if named:
        return named
    if node.args:
        return _const_str(node.args[0])
    return None


def _is_fastmcp_call(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Name) and func.id == "FastMCP":
        return True
    return isinstance(func, ast.Attribute) and func.attr == "FastMCP"


def _fastmcp_names(tree: ast.AST) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        value: ast.AST | None = None
        targets: list[ast.AST] = []
        if isinstance(node, ast.Assign):
            value = node.value
            targets = list(node.targets)
        elif isinstance(node, ast.AnnAssign):
            value = node.value
            targets = [node.target]
        if value is None or not _is_fastmcp_call(value):
            continue
        for target in targets:
            if isinstance(target, ast.Name):
                found.add(target.id)
    return found


def _interpret_decorator(dec: ast.AST, mcp_owners: set[str]) -> tuple[str, str | None] | None:
    explicit: str | None = None
    node: ast.AST = dec
    if isinstance(node, ast.Call):
        explicit = _explicit_name(node)
        node = node.func
    if isinstance(node, ast.Name):
        if node.id == "function_tool":
            return ("function_tool", explicit)
        if node.id == "tool":
            return ("langchain_style_tool", explicit)
        if node.id in _PLAIN_DECORATORS:
            return ("decorated_function", explicit)
        return None
    if isinstance(node, ast.Attribute):
        owner = node.value.id if isinstance(node.value, ast.Name) else ""
        if node.attr == "tool":
            if owner in _BUILTIN_MCP_OWNERS or owner in mcp_owners:
                return ("mcp_tool", explicit)
            return ("langchain_style_tool", explicit)
        if node.attr == "call_tool":
            return ("mcp_handler", explicit)
    return None


def _base_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def _class_tool_name(node: ast.ClassDef) -> str | None:
    for stmt in node.body:
        if isinstance(stmt, ast.Assign):
            for target in stmt.targets:
                if isinstance(target, ast.Name) and target.id == "name":
                    found = _const_str(stmt.value)
                    if found:
                        return found
        if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            if stmt.target.id == "name" and stmt.value is not None:
                found = _const_str(stmt.value)
                if found:
                    return found
    return None


def _is_identifier_check(node: ast.AST) -> bool:
    return isinstance(node, ast.Name) and node.id in _NAME_IDS


def _is_attribute_name_check(node: ast.AST) -> bool:
    if not isinstance(node, ast.Attribute) or node.attr != "name":
        return False
    value = node.value
    if isinstance(value, ast.Name):
        return True
    return isinstance(value, ast.Attribute) and value.attr == "function"


def _comparisons(fn: ast.AST, predicate) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []

    class Visitor(ast.NodeVisitor):
        def visit_Compare(self, node: ast.Compare) -> None:
            if len(node.ops) == 1 and isinstance(node.ops[0], ast.Eq) and node.comparators:
                left = node.left
                right = node.comparators[0]
                text = _const_str(right)
                other: ast.AST = left
                if text is None:
                    text = _const_str(left)
                    other = right
                if text and predicate(other):
                    found.append((node.lineno, text))
            self.generic_visit(node)

    Visitor().visit(fn)
    return found


def _match_strings(fn: ast.AST) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []

    class Visitor(ast.NodeVisitor):
        def visit_Match(self, node: ast.Match) -> None:
            for case in node.cases:
                self._pattern(case.pattern)
            self.generic_visit(node)

        def _pattern(self, pattern: ast.AST) -> None:
            if isinstance(pattern, ast.MatchValue):
                text = _const_str(pattern.value)
                if text:
                    found.append((pattern.lineno, text))
            elif isinstance(pattern, ast.MatchOr):
                for sub in pattern.patterns:
                    self._pattern(sub)

    Visitor().visit(fn)
    return found


def _is_tool_handler(kind: str | None, name: str) -> bool:
    if kind == "mcp_handler":
        return True
    lowered = name.lower()
    return "tool" in lowered or lowered.startswith("handle") or "dispatch" in lowered


def _dict_tool(node: ast.Dict) -> tuple[str, str] | None:
    mapping = _pairs(node)
    type_node = mapping.get("type")
    function_node = mapping.get("function")
    if _const_str(type_node) == "function":
        if isinstance(function_node, ast.Dict):
            nested = _const_str(_pairs(function_node).get("name"))
            if nested:
                return ("openai_tool", nested)
        flat = _const_str(mapping.get("name"))
        if flat:
            return ("openai_tool", flat)
    if "input_schema" in mapping:
        name = _const_str(mapping.get("name"))
        if name:
            return ("anthropic_tool", name)
    return None


def _func_keyword_name(node: ast.Call) -> str | None:
    for keyword in node.keywords:
        if keyword.arg == "func" and isinstance(keyword.value, ast.Name):
            return keyword.value.id
    if node.args and isinstance(node.args[0], ast.Name):
        return node.args[0].id
    return None


def _tool_call_name(node: ast.Call) -> str | None:
    named = _keyword(node, "name")
    if named:
        return named
    if node.args:
        return _const_str(node.args[0])
    return None


def _constructor_tool(node: ast.Call) -> str | None:
    func = node.func
    if isinstance(func, ast.Name) and func.id == "Tool":
        return _tool_call_name(node)
    if isinstance(func, ast.Attribute) and func.attr == "Tool":
        return _tool_call_name(node)
    if isinstance(func, ast.Attribute) and func.attr == "from_function":
        owner = func.value.id if isinstance(func.value, ast.Name) else ""
        if owner == "StructuredTool":
            return _keyword(node, "name") or _func_keyword_name(node)
    return None


def _definitions(tree: ast.AST, label: str, mcp_owners: set[str]) -> list[Item]:
    items: list[Item] = []

    class Visitor(ast.NodeVisitor):
        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            self._function(node)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            self._function(node)

        def _function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
            interpreted: tuple[str, str | None] | None = None
            for decorator in node.decorator_list:
                interpreted = _interpret_decorator(decorator, mcp_owners)
                if interpreted is not None:
                    break
            kind: str | None = None
            if interpreted is not None:
                kind, explicit = interpreted
                name = explicit or node.name
                items.append(
                    Item(
                        language="python",
                        kind=kind,
                        name=name,
                        path=label,
                        line=node.lineno,
                        detail=f"decorator on function {node.name}",
                        callable_name=node.name,
                    )
                )
            handler = _is_tool_handler(kind, node.name)
            branch_kind = "mcp_tool" if kind == "mcp_handler" else "tool_handler"
            if handler:
                for line, compared in _comparisons(node, _is_identifier_check):
                    items.append(
                        Item(
                            language="python",
                            kind=branch_kind,
                            name=compared,
                            path=label,
                            line=line,
                            detail=f"name comparison inside {node.name}",
                            callable_name="",
                        )
                    )
                for line, compared in _match_strings(node):
                    items.append(
                        Item(
                            language="python",
                            kind=branch_kind,
                            name=compared,
                            path=label,
                            line=line,
                            detail=f"match branch inside {node.name}",
                            callable_name="",
                        )
                    )
            attr_kind = "mcp_tool" if kind == "mcp_handler" else "tool_handler"
            for line, compared in _comparisons(node, _is_attribute_name_check):
                items.append(
                    Item(
                        language="python",
                        kind=attr_kind,
                        name=compared,
                        path=label,
                        line=line,
                        detail=f"attribute name comparison inside {node.name}",
                        callable_name="",
                    )
                )
            self.generic_visit(node)

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            bases = [_base_name(base) for base in node.bases]
            if "BaseTool" in bases or "StructuredTool" in bases:
                name = _class_tool_name(node) or node.name
                items.append(
                    Item(
                        language="python",
                        kind="tool_class",
                        name=name,
                        path=label,
                        line=node.lineno,
                        detail=f"class {node.name} subclasses a tool base",
                        callable_name=node.name,
                    )
                )
            self.generic_visit(node)

        def visit_Dict(self, node: ast.Dict) -> None:
            found = _dict_tool(node)
            if found is not None:
                kind, name = found
                items.append(
                    Item(
                        language="python",
                        kind=kind,
                        name=name,
                        path=label,
                        line=node.lineno,
                        detail="tool object literal",
                        callable_name="",
                    )
                )
            self.generic_visit(node)

        def visit_Call(self, node: ast.Call) -> None:
            name = _constructor_tool(node)
            if name:
                items.append(
                    Item(
                        language="python",
                        kind="tool_constructor",
                        name=name,
                        path=label,
                        line=node.lineno,
                        detail="tool constructor call",
                        callable_name="",
                    )
                )
            self.generic_visit(node)

    Visitor().visit(tree)
    return items


def _receiver_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def _call_sites(tree: ast.AST, label: str, defined: set[str]) -> list[Item]:
    items: list[Item] = []

    class Visitor(ast.NodeVisitor):
        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            self._skip_decorators(node)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            self._skip_decorators(node)

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            for stmt in node.body:
                self.visit(stmt)

        def _skip_decorators(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
            for stmt in node.body:
                self.visit(stmt)

        def visit_Call(self, node: ast.Call) -> None:
            func = node.func
            if isinstance(func, ast.Name) and func.id in defined and func.id not in {"Tool"}:
                items.append(
                    Item(
                        language="python",
                        kind="call_site",
                        name=func.id,
                        path=label,
                        line=node.lineno,
                        detail=f"call to {func.id}",
                        callable_name=func.id,
                    )
                )
            elif isinstance(func, ast.Attribute) and func.attr in _INVOKE_ATTRS:
                receiver = _receiver_name(func.value)
                items.append(
                    Item(
                        language="python",
                        kind="call_site",
                        name=receiver or func.attr,
                        path=label,
                        line=node.lineno,
                        detail=(
                            f"attribute call named {func.attr}; "
                            "static scan cannot confirm the receiver is a tool"
                        ),
                        callable_name=receiver,
                    )
                )
            self.generic_visit(node)

    Visitor().visit(tree)
    return items


def _scan_typescript(path: Path, label: str, notes: list[str]) -> list[Item]:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        notes.append(f"{label}: could not decode as utf-8; file skipped")
        return []
    lines = text.splitlines()
    items: list[Item] = []
    seen: set[tuple[int, str]] = set()

    def add(line: int, name: str, detail: str) -> None:
        key = (line, name)
        if key in seen:
            return
        seen.add(key)
        items.append(
            Item(
                language="typescript",
                kind="typescript_tool",
                name=name,
                path=label,
                line=line,
                detail=detail,
                callable_name="",
            )
        )

    for index, line in enumerate(lines, start=1):
        for match in _SERVER_TOOL.finditer(line):
            add(index, match.group(1), "server.tool or mcp.tool string literal")
        for match in _REGISTER_TOOL.finditer(line):
            add(index, match.group(1), "server.registerTool or mcp.registerTool string literal")
    for index, line in enumerate(lines):
        if "inputSchema" not in line and "input_schema" not in line:
            continue
        start = max(0, index - 8)
        end = min(len(lines), index + 9)
        for cursor in range(start, end):
            for match in _NAME_FIELD.finditer(lines[cursor]):
                add(
                    cursor + 1,
                    match.group(1),
                    "name field within eight lines of inputSchema",
                )
    return items
