# AI Agent

An autonomous AI agent powered by LLMs (Gemini 2.0 Flash, Claude) that can read files, write code, run commands, and complete complex tasks.

## Architecture

```
agent/
├── cli.py                # Terminal UI, entry point
├── core/
│   ├── loop.py           # Main agent loop (think-act-repeat)
│   ├── context.py        # AGENTS.md loader, history trimming [Phase 3]
│   └── permissions.py    # Allow/ask/deny rules [Phase 2]
├── models/
│   ├── base.py           # Provider interface
│   ├── gemini.py         # Gemini 2.0 Flash adapter ✅
│   └── claude.py         # Claude adapter [Phase 6]
├── tools/
│   ├── registry.py       # JSON Schema tool definitions
│   ├── files.py          # Read, write, list files ✅
│   ├── shell.py          # Shell commands (unsafe for now) ✅
│   ├── worktree.py       # Git worktree per task [Phase 2]
│   └── mcp_client.py     # MCP SDK client [Phase 5]
├── store/
│   ├── base.py           # Store interface [Phase 4]
│   ├── redis_store.py    # KeyLens Redis integration [Phase 4]
│   └── memory_store.py   # In-memory fallback [Phase 4]
├── telemetry.py          # OpenTelemetry tracing [Phase 6]
└── evals/                # Test suite [Phase 6]
```

## Phase 1: MVP (Current) ✅

**Status:** Complete  
**Features:**
- ✅ Gemini 2.0 Flash provider
- ✅ Agent loop (think-act-repeat)
- ✅ Tools: `read_file`, `write_file`, `list_files`, `run_command`
- ✅ CLI interface

## Phase 2: Safety & Isolation ✅

**Status:** Complete  
**Features:**
- ✅ Permission system (allow/ask/deny)
- ✅ Sandboxed command execution
- ✅ Git worktree isolation
- ✅ User confirmation for risky operations

**See:** `PHASE2_README.md` for full documentation

## Phase 3: Context Management ✅

**Status:** Complete  
**Features:**
- ✅ AGENTS.md configuration format
- ✅ Automatic history trimming
- ✅ Token counting and management
- ✅ Configurable system prompts and rules

**See:** `PHASE3_README.md` for full documentation

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure API keys

```bash
# Copy the example env file
cp .env.example .env

# Edit .env and add your Gemini API key
# Get it from: https://aistudio.google.com/app/apikey
```

Your `.env` should look like:
```
GEMINI_API_KEY=your_actual_key_here
```

### 3. Run the agent

```bash
# Simple task
python -m agent.cli "read the README.md file"

# Complex task
python -m agent.cli "create a new Python file called hello.py that prints 'Hello, World!'"

# Interactive mode (no argument)
python -m agent.cli
```

## Usage Examples

```bash
# Read a file
python -m agent.cli "read the requirements.txt file"

# List files
python -m agent.cli "list all Python files in the agent directory"

# Write code
python -m agent.cli "create a simple calculator.py with add, subtract, multiply, divide functions"

# Run tests
python -m agent.cli "run the tests in tests/ and show me the results"

# Debug
python -m agent.cli "find why test_parser.py is failing and fix it"
```

## Options

```bash
--model TEXT           Model provider (default: gemini)
--max-iterations INT   Maximum agent iterations (default: 10)
--workspace PATH       Workspace directory (default: current)
```

## How It Works

1. **User gives a task** → "Fix the failing test in test_parser.py"
2. **Agent loads context** → System prompt, task, available tools
3. **Agent thinks** → Calls Gemini with tools=\[read_file, run_command, ...\]
4. **Agent acts** → Gemini returns tool calls: `read_file(path="test_parser.py")`
5. **Tools execute** → File contents returned
6. **Agent loops** → Gemini analyzes, decides to run the test
7. **More tool calls** → `run_command(command="pytest test_parser.py")`
8. **Agent fixes** → Writes corrected code with `write_file(...)`
9. **Final answer** → "Fixed the test. The issue was X."

## Development

### Project Structure

- **models/** - LLM provider adapters (swappable, never imported directly by core)
- **tools/** - Agent capabilities (file ops, shell, git, MCP)
- **core/** - Agent loop, context, permissions
- **store/** - Session state, caching (Redis via KeyLens)

### Design Principles

1. **Core never imports concrete implementations** - only interfaces
2. **Provider swap = one line change** in loop.py
3. **Store swap = one line change** in loop.py
4. **Tools are sandboxed** (Phase 2+)
5. **Everything is traced** (Phase 6)

## Roadmap

- [x] **Phase 1:** MVP agent loop + Gemini + basic tools
- [ ] **Phase 2:** Sandbox, permissions, git worktrees
- [ ] **Phase 3:** Context management (AGENTS.md, history trimming)
- [ ] **Phase 4:** Redis integration (KeyLens) for state & caching
- [ ] **Phase 5:** MCP client for external tools (GitHub, DBs, docs)
- [ ] **Phase 6:** Tracing, evals, Claude adapter

## Safety Notes

✅ **Phase 2 NOW HAS SAFETY:**
- ✅ Permission system gates all operations
- ✅ Commands run in sandbox
- ✅ Git worktrees isolate changes
- ✅ User approval for risky operations

**Default behavior:**
```bash
# Permissions and sandbox enabled by default
python -m agent.cli "your task"

# With worktree isolation (requires git repo)
python -m agent.cli --enable-worktree "your task"
```

**See `PHASE2_README.md` for complete safety documentation.**

## Redis Integration (Phase 4)

This agent will use your [KeyLens](https://github.com/Vaibhavk0202/KeyLens) Redis implementation for:
- Session state persistence
- LLM prompt caching
- Tool result caching
- Background job queue

## License

MIT
