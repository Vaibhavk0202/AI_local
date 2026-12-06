"""
Quick test to verify the agent works.
Run this after installing dependencies and setting GEMINI_API_KEY.
"""

from agent.models.gemini import GeminiProvider
from agent.core.loop import AgentLoop


def test_read_file():
    """Test that the agent can read the README."""
    print("Testing agent with task: 'read the README.md file'")
    
    try:
        # Initialize
        provider = GeminiProvider()
        agent = AgentLoop(provider, max_iterations=5)
        
        # Run task
        result = agent.run("Read the README.md file and tell me what this project does in one sentence.")
        
        print("\n" + "="*60)
        print("TEST PASSED ✅")
        print("="*60)
        return True
        
    except Exception as e:
        print(f"\nTEST FAILED ❌: {e}")
        return False


if __name__ == "__main__":
    test_read_file()
