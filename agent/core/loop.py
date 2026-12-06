"""
Main agent loop: think, act, repeat.
"""

from typing import List, Optional
from pathlib import Path

from ..models.base import Provider, ChatMessage
from ..tools.registry import ToolRegistry
from ..tools.files import (
    read_file, write_file, list_files,
    READ_FILE_SCHEMA, WRITE_FILE_SCHEMA, LIST_FILES_SCHEMA
)
from ..tools.shell import run_command_sandboxed, RUN_COMMAND_SCHEMA

# Phase 2 imports
try:
    from .permissions import PermissionManager
    PERMISSIONS_AVAILABLE = True
except ImportError:
    PERMISSIONS_AVAILABLE = False

try:
    from ..tools.sandbox import SandboxManager
    SANDBOX_AVAILABLE = True
except ImportError:
    SANDBOX_AVAILABLE = False

try:
    from ..tools.worktree import WorktreeManager, GitWorktree
    WORKTREE_AVAILABLE = True
except ImportError:
    WORKTREE_AVAILABLE = False


class AgentLoop:
    """
    The core agent loop:
    1. Load context (task, history, tools)
    2. Call the model with available tools
    3. If model returns tool calls, execute them
    4. Add results to history and repeat
    5. If model returns text, we're done
    """
    
    def __init__(
        self,
        provider: Provider,
        max_iterations: int = 10,
        enable_permissions: bool = True,
        enable_sandbox: bool = True,
        enable_worktree: bool = False
    ):
        """
        Initialize the agent loop.
        
        Args:
            provider: LLM provider (Gemini, Claude, etc.)
            max_iterations: Maximum number of think-act cycles
            enable_permissions: Enable permission system (Phase 2)
            enable_sandbox: Enable command sandboxing (Phase 2)
            enable_worktree: Enable git worktree isolation (Phase 2)
        """
        self.provider = provider
        self.max_iterations = max_iterations
        self.tools = ToolRegistry()
        self.history: List[ChatMessage] = []
        
        # Phase 2: Safety features
        self.enable_permissions = enable_permissions and PERMISSIONS_AVAILABLE
        self.enable_sandbox = enable_sandbox and SANDBOX_AVAILABLE
        self.enable_worktree = enable_worktree and WORKTREE_AVAILABLE
        
        # Initialize permission manager if available
        self.permissions = None
        if self.enable_permissions:
            self.permissions = PermissionManager()
        
        # Worktree manager
        self.worktree: Optional[GitWorktree] = None
        
        # Register built-in tools
        self._register_tools()
    
    def _register_tools(self):
        """Register all available tools."""
        self.tools.register(
            name="read_file",
            description="Read the contents of a file",
            input_schema=READ_FILE_SCHEMA,
            handler=read_file
        )
        
        self.tools.register(
            name="write_file",
            description="Write content to a file",
            input_schema=WRITE_FILE_SCHEMA,
            handler=write_file
        )
        
        self.tools.register(
            name="list_files",
            description="List files in a directory",
            input_schema=LIST_FILES_SCHEMA,
            handler=list_files
        )
        
        self.tools.register(
            name="run_command",
            description="Execute a shell command in a secure sandbox",
            input_schema=RUN_COMMAND_SCHEMA,
            handler=run_command_sandboxed
        )
    
    def run(self, task: str, system_prompt: Optional[str] = None) -> str:
        """
        Execute a task using the agent loop.
        
        Args:
            task: User's task description
            system_prompt: Optional system prompt (default: basic assistant)
        
        Returns:
            Final answer from the agent
        """
        # Initialize conversation
        if system_prompt:
            self.history.append(ChatMessage(role="system", content=system_prompt))
        else:
            default_prompt = "You are a helpful AI agent that can read files, write files, and run commands to complete tasks."
            if self.enable_permissions:
                default_prompt += " All operations are gated by a permission system for safety."
            if self.enable_sandbox:
                default_prompt += " Commands run in a secure sandbox."
            self.history.append(ChatMessage(role="system", content=default_prompt))
        
        self.history.append(ChatMessage(role="user", content=task))
        
        # Main loop
        for iteration in range(self.max_iterations):
            print(f"\n{'='*60}")
            print(f"Iteration {iteration + 1}/{self.max_iterations}")
            print(f"{'='*60}")
            
            # Call the model
            print(f"🤖 Calling {self.provider.name()}...")
            response = self.provider.chat(
                messages=self.history,
                tools=self.tools.list_schemas()
            )
            
            self.history.append(response)
            
            # Check if model wants to use tools
            if response.tool_calls:
                print(f"\n🔧 Executing {len(response.tool_calls)} tool(s)...")
                
                tool_results = []
                for tool_call in response.tool_calls:
                    print(f"  → {tool_call['name']}({tool_call['arguments']})")
                    
                    # Phase 2: Check permission if enabled
                    if self.permissions:
                        allowed, reason = self.permissions.check_permission(
                            tool_call['name'],
                            tool_call['arguments']
                        )
                        
                        if not allowed:
                            result = f"❌ Permission denied: {reason}"
                            print(f"  ❌ {tool_call['name']} - Permission denied")
                            tool_results.append({
                                "tool_call_id": tool_call['id'],
                                "name": tool_call['name'],
                                "output": result
                            })
                            continue
                    
                    # Execute the tool
                    result = self.tools.execute(
                        tool_call['name'],
                        tool_call['arguments']
                    )
                    
                    tool_results.append({
                        "tool_call_id": tool_call['id'],
                        "name": tool_call['name'],
                        "output": result
                    })
                    
                    print(f"  ✓ {tool_call['name']} completed")
                
                # Add tool results to history
                self.history.append(ChatMessage(
                    role="user",
                    content="",
                    tool_results=tool_results
                ))
                
                # Continue loop
                continue
            
            # Model returned text answer - we're done
            if response.content:
                print(f"\n✅ Task complete!")
                print(f"\n{response.content}")
                return response.content
            
            # Shouldn't happen, but handle empty response
            print("\n⚠️  Empty response from model")
            break
        
        # Max iterations reached
        print(f"\n⚠️  Reached maximum iterations ({self.max_iterations})")
        return "Task incomplete: maximum iterations reached"
    
    def reset(self):
        """Clear conversation history."""
        self.history = []
