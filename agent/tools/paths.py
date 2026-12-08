"""
Path safety helpers shared by the tools and the permission system.
"""

from pathlib import Path

# Folders that are never worth searching or mapping
SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", ".venv", "venv", "env", ".agent",
    ".idea", ".vscode", "dist", "build", ".mypy_cache", ".pytest_cache",
}

_TEMPLATE_SUFFIXES = (".example", ".sample", ".template")
_KEY_SUFFIXES = (".pem", ".pfx", ".p12")


def is_secret_path(path) -> bool:
    """True for files the agent must never read or write: .env files and private keys."""
    p = Path(path)
    name = p.name.lower()
    if any(part.lower() == ".ssh" for part in p.parts):
        return True
    if name.startswith(("id_rsa", "id_ed25519")):
        return True
    if name == ".env" or name.startswith(".env.") or name.endswith(".env"):
        return not name.endswith(_TEMPLATE_SUFFIXES)
    return name.endswith(_KEY_SUFFIXES)


def is_inside(path, root) -> bool:
    """True if path is root itself or somewhere under it (after resolving '..' and links)."""
    resolved = Path(path).expanduser().resolve()
    base = Path(root).resolve()
    return resolved == base or base in resolved.parents
