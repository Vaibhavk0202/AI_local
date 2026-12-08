"""
Permission system for safe agent operations.

Three levels of permission:
- ALLOW: Execute without asking
- ASK: Prompt user for confirmation
- DENY: Block completely
"""

import re
from typing import Dict, List, Literal, Optional
from pathlib import Path
import fnmatch
import yaml

from ..tools.paths import is_inside, is_secret_path


PermissionLevel = Literal["allow", "ask", "deny"]


class PermissionRule:
    """A single permission rule."""
    
    def __init__(
        self,
        pattern: str,
        action: PermissionLevel,
        description: Optional[str] = None
    ):
        self.pattern = pattern
        self.action = action
        self.description = description
        
        # Parse pattern - format: "tool_name:argument_pattern"
        if ":" in pattern:
            self.tool_pattern, self.arg_pattern = pattern.split(":", 1)
        else:
            self.tool_pattern = pattern
            self.arg_pattern = "*"
    
    def matches(self, tool_name: str, arguments: Dict) -> bool:
        """Check if this rule matches the tool call."""
        # Check tool name
        if not fnmatch.fnmatch(tool_name, self.tool_pattern):
            return False
        
        # If no argument pattern, match any arguments
        if self.arg_pattern == "*":
            return True
        
        # For tool-specific patterns
        if tool_name == "run_command":
            command = arguments.get("command", "")
            return fnmatch.fnmatch(command, self.arg_pattern)
        
        elif tool_name == "write_file":
            path = arguments.get("path", "")
            return fnmatch.fnmatch(path, self.arg_pattern)
        
        elif tool_name == "read_file":
            path = arguments.get("path", "")
            return fnmatch.fnmatch(path, self.arg_pattern)
        
        return False


class PermissionManager:
    """
    Manages permission rules and checks tool calls.
    
    Order of checks: secrets and deny rules always win; then the risk tiers
    (outside the project asks, edits inside an isolated worktree are allowed);
    then the first matching rule.
    """

    def __init__(
        self,
        rules_file: Optional[str] = None,
        workspace_root: Optional[str] = None,
        auto_allow_edits: bool = False
    ):
        self.rules: List[PermissionRule] = []
        self.user_responses: Dict[str, bool] = {}  # Cache user responses
        self.workspace_root = workspace_root    # None = no inside/outside check
        self.auto_allow_edits = auto_allow_edits  # only safe inside an isolated worktree
        
        # Load rules from file or use defaults
        if rules_file and Path(rules_file).exists():
            self.load_rules(rules_file)
        else:
            self._load_default_rules()
    
    def _load_default_rules(self):
        """Load default safe rules."""
        # ALLOW - Safe read operations
        self.add_rule("read_file:*", "allow", "Reading files is safe")
        self.add_rule("list_files:*", "allow", "Listing files is safe")
        self.add_rule("search_code:*", "allow", "Searching code is safe")
        self.add_rule("repo_map:*", "allow", "Outlining code is safe")
        self.add_rule("remember:*", "allow", "Only writes to .agent/memory.md")
        
        # ASK - Write operations
        self.add_rule("write_file:*.py", "ask", "Writing Python files")
        self.add_rule("write_file:*.md", "ask", "Writing documentation")
        self.add_rule("write_file:*.txt", "ask", "Writing text files")
        self.add_rule("write_file:*.json", "ask", "Writing config files")
        self.add_rule("write_file:*.yaml", "ask", "Writing config files")
        self.add_rule("write_file:*.yml", "ask", "Writing config files")
        
        # ASK - Safe commands
        self.add_rule("run_command:ls*", "ask", "Listing files")
        self.add_rule("run_command:dir*", "ask", "Listing files (Windows)")
        self.add_rule("run_command:pwd*", "ask", "Show current directory")
        self.add_rule("run_command:echo*", "ask", "Echo command")
        self.add_rule("run_command:cat*", "ask", "Read file")
        self.add_rule("run_command:grep*", "ask", "Search in files")
        self.add_rule("run_command:find*", "ask", "Find files")
        self.add_rule("run_command:python -m pytest*", "ask", "Run tests")
        self.add_rule("run_command:pytest*", "ask", "Run tests")
        self.add_rule("run_command:python *.py", "ask", "Run Python script")
        self.add_rule("run_command:git status*", "ask", "Check git status")
        self.add_rule("run_command:git diff*", "ask", "Show git diff")
        self.add_rule("run_command:git log*", "ask", "Show git log")
        self.add_rule("run_command:git branch*", "ask", "List branches")
        
        # DENY - System file writes
        self.add_rule("write_file:/etc/*", "deny", "Cannot modify system files")
        self.add_rule("write_file:/sys/*", "deny", "Cannot modify system files")
        self.add_rule("write_file:/proc/*", "deny", "Cannot modify system files")
        self.add_rule("write_file:C:\\Windows\\*", "deny", "Cannot modify Windows system files")
        self.add_rule("write_file:C:\\Program Files\\*", "deny", "Cannot modify program files")
        
        # DENY - Sensitive file writes
        self.add_rule("write_file:*/.ssh/*", "deny", "Cannot modify SSH keys")
        self.add_rule("write_file:*/.env", "deny", "Cannot modify environment secrets")
        self.add_rule("write_file:*/id_rsa*", "deny", "Cannot modify SSH keys")
        
        # DENY - Dangerous commands
        self.add_rule("run_command:rm -rf /*", "deny", "Extremely dangerous")
        self.add_rule("run_command:rm -rf .*", "deny", "Dangerous recursive delete")
        self.add_rule("run_command:rm -rf ~*", "deny", "Would delete home directory")
        self.add_rule("run_command:del /s /q C:\\*", "deny", "Would delete C drive")
        self.add_rule("run_command:format*", "deny", "Would format drive")
        self.add_rule("run_command:dd if=*", "deny", "Dangerous disk operation")
        self.add_rule("run_command:sudo*", "deny", "No sudo access")
        self.add_rule("run_command:su *", "deny", "No su access")
        self.add_rule("run_command:chmod 777*", "deny", "Unsafe permissions")
        self.add_rule("run_command:curl * | sh", "deny", "Unsafe pipe to shell")
        self.add_rule("run_command:wget * -O - | sh", "deny", "Unsafe pipe to shell")
        
        # DENY - Git dangerous operations
        self.add_rule("run_command:git push --force*", "deny", "Force push is dangerous")
        self.add_rule("run_command:git reset --hard*", "deny", "Hard reset loses changes")
        self.add_rule("run_command:git clean -fd*", "deny", "Would delete untracked files")
        
        # ASK - Git write operations
        self.add_rule("run_command:git add*", "ask", "Stage changes")
        self.add_rule("run_command:git commit*", "ask", "Commit changes")
        self.add_rule("run_command:git push*", "ask", "Push to remote")
        self.add_rule("run_command:git checkout*", "ask", "Switch branch")
        self.add_rule("run_command:git merge*", "ask", "Merge branches")
        
        # DENY by default for any other commands
        self.add_rule("run_command:*", "ask", "Unknown command - requires approval")
        
        # ASK by default for other writes
        self.add_rule("write_file:*", "ask", "Writing files requires approval")
    
    def add_rule(self, pattern: str, action: PermissionLevel, description: str = ""):
        """Add a permission rule."""
        if action not in ("allow", "ask", "deny"):
            raise ValueError(
                f"Invalid permission action {action!r} for rule {pattern!r} "
                f"(must be 'allow', 'ask' or 'deny')"
            )
        rule = PermissionRule(pattern, action, description)
        self.rules.append(rule)
    
    def load_rules(self, rules_file: str):
        """Load rules from YAML file."""
        with open(rules_file, 'r') as f:
            config = yaml.safe_load(f)
        
        for rule_dict in config.get('rules', []):
            self.add_rule(
                rule_dict['pattern'],
                rule_dict['action'],
                rule_dict.get('description', '')
            )
    
    def check_permission(
        self,
        tool_name: str,
        arguments: Dict,
        auto_approve: bool = False
    ) -> tuple[bool, Optional[str]]:
        """
        Check if a tool call is allowed.
        
        Args:
            tool_name: Name of the tool being called
            arguments: Tool arguments
            auto_approve: If True, skip user prompts (for testing)
        
        Returns:
            (is_allowed, reason) tuple
        """
        # edit_file / run_tests reuse the write_file / run_command rules
        # (same path / command checks, same deny lists)
        match_name, match_args = tool_name, arguments
        if tool_name == "edit_file":
            match_name = "write_file"
        elif tool_name == "run_tests":
            match_name = "run_command"
            match_args = {"command": arguments.get("command") or "python -m pytest -x -q"}
        
        # The path this call touches, if it is a file tool
        raw_path = None
        if match_name in ("read_file", "write_file"):
            raw_path = arguments.get("path")
        elif tool_name in ("list_files", "search_code", "repo_map"):
            raw_path = arguments.get("directory") or "."
        resolved = Path(raw_path).expanduser().resolve() if raw_path else None

        if resolved is not None:
            if is_secret_path(raw_path) or is_secret_path(resolved):
                return False, "Secret files (.env, private keys) are off limits to the agent"
            if match_name == "write_file" and ".git" in resolved.parts:
                return False, "Cannot modify git internals"

        # A matching deny rule always wins, even if an earlier allow/ask rule also
        # matches. Paths are checked as written and fully resolved ('..' tricks).
        variants = [match_args]
        if resolved is not None and match_name in ("read_file", "write_file"):
            variants.append({**match_args, "path": str(resolved)})
        matched_rule = None
        for rule in self.rules:
            if rule.action == "deny" and any(rule.matches(match_name, v) for v in variants):
                matched_rule = rule
                break

        # Risk tiers based on where the path is
        if matched_rule is None and resolved is not None and self.workspace_root:
            if not is_inside(resolved, self.workspace_root):
                matched_rule = PermissionRule(f"{match_name}:*", "ask", "Outside the project folder")
            elif match_name == "write_file" and self.auto_allow_edits:
                return True, None

        # Otherwise the first matching rule wins
        if matched_rule is None:
            for rule in self.rules:
                if rule.matches(match_name, match_args):
                    matched_rule = rule
                    break
        
        # No rule matched - deny by default (safe)
        if not matched_rule:
            return False, "No matching permission rule (default deny)"
        
        # Check action
        if matched_rule.action == "allow":
            return True, None
        
        elif matched_rule.action == "deny":
            reason = matched_rule.description or "Operation denied by policy"
            return False, reason
        
        elif matched_rule.action == "ask":
            # Check cache first
            cache_key = f"{tool_name}:{str(arguments)}"
            if cache_key in self.user_responses:
                cached = self.user_responses[cache_key]
                return cached, None if cached else "User denied"
            
            # Auto-approve for testing
            if auto_approve:
                self.user_responses[cache_key] = True
                return True, None
            
            # Ask user
            approved = self._ask_user(tool_name, arguments, matched_rule)
            self.user_responses[cache_key] = approved
            
            return approved, None if approved else "User denied"
        
        # Unknown action - deny
        return False, f"Unknown permission action: {matched_rule.action}"
    
    def _ask_user(self, tool_name: str, arguments: Dict, rule: PermissionRule) -> bool:
        """Prompt user for permission."""
        print("\n" + "="*60)
        print("⚠️  PERMISSION REQUIRED")
        print("="*60)
        print(f"Tool: {tool_name}")
        print(f"Arguments: {arguments}")
        if rule.description:
            print(f"Note: {rule.description}")
        print("="*60)
        
        response = input("Allow this operation? [y/N]: ").strip().lower()
        return response in ['y', 'yes']
    
    def save_rules(self, rules_file: str):
        """Save current rules to YAML file."""
        rules_data = {
            'rules': [
                {
                    'pattern': rule.pattern,
                    'action': rule.action,
                    'description': rule.description or ''
                }
                for rule in self.rules
            ]
        }
        
        with open(rules_file, 'w') as f:
            yaml.dump(rules_data, f, default_flow_style=False)
