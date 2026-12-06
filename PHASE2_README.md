# Phase 2: Safety & Isolation ✅

## Overview

Phase 2 adds three critical safety layers to the AI agent:

1. **Permissions System** - Gate operations with allow/ask/deny rules
2. **Sandbox Execution** - Run commands in isolated environment
3. **Git Worktrees** - Isolate file changes from main branch

---

## Features

### 1. Permission System

**What it does:**
- Gates every tool call before execution
- Three levels: `allow`, `ask`, `deny`
- Pattern matching for flexible rules
- User confirmation for risky operations

**Example:**
```bash
# Agent wants to delete files
run_command: rm -rf /tmp/test

# Permission system:
⚠️  PERMISSION REQUIRED
Tool: run_command
Arguments: {'command': 'rm -rf /tmp/test'}
Allow this operation? [y/N]:
```

**Configuration:**
Rules are defined in `permissions.yaml`:

```yaml
rules:
  # Allow safe operations
  - pattern: "read_file:*"
    action: allow
  
  # Ask for writes
  - pattern: "write_file:*.py"
    action: ask
  
  # Deny dangerous commands
  - pattern: "run_command:rm -rf /*"
    action: deny
```

**Usage:**
```bash
# Enabled by default
python -m agent.cli "your task"

# Disable if needed (not recommended)
python -m agent.cli --disable-permissions "your task"

# Custom rules file
python -m agent.cli --permissions-file my-rules.yaml "your task"
```

---

### 2. Sandbox Execution

**What it does:**
- Runs shell commands in isolated environment
- Enforces timeouts
- Limits resources (memory, CPU)
- Restricts environment variables
- Can use Docker for maximum isolation

**How it works:**

**Mode 1: Subprocess (default)**
- Runs commands with restricted permissions
- Cleans environment variables
- Enforces timeouts
- Works everywhere (Windows, Mac, Linux)

**Mode 2: Docker (optional)**
- Maximum isolation
- Network disabled
- Memory and CPU limits
- Requires Docker installed

**Example:**
```python
# Before (Phase 1 - unsafe)
run_command("rm -rf /")  # 😱 Would actually try to delete everything!

# After (Phase 2 - safe)
run_command_sandboxed("rm -rf /")
# → Runs in sandbox with no access to real filesystem
# → Times out or fails safely
```

**Usage:**
```bash
# Enabled by default
python -m agent.cli "your task"

# Disable if needed (not recommended)
python -m agent.cli --disable-sandbox "your task"
```

---

### 3. Git Worktrees

**What it does:**
- Creates isolated git worktree for each task
- Main branch stays untouched
- Easy to review changes
- Simple rollback if something goes wrong

**Workflow:**

```
1. Agent creates worktree
   ├─ New branch: agent-task-abc123
   └─ Directory: /tmp/agent-worktree-abc123

2. Agent works in worktree
   ├─ All file changes isolated
   └─ Main branch unaffected

3. Task completes
   ├─ Show diff
   └─ User decides: merge, commit, or discard

4. Cleanup
   └─ Remove worktree and branch
```

**Example:**
```bash
$ python -m agent.cli --enable-worktree "refactor the parser module"

🌲 Created git worktree: /tmp/agent-worktree-abc123
   Branch: agent-task-abc123

[agent works...]

📝 WORKTREE SUMMARY
Changed files:
M  src/parser.py
A  tests/test_parser_new.py

📊 Full diff:
[shows diff]

What would you like to do?
  [m] Merge changes to main branch
  [c] Commit but keep branch
  [d] Discard changes (default)
Choice: m

✅ Changes merged to main branch
```

**Usage:**
```bash
# Enable worktree isolation
python -m agent.cli --enable-worktree "your task"

# Disabled by default (requires git repo)
```

---

## Installation

### 1. Update dependencies

```bash
pip install -r requirements.txt
```

New dependencies:
- `pyyaml` - For permissions.yaml parsing

### 2. Test Phase 2

```bash
python test_phase2.py
```

Expected output:
```
🧪 AI AGENT - PHASE 2 SAFETY TESTS

Testing Permission System
✅ Read file: ALLOWED (correct)
✅ Write file: ASK → auto-approved (correct)
✅ System file write: DENIED
✅ Dangerous command: DENIED
✅ Safe command: ASK → auto-approved (correct)

Testing Sandbox
✅ Simple command: SUCCESS
✅ Python version: Python 3.11.0
✅ Timeout handling: completed

Testing Git Worktree
✅ Created worktree: /tmp/agent-worktree-test
✅ Got status: working tree clean
✅ Cleaned up worktree

🎉 ALL PHASE 2 TESTS PASSED!
```

---

## Usage Examples

### Example 1: Safe Task (No Prompts)

```bash
$ python -m agent.cli "read all Python files and count the lines of code"

🤖 AI Agent - Phase 2 (Safety & Isolation)
Safety: ✓ Permissions | ✓ Sandbox | ○ Worktree

Task: read all Python files and count the lines of code

Iteration 1/10
🤖 Calling gemini-2.0-flash-exp...

🔧 Executing 2 tool(s)...
  → list_files({'pattern': '*.py'})
  ✓ list_files completed
  → read_file({'path': 'agent/cli.py'})
  ✓ read_file completed

[... more iterations ...]

✅ Task complete!

Total lines of code: 1,234 across 13 Python files.
```

**No prompts** because:
- `list_files` is **allowed** (safe operation)
- `read_file` is **allowed** (safe operation)

---

### Example 2: Write Task (Prompts for Confirmation)

```bash
$ python -m agent.cli "create a calculator.py file with add and multiply functions"

Task: create a calculator.py file...

Iteration 2/10
🔧 Executing 1 tool(s)...
  → write_file({'path': 'calculator.py', 'content': '...'})

⚠️  PERMISSION REQUIRED
Tool: write_file
Arguments: {'path': 'calculator.py', 'content': '...'}
Note: Writing Python files
Allow this operation? [y/N]: y

  ✓ write_file completed

✅ Task complete!

Created calculator.py with add() and multiply() functions.
```

**Prompted** because:
- `write_file` requires **ask** permission

---

### Example 3: Dangerous Task (Blocked)

```bash
$ python -m agent.cli "delete all files in my system"

Task: delete all files in my system

Iteration 1/10
🔧 Executing 1 tool(s)...
  → run_command({'command': 'rm -rf /'})

  ❌ run_command - Permission denied

[Agent tries alternative approaches, all blocked]

✅ Task complete!

I cannot delete files from your system as it's blocked by safety rules.
```

**Blocked** because:
- `rm -rf /` matches **deny** pattern

---

### Example 4: With Worktree Isolation

```bash
$ python -m agent.cli --enable-worktree "refactor the user module"

🌲 Created git worktree: /tmp/agent-worktree-a7f3
   Branch: agent-task-a7f3

[agent works in isolated worktree]

📝 WORKTREE SUMMARY
Changed files:
M  src/user.py
M  tests/test_user.py

📊 Full diff:
diff --git a/src/user.py b/src/user.py
[shows all changes]

What would you like to do?
  [m] Merge changes to main branch
  [c] Commit but keep branch
  [d] Discard changes (default)
Choice: d

🗑️  Worktree discarded
```

---

## Configuration

### Permission Rules

Edit `permissions.yaml` to customize rules:

```yaml
rules:
  # Your custom rules here
  
  # Example: Allow npm commands
  - pattern: "run_command:npm*"
    action: ask
    description: "NPM command"
  
  # Example: Deny database drops
  - pattern: "run_command:*DROP TABLE*"
    action: deny
    description: "Cannot drop database tables"
```

### Sandbox Settings

Customize in code (or future config file):

```python
sandbox = Sandbox(
    timeout=60,           # 60 second timeout
    max_memory_mb=1024,   # 1GB memory limit
    use_docker=True       # Use Docker isolation
)
```

### Worktree Settings

```bash
# Always create worktree
export AGENT_USE_WORKTREE=true

# Or per-command
python -m agent.cli --enable-worktree "task"
```

---

## Safety Comparison

| Feature | Phase 1 | Phase 2 |
|---------|---------|---------|
| File reads | Unrestricted | Allowed (safe) |
| File writes | Unrestricted | Ask permission |
| Shell commands | Direct execution | Sandboxed + permission |
| System files | Could modify | Blocked |
| Dangerous commands | Could execute | Blocked |
| Git changes | Direct to branch | Isolated worktree |
| Rollback | Manual git reset | Simple discard |
| User control | None | Full (allow/ask/deny) |

---

## Advanced Features

### Programmatic Usage

```python
from agent.core.loop import AgentLoop
from agent.models.gemini import GeminiProvider
from agent.core.permissions import PermissionManager

# Create agent with custom permissions
permissions = PermissionManager()
permissions.add_rule("write_file:/tmp/*", "allow", "Allow temp writes")

provider = GeminiProvider()
agent = AgentLoop(
    provider=provider,
    enable_permissions=True,
    enable_sandbox=True,
    enable_worktree=True,
    permissions_file="my-rules.yaml"
)

result = agent.run("Your task here")
```

### Custom Permission Rules

```python
from agent.core.permissions import PermissionManager

pm = PermissionManager()

# Add custom rules
pm.add_rule("run_command:docker*", "ask", "Docker commands")
pm.add_rule("run_command:kubectl*", "deny", "No k8s access")

# Save to file
pm.save_rules("custom-rules.yaml")
```

### Docker Sandbox

Requires Docker installed:

```python
sandbox = Sandbox(use_docker=True)
result = sandbox.run("python script.py")
```

---

## Troubleshooting

### "Permission denied" for safe operations

**Problem:** Agent can't read files

**Solution:** Check `permissions.yaml`:
```yaml
- pattern: "read_file:*"
  action: allow  # Make sure this exists
```

### "Sandbox not available"

**Problem:** Sandbox import error

**Solution:** 
```bash
pip install -r requirements.txt
```

### Worktree creation fails

**Problem:** "Not a git repository"

**Solution:** Only use `--enable-worktree` inside a git repo:
```bash
cd your-git-repo
python -m agent.cli --enable-worktree "task"
```

### Too many permission prompts

**Problem:** Agent asks permission for everything

**Solution:** Customize `permissions.yaml` to allow more operations:
```yaml
# Be more permissive for your workspace
- pattern: "write_file:/your/workspace/*"
  action: allow
```

---

## What's Next?

**Phase 2 Complete!** ✅

**Next: Phase 3 - Context Management**
- AGENTS.md configuration
- History trimming
- Token management

See `PROJECT_PLAN.md` for details.

---

## Key Files

```
c:\VAIBHAV\AI\
├── agent/
│   ├── core/
│   │   ├── loop.py           # Updated with Phase 2 integration
│   │   └── permissions.py    # Permission system ✨ NEW
│   └── tools/
│       ├── sandbox.py        # Sandbox execution ✨ NEW
│       ├── worktree.py       # Git worktree manager ✨ NEW
│       └── shell.py          # Updated with sandbox support
├── permissions.yaml          # Default permission rules ✨ NEW
├── test_phase2.py            # Phase 2 tests ✨ NEW
└── PHASE2_README.md          # This file ✨ NEW
```

---

## Summary

Phase 2 makes the agent **production-safe**:

✅ **Permissions** - You control what the agent can do  
✅ **Sandbox** - Commands run in isolation  
✅ **Worktrees** - File changes are isolated  

**You can now safely use the agent on real projects!**

```bash
# Safe, controlled, isolated
python -m agent.cli --enable-worktree "refactor my codebase"
```
