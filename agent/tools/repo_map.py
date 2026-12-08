"""
repo_map tool: an outline of the code (classes, functions, line numbers)
so the model can find things without reading whole files.

Python files are parsed with the built-in `ast` module. Other files are listed by name.
"""

import ast
import os
from pathlib import Path

from .paths import SKIP_DIRS, is_secret_path

MAX_MAP_CHARS = 10000
OTHER_SUFFIXES = {
    ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java", ".c", ".h", ".cpp", ".cs",
    ".rb", ".php", ".sh", ".ps1", ".sql", ".toml", ".yaml", ".yml", ".json", ".md", ".txt",
}


def _signature(node) -> str:
    args = node.args
    names = [a.arg for a in args.posonlyargs + args.args + args.kwonlyargs]
    names = [n for n in names if n not in ("self", "cls")]
    return f"{node.name}({', '.join(names)})"


def _outline_python(path: Path, rel: str) -> str:
    source = path.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError) as e:
        return f"{rel} (cannot parse, line {getattr(e, 'lineno', '?')})"

    functions = (ast.FunctionDef, ast.AsyncFunctionDef)
    lines = [f"{rel} ({len(source.splitlines())} lines)"]
    for node in tree.body:
        if isinstance(node, functions):
            lines.append(f"  def {_signature(node)}  :{node.lineno}")
        elif isinstance(node, ast.ClassDef):
            lines.append(f"  class {node.name}  :{node.lineno}")
            for sub in node.body:
                if isinstance(sub, functions):
                    lines.append(f"    def {_signature(sub)}  :{sub.lineno}")
    return "\n".join(lines)


def repo_map(directory: str = ".") -> str:
    """Outline the code under a directory (or a single file)."""
    root = Path(directory or ".").expanduser().resolve()
    if not root.exists():
        return f"Error: Directory not found: {directory} (working directory: {Path.cwd()})"
    if root.is_file():
        if is_secret_path(root):
            return "Error: that file holds secrets and cannot be read"
        return _outline_python(root, root.name) if root.suffix == ".py" else root.name

    python_files, other_files = [], []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            path = Path(dirpath) / name
            if is_secret_path(path):
                continue
            if path.suffix == ".py":
                python_files.append(path)
            elif path.suffix in OTHER_SUFFIXES:
                other_files.append(path)

    blocks, size, skipped = [], 0, 0
    for path in python_files:
        block = _outline_python(path, path.relative_to(root).as_posix())
        if size + len(block) > MAX_MAP_CHARS:
            skipped += 1
            continue
        blocks.append(block)
        size += len(block)

    if other_files:
        names = ", ".join(p.relative_to(root).as_posix() for p in other_files)
        blocks.append("Other files: " + names[:1500])
    if skipped:
        blocks.append(f"[{skipped} Python files not shown. Call repo_map on a subfolder to see them.]")

    return "\n".join(blocks) if blocks else "No code files found."


REPO_MAP_SCHEMA = {
    "type": "object",
    "properties": {
        "directory": {"type": "string", "description": "Folder or file to outline (default: working directory)"},
    },
    "required": [],
}
