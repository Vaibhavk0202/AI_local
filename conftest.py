"""pytest config: skip manual scripts that call live APIs or exit at import time."""

collect_ignore = [
    "test_api_key.py",
    "test_direct_api.py",
    "test_gemini_simple.py",
    "test_with_timeout.py",
]
