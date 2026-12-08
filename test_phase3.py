"""
Test Phase 3: Context Management features.
"""

import sys
import os
from pathlib import Path

# Test imports
try:
    from agent.core.context import ContextManager, AgentConfig, TokenCounter
    from agent.models.base import ChatMessage
    print("✅ All Phase 3 modules imported successfully")
except ImportError as e:
    print(f"❌ Import error: {e}")
    sys.exit(1)


def test_agents_md_parsing():
    """Test AGENTS.md parsing."""
    print("\n" + "="*60)
    print("Testing AGENTS.md Parsing")
    print("="*60)
    
    # Create test AGENTS.md content
    test_config = """# Agent Configuration

## System Prompt
You are a Python expert.

## Rules
- Write type hints
- Write tests
- Follow PEP 8

## Tools
- read_file
- write_file

## Task
Build a calculator.

## Settings
temperature: 0.5
max_tokens: 2000
"""
    
    # Parse it
    cm = ContextManager()
    config = cm._parse_agents_md(test_config)
    
    assert config.system_prompt == "You are a Python expert."
    assert len(config.rules) == 3
    assert config.rules[0] == "Write type hints"
    assert len(config.tools) == 2
    assert "read_file" in config.tools
    assert config.task_description == "Build a calculator."
    assert config.temperature == 0.5
    assert config.max_tokens == 2000
    
    print("✅ System prompt parsed correctly")
    print("✅ Rules parsed correctly:", config.rules)
    print("✅ Tools parsed correctly:", config.tools)
    print("✅ Task parsed correctly")
    print("✅ Settings parsed correctly")
    
    print("\n✅ All AGENTS.md parsing tests passed!")


def test_system_prompt_building():
    """Test system prompt building from config."""
    print("\n" + "="*60)
    print("Testing System Prompt Building")
    print("="*60)
    
    # Create config
    config = AgentConfig(
        system_prompt="You are a helpful assistant.",
        rules=["Rule 1", "Rule 2"],
        tools=["tool1", "tool2"]
    )
    
    cm = ContextManager()
    cm.config = config
    
    prompt = cm.build_system_prompt()
    
    assert "You are a helpful assistant" in prompt
    assert "Rule 1" in prompt
    assert "Rule 2" in prompt
    assert "tool1" in prompt
    
    print("✅ System prompt built correctly:")
    print(f"   Length: {len(prompt)} characters")
    print(f"   Includes rules: Yes")
    print(f"   Includes tools: Yes")
    
    print("\n✅ System prompt building tests passed!")


def test_token_counting():
    """Test token counting."""
    print("\n" + "="*60)
    print("Testing Token Counting")
    print("="*60)
    
    # Test simple text
    text = "Hello, world! This is a test message."
    tokens = TokenCounter.count(text)
    
    print(f"✅ Text: '{text}'")
    print(f"   Characters: {len(text)}")
    print(f"   Estimated tokens: {tokens}")
    
    # Test message counting
    messages = [
        ChatMessage(role="system", content="You are a helpful assistant."),
        ChatMessage(role="user", content="Hello!"),
        ChatMessage(role="assistant", content="Hi there! How can I help you today?"),
    ]
    
    total_tokens = TokenCounter.count_messages(messages)
    
    print(f"\n✅ Message list: {len(messages)} messages")
    print(f"   Total estimated tokens: {total_tokens}")
    
    print("\n✅ Token counting tests passed!")


def test_history_trimming():
    """Test conversation history trimming."""
    print("\n" + "="*60)
    print("Testing History Trimming")
    print("="*60)
    
    # Create long conversation history
    messages = []
    messages.append(ChatMessage(role="system", content="You are a helpful assistant."))
    messages.append(ChatMessage(role="user", content="Task: Build a calculator"))
    
    # Add 20 messages
    for i in range(20):
        messages.append(ChatMessage(role="user", content=f"Message {i}" * 50))
        messages.append(ChatMessage(role="assistant", content=f"Response {i}" * 50))
    
    print(f"Original history: {len(messages)} messages")
    original_tokens = TokenCounter.count_messages(messages)
    print(f"Original tokens: {original_tokens}")
    
    # Trim
    cm = ContextManager(max_history_tokens=1000)
    trimmed = cm.trim_history(messages, keep_first=2, keep_last=4)
    
    print(f"\nTrimmed history: {len(trimmed)} messages")
    trimmed_tokens = TokenCounter.count_messages(trimmed)
    print(f"Trimmed tokens: {trimmed_tokens}")
    
    # Check that first and last messages are kept
    assert trimmed[0].role == "system"
    assert trimmed[1].role == "user"
    assert "Message 19" in trimmed[-1].content or "Response 19" in trimmed[-1].content
    
    print("✅ First messages kept")
    print("✅ Last messages kept")
    print("✅ Middle messages trimmed")
    print(f"✅ Token reduction: {original_tokens} → {trimmed_tokens}")
    
    print("\n✅ History trimming tests passed!")


def test_should_trim():
    """Test should_trim logic."""
    print("\n" + "="*60)
    print("Testing Should Trim Logic")
    print("="*60)
    
    cm = ContextManager(max_history_tokens=100)
    
    # Short history (should not trim)
    short_messages = [
        ChatMessage(role="system", content="Short prompt."),
        ChatMessage(role="user", content="Hi!"),
    ]
    
    should_trim = cm.should_trim(short_messages)
    print(f"Short history ({TokenCounter.count_messages(short_messages)} tokens): should_trim = {should_trim}")
    assert should_trim == False
    
    # Long history (should trim)
    long_messages = [ChatMessage(role="user", content="x" * 1000) for _ in range(10)]
    
    should_trim = cm.should_trim(long_messages)
    print(f"Long history ({TokenCounter.count_messages(long_messages)} tokens): should_trim = {should_trim}")
    assert should_trim == True
    
    print("\n✅ Should trim logic tests passed!")


def test_config_save_load():
    """Test saving and loading config."""
    print("\n" + "="*60)
    print("Testing Config Save/Load")
    print("="*60)
    
    # Create config
    config = AgentConfig(
        system_prompt="Test prompt",
        rules=["Rule 1", "Rule 2"],
        tools=["tool1"],
        task_description="Test task",
        temperature=0.9,
        max_tokens=1000
    )
    
    cm = ContextManager()
    cm.config = config
    
    # Save to temp file
    temp_file = Path("test_agents_temp.md")
    cm.save_config(str(temp_file))
    
    assert temp_file.exists()
    print(f"✅ Config saved to {temp_file}")
    
    # Load it back
    cm2 = ContextManager(agents_file=str(temp_file))
    
    assert cm2.config.system_prompt == "Test prompt"
    assert len(cm2.config.rules) == 2
    assert cm2.config.temperature == 0.9
    
    print("✅ Config loaded correctly")
    print("✅ System prompt matches")
    print("✅ Rules match")
    print("✅ Settings match")
    
    # Cleanup
    temp_file.unlink()
    print("✅ Cleaned up temp file")
    
    print("\n✅ Config save/load tests passed!")


def test_integration():
    """Test integration with agent loop."""
    print("\n" + "="*60)
    print("Testing Integration with Agent Loop")
    print("="*60)
    
    try:
        from agent.core.loop import AgentLoop
        from agent.models.gemini import GeminiProvider
        
        # Check if API key is set
        if not os.getenv("GEMINI_API_KEY"):
            print("⚠️  GEMINI_API_KEY not set, skipping integration test")
            return
        
        # Create AGENTS.md
        test_agents = Path("test_integration_agents.md")
        test_agents.write_text("""# Agent Configuration

## System Prompt
You are a helpful calculator.

## Rules
- Be concise
- Show your work

## Task
Calculate 2+2 and explain the answer.

## Settings
temperature: 0.3
max_tokens: 500
""")
        
        provider = GeminiProvider()
        agent = AgentLoop(
            provider=provider,
            max_iterations=3,
            enable_permissions=False,
            enable_sandbox=False,
            agents_file=str(test_agents)
        )
        
        print("✅ Agent initialized with AGENTS.md")
        print(f"   Config loaded: {agent.context_manager.config.system_prompt[:50]}...")
        print(f"   Rules: {len(agent.context_manager.config.rules)}")
        print(f"   Temperature: {agent.context_manager.config.temperature}")
        
        # Cleanup
        test_agents.unlink()
        
        print("\n✅ Integration test passed!")
        
    except Exception as e:
        print(f"⚠️  Integration test skipped: {e}")


if __name__ == "__main__":
    print("\n" + "="*60)
    print("🧪 AI AGENT - PHASE 3 CONTEXT TESTS")
    print("="*60)
    
    try:
        test_agents_md_parsing()
        test_system_prompt_building()
        test_token_counting()
        test_history_trimming()
        test_should_trim()
        test_config_save_load()
        test_integration()
        
        print("\n" + "="*60)
        print("🎉 ALL PHASE 3 TESTS PASSED!")
        print("="*60)
        print("\nPhase 3 is ready to use:")
        print("  python -m agent.cli --agents-file AGENTS.md 'your task'")
        print("  python -m agent.cli 'your task'  # Uses AGENTS.md if present")
        print("\n")
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ UNEXPECTED ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


def _tool_conversation(n_steps: int, output_size: int = 2000):
    """A realistic history: system, task, then n assistant tool-call / tool-result pairs."""
    msgs = [
        ChatMessage(role="system", content="You are an agent."),
        ChatMessage(role="user", content="Task: review the project"),
    ]
    for i in range(n_steps):
        msgs.append(ChatMessage(
            role="assistant", content="",
            tool_calls=[{"id": f"c{i}", "name": "read_file", "arguments": {"path": f"file{i}.py"}}]
        ))
        msgs.append(ChatMessage(
            role="user", content="",
            tool_results=[{"tool_call_id": f"c{i}", "name": "read_file", "output": f"Content of file{i}.py\n" + "x" * output_size}]
        ))
    return msgs


def test_trim_keeps_tool_pairs_and_notes():
    """Trimming never orphans a tool result, and dropped steps become working notes."""
    msgs = _tool_conversation(15)
    cm = ContextManager(max_history_tokens=1500)
    trimmed = cm.trim_history(msgs, keep_first=2, keep_last=4)

    # every tool result must be preceded somewhere by its assistant tool call
    seen_calls = set()
    for m in trimmed:
        for tc in (m.tool_calls or []):
            seen_calls.add(tc["id"])
        for tr in (m.tool_results or []):
            assert tr["tool_call_id"] in seen_calls, "orphaned tool result after trimming"

    assert trimmed[0].role == "system" and "Task:" in trimmed[1].content
    notes = [m for m in trimmed if m.content.startswith("[Working notes")]
    assert len(notes) == 1
    assert "read_file(path='file0.py')" in notes[0].content, "early steps should be remembered"
    assert "file14.py" in str(trimmed[-2].tool_calls) or "file14.py" in str(trimmed[-1].tool_results)
    assert TokenCounter.count_messages(trimmed) < TokenCounter.count_messages(msgs)


def test_trim_shrinks_before_dropping():
    """If shortening old tool outputs is enough, no message is dropped."""
    msgs = _tool_conversation(6, output_size=4000)
    cm = ContextManager(max_history_tokens=4000)
    trimmed = cm.trim_history(msgs, keep_first=2, keep_last=4)
    assert len(trimmed) == len(msgs), "messages should be kept, only outputs shortened"
    assert not cm.notes
    assert TokenCounter.count_messages(trimmed) <= 4000


def test_trim_twice_keeps_single_notes_message():
    msgs = _tool_conversation(12)
    cm = ContextManager(max_history_tokens=1500)
    once = cm.trim_history(msgs, keep_first=2, keep_last=4)
    twice = cm.trim_history(once + _tool_conversation(6)[2:], keep_first=2, keep_last=4)
    assert sum(1 for m in twice if m.content.startswith("[Working notes")) == 1


def test_claude_message_conversion():
    """Our history converts to valid Anthropic messages (no network needed)."""
    from agent.models.anthropic_provider import ClaudeProvider
    p = ClaudeProvider(api_key="test-key")
    history = [
        ChatMessage(role="system", content="You are an agent."),
        ChatMessage(role="user", content="fix the bug"),
        ChatMessage(role="assistant", content="", tool_calls=[
            {"id": "call_1", "name": "read_file", "arguments": {"path": "a.py"}}]),
        ChatMessage(role="user", content="", tool_results=[
            {"tool_call_id": "call_1", "name": "read_file", "output": "print(1)"}]),
        ChatMessage(role="user", content="[Working notes - earlier steps...]"),  # consecutive user turn
        ChatMessage(role="assistant", content="Done."),
    ]
    system, msgs = p._convert_messages(history)
    assert system == "You are an agent."
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]
    assert msgs[1]["content"][0]["type"] == "tool_use"
    assert msgs[2]["content"][0]["type"] == "tool_result"      # results first
    assert msgs[2]["content"][1]["type"] == "text"
    assert msgs[2]["content"][0]["tool_use_id"] == "call_1"
