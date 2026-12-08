"""
Main agent loop: think, act, repeat.
"""

import json
import os
import platform
import re
from typing import List, Optional
from pathlib import Path

from ..models.base import Provider, ChatMessage
from ..tools.registry import ToolRegistry
from ..tools.files import (
    read_file, write_file, list_files,
    READ_FILE_SCHEMA, WRITE_FILE_SCHEMA, LIST_FILES_SCHEMA
)
from ..tools.shell import run_command_sandboxed, RUN_COMMAND_SCHEMA
from ..tools.code import (
    search_code, edit_file, run_tests,
    SEARCH_CODE_SCHEMA, EDIT_FILE_SCHEMA, RUN_TESTS_SCHEMA
)
from ..tools.repo_map import repo_map, REPO_MAP_SCHEMA
from ..tools.isolation import IsolatedWorkspace
from .context import ContextManager, TokenCounter  # Phase 3
from .memory import ProjectMemory, REMEMBER_SCHEMA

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

# Repeating one of these gives the same answer, until something changes the files
READ_ONLY_TOOLS = {"read_file", "list_files", "search_code", "repo_map"}
CHANGING_TOOLS = {"edit_file", "write_file", "run_command"}


class AgentLoop:
    """
    The core agent loop:
    1. Load context (task, history, tools)
    2. Call the model with available tools
    3. If model returns tool calls, execute them
    4. Add results to history and repeat
    5. If model returns text, we're done

    It stops and hands back to you when it runs out of iterations, when tests keep
    failing, or when tool calls keep failing.
    """

    def __init__(
        self,
        provider: Provider,
        max_iterations: int = 10,
        enable_permissions: bool = True,
        enable_sandbox: bool = True,
        enable_worktree: bool = False,
        agents_file: Optional[str] = "AGENTS.md",
        max_history_tokens: int = 24000,
        max_test_failures: int = 4,
        max_consecutive_errors: int = 5
    ):
        """
        Initialize the agent loop.

        Args:
            provider: LLM provider (Gemini, Claude, etc.)
            max_iterations: Maximum number of think-act cycles
            enable_permissions: Enable permission system (Phase 2)
            enable_sandbox: Enable command sandboxing (Phase 2)
            enable_worktree: Edit an isolated copy and review the diff afterwards
            agents_file: Path to AGENTS.md configuration (Phase 3)
            max_history_tokens: Maximum tokens for history (Phase 3)
            max_test_failures: Failed test runs in a row before handing back
            max_consecutive_errors: Failed tool calls in a row before handing back
        """
        self.provider = provider
        self.max_iterations = max_iterations
        self.max_test_failures = max_test_failures
        self.max_consecutive_errors = max_consecutive_errors
        self.tools = ToolRegistry()
        self.history: List[ChatMessage] = []
        self._seen_calls = set()
        self._test_failures = 0
        self._consecutive_errors = 0

        # Phase 2: Safety features
        self.enable_permissions = enable_permissions and PERMISSIONS_AVAILABLE
        self.enable_sandbox = enable_sandbox and SANDBOX_AVAILABLE
        self.enable_worktree = enable_worktree

        # Initialize permission manager if available
        self.permissions = None
        if self.enable_permissions:
            self.permissions = PermissionManager()

        # Phase 3: Context management
        self.context_manager = ContextManager(
            agents_file=agents_file,
            max_history_tokens=max_history_tokens
        )

        # Facts saved between runs, tied to the real project folder
        self.memory = ProjectMemory(os.getcwd())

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

        self.tools.register(
            name="search_code",
            description="Search file contents with a regex (like grep -rn). Skips .git, caches and secrets. Use this to find where things are defined or used before reading or editing.",
            input_schema=SEARCH_CODE_SCHEMA,
            handler=search_code
        )

        self.tools.register(
            name="edit_file",
            description="Edit a file by replacing exact text (old_string -> new_string). Prefer this over write_file for changing existing files. old_string must match exactly and be unique. Python files get a syntax check after the edit.",
            input_schema=EDIT_FILE_SCHEMA,
            handler=edit_file
        )

        self.tools.register(
            name="run_tests",
            description="Run the project's tests (default: python -m pytest -x -q) and return the report. Use after editing code to verify it works.",
            input_schema=RUN_TESTS_SCHEMA,
            handler=run_tests
        )

        self.tools.register(
            name="repo_map",
            description="Outline the project's code: files, classes, functions and line numbers. Use it first to find your way around without reading whole files.",
            input_schema=REPO_MAP_SCHEMA,
            handler=repo_map
        )

        self.tools.register(
            name="remember",
            description="Save one short, lasting fact about this project for future runs (how to run tests, where things live, user preferences). Never save secrets.",
            input_schema=REMEMBER_SCHEMA,
            handler=self.memory.remember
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
        if not self.enable_worktree:
            self._set_workspace(os.getcwd(), isolated=False)
            return self._run(task, system_prompt)

        original = os.getcwd()
        workspace = IsolatedWorkspace(original)
        work_dir = workspace.create()
        print(f"🌿 Working in an isolated copy: {work_dir}")
        try:
            os.chdir(work_dir)
            self._set_workspace(work_dir, isolated=True)
            result = self._run(task, system_prompt)
        except BaseException:
            os.chdir(original)
            print(f"\nStopped early. The agent's work so far is kept in: {workspace.path}")
            raise
        os.chdir(original)
        self._review(workspace)
        return result

    def _set_workspace(self, root, isolated: bool):
        if self.permissions:
            self.permissions.workspace_root = str(Path(root).resolve())
            self.permissions.auto_allow_edits = isolated

    def _review(self, workspace: IsolatedWorkspace):
        """Show what changed in the isolated copy and let the user decide."""
        if not workspace.changes():
            print("\nNo files were changed.")
            workspace.remove()
            return

        print(f"\n{'='*60}\nChanges made by the agent\n{'='*60}")
        print(workspace.diff())
        try:
            answer = input("\nApply to your project? [y = apply / n = discard / Enter = decide later]: ")
        except EOFError:
            answer = ""
        answer = answer.strip().lower()

        if answer in ("y", "yes"):
            applied, conflicts = workspace.apply()
            if conflicts:
                print(f"Nothing applied: these files changed in your project during the run: {', '.join(conflicts)}")
                print(f"The agent's version is kept in: {workspace.path}")
                return
            print(f"Applied {len(applied)} file(s): {', '.join(applied)}")
            workspace.remove()
        elif answer in ("n", "no"):
            workspace.remove()
            print("Discarded. Your project is unchanged.")
        else:
            print(f"Your project is unchanged. The agent's version is kept in: {workspace.path}")

    def _system_prompt(self, system_prompt: Optional[str]) -> str:
        # Phase 3: Use context manager for system prompt
        if system_prompt:
            # Use provided system prompt
            prompt = system_prompt
        else:
            # Build from AGENTS.md config
            prompt = self.context_manager.build_system_prompt()

            # Add Phase 2 safety notes
            if self.enable_permissions:
                prompt += "\n\nAll operations are gated by a permission system for safety."
            if self.enable_sandbox:
                prompt += " Commands run in a secure sandbox."

        # Environment facts so the model doesn't guess (e.g. Linux commands on Windows)
        prompt += "\n\n## Environment\n"
        prompt += f"- OS: {platform.system()}\n- Working directory: {os.getcwd()}\n"
        if os.name == "nt":
            prompt += (
                "- Commands run in Windows PowerShell. Use Windows commands "
                "(dir, Get-ChildItem, Get-Content, Select-String, Measure-Object), NOT ls/cat/grep/wc. "
                "You are ALREADY in PowerShell: never wrap commands in 'powershell -Command' or 'cmd /c'.\n"
            )
        if self.enable_worktree:
            prompt += "- You are working in a copy of the project. Use relative paths only.\n"
        prompt += (
            "- Omit the cwd argument to use the working directory. To explore code: repo_map for the "
            "outline, search_code to find things, then read_file. To change existing files use edit_file "
            "(small exact replacements), not write_file. After editing code, run_tests or run the script "
            "to verify, and fix any failure. Read tool output before deciding the next step and do not "
            "repeat the same call. When you learn a lasting fact about the project, save it with remember. "
            "When done, give a clear, concise final answer."
        )

        facts = self.memory.load()
        if facts:
            prompt += f"\n\n## Project memory (saved in earlier runs; check if unsure)\n{facts}"
        return prompt

    def _run(self, task: str, system_prompt: Optional[str] = None) -> str:
        self._test_failures = 0
        self._consecutive_errors = 0
        self.history.append(ChatMessage(role="system", content=self._system_prompt(system_prompt)))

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
        stop_reason = None  # set when an exit rule says to hand back to the user

        # Main loop
        for iteration in range(self.max_iterations):
            print(f"\n{'='*60}")
            print(f"Iteration {iteration + 1}/{self.max_iterations}")

            # Phase 3: Trim history if needed
            if self.context_manager.should_trim(self.history):
                self.history = self.context_manager.trim_history(self.history)
                self._seen_calls.clear()  # old results may be gone: allow re-reading

            # Show token count
            token_count = TokenCounter.count_messages(self.history)
            print(f"History: {len(self.history)} messages, ~{token_count} tokens")
            print(f"{'='*60}")

            # On the last turn, take tools away and ask for a report
            out_of_turns = iteration == self.max_iterations - 1 and self.max_iterations > 1
            final_turn = out_of_turns or stop_reason is not None
            if final_turn:
                why = stop_reason or "you have no tool calls left"
                self.history.append(ChatMessage(
                    role="user",
                    content=(f"Stop using tools now ({why}). Report to the user: what you did, what "
                             "works, what failed or is still unknown, and what they should check next. "
                             "Do not claim anything you did not verify.")
                ))

            # Call the model
            print(f"🤖 Calling {self.provider.name()}...")
            response = self.provider.chat(
                messages=self.history,
                tools=None if final_turn else self.tools.list_schemas(),
                temperature=temperature,  # From AGENTS.md
                max_tokens=max_tokens      # From AGENTS.md
            )

            if response.error:
                print(f"\n⚠️  Model error, task not completed:\n{response.content}")
                return response.content

            self.history.append(response)

            # Check if model wants to use tools
            if response.tool_calls and not final_turn:
                print(f"\n🔧 Executing {len(response.tool_calls)} tool(s)...")
                results = [self._run_tool_call(call) for call in response.tool_calls]

                # Add tool results to history
                self.history.append(ChatMessage(role="user", content="", tool_results=results))

                # Exit rules
                if self._test_failures >= self.max_test_failures:
                    stop_reason = f"tests failed {self._test_failures} times in a row"
                elif self._consecutive_errors >= self.max_consecutive_errors:
                    stop_reason = f"{self._consecutive_errors} tool calls in a row failed"
                continue

            # Model returned text answer - we're done
            if response.content:
                if stop_reason:
                    print(f"\n🤚 Handing back to you: {stop_reason}")
                elif out_of_turns:
                    print("\n⚠️  Out of iterations. Report so far:")
                else:
                    print("\n✅ Task complete!")
                print(f"\n{response.content}")
                return response.content

            # Shouldn't happen, but handle empty response
            print("\n⚠️  Empty response from model")
            break

        # Max iterations reached
        print(f"\n⚠️  Reached maximum iterations ({self.max_iterations})")
        return "Task incomplete: maximum iterations reached"

    def _run_tool_call(self, tool_call: dict) -> dict:
        """Validate, permission-check and execute one tool call."""
        name = tool_call["name"]
        arguments = tool_call.get("arguments") or {}
        shown = str(arguments)
        print(f"  → {name}({shown if len(shown) <= 200 else shown[:200] + '...'})")

        def result_for(output: str) -> dict:
            return {"tool_call_id": tool_call["id"], "name": name, "output": output}

        def failed(output: str, label: str) -> dict:
            self._consecutive_errors += 1
            print(f"  {label}")
            return result_for(output)

        # 1. Arguments must match the schema
        arguments, error = self.tools.validate(name, arguments)
        if error:
            return failed(error, f"✗ {error}")

        # 2. Phase 2: Check permission if enabled
        if self.permissions:
            allowed, reason = self.permissions.check_permission(name, arguments)
            if not allowed:
                return failed(f"❌ Permission denied: {reason}", f"❌ {name} - {reason}")

        # 3. Skip exact repeats of a read-only call (the model is looping)
        if name in READ_ONLY_TOOLS:
            signature = (name, json.dumps(arguments, sort_keys=True, default=str))
            if signature in self._seen_calls:
                return failed(
                    "You already made this exact call and nothing has changed since. Its result is "
                    "earlier in the conversation: try something different, or give your final answer.",
                    f"↺ {name} - duplicate call skipped"
                )
            self._seen_calls.add(signature)

        # 4. Execute
        result = self.tools.execute(name, arguments)
        if name in CHANGING_TOOLS:
            self._seen_calls.clear()

        if result.startswith(("Error", "Sandbox error")):
            self._consecutive_errors += 1
        else:
            self._consecutive_errors = 0

        print(f"  ✓ {name} completed")
        preview = result.strip().splitlines()
        for line in preview[:6]:
            print(f"    | {line[:140]}")
        if len(preview) > 6:
            print(f"    | ... ({len(preview) - 6} more lines)")

        # 5. Failed tests feed back with a request to reflect before retrying
        if self._is_test_run(name, arguments):
            exit_code = re.search(r"^Exit code: (-?\d+)", result, re.MULTILINE)
            if exit_code and exit_code.group(1) != "0":
                self._test_failures += 1
                result += (
                    f"\n\n[Test failure {self._test_failures} of {self.max_test_failures}] Before "
                    "changing anything, write one or two sentences: what went wrong and what you will "
                    "do differently. Then make the change and run the tests again."
                )
            elif exit_code:
                self._test_failures = 0

        return result_for(result)

    @staticmethod
    def _is_test_run(name: str, arguments: dict) -> bool:
        if name == "run_tests":
            return True
        return name == "run_command" and bool(
            re.search(r"\b(pytest|unittest)\b", arguments.get("command", ""))
        )

    def reset(self):
        """Clear conversation history."""
        self.history = []
        self._seen_calls = set()
        self._test_failures = 0
        self._consecutive_errors = 0
        self.context_manager.notes = []
