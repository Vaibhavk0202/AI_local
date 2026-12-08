"""
Isolated workspace: the agent edits a git worktree copy of the project.

The copy includes your uncommitted and untracked (not ignored) files. Nothing is
committed, merged or checked out in your repository. After the run you review the
diff and choose to apply it or discard it.
"""

import difflib
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import List, Tuple

from .paths import is_secret_path

IGNORE_PARTS = {"__pycache__", ".pytest_cache", ".agent"}


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class IsolatedWorkspace:
    def __init__(self, start_dir):
        self.start_dir = Path(start_dir).resolve()
        result = self._git(self.start_dir, "rev-parse", "--show-toplevel")
        if result.returncode != 0:
            raise ValueError("--enable-worktree needs a git repository with at least one commit")
        self.repo_root = Path(result.stdout.strip()).resolve()
        self.path = None
        self._snapshot = {}  # relative path -> hash of the file when the run started

    @staticmethod
    def _git(cwd, *args):
        return subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=120
        )

    def _files(self, root: Path) -> set:
        """Existing tracked + untracked (not ignored) files, without secrets and caches."""
        result = self._git(root, "ls-files", "-co", "--exclude-standard", "-z")
        return {
            rel for rel in result.stdout.split("\0")
            if rel and (root / rel).is_file()
            and not is_secret_path(rel)
            and not IGNORE_PARTS.intersection(Path(rel).parts)
        }

    def create(self) -> Path:
        """Create the copy and return the folder matching where you started."""
        target = Path(tempfile.mkdtemp(prefix="agent-worktree-")).resolve()
        result = self._git(self.repo_root, "worktree", "add", "--detach", str(target), "HEAD")
        if result.returncode != 0:
            shutil.rmtree(target, ignore_errors=True)
            raise ValueError(f"Could not create worktree: {result.stderr.strip()}")
        self.path = target

        originals = self._files(self.repo_root)
        for rel in originals:
            destination = target / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((self.repo_root / rel).read_bytes())
            self._snapshot[rel] = _digest(destination)
        # Files that are in the last commit but that you have since deleted
        for rel in self._files(target) - originals:
            (target / rel).unlink()

        work_dir = target / self.start_dir.relative_to(self.repo_root)
        work_dir.mkdir(parents=True, exist_ok=True)
        return work_dir

    def changes(self) -> List[Tuple[str, str]]:
        """What the agent changed, as (added|modified|deleted, relative path)."""
        current = self._files(self.path)
        found = []
        for rel in sorted(current | set(self._snapshot)):
            if rel not in self._snapshot:
                found.append(("added", rel))
            elif rel not in current:
                found.append(("deleted", rel))
            elif _digest(self.path / rel) != self._snapshot[rel]:
                found.append(("modified", rel))
        return found

    def diff(self, max_lines: int = 200) -> str:
        output = []
        for status, rel in self.changes():
            before = b"" if status == "added" else (self.repo_root / rel).read_bytes() \
                if (self.repo_root / rel).is_file() else b""
            after = b"" if status == "deleted" else (self.path / rel).read_bytes()
            output.append(f"== {status}: {rel}")
            if b"\0" in before or b"\0" in after:
                output.append("(binary file)")
                continue
            output.extend(difflib.unified_diff(
                before.decode("utf-8", "replace").splitlines(),
                after.decode("utf-8", "replace").splitlines(),
                f"a/{rel}", f"b/{rel}", lineterm="", n=2
            ))
        if len(output) > max_lines:
            output = output[:max_lines] + [f"... ({len(output) - max_lines} more diff lines)"]
        return "\n".join(output)

    def apply(self) -> Tuple[List[str], List[str]]:
        """
        Copy the agent's changes into your project. Returns (applied, conflicts).
        If any of those files changed in your project during the run, nothing is applied.
        """
        changes = self.changes()
        conflicts = []
        for _, rel in changes:
            mine = self.repo_root / rel
            current = _digest(mine) if mine.is_file() else None
            if current != self._snapshot.get(rel):
                conflicts.append(rel)
        if conflicts:
            return [], conflicts

        applied = []
        for status, rel in changes:
            mine = self.repo_root / rel
            if status == "deleted":
                mine.unlink()
            else:
                mine.parent.mkdir(parents=True, exist_ok=True)
                mine.write_bytes((self.path / rel).read_bytes())
            applied.append(rel)
        return applied, []

    def remove(self) -> None:
        """Delete the temporary copy."""
        if self.path:
            self._git(self.repo_root, "worktree", "remove", "--force", str(self.path))
            self.path = None
