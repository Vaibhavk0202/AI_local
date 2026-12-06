# Setup Instructions

## Quick Start (5 minutes)

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

This installs:
- `google-genai` - Gemini API
- `click` + `rich` - CLI interface
- `pydantic` - Data validation
- `python-dotenv` - Environment variables

### 2. Configure Gemini API Key

```bash
# Copy example env
cp .env.example .env

# Edit .env and add your key
# Get key from: https://aistudio.google.com/app/apikey
```

Your `.env` should look like:
```
GEMINI_API_KEY=AIzaSy...your_actual_key_here
```

### 3. Test It

```bash
# Quick test
python test_agent.py

# Or run the CLI
python -m agent.cli "read the README.md file"
```

## Expected Output

```
🤖 AI Agent - Phase 1 MVP
Model: gemini | Max iterations: 10

Task: read the README.md file

============================================================
Iteration 1/10
============================================================
🤖 Calling gemini-2.0-flash-exp...

🔧 Executing 1 tool(s)...
  → read_file({'path': 'README.md'})
  ✓ read_file completed

============================================================
Iteration 2/10
============================================================
🤖 Calling gemini-2.0-flash-exp...

✅ Task complete!

This project is an autonomous AI agent that uses LLMs (like Gemini)
to read files, write code, run commands, and complete tasks.
```

## Troubleshooting

### "GEMINI_API_KEY not found"
- Make sure you created `.env` from `.env.example`
- Check that the API key is correct (no extra spaces)
- Try setting it directly: `export GEMINI_API_KEY=your_key` (Unix) or `$env:GEMINI_API_KEY="your_key"` (Windows PowerShell)

### "Module not found"
- Run `pip install -r requirements.txt` again
- Make sure you're in the correct directory (`c:\VAIBHAV\AI`)

### "Permission denied" or "File not found"
- The agent runs from the current directory
- Use absolute paths or `--workspace` option

## Next Steps

Once Phase 1 works:

1. **Phase 2:** Add sandboxing and permissions
2. **Phase 3:** Add context management (AGENTS.md)
3. **Phase 4:** Integrate your KeyLens Redis build
4. **Phase 5:** Add MCP client for external tools
5. **Phase 6:** Add tracing and evaluation suite

## Redis Integration (Phase 4)

Your [KeyLens](https://github.com/Vaibhavk0202/KeyLens) will be used for:
- Session state persistence
- LLM prompt caching
- Tool result caching
- Background job queue

We'll add this in Phase 4 after the core agent loop is stable.
