"""
File operation tools: read, write, search.
"""

import os
from pathlib import Path
from typing import Optional

MAX_READ_CHARS = 10000


def read_file(path: str, start_line: Optional[int] = None, end_line: Optional[int] = None) -> str:
    """
    Read a file from disk.
    
    Args:
        path: File path relative to workspace root
        start_line: Optional starting line (1-indexed)
        end_line: Optional ending line (1-indexed)
    
    Returns:
        File contents or error message
    """
    try:
        file_path = Path(path).resolve()
        
        if not file_path.exists():
            return (f"Error: File not found: {path} (looked in {file_path}). "
                    f"Paths are relative to the working directory: {Path.cwd()}")

        if not file_path.is_file():
            return f"Error: Path is not a file: {path}"

        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        # Handle line range
        total = len(lines)
        first = max(start_line or 1, 1)
        lines = lines[first - 1:end_line if end_line else total]

        # Cap the size, cutting on a line boundary so the model can ask for the rest
        shown, size = [], 0
        for line in lines:
            if shown and size + len(line) > MAX_READ_CHARS:
                break
            shown.append(line)
            size += len(line)

        content = ''.join(shown)
        if len(shown) < len(lines):
            last = first + len(shown) - 1
            content += (f"\n[Showing lines {first}-{last} of {total}. "
                        f"Call read_file with start_line={last + 1} to continue.]")
        return f"Content of {path}:\n\n{content}"
    
    except UnicodeDecodeError:
        return f"Error: Cannot read {path} (binary file or encoding issue)"
    except Exception as e:
        return f"Error reading {path}: {str(e)}"


def write_file(path: str, content: str) -> str:
    """
    Write content to a file.
    
    Args:
        path: File path relative to workspace root
        content: Content to write
    
    Returns:
        Success message or error
    """
    try:
        file_path = Path(path).resolve()
        
        # Create parent directories if needed
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return f"Successfully wrote to {path}"
    
    except Exception as e:
        return f"Error writing to {path}: {str(e)}"


def list_files(directory: str = ".", pattern: Optional[str] = None) -> str:
    """
    List files in a directory.
    
    Args:
        directory: Directory path relative to workspace root
        pattern: Optional glob pattern (e.g., "*.py")
    
    Returns:
        List of files or error message
    """
    try:
        dir_path = Path(directory).resolve()
        
        if not dir_path.exists():
            return f"Error: Directory not found: {directory}"
        
        if not dir_path.is_dir():
            return f"Error: Path is not a directory: {directory}"
        
        # Get files
        if pattern:
            files = sorted(dir_path.glob(pattern))
        else:
            files = sorted(dir_path.iterdir())
        
        # Format output
        result = [f"Files in {directory}:"]
        skip = {".git", "__pycache__", "node_modules", ".venv", ".pytest_cache"}
        shown = 0
        for f in files:
            rel = f.relative_to(dir_path)
            if any(part in skip for part in rel.parts):
                continue
            prefix = "[D]" if f.is_dir() else "[F]"
            result.append(f"{prefix} {rel.as_posix()}")
            shown += 1
            if shown >= 300:
                result.append("... (truncated at 300 entries, use a narrower pattern)")
                break
        
        return "\n".join(result)
    
    except Exception as e:
        return f"Error listing {directory}: {str(e)}"


# JSON Schema definitions for the tools
READ_FILE_SCHEMA = {
    "type": "object",
    "properties": {
        "path": {
            "type": "string",
            "description": "Path to the file to read"
        },
        "start_line": {
            "type": "integer",
            "description": "Optional starting line number (1-indexed)"
        },
        "end_line": {
            "type": "integer",
            "description": "Optional ending line number (1-indexed)"
        }
    },
    "required": ["path"]
}

WRITE_FILE_SCHEMA = {
    "type": "object",
    "properties": {
        "path": {
            "type": "string",
            "description": "Path to the file to write"
        },
        "content": {
            "type": "string",
            "description": "Content to write to the file"
        }
    },
    "required": ["path", "content"]
}

LIST_FILES_SCHEMA = {
    "type": "object",
    "properties": {
        "directory": {
            "type": "string",
            "description": "Directory to list files from (default: current directory)"
        },
        "pattern": {
            "type": "string",
            "description": "Optional glob pattern like '*.py' or '**/*.txt'"
        }
    },
    "required": []
}
