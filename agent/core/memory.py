"""
Simple file-based project memory: short facts kept in .agent/memory.md between runs.
"""

import re
from pathlib import Path

MAX_FACTS = 50
MAX_FACT_CHARS = 300

_SECRET_LOOKING = re.compile(
    r"(?i:(api[_-]?key|token|secret|password|passwd)\s*(is|=|:)\s*\S{8,})"
    r"|\bsk-[A-Za-z0-9_\-]{16,}"
    r"|\b(?=[A-Za-z0-9_\-]*\d)(?=[A-Za-z0-9_\-]*[A-Z])[A-Za-z0-9_\-]{32,}"
)


class ProjectMemory:
    def __init__(self, project_root):
        # Bound to the real project folder, so facts survive even if a worktree is discarded
        self.path = Path(project_root).resolve() / ".agent" / "memory.md"

    def _facts(self):
        if not self.path.is_file():
            return []
        text = self.path.read_text(encoding="utf-8", errors="replace")
        return [line for line in text.splitlines() if line.startswith("- ")]

    def load(self, max_chars: int = 3000) -> str:
        """The saved facts (newest kept if too long), or an empty string."""
        return "\n".join(self._facts())[-max_chars:]

    def remember(self, fact: str) -> str:
        """Save one fact about the project."""
        fact = " ".join(str(fact).split())[:MAX_FACT_CHARS]
        if not fact:
            return "Error: nothing to remember"
        if _SECRET_LOOKING.search(fact):
            return "Error: that looks like a secret. Secrets are never saved to memory."
        line = f"- {fact}"
        facts = self._facts()
        if line in facts:
            return "Already remembered."
        facts = (facts + [line])[-MAX_FACTS:]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("\n".join(facts) + "\n", encoding="utf-8")
        return f"Remembered: {fact}"


REMEMBER_SCHEMA = {
    "type": "object",
    "properties": {
        "fact": {
            "type": "string",
            "description": "One short, lasting fact about this project, e.g. 'Tests run with python -m pytest -q'",
        },
    },
    "required": ["fact"],
}
