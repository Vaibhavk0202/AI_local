# Architecture Overview

## System Design

The agent follows a **clean architecture** with strict separation of concerns:

```
┌─────────────────────────────────────────────────────────────┐
│                         CLI Layer                            │
│                      (agent/cli.py)                          │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                      Agent Core                              │
│  ┌─────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │   Loop      │  │  Context     │  │ Permissions  │       │
│  │ (Think-Act) │  │ (History)    │  │ (Safety)     │       │
│  └─────────────┘  └──────────────┘  └──────────────┘       │
└───────────────────────┬─────────────────────────────────────┘
                        │
         ┌──────────────┼──────────────┐
         ▼              ▼              ▼
┌────────────┐  ┌────────────┐  ┌────────────┐
│   Model    │  │   Tools    │  │   Store    │
│  Provider  │  │  Registry  │  │ (State)    │
│            │  │            │  │            │
│ ┌────────┐ │  │ ┌────────┐ │  │ ┌────────┐ │
│ │ Gemini │ │  │ │  File  │ │  │ │ Redis  │ │
│ └────────┘ │  │ │  Ops   │ │  │ │(KeyLens)│ │
│            │  │ ├────────┤ │  │ └────────┘ │
│ ┌────────┐ │  │ │ Shell  │ │  │            │
│ │ Claude │ │  │ │        │ │  │ ┌────────┐ │
│ └────────┘ │  │ ├────────┤ │  │ │ Memory │ │
│            │  │ │  Git   │ │  │ └────────┘ │
│            │  │ │Worktree│ │  │            │
│            │  │ ├────────┤ │  │            │
│            │  │ │  MCP   │ │  │            │
│            │  │ │ Client │ │  │            │
│            │  │ └────────┘ │  │            │
└────────────┘  └────────────┘  └────────────┘
```

---

## Core Components

### 1. Agent Loop (`core/loop.py`)

The heart of the system. Implements the think-act-repeat cycle:

```
START
  │
  ├─► Load Context (task, history, tools)
  │
  ├─► Call LLM Provider
  │      ├─► Check Redis cache first
  │      └─► Call Gemini/Claude if cache miss
  │
  ├─► Parse Response
  │      ├─► Text answer? → DONE
  │      └─► Tool calls? → Continue
  │
  ├─► Check Permissions
  │      ├─► Allow? → Execute
  │      ├─► Ask? → Prompt user
  │      └─► Deny? → Block
  │
  ├─► Execute Tools
  │      ├─► Run in sandbox
  │      └─► Collect results
  │
  ├─► Save to History
  │
  └─► LOOP (until done or max iterations)
```

**Key Features:**
- Stateless (all state in Store)
- Provider-agnostic (works with any LLM)
- Tool-agnostic (dynamic tool loading)
- Safe (permissions gate on every action)

---

### 2. Model Providers (`models/`)

**Interface:** `models/base.py`
- Defines `Provider` abstract class
- Core never imports concrete providers
- Easy to swap: change one line in `loop.py`

**Implementations:**
- `gemini.py` - Google Gemini 2.0 Flash ✅
- `claude.py` - Anthropic Claude (Phase 6)

**Provider Interface:**
```python
class Provider(ABC):
    def chat(messages, tools, temperature, max_tokens) -> ChatMessage:
        """Send messages and get response"""
        pass
    
    def name() -> str:
        """Return provider name"""
        pass
```

**Why this design?**
- Swap providers without changing agent logic
- Compare Gemini vs Claude on same tasks
- Add new providers easily (GPT-4, local models, etc.)

---

### 3. Tool Registry (`tools/registry.py`)

Central registry for all agent capabilities.

**How it works:**
1. Tools register with JSON Schema
2. Registry converts schemas for LLM
3. LLM decides which tools to call
4. Registry routes calls to handlers

**Current Tools:**
- `read_file` - Read file contents
- `write_file` - Write to file
- `list_files` - List directory contents
- `run_command` - Execute shell commands

**Coming Soon:**
- `git_worktree` - Git worktree management
- `mcp:*` - Dynamic MCP tools
- `search` - Grep, file search
- `tree_sitter` - Code parsing

**Example Registration:**
```python
registry.register(
    name="read_file",
    description="Read a file from disk",
    input_schema={
        "type": "object",
        "properties": {
            "path": {"type": "string"}
        },
        "required": ["path"]
    },
    handler=read_file_function
)
```

---

### 4. Store Interface (`store/`)

**Interface:** `store/base.py`
- Abstract `Store` class
- Core never imports concrete stores
- Easy to swap: change one line in `loop.py`

**Implementations:**
- `memory_store.py` - In-memory dict (testing) ✅
- `redis_store.py` - KeyLens Redis (Phase 4)

**Store Interface:**
```python
class Store(ABC):
    # Key-value
    def get(key: str) -> Any
    def set(key: str, value: Any, ttl: int)
    def delete(key: str)
    
    # Sessions
    def save_session(session_id: str, state: dict)
    def load_session(session_id: str) -> dict
    
    # LLM cache
    def cache_llm_call(hash: str, response: dict, ttl: int)
    def get_cached_llm_call(hash: str) -> Optional[dict]
```

**What it stores:**
- Conversation history
- Task state (iteration, plan)
- LLM responses (cache)
- Tool results (cache)
- Background jobs (Phase 5+)

---

### 5. Context Manager (`core/context.py`) - Phase 3

Manages conversation history and configuration.

**Responsibilities:**
1. Load AGENTS.md (system prompt, rules, tools)
2. Trim history when too long
3. Inject task context
4. Manage token budget

**History Trimming Strategy:**
```
[System Prompt]        ← Always keep
[Task Description]     ← Always keep
[Turn 1]               
[Turn 2]               
...                    ← Compress or drop
[Turn N-2]             
[Turn N-1]             ← Always keep (recent)
[Turn N]               ← Always keep (current)
```

**AGENTS.md Format:**
```markdown
# Agent Configuration

## System Prompt
You are an expert Python developer...

## Rules
- Always write tests
- Use type hints
- Follow PEP 8

## Tools
- read_file
- write_file
- run_command
- pytest

## Task
Build a REST API for user management
```

---

### 6. Permissions System (`core/permissions.py`) - Phase 2

Safety layer that gates every tool execution.

**Rule Types:**
- **Allow:** Execute without asking (read files, list dirs)
- **Ask:** Prompt user for confirmation (write files, run tests)
- **Deny:** Block completely (rm -rf /, delete /etc)

**Rule Format (permissions.yaml):**
```yaml
rules:
  # Allow safe read operations
  - pattern: "read_file:*"
    action: allow
  
  # Ask before writes
  - pattern: "write_file:*"
    action: ask
  
  # Ask before commands
  - pattern: "run_command:pytest*"
    action: ask
  
  - pattern: "run_command:git*"
    action: ask
  
  # Deny dangerous operations
  - pattern: "run_command:rm -rf /*"
    action: deny
  
  - pattern: "write_file:/etc/*"
    action: deny
```

**Permission Check Flow:**
```
Tool Call Request
  │
  ├─► Match against rules
  │
  ├─► Allow? → Execute immediately
  │
  ├─► Ask? → Prompt user
  │      ├─► User says yes → Execute
  │      └─► User says no → Block
  │
  └─► Deny? → Block with error
```

---

### 7. Sandbox (`tools/sandbox.py`) - Phase 2

Isolated execution environment for shell commands.

**Options:**

**A. Docker Container** (best isolation)
```python
# Spin up container per task
docker run --rm -it \
  --network none \
  --memory 512m \
  --cpus 0.5 \
  python:3.11-slim \
  bash -c "$COMMAND"
```

**B. Subprocess** (lighter)
```python
# Run with restricted permissions
subprocess.run(
    command,
    timeout=30,
    user='sandbox',
    cwd='/tmp/agent',
    env={'PATH': '/usr/bin'}
)
```

**Safety Features:**
- Network isolation (no outbound calls)
- Resource limits (CPU, memory, time)
- Filesystem restrictions (read-only except /tmp)
- No privilege escalation

---

### 8. Git Worktrees (`tools/worktree.py`) - Phase 2

Isolate file changes from main branch.

**How it works:**
```bash
# Task starts
git worktree add /tmp/agent-task-123 -b task-123

# Agent works in /tmp/agent-task-123
# Main branch is untouched

# Task completes
git diff main..task-123  # Show changes
# User reviews, decides to merge or discard

# Cleanup
git worktree remove /tmp/agent-task-123
```

**Benefits:**
- Main branch never touched
- Easy rollback (just delete worktree)
- Parallel tasks (multiple worktrees)
- Clear diff for review

---

### 9. MCP Client (`tools/mcp_client.py`) - Phase 5

Connect to external tools via Model Context Protocol.

**MCP Servers:**
- **GitHub:** repos, issues, PRs, search
- **Database:** query, schema, migrations
- **Docs:** search Python/JS/etc docs
- **Web:** search, scrape, fetch

**Dynamic Tool Loading:**
```python
# Connect to MCP server
client = MCPClient("github")

# Discover tools
tools = client.list_tools()
# → ["list_repos", "create_issue", "search_code", ...]

# Register with agent
for tool in tools:
    registry.register(
        name=f"mcp:github:{tool.name}",
        description=tool.description,
        input_schema=tool.schema,
        handler=lambda **args: client.call(tool.name, args)
    )
```

**Usage:**
```bash
python -m agent.cli "list my GitHub repos"
# → Agent calls mcp:github:list_repos

python -m agent.cli "query the users table in production"
# → Agent calls mcp:database:query
```

---

## Data Flow

### Example: "Fix the failing test in test_parser.py"

```
1. User Input
   │
   ├─► CLI captures task
   │
   └─► Passes to AgentLoop

2. Agent Loop - Iteration 1
   │
   ├─► Context: Load history, task
   ├─► Cache: Check Redis for similar prompt
   ├─► Provider: Call Gemini
   │      Response: [tool_call: read_file("test_parser.py")]
   ├─► Permission: Allow (read is safe)
   ├─► Execute: Read file
   └─► History: Save tool result

3. Agent Loop - Iteration 2
   │
   ├─► Provider: Call Gemini with file contents
   │      Response: [tool_call: run_command("pytest test_parser.py -v")]
   ├─► Permission: Ask user
   │      User: yes
   ├─► Sandbox: Run pytest in container
   └─► History: Save test results

4. Agent Loop - Iteration 3
   │
   ├─► Provider: Call Gemini with test failure
   │      Response: [tool_call: read_file("src/parser.py")]
   ├─► Permission: Allow
   ├─► Execute: Read source file
   └─► History: Save file contents

5. Agent Loop - Iteration 4
   │
   ├─► Provider: Call Gemini with source + test
   │      Response: [tool_call: write_file("src/parser.py", fixed_code)]
   ├─► Permission: Ask user (show diff)
   │      User: yes
   ├─► Worktree: Write to isolated worktree
   └─► History: Save write result

6. Agent Loop - Iteration 5
   │
   ├─► Provider: Call Gemini
   │      Response: [tool_call: run_command("pytest test_parser.py -v")]
   ├─► Permission: Allow (already approved once)
   ├─► Sandbox: Run pytest
   │      Result: PASSED
   └─► History: Save result

7. Agent Loop - Iteration 6
   │
   ├─► Provider: Call Gemini
   │      Response: "Fixed! The issue was X."
   └─► Done! Return answer

8. Output
   │
   ├─► Show diff from worktree
   ├─► Show final answer
   └─► Prompt: Merge changes? [y/N]
```

---

## Design Principles

### 1. **Dependency Inversion**
- Core depends on interfaces, never implementations
- Provider swap = one line change
- Store swap = one line change

### 2. **Stateless Core**
- All state in Store (Redis)
- Agent loop can be killed and resumed
- Scales horizontally

### 3. **Tool Agnostic**
- Tools are plugins
- Register at runtime
- LLM decides which to use

### 4. **Safety First**
- Permissions gate on every action
- Sandboxed execution
- Git worktrees for isolation
- Clear diffs before merge

### 5. **Observable**
- OpenTelemetry spans on everything
- Track iterations, tools, tokens, cost
- Compare providers empirically

### 6. **Testable**
- Each component has clear interface
- Mock providers for testing
- Eval suite measures quality
- Benchmark compares providers

---

## Technology Stack

**Languages:**
- Python 3.10+

**LLM Providers:**
- Google Gemini 2.0 Flash (free tier)
- Anthropic Claude 3.5 Sonnet (paid)

**Storage:**
- Redis (via KeyLens) for state & cache
- In-memory fallback for testing

**External Integrations:**
- MCP (Model Context Protocol) for tools
- OpenTelemetry for tracing

**Key Libraries:**
- `google-genai` - Gemini SDK
- `anthropic` - Claude SDK
- `pydantic` - Data validation
- `click` + `rich` - CLI
- `mcp` - MCP client
- `redis` - KeyLens client
- `tree-sitter` - Code parsing (Phase 3+)

---

## Security Model

### Threat Model

**What we protect against:**
1. Accidental damage (agent deletes important files)
2. Resource exhaustion (infinite loops, memory leaks)
3. Network attacks (agent calls malicious URLs)
4. Privilege escalation (agent modifies system files)

**What we DON'T protect against (yet):**
1. Intentional misuse (user asks agent to do harm)
2. Prompt injection (malicious code in files)
3. Supply chain attacks (compromised dependencies)

### Defense Layers

**Layer 1: Permissions**
- Whitelist safe operations
- Ask on risky operations
- Block dangerous operations

**Layer 2: Sandbox**
- Network isolation
- Filesystem restrictions
- Resource limits
- No privilege escalation

**Layer 3: Git Worktrees**
- Changes isolated from main branch
- User reviews all changes
- Easy rollback

**Layer 4: Telemetry**
- Log all operations
- Audit trail
- Anomaly detection

---

## Performance

### Expected Latency

**Phase 1 (Current):**
- Simple task (read file): 2-3 seconds
- Medium task (write code): 5-10 seconds
- Complex task (debug + fix): 15-30 seconds

**Phase 4 (With Redis Cache):**
- Cached prompt: < 100ms
- Cache hit rate: 50-80%
- Effective 2-5x speedup

### Token Usage

**Typical Task:**
- Input: 2,000-5,000 tokens
- Output: 500-2,000 tokens
- Tools: 1,000-3,000 tokens
- Total: 3,500-10,000 tokens per task

**Cost (Gemini 2.0 Flash):**
- Free tier: 1 million tokens/month
- Paid tier: $0.075 per 1M input tokens
- Typical task: $0.0003 - $0.001

### Scalability

**Current (Phase 1):**
- Single-threaded
- One task at a time
- Local execution

**Future (Phase 7+):**
- Multi-task parallelism
- Background job queue (Redis)
- Distributed execution

---

## Extension Points

Want to add custom functionality? Here's how:

### Add a New Tool

```python
# 1. Write handler
def my_tool(arg1: str, arg2: int) -> str:
    # Do something
    return result

# 2. Define schema
MY_TOOL_SCHEMA = {
    "type": "object",
    "properties": {
        "arg1": {"type": "string", "description": "..."},
        "arg2": {"type": "integer", "description": "..."}
    },
    "required": ["arg1", "arg2"]
}

# 3. Register
registry.register(
    name="my_tool",
    description="Does something cool",
    input_schema=MY_TOOL_SCHEMA,
    handler=my_tool
)
```

### Add a New Provider

```python
# 1. Implement Provider interface
class MyProvider(Provider):
    def chat(self, messages, tools, temperature, max_tokens):
        # Call your LLM API
        return ChatMessage(role="assistant", content=response)
    
    def name(self):
        return "my-llm-v1"

# 2. Use it
provider = MyProvider()
agent = AgentLoop(provider)
```

### Add a New Store

```python
# 1. Implement Store interface
class MyStore(Store):
    def get(self, key):
        # Fetch from your DB
        pass
    
    def set(self, key, value, ttl):
        # Save to your DB
        pass
    
    # ... other methods

# 2. Use it
store = MyStore()
agent = AgentLoop(provider, store=store)
```

---

**Next:** See `PROJECT_PLAN.md` for detailed implementation roadmap.
