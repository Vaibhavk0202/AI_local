# AI Agent - Usage Examples

## Basic Usage

### Reading Files

```bash
# Read a single file
python -m agent.cli "read the README.md file"

# Read specific lines
python -m agent.cli "read lines 10-20 from requirements.txt"

# Read multiple files
python -m agent.cli "read all Python files in the agent/models directory"
```

### Writing Files

```bash
# Create a new file
python -m agent.cli "create a file called hello.py that prints Hello World"

# Modify existing file
python -m agent.cli "add a function called 'add' to calculator.py that adds two numbers"

# Generate from template
python -m agent.cli "create a FastAPI app with a /health endpoint"
```

### Running Commands

```bash
# Run tests
python -m agent.cli "run all pytest tests and show me the results"

# Check dependencies
python -m agent.cli "show me which packages are outdated"

# Git operations
python -m agent.cli "create a new git branch called feature/new-api"
```

---

## Debugging & Fixing

### Fix Failing Tests

```bash
python -m agent.cli "test_parser.py is failing, debug it and fix the issue"
```

**What the agent does:**
1. Reads `test_parser.py`
2. Runs the test with `pytest test_parser.py -v`
3. Analyzes the error
4. Reads the source code being tested
5. Identifies the bug
6. Fixes the code
7. Re-runs the test to confirm

### Find and Fix Bugs

```bash
python -m agent.cli "users are reporting that the login function doesn't work with special characters in passwords"
```

**What the agent does:**
1. Finds the login function
2. Reads related test files
3. Creates a test case for special characters
4. Runs the test (it fails)
5. Fixes the validation logic
6. Re-runs the test (it passes)

---

## Code Generation

### Create a Module

```bash
python -m agent.cli "create a new module called 'validators.py' with email and phone validators"
```

**Result:** `validators.py`
```python
import re
from typing import Optional

def validate_email(email: str) -> bool:
    """Validate email address format."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))

def validate_phone(phone: str, country_code: str = "US") -> bool:
    """Validate phone number format."""
    # Remove common formatting characters
    cleaned = re.sub(r'[\s\-\(\)]', '', phone)
    
    if country_code == "US":
        # US: 10 digits
        return bool(re.match(r'^\d{10}$', cleaned))
    else:
        # International: 7-15 digits
        return bool(re.match(r'^\d{7,15}$', cleaned))
```

### Generate Tests

```bash
python -m agent.cli "write pytest tests for validators.py"
```

**Result:** `test_validators.py`
```python
import pytest
from validators import validate_email, validate_phone

class TestEmailValidator:
    def test_valid_emails(self):
        assert validate_email("user@example.com")
        assert validate_email("test.user+tag@domain.co.uk")
    
    def test_invalid_emails(self):
        assert not validate_email("invalid")
        assert not validate_email("@example.com")
        assert not validate_email("user@.com")

class TestPhoneValidator:
    def test_valid_us_phones(self):
        assert validate_phone("1234567890")
        assert validate_phone("123-456-7890")
        assert validate_phone("(123) 456-7890")
    
    def test_invalid_phones(self):
        assert not validate_phone("123")
        assert not validate_phone("abcdefghij")
```

---

## Refactoring

### Extract Function

```bash
python -m agent.cli "refactor process_data() in utils.py - it's too long, extract helper functions"
```

### Add Type Hints

```bash
python -m agent.cli "add type hints to all functions in parser.py"
```

### Improve Error Handling

```bash
python -m agent.cli "add proper error handling to database.py with custom exceptions"
```

---

## Complex Multi-Step Tasks

### Build a REST API

```bash
python -m agent.cli "create a FastAPI app with CRUD endpoints for a Todo model (title, description, completed)"
```

**What the agent does:**
1. Creates `main.py` with FastAPI setup
2. Creates `models.py` with Todo model
3. Creates `crud.py` with database operations
4. Creates `api.py` with REST endpoints
5. Creates `requirements.txt` with dependencies
6. Creates `README.md` with API docs

### Migrate Database Schema

```bash
python -m agent.cli "migrate the User model to add a 'role' field with default 'user'"
```

**What the agent does:**
1. Reads current `models/user.py`
2. Adds `role` field to User model
3. Creates Alembic migration
4. Updates tests
5. Updates documentation

### Add Feature End-to-End

```bash
python -m agent.cli "add a password reset feature with email verification"
```

**What the agent does:**
1. Creates `services/password_reset.py`
2. Adds reset endpoint to `api/auth.py`
3. Creates email template
4. Writes unit tests
5. Writes integration tests
6. Updates API documentation

---

## Real-World Scenarios

### Scenario 1: New Developer Onboarding

```bash
# Generate development setup
python -m agent.cli "create a dev setup script that installs dependencies, sets up .env, and runs migrations"

# Generate documentation
python -m agent.cli "write a CONTRIBUTING.md with setup instructions, code style guide, and PR process"
```

### Scenario 2: Bug Report from User

```bash
# User reports: "The app crashes when I upload a file larger than 5MB"
python -m agent.cli "users report crashes with files >5MB, investigate upload.py and fix it"
```

### Scenario 3: Performance Optimization

```bash
python -m agent.cli "analyze the performance of get_user_posts() and optimize it"
```

**What the agent does:**
1. Reads the function
2. Identifies N+1 query problem
3. Adds `select_related()` to query
4. Writes benchmark test
5. Confirms improvement

### Scenario 4: Security Audit

```bash
python -m agent.cli "audit auth.py for security issues and fix them"
```

**What the agent does:**
1. Checks for SQL injection vulnerabilities
2. Checks for XSS vulnerabilities
3. Checks password hashing
4. Checks token validation
5. Applies fixes
6. Adds security tests

---

## Advanced Usage

### With Custom System Prompt

```bash
python -m agent.cli --agents-file AGENTS.md "implement the user authentication feature"
```

**AGENTS.md:**
```markdown
# Project: E-commerce API

## System Prompt
You are a senior backend engineer working on an e-commerce platform.
Follow REST best practices and write secure, tested code.

## Rules
- Always use type hints
- Write docstrings for all functions
- Write tests for new features
- Follow PEP 8
- Use async/await for I/O operations

## Tech Stack
- Python 3.11
- FastAPI
- PostgreSQL
- Redis
- pytest
```

### With Multiple Tools

```bash
# The agent will chain multiple tools
python -m agent.cli "find all TODO comments in the codebase and create GitHub issues for them"
```

**Agent's plan:**
1. `run_command("grep -r 'TODO' .")`
2. Parse results
3. For each TODO:
   - `mcp:github:create_issue(title, body, labels)`

### With Git Worktree (Phase 2+)

```bash
python -m agent.cli --worktree "refactor the entire authentication system"
```

**What happens:**
1. Agent creates git worktree `agent-task-123`
2. All changes happen in isolated worktree
3. At the end, agent shows diff
4. You review and decide to merge or discard

---

## Interactive Mode

```bash
python -m agent.cli
```

```
🤖 AI Agent - Phase 1 MVP

Enter task (or 'quit' to exit): read the README

[agent executes]

Enter task (or 'quit' to exit): now create a summary in SUMMARY.md

[agent executes]

Enter task (or 'quit' to exit): quit
```

---

## Tips & Tricks

### Be Specific

❌ Bad: "fix the code"  
✅ Good: "fix the syntax error on line 42 of parser.py"

❌ Bad: "make it faster"  
✅ Good: "optimize the get_users() query that's taking 2 seconds"

### Break Down Complex Tasks

Instead of:
```bash
"Build a complete authentication system"
```

Do:
```bash
"Create a User model with password hashing"
"Add login endpoint with JWT tokens"
"Add password reset with email"
"Write tests for all auth endpoints"
```

### Use the Agent's Strengths

Good for:
- Reading and analyzing code
- Writing boilerplate
- Running tests and debugging
- Generating documentation
- Refactoring

Not good for (yet):
- Understanding business requirements
- Making architectural decisions
- Complex logic without clear specs

### Review the Output

Always review what the agent did:
```bash
# Show what changed
git diff

# Run tests
pytest

# Check the generated code
cat agent/new_module.py
```

---

## Coming in Later Phases

### Phase 2+: Safety

```bash
# Agent will ask permission for dangerous operations
python -m agent.cli "delete all log files older than 30 days"

# Output:
# ⚠️  This will delete 143 files in /var/logs/
#    Continue? [y/N]
```

### Phase 4+: Session Resume

```bash
# Start a long task
python -m agent.cli "migrate the entire codebase to Python 3.11"

# [agent runs for a while, you close the terminal]

# Later, resume from where it left off
python -m agent.cli --resume last "continue"
```

### Phase 5+: MCP Integration

```bash
# GitHub operations
python -m agent.cli "create a PR with my changes"

# Database queries
python -m agent.cli "show me all users who haven't logged in for 30 days"

# Documentation search
python -m agent.cli "how do I use FastAPI's dependency injection?"
```

---

## Troubleshooting

### Agent is stuck in a loop
- Reduce `--max-iterations`
- Make the task more specific
- Check if the agent has the right tools

### Agent can't find files
- Check you're in the right directory
- Use `--workspace` flag
- Use absolute paths

### API rate limits
- Wait a minute
- Use smaller tasks
- Enable caching (Phase 4+)

### Wrong results
- Be more specific in your prompt
- Break the task into smaller steps
- Check the agent's reasoning in verbose mode
