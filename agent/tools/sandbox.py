"""
Sandbox for safe command execution.

Provides isolated execution environment with resource limits.
"""

import subprocess
import tempfile
import os
import shutil
from pathlib import Path
from typing import Optional, Dict, Any
import time


class SandboxResult:
    """Result of a sandboxed command execution."""
    
    def __init__(
        self,
        stdout: str,
        stderr: str,
        exit_code: int,
        execution_time: float,
        timed_out: bool = False
    ):
        self.stdout = stdout
        self.stderr = stderr
        self.exit_code = exit_code
        self.execution_time = execution_time
        self.timed_out = timed_out
    
    def success(self) -> bool:
        """Check if command succeeded."""
        return self.exit_code == 0 and not self.timed_out
    
    def __str__(self) -> str:
        """Format result as string."""
        lines = []
        
        if self.timed_out:
            lines.append("⚠️  Command timed out")
        
        lines.append(f"Exit code: {self.exit_code}")
        lines.append(f"Execution time: {self.execution_time:.2f}s")
        
        if self.stdout:
            lines.append(f"\nStdout:\n{self.stdout}")
        
        if self.stderr:
            lines.append(f"\nStderr:\n{self.stderr}")
        
        return "\n".join(lines)


class Sandbox:
    """
    Sandboxed execution environment.
    
    Provides:
    - Timeout enforcement
    - Resource limits (memory, CPU)
    - Working directory isolation
    - Environment variable control
    
    Two modes:
    1. Basic subprocess (current, works everywhere)
    2. Docker container (future, best isolation)
    """
    
    def __init__(
        self,
        timeout: int = 30,
        max_memory_mb: Optional[int] = 512,
        working_dir: Optional[str] = None,
        use_docker: bool = False
    ):
        """
        Initialize sandbox.
        
        Args:
            timeout: Maximum execution time in seconds
            max_memory_mb: Maximum memory in MB (not enforced in basic mode)
            working_dir: Working directory for commands
            use_docker: Use Docker for isolation (requires Docker)
        """
        self.timeout = timeout
        self.max_memory_mb = max_memory_mb
        self.working_dir = working_dir or os.getcwd()
        self.use_docker = use_docker
        
        # Create temp dir for sandbox if needed
        if not Path(self.working_dir).exists():
            Path(self.working_dir).mkdir(parents=True, exist_ok=True)
    
    def run(
        self,
        command: str,
        env: Optional[Dict[str, str]] = None,
        shell: bool = True
    ) -> SandboxResult:
        """
        Run a command in the sandbox.
        
        Args:
            command: Command to execute
            env: Environment variables (default: minimal safe env)
            shell: Whether to run in shell
        
        Returns:
            SandboxResult with output and status
        """
        if self.use_docker:
            return self._run_docker(command, env)
        else:
            return self._run_subprocess(command, env, shell)
    
    def _run_subprocess(
        self,
        command: str,
        env: Optional[Dict[str, str]],
        shell: bool
    ) -> SandboxResult:
        """Run command using subprocess (basic sandboxing)."""
        # Build safe environment
        safe_env = self._build_safe_env(env)
        
        # Prepare command for Windows/Unix
        if os.name == 'nt':  # Windows
            if shell:
                # Use PowerShell for better compatibility
                full_command = ['powershell', '-NoProfile', '-Command', command]
                shell = False
            else:
                full_command = command
        else:  # Unix/Linux/Mac
            full_command = command
        
        # Execute
        start_time = time.time()
        timed_out = False
        
        try:
            result = subprocess.run(
                full_command,
                shell=shell,
                cwd=self.working_dir,
                env=safe_env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout
            )
            
            execution_time = time.time() - start_time
            
            return SandboxResult(
                stdout=result.stdout,
                stderr=result.stderr,
                exit_code=result.returncode,
                execution_time=execution_time,
                timed_out=False
            )
        
        except subprocess.TimeoutExpired as e:
            execution_time = time.time() - start_time
            
            return SandboxResult(
                stdout=e.stdout.decode() if e.stdout else "",
                stderr=e.stderr.decode() if e.stderr else "",
                exit_code=-1,
                execution_time=execution_time,
                timed_out=True
            )
        
        except Exception as e:
            execution_time = time.time() - start_time
            
            return SandboxResult(
                stdout="",
                stderr=f"Sandbox error: {str(e)}",
                exit_code=-1,
                execution_time=execution_time,
                timed_out=False
            )
    
    def _run_docker(
        self,
        command: str,
        env: Optional[Dict[str, str]]
    ) -> SandboxResult:
        """
        Run command in Docker container (best isolation).
        
        Requires Docker to be installed and running.
        """
        # Build docker run command
        docker_cmd = [
            'docker', 'run',
            '--rm',  # Remove container after execution
            '--network', 'none',  # No network access
            f'--memory={self.max_memory_mb}m',  # Memory limit
            '--cpus=0.5',  # CPU limit
            f'--workdir={self.working_dir}',
            '-v', f'{self.working_dir}:{self.working_dir}',  # Mount working dir
        ]
        
        # Add environment variables
        if env:
            for key, value in env.items():
                docker_cmd.extend(['-e', f'{key}={value}'])
        
        # Use Python slim image
        docker_cmd.append('python:3.11-slim')
        
        # Command to run
        docker_cmd.extend(['sh', '-c', command])
        
        # Execute
        start_time = time.time()
        
        try:
            result = subprocess.run(
                docker_cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout
            )
            
            execution_time = time.time() - start_time
            
            return SandboxResult(
                stdout=result.stdout,
                stderr=result.stderr,
                exit_code=result.returncode,
                execution_time=execution_time,
                timed_out=False
            )
        
        except subprocess.TimeoutExpired as e:
            execution_time = time.time() - start_time
            
            return SandboxResult(
                stdout=e.stdout.decode() if e.stdout else "",
                stderr=e.stderr.decode() if e.stderr else "",
                exit_code=-1,
                execution_time=execution_time,
                timed_out=True
            )
        
        except Exception as e:
            execution_time = time.time() - start_time
            
            return SandboxResult(
                stdout="",
                stderr=f"Docker sandbox error: {str(e)}",
                exit_code=-1,
                execution_time=execution_time,
                timed_out=False
            )
    
    def _build_safe_env(self, custom_env: Optional[Dict[str, str]]) -> Dict[str, str]:
        """
        Build a safe environment with minimal variables.
        
        Only allows essential variables, blocks dangerous ones.
        """
        # Start with minimal safe environment
        safe_env = {
            'PATH': os.environ.get('PATH', ''),
            'HOME': os.environ.get('HOME', ''),
            'USER': os.environ.get('USER', ''),
            'LANG': os.environ.get('LANG', 'en_US.UTF-8'),
            'TERM': os.environ.get('TERM', 'xterm'),
        }
        
        # Windows-specific
        if os.name == 'nt':
            safe_env.update({
                'SYSTEMROOT': os.environ.get('SYSTEMROOT', ''),
                'WINDIR': os.environ.get('WINDIR', ''),
                'PROGRAMFILES': os.environ.get('PROGRAMFILES', ''),
                'USERPROFILE': os.environ.get('USERPROFILE', ''),
            })
            # Needed so commands like `python`/`git` resolve and run (PATHEXT especially)
            for key in ('PATHEXT', 'COMSPEC', 'SYSTEMDRIVE', 'PROGRAMDATA',
                        'TEMP', 'TMP', 'APPDATA', 'LOCALAPPDATA',
                        'PROGRAMFILES(X86)', 'PROCESSOR_ARCHITECTURE'):
                if key in os.environ:
                    safe_env[key] = os.environ[key]
        
        # Add custom env vars (but filter dangerous ones)
        if custom_env:
            dangerous_keys = {
                'LD_PRELOAD', 'LD_LIBRARY_PATH',
                'PYTHONPATH',  # Could inject malicious code
                'AWS_ACCESS_KEY_ID', 'AWS_SECRET_ACCESS_KEY',  # Credentials
                'GITHUB_TOKEN', 'GITLAB_TOKEN',  # Tokens
            }
            
            for key, value in custom_env.items():
                if key not in dangerous_keys:
                    safe_env[key] = value
        
        return safe_env
    
    def cleanup(self):
        """Clean up sandbox resources."""
        # For subprocess mode, nothing to clean
        # For Docker mode, containers are --rm so auto-cleanup
        pass


class SandboxManager:
    """
    Manages sandbox instances.
    
    Creates sandboxes with appropriate settings based on task type.
    """
    
    @staticmethod
    def create(
        task_type: str = "general",
        timeout: int = 30,
        working_dir: Optional[str] = None
    ) -> Sandbox:
        """
        Create a sandbox for a specific task type.
        
        Args:
            task_type: Type of task (general, test, build, etc.)
            timeout: Maximum execution time
            working_dir: Working directory
        
        Returns:
            Configured Sandbox instance
        """
        # Adjust settings based on task type
        if task_type == "test":
            timeout = 60  # Tests might take longer
        elif task_type == "build":
            timeout = 120  # Builds can be slow
        
        # Check if Docker is available
        use_docker = SandboxManager._is_docker_available()
        
        return Sandbox(
            timeout=timeout,
            max_memory_mb=512,
            working_dir=working_dir,
            use_docker=use_docker
        )
    
    @staticmethod
    def _is_docker_available() -> bool:
        """Check if Docker is installed and running."""
        try:
            result = subprocess.run(
                ['docker', 'version'],
                capture_output=True,
                timeout=5
            )
            return result.returncode == 0
        except:
            return False
