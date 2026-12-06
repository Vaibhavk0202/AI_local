"""
Shell command execution tool.
"""

import subprocess
import os
from typing import Optional


def run_command(
    command: str,
    cwd: Optional[str] = None,
    timeout: int = 30
) -> str:
    """
    Execute a shell command.
    
    WARNING: This is UNSAFE in Phase 1. Will be sandboxed in Phase 2.
    
    Args:
        command: Shell command to execute
        cwd: Working directory (default: current directory)
        timeout: Command timeout in seconds
    
    Returns:
        Command output (stdout + stderr) or error message
    """
    try:
        # Determine shell based on OS
        shell = True
        if os.name == 'nt':  # Windows
            # Use PowerShell for better compatibility
            full_command = ['powershell', '-Command', command]
            shell = False
        else:  # Unix/Linux/Mac
            full_command = command
        
        # Run the command
        result = subprocess.run(
            full_command,
            cwd=cwd,
            shell=shell,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        
        # Combine stdout and stderr
        output = []
        if result.stdout:
            output.append(result.stdout)
        if result.stderr:
            output.append(f"STDERR:\n{result.stderr}")
        
        output_text = "\n".join(output) if output else "(no output)"
        
        return f"Command: {command}\nExit code: {result.returncode}\n\n{output_text}"
    
    except subprocess.TimeoutExpired:
        return f"Error: Command timed out after {timeout} seconds"
    except Exception as e:
        return f"Error executing command: {str(e)}"


# JSON Schema definition
RUN_COMMAND_SCHEMA = {
    "type": "object",
    "properties": {
        "command": {
            "type": "string",
            "description": "Shell command to execute"
        },
        "cwd": {
            "type": "string",
            "description": "Working directory for the command (optional)"
        },
        "timeout": {
            "type": "integer",
            "description": "Command timeout in seconds (default: 30)"
        }
    },
    "required": ["command"]
}
