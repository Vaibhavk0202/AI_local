# Phase 3: Context Management ✅

## Overview

Phase 3 adds intelligent context management to the AI agent:

1. **AGENTS.md Configuration** - Define agent behavior in a simple file
2. **History Trimming** - Automatically manage conversation length
3. **Token Management** - Stay within context limits

---

## Features

### 1. AGENTS.md Configuration

**What it does:**
- Configure agent behavior without changing code
- Define system prompts, rules, and available tools
- Set temperature and token limits
- Specify tasks to execute

**Format:**
```markdown
# Agent Configuration

## System Prompt
You are an expert Python developer...

## Rules
- Write type hints for all functions
- Follow PEP 8 style guide
- Write tests with pytest

## Tools
- read_file
- write_file
- run_command

## Task
Build a REST API for user management.

## Settings
temperature: 0.7
max_tokens: 4096
```

**Benefits:**
- **Reusable configurations** - Save per-project configs
- **Consistent behavior** - Same rules across sessions
- **Easy customization** - Edit text file, no code changes
- **Team sharing** - Commit AGENTS.md to repo

---

### 2. History Trimming

**What it does:**
- Automatically trims conversation when too long
- Keeps first messages (system prompt, task)
- Keeps last messages (recent context)
- Drops or compresses middle messages

**Strategy:**
```
[System Prompt]        ← Always keep
[Task]                 ← Always keep
[Message 1]            
[Message 2]            
...                    ← Trim these
[Message N-2]          
[Message N-1]          ← Always keep (recent)
[Message N]            ← Always keep (current)
```

**Why it matters:**
- **Long conversations** - Multi-step tasks generate many messages
- **Context limits** - LLMs have token limits (Gemini: ~1M, practical: ~8K)
- **Cost control** - Fewer tokens = lower API costs
- **Performance** - Shorter context = faster responses

**Example:**
```
Original: 50 messages, 15,000 tokens
Trimmed:  12 messages,  3,500 tokens
```

---

### 3. Token Management

**What it does:**
- Counts tokens in conversation history
- Shows token usage in CLI output
- Triggers trimming when approaching limit
- Estimates tokens (4 chars ≈ 1 token)

**Display:**
```
Iteration 5/10
History: 25 messages, ~6,842 tokens
=================================================================
```

**Features:**
- **Budget aware** - Set `--max-history-tokens` limit
- **Automatic trimming** - Triggers when exceeded
- **Transparent** - See token usage in real-time

---

## Installation

No new dependencies! Phase 3 uses only standard Python libraries.

---

## Usage

### Basic Usage

**Without AGENTS.md:**
```bash
python -m agent.cli "your task here"
```
Uses default configuration.

**With AGENTS.md:**
```bash
# Create AGENTS.md in your project
python -m agent.cli "your task"
```
Automatically loads AGENTS.md from current directory.

**Custom config file:**
```bash
python -m agent.cli --agents-file my-config.md "your task"
```

**Use task from AGENTS.md:**
```bash
# AGENTS.md contains ## Task section
python -m agent.cli
```
Agent uses task from configuration.

---

### Creating AGENTS.md

**Copy the example:**
```bash
cp AGENTS.example.md AGENTS.md
# Edit AGENTS.md for your project
```

**Minimal example:**
```markdown
# Agent Configuration

## System Prompt
You are a Python expert who writes clean, tested code.

## Rules
- Write docstrings
- Follow PEP 8
```

**Full example:**
```markdown
# Agent Configuration

## System Prompt
You are an expert full-stack developer building a production SaaS application.
You prioritize security, scalability, and user experience.

## Rules
- Write comprehensive tests (aim for 80%+ coverage)
- Use type hints for all function signatures
- Handle errors gracefully with try-except
- Validate all user inputs
- Never use eval() or exec()
- Write security-conscious code (SQL injection, XSS, etc.)
- Document complex logic with comments
- Keep functions small and focused
- Use meaningful variable names
- Prefer composition over inheritance

## Tools
- read_file
- write_file
- list_files
- run_command

## Task
Build a user authentication system with:
- User registration with email validation
- Login with JWT tokens
- Password reset flow
- Role-based access control
- Comprehensive tests

## Settings
temperature: 0.7
max_tokens: 4096
```

---

## Configuration Options

### System Prompt
```markdown
## System Prompt
Your custom system prompt here...
```
- Defines agent's role and expertise
- Sets tone and style
- Can be multi-paragraph

### Rules
```markdown
## Rules
- Rule 1
- Rule 2
- Rule 3
```
- Bullet-point list
- Each rule on its own line
- Agent will follow these guidelines

### Tools
```markdown
## Tools
- read_file
- write_file
- run_command
```
- Lists available tools
- Currently informational
- Future: Can restrict tool access

### Task
```markdown
## Task
Your task description...
```
- Optional task to execute
- Used if no task provided via CLI
- Can be multi-paragraph

### Settings
```markdown
## Settings
temperature: 0.7
max_tokens: 4096
```
- `temperature`: 0.0-1.0 (creativity vs consistency)
  - 0.0: Very consistent, deterministic
  - 0.5: Balanced
  - 1.0: Very creative, random
- `max_tokens`: Maximum response length
  - Typical: 2000-4096
  - Short tasks: 1000-2000
  - Long tasks: 4096-8000

---

## Examples

### Example 1: Python Project

**AGENTS.md:**
```markdown
# Python Development Agent

## System Prompt
You are a senior Python developer following modern best practices.

## Rules
- Use Python 3.11+ features
- Write type hints (use typing module)
- Docstrings in Google style
- Tests with pytest
- Format with black
- Lint with ruff
- 100-character line length

## Task
Build a command-line tool for data processing.

## Settings
temperature: 0.5
max_tokens: 3000
```

**Usage:**
```bash
python -m agent.cli  # Uses task from AGENTS.md
```

---

### Example 2: Web Development

**AGENTS.md:**
```markdown
# Full-Stack Web Agent

## System Prompt
You are an expert full-stack developer building modern web applications.
You use React for frontend and FastAPI for backend.

## Rules
- Use React hooks (no class components)
- TypeScript for type safety
- Tailwind CSS for styling
- FastAPI with Pydantic models
- PostgreSQL for database
- Write E2E tests with Playwright
- API documentation with OpenAPI

## Task
Create a task management web app with real-time updates.

## Settings
temperature: 0.6
max_tokens: 4096
```

---

### Example 3: Data Science

**AGENTS.md:**
```markdown
# Data Science Agent

## System Prompt
You are a data scientist expert in Python, pandas, and machine learning.
You write production-quality ML code with proper validation and monitoring.

## Rules
- Use pandas for data manipulation
- Scikit-learn for ML models
- Cross-validation for model evaluation
- Document data assumptions
- Handle missing data explicitly
- Plot visualizations with matplotlib
- Write reproducible notebooks

## Task
Analyze the sales data and build a predictive model.

## Settings
temperature: 0.4
max_tokens: 5000
```

---

## Token Management Details

### Token Counting

**Estimation formula:**
```
tokens ≈ characters / 4
```

**Example:**
- Text: "Hello, world!"
- Length: 13 characters
- Tokens: ~3 tokens

**Actual counts (Gemini):**
- ASCII text: ~4 chars/token
- Code: ~3 chars/token
- JSON: ~2.5 chars/token

### History Trimming Parameters

**Default settings:**
```python
max_history_tokens = 8000  # Trigger trimming
keep_first = 2             # Keep first 2 messages
keep_last = 4              # Keep last 4 messages
```

**Customize:**
```bash
python -m agent.cli --max-history-tokens 10000 "task"
```

**What gets trimmed:**
```
Before (50 messages, 15,000 tokens):
├─ System prompt (keep)
├─ Task (keep)
├─ Message 3
├─ Message 4
├─ ...
├─ Message 48 (drop all these)
├─ Message 49 (keep - recent)
└─ Message 50 (keep - recent)

After (8 messages, 4,000 tokens):
├─ System prompt
├─ Task
├─ [38 messages trimmed]
├─ Message 47
├─ Message 48
├─ Message 49
└─ Message 50
```

---

## Advanced Usage

### Programmatic Access

```python
from agent.core.context import ContextManager, AgentConfig

# Create config
config = AgentConfig(
    system_prompt="You are a helpful assistant.",
    rules=["Be concise", "Be accurate"],
    tools=["read_file", "write_file"],
    temperature=0.7,
    max_tokens=2000
)

# Initialize context manager
cm = ContextManager(agents_file="my-config.md")

# Build system prompt
prompt = cm.build_system_prompt()

# Trim history
trimmed = cm.trim_history(messages)

# Count tokens
tokens = cm._count_tokens(messages)
```

### Custom Token Counting

```python
from agent.core.context import TokenCounter

# Count text
tokens = TokenCounter.count("Hello, world!")

# Count messages
from agent.models.base import ChatMessage

messages = [
    ChatMessage(role="system", content="You are helpful."),
    ChatMessage(role="user", content="Hello!")
]

total = TokenCounter.count_messages(messages)
print(f"Total tokens: {total}")
```

### Save/Load Config

```python
from agent.core.context import ContextManager

# Load
cm = ContextManager(agents_file="project_a.md")

# Modify
cm.config.temperature = 0.8
cm.config.rules.append("New rule")

# Save
cm.save_config("project_a_updated.md")
```

---

## Comparison

### Without Phase 3

```bash
$ python -m agent.cli "build a REST API"

# Hard-coded system prompt
# No configuration
# History grows unbounded
# May hit token limits and crash
# No token visibility
```

### With Phase 3

```bash
$ python -m agent.cli

# Loads AGENTS.md configuration
# Custom system prompt and rules
# History auto-trimmed at 8K tokens
# Shows token usage: "History: 25 messages, ~6,842 tokens"
# Never crashes from token limits
# Reusable configuration
```

---

## Best Practices

### 1. Project-Specific Configs

Create AGENTS.md per project:
```
my-project/
├── AGENTS.md           # Project-specific config
├── src/
└── tests/
```

Commit to version control:
```bash
git add AGENTS.md
git commit -m "Add agent configuration"
```

### 2. Clear System Prompts

**❌ Bad:**
```markdown
## System Prompt
You are helpful.
```

**✅ Good:**
```markdown
## System Prompt
You are an expert Python backend developer specializing in
FastAPI and PostgreSQL. You write production-ready code with
comprehensive error handling, logging, and tests.
```

### 3. Specific Rules

**❌ Vague:**
```markdown
## Rules
- Write good code
- Be careful
```

**✅ Specific:**
```markdown
## Rules
- Use type hints for all function parameters and return values
- Write docstrings in Google style
- Handle all exceptions explicitly (no bare except)
- Validate user inputs before processing
- Use parameterized SQL queries (never string concatenation)
```

### 4. Token Budget Management

**For short tasks:**
```markdown
## Settings
temperature: 0.5
max_tokens: 2000
```

**For long, complex tasks:**
```markdown
## Settings
temperature: 0.7
max_tokens: 6000
```

Adjust `--max-history-tokens` based on task complexity:
- Simple: 4000-6000
- Medium: 6000-10000
- Complex: 10000-15000

---

## Troubleshooting

### "No task provided"

**Problem:** Agent says "No task provided and no task found in AGENTS.md"

**Solution:**
```bash
# Either provide task via CLI:
python -m agent.cli "your task"

# Or add to AGENTS.md:
## Task
Your task here...
```

### "History trimming too aggressive"

**Problem:** Agent loses context mid-task

**Solution:** Increase token limit:
```bash
python -m agent.cli --max-history-tokens 15000 "task"
```

### "AGENTS.md not loading"

**Problem:** Config file not found

**Solution:**
```bash
# Check file exists
ls AGENTS.md

# Or specify path:
python -m agent.cli --agents-file path/to/AGENTS.md "task"
```

### "Token count seems wrong"

**Problem:** Estimation is rough (~4 chars/token)

**Solution:** This is normal. For exact counts, would need tiktoken library.
The estimation is good enough for triggering trimming.

---

## What's Next?

**Phase 3 Complete!** ✅

**Next: Phase 4 - KeyLens Redis Integration**
- Session state persistence
- LLM prompt caching
- Tool result caching
- Background job queue

See `PROJECT_PLAN.md` for details.

---

## Key Files

```
c:\VAIBHAV\AI\
├── agent/
│   └── core/
│       └── context.py          # Context manager ✨ NEW
├── AGENTS.example.md            # Example config ✨ NEW
├── test_phase3.py               # Phase 3 tests ✨ NEW
└── PHASE3_README.md             # This file ✨ NEW
```

---

## Summary

Phase 3 makes the agent **smarter and more configurable**:

✅ **AGENTS.md** - Configure behavior without code changes  
✅ **History Trimming** - Never hit token limits  
✅ **Token Management** - Transparent usage tracking  

**You can now customize the agent for each project!**

```bash
# Create project config
cp AGENTS.example.md AGENTS.md
# Edit for your needs
# Run agent
python -m agent.cli
```
