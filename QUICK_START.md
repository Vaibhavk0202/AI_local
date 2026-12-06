# Quick Start - 5 Minutes to First Task

## 1. Install Dependencies (1 minute)

```bash
cd c:\VAIBHAV\AI
pip install -r requirements.txt
```

**What gets installed:**
- `google-genai` - Gemini API
- `click`, `rich` - CLI interface
- `pydantic` - Data validation
- `python-dotenv` - Environment config

---

## 2. Get Gemini API Key (2 minutes)

1. Go to: https://aistudio.google.com/app/apikey
2. Click "Create API Key"
3. Copy the key (starts with `AIzaSy...`)

---

## 3. Configure Environment (30 seconds)

```bash
# Copy the template
cp .env.example .env
```

Edit `.env` and add your key:
```
GEMINI_API_KEY=AIzaSy...your_key_here
```

---

## 4. Test It! (1 minute)

```bash
# Quick automated test
python test_agent.py
```

**Expected output:**
```
Testing agent with task: 'read the README.md file'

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

This project is an autonomous AI agent...

============================================================
TEST PASSED ✅
============================================================
```

---

## 5. Try Real Tasks (ongoing)

```bash
# Read a file
python -m agent.cli "read the README.md and summarize it"

# Create a file
python -m agent.cli "create a file called calculator.py with add and multiply functions"

# Run commands
python -m agent.cli "show me the Python version"

# Debug code
python -m agent.cli "check if there are any syntax errors in agent/cli.py"
```

---

## Troubleshooting

### "GEMINI_API_KEY not found"
- Check `.env` file exists (not `.env.example`)
- Check no extra spaces around the key
- Try: `echo $env:GEMINI_API_KEY` (Windows) or `echo $GEMINI_API_KEY` (Unix)

### "Module 'google.generativeai' not found"
- Run `pip install -r requirements.txt` again
- Check you're in the right directory: `c:\VAIBHAV\AI`

### Agent is not responding
- Check your internet connection (needs to call Gemini API)
- Check the API key is valid
- Try reducing `--max-iterations`

---

## What's Next?

**Current:** Phase 1 MVP ✅
- Basic agent loop
- Gemini provider
- File and shell tools

**Coming Soon:**
- **Phase 2:** Sandbox & permissions (safety!)
- **Phase 3:** Context management (AGENTS.md)
- **Phase 4:** Your KeyLens Redis integration
- **Phase 5:** MCP for GitHub, databases, docs
- **Phase 6:** Claude provider & eval suite

---

## Learn More

- **Full docs:** `README.md`
- **Examples:** `EXAMPLES.md`
- **Setup guide:** `SETUP.md`
- **Detailed plan:** `PROJECT_PLAN.md`

---

## Get Help

If something's not working:
1. Check the error message
2. Read `SETUP.md` troubleshooting section
3. Check `.env` configuration
4. Try a simpler task first

---

**You're ready!** 🚀
