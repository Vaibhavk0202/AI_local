"""
Shell command execution tool.
"""

import subprocess
import os
import re
from typing import Optional

# Import sandbox for Phase 2
try:
    from .sandbox import Sandbox, SandboxManager
    SANDBOX_AVAILABLE = True
except ImportError:
    SANDBOX_AVAILABLE = False


def run_command(
    command: str,
    cwd: Optional[str] = None,
    timeout: int = 30
) -> str:
    """
    Execute a shell command (UNSAFE - no sandboxing).
    
    WARNING: This is UNSAFE. Use run_command_sandboxed instead.
    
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
            encoding="utf-8",
            errors="replace",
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


def run_command_sandboxed(
    command: str,
    cwd: Optional[str] = None,
    timeout: int = 30
) -> str:
    """
    Execute a shell command in a sandbox (Phase 2).
    
    Uses Sandbox class for safe execution with:
    - Timeout enforcement
    - Resource limits
    - Restricted environment
    
    Args:
        command: Shell command to execute
        cwd: Working directory (default: current directory)
        timeout: Command timeout in seconds
    
    Returns:
        Command output (stdout + stderr) or error message
    """
    if not SANDBOX_AVAILABLE:
        return "Error: Sandbox not available. Install Phase 2 dependencies."
    
    # Commands already run inside PowerShell on Windows. Models often wrap them in
    # `powershell -Command "..."`, which fails in the sandbox, so unwrap it.
    if os.name == 'nt':
        m = re.match(
            r'^\s*(?:powershell|pwsh)(?:\.exe)?\s+(?:-\w+\s+)*-Command\s+(["\'])(.*)\1\s*$',
            command, re.IGNORECASE | re.DOTALL
        )
        if m:
            command = m.group(2)

    # Models sometimes send timeout as a string and a cwd that doesn't exist here
    try:
        timeout = int(timeout)
    except (TypeError, ValueError):
        timeout = 30
    timeout = max(1, min(timeout, 600))  # models sometimes ask for absurd timeouts
    if cwd:
        cwd = os.path.expanduser(cwd.replace('\\\\', '\\'))
        if not os.path.isdir(cwd):
            cwd = None
    
    try:
        # Create sandbox
        sandbox = Sandbox(
            timeout=timeout,
            working_dir=cwd or os.getcwd(),
            use_docker=False  # Start with subprocess, can enable Docker later
        )
        
        # Run command
        result = sandbox.run(command)
        
        # Format output
        output = []
        output.append(f"Command: {command}")
        output.append(f"Exit code: {result.exit_code}")
        output.append(f"Execution time: {result.execution_time:.2f}s")
        
        if result.timed_out:
            output.append(f"\n⚠️  Command timed out after {timeout} seconds")
        
        if result.stdout:
            output.append(f"\nStdout:\n{result.stdout}")
        
        if result.stderr:
            output.append(f"\nStderr:\n{result.stderr}")
        
        if not result.stdout and not result.stderr:
            output.append("\n(no output)")
        
        return "\n".join(output)
    
    except Exception as e:
        return f"Sandbox error: {str(e)}"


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
