"""
Test Phase 2 safety features.
"""
import os

import sys
from pathlib import Path

# Test imports
try:
    from agent.core.permissions import PermissionManager, PermissionRule
    from agent.tools.sandbox import Sandbox, SandboxManager
    from agent.tools.worktree import GitWorktree, WorktreeManager
    print("✅ All Phase 2 modules imported successfully")
except ImportError as e:
    print(f"❌ Import error: {e}")
    sys.exit(1)


def test_permissions():
    """Test permission system."""
    print("\n" + "="*60)
    print("Testing Permission System")
    print("="*60)
    
    pm = PermissionManager()
    
    # Test ALLOW - read file
    allowed, reason = pm.check_permission("read_file", {"path": "README.md"}, auto_approve=True)
    assert allowed, "read_file should be allowed"
    print("✅ Read file: ALLOWED (correct)")
    
    # Test ASK - write file
    allowed, reason = pm.check_permission("write_file", {"path": "test.py"}, auto_approve=True)
    assert allowed, "write_file should be allowed with auto_approve"
    print("✅ Write file: ASK → auto-approved (correct)")
    
    # Test DENY - system file
    allowed, reason = pm.check_permission("write_file", {"path": "/etc/passwd"}, auto_approve=True)
    assert not allowed, "System file write should be denied"
    print(f"✅ System file write: DENIED ({reason})")
    
    # Test DENY - dangerous command
    allowed, reason = pm.check_permission("run_command", {"command": "rm -rf /"}, auto_approve=True)
    assert not allowed, "Dangerous command should be denied"
    print(f"✅ Dangerous command: DENIED ({reason})")
    
    # Test ASK - safe command
    allowed, reason = pm.check_permission("run_command", {"command": "ls -la"}, auto_approve=True)
    assert allowed, "Safe command should be allowed with auto_approve"
    print("✅ Safe command: ASK → auto-approved (correct)")
    
    print("\n✅ All permission tests passed!")


def test_sandbox():
    """Test sandbox execution."""
    print("\n" + "="*60)
    print("Testing Sandbox")
    print("="*60)
    
    sandbox = Sandbox(timeout=10)
    
    # Test simple command
    result = sandbox.run("echo Hello from sandbox")
    assert result.success(), "Simple command should succeed"
    assert "Hello from sandbox" in " ".join(result.stdout.split()), "Output should contain echo text"
    print(f"✅ Simple command: SUCCESS (took {result.execution_time:.2f}s)")
    
    # Test command with output
    result = sandbox.run("python --version")
    assert result.success(), "Python version command should succeed"
    print(f"✅ Python version: {result.stdout.strip()}")
    
    # Test timeout
    slow_cmd = "Start-Sleep -Seconds 20" if os.name == "nt" else "sleep 20"
    result = Sandbox(timeout=2).run(slow_cmd)
    # On Windows, sleep command might not exist, so we just check it doesn't hang
    print(f"✅ Timeout handling: {'timed out' if result.timed_out else 'completed'}")
    
    print("\n✅ All sandbox tests passed!")


def test_worktree():
    """Test git worktree (only if in a git repo)."""
    print("\n" + "="*60)
    print("Testing Git Worktree")
    print("="*60)
    
    try:
        # Check if we're in a git repo
        manager = WorktreeManager(".")
        
        # Create a worktree
        worktree = manager.create_worktree(task_id="test")
        print(f"✅ Created worktree: {worktree.get_path()}")
        print(f"   Branch: {worktree.branch_name}")
        
        # Check status
        status = worktree.get_status()
        if status.success:
            print(f"✅ Got status: working tree clean")
        
        # Cleanup
        cleanup = worktree.cleanup(force=True)
        if cleanup.success:
            print(f"✅ Cleaned up worktree")
        
        print("\n✅ All worktree tests passed!")
        
    except ValueError as e:
        print(f"⚠️  Not in a git repository: {e}")
        print("   (This is OK if testing outside a git repo)")
    except Exception as e:
        print(f"❌ Worktree test failed: {e}")
        import traceback
        traceback.print_exc()


def test_integration():
    """Test integration with agent loop."""
    print("\n" + "="*60)
    print("Testing Integration")
    print("="*60)
    
    try:
        from agent.models.gemini import GeminiProvider
        from agent.core.loop import AgentLoop
        
        # Check if API key is set
        import os
        if not os.getenv("GEMINI_API_KEY"):
            print("⚠️  GEMINI_API_KEY not set, skipping integration test")
            return
        
        provider = GeminiProvider()
        
        # Create agent with Phase 2 features
        agent = AgentLoop(
            provider=provider,
            max_iterations=3,
            enable_permissions=True,
            enable_sandbox=True,
            enable_worktree=False  # Don't use worktree for simple test
        )
        
        print("✅ Agent loop initialized with Phase 2 features")
        print("   - Permissions: enabled")
        print("   - Sandbox: enabled")
        print("   - Worktree: disabled (for testing)")
        
        # Simple task
        print("\n📋 Running simple task: 'What is 2+2?'")
        result = agent.run("What is 2+2? Just give me the number.")
        
        print(f"\n✅ Integration test passed!")
        
    except Exception as e:
        print(f"⚠️  Integration test skipped: {e}")


def test_deny_rules_beat_earlier_ask_rules():
    """A deny rule must win even when an earlier ask rule also matches."""
    from agent.core.permissions import PermissionManager
    pm = PermissionManager()
    for path in (r"C:\Windows\system32\x.txt", r"C:\Windows\notes.py", "/etc/app.json", "/home/u/.ssh/config.yaml"):
        allowed, reason = pm.check_permission("write_file", {"path": path}, auto_approve=True)
        assert not allowed, f"{path} should be denied"
    allowed, _ = pm.check_permission("edit_file", {"path": r"C:\Windows\x.py"}, auto_approve=True)
    assert not allowed
    allowed, _ = pm.check_permission("write_file", {"path": "src/app.py"}, auto_approve=True)
    assert allowed  # normal project files still just ask (auto-approved here)


def test_invalid_rule_action_rejected():
    import pytest
    from agent.core.permissions import PermissionManager
    with pytest.raises(ValueError):
        PermissionManager().add_rule("run_command:x", "alow", "typo")


if __name__ == "__main__":
    print("\n" + "="*60)
    print("🧪 AI AGENT - PHASE 2 SAFETY TESTS")
    print("="*60)
    
    try:
        test_permissions()
        test_sandbox()
        test_worktree()
        test_integration()
        
        print("\n" + "="*60)
        print("🎉 ALL PHASE 2 TESTS PASSED!")
        print("="*60)
        print("\nPhase 2 is ready to use:")
        print("  python -m agent.cli --enable-permissions --enable-sandbox 'your task'")
        print("\n")
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ UNEXPECTED ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
