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
from .context import ContextManager, TokenCounter  # Phase 3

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
        enable_worktree: bool = False,
        agents_file: Optional[str] = "AGENTS.md",
        max_history_tokens: int = 8000
    ):
        """
        Initialize the agent loop.
        
        Args:
            provider: LLM provider (Gemini, Claude, etc.)
            max_iterations: Maximum number of think-act cycles
            enable_permissions: Enable permission system (Phase 2)
            enable_sandbox: Enable command sandboxing (Phase 2)
            enable_worktree: Enable git worktree isolation (Phase 2)
            agents_file: Path to AGENTS.md configuration (Phase 3)
            max_history_tokens: Maximum tokens for history (Phase 3)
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
        
        # Phase 3: Context management
        self.context_manager = ContextManager(
            agents_file=agents_file,
            max_history_tokens=max_history_tokens
        )
        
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
            system_prompt: Optional system prompt (overrides AGENTS.md)
        
        Returns:
            Final answer from the agent
        """
        # Phase 3: Use context manager for system prompt
        if system_prompt:
            # Use provided system prompt
            final_system_prompt = system_prompt
        else:
            # Build from AGENTS.md config
            final_system_prompt = self.context_manager.build_system_prompt()
            
            # Add Phase 2 safety notes
            if self.enable_permissions:
                final_system_prompt += "\n\nAll operations are gated by a permission system for safety."
            if self.enable_sandbox:
                final_system_prompt += " Commands run in a secure sandbox."
        
        self.history.append(ChatMessage(role="system", content=final_system_prompt))
        
        # Add task (use from AGENTS.md if no task provided)
        if task:
            self.history.append(ChatMessage(role="user", content=task))
        elif self.context_manager.get_task_description():
            task_from_config = self.context_manager.get_task_description()
            self.history.append(ChatMessage(role="user", content=task_from_config))
            print(f"📋 Task from AGENTS.md: {task_from_config[:100]}...")
        else:
            raise ValueError("No task provided and no task found in AGENTS.md")
        
        # Get temperature and max_tokens from config
        temperature = self.context_manager.get_temperature()
        max_tokens = self.context_manager.get_max_tokens()
        
        # Main loop
        for iteration in range(self.max_iterations):
            print(f"\n{'='*60}")
            print(f"Iteration {iteration + 1}/{self.max_iterations}")
            
            # Phase 3: Trim history if needed
            if self.context_manager.should_trim(self.history):
                self.history = self.context_manager.trim_history(self.history)
            
            # Show token count
            token_count = TokenCounter.count_messages(self.history)
            print(f"History: {len(self.history)} messages, ~{token_count} tokens")
            print(f"{'='*60}")
            
            # Call the model
            print(f"🤖 Calling {self.provider.name()}...")
            response = self.provider.chat(
                messages=self.history,
                tools=self.tools.list_schemas(),
                temperature=temperature,  # From AGENTS.md
                max_tokens=max_tokens      # From AGENTS.md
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
