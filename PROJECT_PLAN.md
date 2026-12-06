# AI Agent - Full Implementation Plan

## Overview

Building an autonomous AI agent with:
- **LLM providers:** Gemini (now), Claude (later)
- **Tools:** File ops, shell, git worktrees, MCP
- **Storage:** KeyLens Redis for state & caching
- **Safety:** Sandboxing, permissions, tracing

---

## Phase 1: Core Agent Loop (MVP) ✅ COMPLETE

**Goal:** Get a basic agent that can read files and run commands.

### Deliverables
- [x] `models/base.py` - Provider interface
- [x] `models/gemini.py` - Gemini 2.0 Flash implementation
- [x] `tools/registry.py` - Tool registry with JSON Schema
- [x] `tools/files.py` - read_file, write_file, list_files
- [x] `tools/shell.py` - run_command (unsafe for now)
- [x] `core/loop.py` - Main agent loop
- [x] `cli.py` - Terminal interface
- [x] `.env.example` - Environment template
- [x] `README.md` - Documentation
- [x] `requirements.txt` - Dependencies

### Test
```bash
python -m agent.cli "read the README.md file"
```

**Status:** ✅ Ready to test after `pip install -r requirements.txt` and setting `GEMINI_API_KEY`

---

## Phase 2: Safety & Isolation (Week 1-2)

**Goal:** Add sandbox, permissions, git worktrees before the agent can cause damage.

### Tasks

#### 2.1 Permissions System
- [ ] Create `core/permissions.py`
  - Rule engine: `allow`, `ask`, `deny` patterns
  - File path rules (e.g., deny `/etc/*`, ask `~/.ssh/*`)
  - Command rules (e.g., deny `rm -rf /`, ask `git push`)
  - Pattern matching (glob, regex)
- [ ] Integrate with `core/loop.py`
  - Check permission before every tool execution
  - Prompt user for confirmation on `ask` rules
  - Block execution on `deny` rules
- [ ] Add default ruleset in `permissions.yaml`

#### 2.2 Sandbox Environment
- [ ] Create `tools/sandbox.py`
  - Option A: Docker container per task
  - Option B: Python subprocess with limited permissions
  - Option C: Firejail or similar (Linux only)
- [ ] Update `tools/shell.py` to run inside sandbox
- [ ] Add timeout enforcement
- [ ] Add resource limits (CPU, memory)

#### 2.3 Git Worktrees
- [ ] Create `tools/worktree.py`
  - Create git worktree per task
  - Isolate changes from main branch
  - Easy rollback on failure
  - Generate diff for review
- [ ] Integrate with `core/loop.py`
  - Create worktree at task start
  - Run all file operations in worktree
  - Show diff at task completion

### Test
```bash
# Should ask permission
python -m agent.cli "delete all files in /tmp"

# Should deny
python -m agent.cli "rm -rf /"

# Should work in isolated worktree
python -m agent.cli "refactor src/parser.py"
```

**Deliverables:**
- `core/permissions.py`
- `tools/sandbox.py`
- `tools/worktree.py`
- `permissions.yaml` (default rules)
- Updated `README.md` with safety docs

---

## Phase 3: Context Management (Week 3)

**Goal:** Load AGENTS.md config, trim history, maintain conversation state.

### Tasks

#### 3.1 AGENTS.md Format Design
- [ ] Design AGENTS.md schema:
  ```markdown
  # Agent Configuration
  
  ## System Prompt
  You are an expert Python developer...
  
  ## Rules
  - Always write tests for new features
  - Follow PEP 8 style guide
  - Use type hints
  
  ## Tools
  - read_file
  - write_file
  - run_command
  - pytest
  ```

#### 3.2 Context Loader
- [ ] Create `core/context.py`
  - Load AGENTS.md from workspace
  - Parse sections (system prompt, rules, tools)
  - Inject into conversation history
  - Validate structure

#### 3.3 History Trimming
- [ ] Implement token counting
- [ ] Add sliding window strategy
  - Keep first N messages (system prompt, task)
  - Keep last N messages (recent context)
  - Summarize middle messages
- [ ] Add compression for long tool outputs
- [ ] Add importance scoring (keep critical messages)

#### 3.4 Integration
- [ ] Update `core/loop.py` to use context manager
- [ ] Add `--agents-file` CLI option
- [ ] Add automatic AGENTS.md detection

### Test
```bash
# Create AGENTS.md with specific rules
python -m agent.cli --agents-file AGENTS.md "build a REST API"
```

**Deliverables:**
- `core/context.py`
- Example `AGENTS.md` files
- History trimming algorithm
- Updated README

---

## Phase 4: Redis Integration (Week 4)

**Goal:** Use your KeyLens Redis for session state and caching.

### Tasks

#### 4.1 Store Interface
- [ ] Create `store/base.py`
  - Abstract `Store` interface
  - Methods: `get`, `set`, `delete`, `exists`
  - Session methods: `get_session`, `save_session`
  - Cache methods: `cache_llm_call`, `get_cached_llm_call`

#### 4.2 Memory Store (Fallback)
- [ ] Create `store/memory_store.py`
  - In-memory dictionary
  - Used for testing
  - No persistence

#### 4.3 Redis Store (KeyLens)
- [ ] Clone/integrate your KeyLens Redis
- [ ] Create `store/redis_store.py`
  - Connect to KeyLens
  - Implement Store interface
  - Add connection pooling
  - Add error handling (fallback to memory)
- [ ] Add connection config to `.env`:
  ```
  REDIS_HOST=localhost
  REDIS_PORT=6379
  ```

#### 4.4 Session Persistence
- [ ] Save conversation history to Redis
- [ ] Save task state (current iteration, tool calls)
- [ ] Add `--resume` flag to continue previous session
- [ ] Add session ID generation

#### 4.5 LLM Caching
- [ ] Hash LLM prompts (messages + tools + params)
- [ ] Cache responses in Redis
- [ ] Add TTL (time-to-live) for cache entries
- [ ] Add cache hit/miss metrics

#### 4.6 Integration
- [ ] Update `core/loop.py` to use Store
- [ ] Add `--store` CLI option (redis, memory)
- [ ] Add cache statistics to output

### Test
```bash
# First run - should hit LLM
python -m agent.cli "explain what this project does"

# Second run - should use cache
python -m agent.cli "explain what this project does"

# Resume previous session
python -m agent.cli --resume last "continue where we left off"
```

**Deliverables:**
- `store/base.py`
- `store/memory_store.py`
- `store/redis_store.py`
- KeyLens integration
- Session persistence
- LLM caching
- Updated README

---

## Phase 5: MCP Client (Week 5)

**Goal:** Add Model Context Protocol for external tools (GitHub, DBs, docs).

### Tasks

#### 5.1 MCP Client Implementation
- [ ] Install MCP SDK: `pip install mcp`
- [ ] Create `tools/mcp_client.py`
  - Connect to MCP servers
  - Discover available tools
  - Call MCP tools
  - Handle errors

#### 5.2 MCP Server Setup
- [ ] Set up GitHub MCP server (first example)
- [ ] Add MCP config to `.env`:
  ```
  MCP_GITHUB_TOKEN=ghp_...
  ```
- [ ] Test connection and tool discovery

#### 5.3 Dynamic Tool Registration
- [ ] Update `tools/registry.py`
  - Add MCP tools dynamically at runtime
  - Convert MCP schemas to our format
  - Route tool calls to MCP servers
- [ ] Add MCP tool namespace (e.g., `github:list_repos`)

#### 5.4 Additional MCP Servers
- [ ] Add database MCP server (Postgres/MySQL)
- [ ] Add documentation MCP server (search docs)
- [ ] Add web search MCP server

#### 5.5 Integration
- [ ] Update `core/loop.py` to load MCP tools
- [ ] Add `--mcp-servers` CLI option
- [ ] Add MCP tool filtering

### Test
```bash
# GitHub operations
python -m agent.cli "list my GitHub repositories"
python -m agent.cli "create a new repo called 'test-agent'"

# Database operations
python -m agent.cli "show me the schema of the users table"

# Documentation search
python -m agent.cli "how do I use asyncio in Python?"
```

**Deliverables:**
- `tools/mcp_client.py`
- MCP server configs
- GitHub integration
- Database integration
- Updated README

---

## Phase 6: Observability & Evals (Week 6)

**Goal:** Add tracing and evaluation suite to measure quality.

### Tasks

#### 6.1 Telemetry Setup
- [ ] Install OpenTelemetry: `pip install opentelemetry-api opentelemetry-sdk`
- [ ] Create `telemetry.py`
  - Span creation for each loop iteration
  - Tool execution tracing
  - LLM call tracing
  - Error tracking
- [ ] Add Jaeger or Zipkin exporter
- [ ] Add metrics (iteration count, tool usage, cache hits)

#### 6.2 Evaluation Suite
- [ ] Create `evals/` directory structure:
  ```
  evals/
  ├── test_basic.py          # Simple file ops
  ├── test_code_edit.py      # Code modifications
  ├── test_debugging.py      # Bug fixes
  ├── test_git.py            # Git operations
  └── test_complex.py        # Multi-step tasks
  ```

#### 6.3 Eval Test Cases
- [ ] **Basic (5 tests):**
  - Read a file
  - Write a file
  - List files matching pattern
  - Run a command
  - Search for text in files

- [ ] **Code Edit (5 tests):**
  - Add a function to a module
  - Rename a variable
  - Fix a syntax error
  - Refactor a function
  - Add type hints

- [ ] **Debugging (5 tests):**
  - Fix a failing unit test
  - Debug a runtime error
  - Find and fix a logic bug
  - Add error handling
  - Optimize slow code

- [ ] **Git (3 tests):**
  - Create a branch
  - Commit changes
  - Generate a diff

- [ ] **Complex (5 tests):**
  - Build a simple CLI tool
  - Create a REST API endpoint
  - Write tests for existing code
  - Migrate code to new structure
  - Generate documentation

#### 6.4 Claude Provider
- [ ] Create `models/claude.py`
  - Copy structure from `gemini.py`
  - Adapt to Anthropic API
  - Handle tool calling format differences
- [ ] Update `cli.py` to support `--model claude`

#### 6.5 Benchmarking
- [ ] Run all evals on Gemini
- [ ] Run all evals on Claude
- [ ] Generate comparison report:
  - Pass rate
  - Average iterations
  - Token usage
  - Cost per task
  - Cache hit rate

### Test
```bash
# Run all evals
pytest evals/ -v

# Run with Gemini
pytest evals/ --model gemini

# Run with Claude
pytest evals/ --model claude

# Generate benchmark report
python -m agent.benchmark --models gemini,claude --output report.md
```

**Deliverables:**
- `telemetry.py`
- Complete eval suite (20+ tests)
- `models/claude.py`
- Benchmark report
- Updated README

---

## Phase 7: Polish & Production (Week 7)

**Goal:** Production-ready features and documentation.

### Tasks

#### 7.1 CLI Improvements
- [ ] Add interactive mode
- [ ] Add progress indicators
- [ ] Add colored output (rich)
- [ ] Add `--verbose` and `--quiet` modes
- [ ] Add `--dry-run` mode (show what would happen)
- [ ] Add `--resume <session-id>` flag
- [ ] Add `--task <name>` from AGENTS.md

#### 7.2 Error Handling
- [ ] Graceful degradation on API errors
- [ ] Retry logic with exponential backoff
- [ ] Better error messages
- [ ] Stack trace only in verbose mode

#### 7.3 Configuration Files
- [ ] Create `agent.yaml` for defaults:
  ```yaml
  model: gemini
  max_iterations: 10
  temperature: 0.7
  store: redis
  mcp_servers:
    - github
    - database
  ```
- [ ] Add `--config` CLI option

#### 7.4 Documentation
- [ ] Architecture guide
- [ ] API reference
- [ ] Tool development guide
- [ ] MCP integration guide
- [ ] Redis integration guide
- [ ] Troubleshooting guide
- [ ] Video tutorial

#### 7.5 Packaging
- [ ] Publish to PyPI
- [ ] Add `pip install ai-agent`
- [ ] Add Docker image
- [ ] Add GitHub Actions CI/CD

### Test
```bash
# Should be this simple
pip install ai-agent
agent "build me a calculator"
```

**Deliverables:**
- Production-ready CLI
- Complete documentation
- PyPI package
- Docker image
- CI/CD pipeline

---

## Success Criteria

### Phase 1 (MVP)
- ✅ Can read files
- ✅ Can write files
- ✅ Can run commands
- ✅ Basic agent loop works

### Phase 2 (Safety)
- [ ] Dangerous operations blocked
- [ ] Sensitive operations ask permission
- [ ] All operations sandboxed
- [ ] Git worktrees isolate changes

### Phase 3 (Context)
- [ ] AGENTS.md loaded correctly
- [ ] History trimming prevents token overflow
- [ ] Task context maintained across iterations

### Phase 4 (Redis)
- [ ] Sessions persist across runs
- [ ] LLM cache reduces API calls by 50%+
- [ ] KeyLens integration stable

### Phase 5 (MCP)
- [ ] Can list GitHub repos
- [ ] Can query databases
- [ ] Can search documentation
- [ ] Dynamic tool discovery works

### Phase 6 (Evals)
- [ ] 80%+ pass rate on eval suite
- [ ] Clear comparison between Gemini and Claude
- [ ] All operations traced
- [ ] Performance metrics available

### Phase 7 (Production)
- [ ] One-command installation
- [ ] Complete documentation
- [ ] Ready for public use

---

## Timeline

| Phase | Duration | Status |
|-------|----------|--------|
| Phase 1: MVP | 1 day | ✅ Done |
| Phase 2: Safety | 1-2 weeks | 🔜 Next |
| Phase 3: Context | 1 week | ⏳ |
| Phase 4: Redis | 1 week | ⏳ |
| Phase 5: MCP | 1 week | ⏳ |
| Phase 6: Evals | 1 week | ⏳ |
| Phase 7: Polish | 1 week | ⏳ |
| **Total** | **6-7 weeks** | |

---

## Questions & Decisions

### Sandbox Approach
- **Option A:** Docker (best isolation, requires Docker)
- **Option B:** Subprocess (lighter, less isolation)
- **Decision:** Start with subprocess, add Docker later

### Redis Integration
- **Option A:** Use standard Redis client
- **Option B:** Use your KeyLens directly
- **Decision:** Use KeyLens to test your implementation

### MCP Servers Priority
1. GitHub (most useful)
2. Database (for data tasks)
3. Web search (for research)
4. Documentation (for learning)

---

## Notes

- The agent core NEVER imports concrete implementations (only interfaces)
- Provider swap = one line change in loop.py
- Store swap = one line change in loop.py
- All design decisions prioritize swappability and testability
- Each phase is independently testable
- Can deploy after Phase 2 with safety measures in place

---

## Current Status

**Phase 1:** ✅ Complete and ready to test

**Next Step:** Install dependencies and test the MVP:
```bash
pip install -r requirements.txt
cp .env.example .env
# Add your GEMINI_API_KEY to .env
python test_agent.py
```
