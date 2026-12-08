"""
Code-focused tools: search_code, edit_file, run_tests.
"""

import difflib
import fnmatch
import os
import py_compile
import re
import tempfile
from pathlib import Path
from typing import Optional

from .paths import SKIP_DIRS, is_secret_path
from .shell import run_command_sandboxed

MAX_FILE_BYTES = 1_000_000


def _is_text(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            return b"\0" not in f.read(2048)
    except OSError:
        return False


def search_code(
    pattern: str,
    directory: str = ".",
    file_glob: Optional[str] = None,
    case_sensitive: bool = False,
    max_results: int = 40,
    context_lines: int = 0,
) -> str:
    """Regex search through file contents (like grep -rn), skipping junk folders and secrets."""
    try:
        max_results = int(max_results)
        context_lines = max(0, min(int(context_lines), 5))
    except (TypeError, ValueError):
        max_results, context_lines = 40, 0

    try:
        regex = re.compile(pattern, 0 if case_sensitive else re.IGNORECASE)
    except re.error:
        # Model passed plain text containing regex characters: search it literally
        regex = re.compile(re.escape(pattern), 0 if case_sensitive else re.IGNORECASE)

    root = Path(directory or ".").expanduser().resolve()
    if not root.exists():
        return f"Error: Directory not found: {directory} (working directory: {Path.cwd()})"

    cwd = Path.cwd()
    results, files_searched, truncated = [], 0, False

    def rel(p: Path) -> str:
        try:
            return str(p.relative_to(cwd))
        except ValueError:
            return str(p)

    if root.is_file() and is_secret_path(root):
        return "Error: that file holds secrets and cannot be searched"

    files = [root] if root.is_file() else None
    if files is None:
        files = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for name in sorted(filenames):
                if is_secret_path(Path(dirpath) / name):
                    continue
                if file_glob and not fnmatch.fnmatch(name, file_glob):
                    continue
                files.append(Path(dirpath) / name)

    for path in files:
        try:
            if path.stat().st_size > MAX_FILE_BYTES or not _is_text(path):
                continue
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        files_searched += 1
        for i, line in enumerate(lines):
            if regex.search(line):
                if len(results) >= max_results:
                    truncated = True
                    break
                if context_lines:
                    lo, hi = max(0, i - context_lines), min(len(lines), i + context_lines + 1)
                    block = [f"{rel(path)}:{j + 1}{':' if j == i else '-'} {lines[j].rstrip()[:200]}"
                             for j in range(lo, hi)]
                    results.append("\n".join(block))
                else:
                    results.append(f"{rel(path)}:{i + 1}: {line.strip()[:200]}")
        if truncated:
            break

    if not results:
        return f"No matches for '{pattern}' in {files_searched} files under {rel(root) or '.'}"
    header = f"{len(results)} match(es) for '{pattern}' ({files_searched} files searched)"
    if truncated:
        header += f" - stopped at max_results={max_results}, narrow the search or use file_glob"
    return header + ":\n" + "\n".join(results)


def _syntax_check(path: Path) -> str:
    """Return '' if OK, else a short syntax error message (Python files only)."""
    if path.suffix != ".py":
        return ""
    try:
        with tempfile.TemporaryDirectory() as tmp:
            py_compile.compile(str(path), cfile=os.path.join(tmp, "x.pyc"), doraise=True)
        return ""
    except py_compile.PyCompileError as e:
        return str(e.msg).strip()


def edit_file(path: str, old_string: str, new_string: str, replace_all: bool = False) -> str:
    """
    Replace exact text in a file. old_string must appear exactly once unless replace_all.
    If the file does not exist and old_string is empty, the file is created.
    """
    try:
        file_path = Path(path).expanduser().resolve()

        if not file_path.exists():
            if old_string == "":
                file_path.parent.mkdir(parents=True, exist_ok=True)
                file_path.write_text(new_string, encoding="utf-8")
                err = _syntax_check(file_path)
                return f"Created {path}" + (f"\nWARNING syntax error: {err}" if err else "")
            return f"Error: File not found: {path} (working directory: {Path.cwd()})"
        if not file_path.is_file():
            return f"Error: Path is not a file: {path}"
        if old_string == "":
            return "Error: old_string is empty. Give the exact existing text to replace."
        if old_string == new_string:
            return "Error: old_string and new_string are identical, nothing to change."

        original = file_path.read_text(encoding="utf-8")
        # Preserve the file's newline style
        crlf = "\r\n" in original
        text = original.replace("\r\n", "\n") if crlf else original
        old = old_string.replace("\r\n", "\n")
        new = new_string.replace("\r\n", "\n")

        count = text.count(old)
        if count == 0:
            # Help the model self-correct: show the closest existing line
            first = old.strip().splitlines()[0] if old.strip() else ""
            close = difflib.get_close_matches(first, [l.strip() for l in text.splitlines()], n=1, cutoff=0.6)
            hint = f" Closest line in file: '{close[0]}'." if close else ""
            return (f"Error: old_string not found in {path}. It must match exactly, including "
                    f"whitespace/indentation. Use read_file or search_code to copy the real text.{hint}")
        if count > 1 and not replace_all:
            return (f"Error: old_string appears {count} times in {path}. Include more surrounding "
                    f"lines to make it unique, or set replace_all=true.")

        updated = text.replace(old, new) if replace_all else text.replace(old, new, 1)
        out = updated.replace("\n", "\r\n") if crlf else updated
        with open(file_path, "w", encoding="utf-8", newline="") as f:
            f.write(out)

        diff = list(difflib.unified_diff(
            text.splitlines(), updated.splitlines(), f"a/{path}", f"b/{path}", lineterm="", n=2
        ))
        shown = "\n".join(diff[:40]) + ("\n... (diff truncated)" if len(diff) > 40 else "")
        msg = f"Edited {path} ({count if replace_all else 1} replacement(s)).\n{shown}"
        err = _syntax_check(file_path)
        if err:
            msg += f"\n\nWARNING: the file now has a Python syntax error: {err}\nFix it before continuing."
        elif file_path.suffix == ".py":
            msg += "\n\nSyntax check: OK"
        return msg

    except UnicodeDecodeError:
        return f"Error: Cannot edit {path} (binary file or encoding issue)"
    except Exception as e:
        return f"Error editing {path}: {e}"


def run_tests(command: Optional[str] = None, timeout: int = 120) -> str:
    """Run the project's tests (default: pytest) in the sandbox and return a trimmed report."""
    import sys
    if not command or not command.strip():
        # Use the same interpreter that runs the agent, so 'python' always resolves
        command = f'& "{sys.executable}" -m pytest -x -q' if os.name == "nt" else f'"{sys.executable}" -m pytest -x -q'
    command = command.strip()
    out = run_command_sandboxed(command, None, timeout)
    if len(out) > 6000:
        out = out[:1500] + "\n... (output trimmed) ...\n" + out[-4000:]
    if "No module named pytest" in out:
        out += "\n\nNOTE: pytest is not installed (pip install pytest). Tests were NOT run - do not claim they pass."
    elif "(no output)" in out and "Exit code: 0" in out:
        out += "\n\nNOTE: the command printed nothing, so this does not confirm the tests ran or passed."
    return out


# JSON Schemas
SEARCH_CODE_SCHEMA = {
    "type": "object",
    "properties": {
        "pattern": {"type": "string", "description": "Regex (or plain text) to search for in file contents"},
        "directory": {"type": "string", "description": "Directory or file to search (default: working directory)"},
        "file_glob": {"type": "string", "description": "Only search file names matching this, e.g. '*.py'"},
        "case_sensitive": {"type": "boolean", "description": "Default false"},
        "max_results": {"type": "integer", "description": "Max matching lines to return (default 40)"},
        "context_lines": {"type": "integer", "description": "Lines of context around each match (0-5)"},
    },
    "required": ["pattern"],
}

EDIT_FILE_SCHEMA = {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": "File to edit"},
        "old_string": {"type": "string",
                       "description": "Exact existing text to replace (must be unique in the file). Empty only to create a new file."},
        "new_string": {"type": "string", "description": "Replacement text"},
        "replace_all": {"type": "boolean", "description": "Replace every occurrence (default false)"},
    },
    "required": ["path", "old_string", "new_string"],
}

RUN_TESTS_SCHEMA = {
    "type": "object",
    "properties": {
        "command": {"type": "string", "description": "Test command. Leave empty to run pytest with the right Python."},
        "timeout": {"type": "integer", "description": "Seconds before giving up (default 120)"},
    },
    "required": [],
}
