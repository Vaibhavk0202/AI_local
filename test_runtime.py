"""
Tests for the agent runtime: validation, permissions, exit rules, memory,
repo map, isolated worktree and the Claude request format. No network needed.
"""

import subprocess
from types import SimpleNamespace

import pytest

from agent.core.context import ContextManager
from agent.core.loop import AgentLoop
from agent.core.memory import ProjectMemory
from agent.core.permissions import PermissionManager
from agent.models.base import ChatMessage, Provider
from agent.tools.files import read_file, READ_FILE_SCHEMA
from agent.tools.registry import ToolRegistry
from agent.tools.repo_map import repo_map


class ScriptedProvider(Provider):
    """Returns prepared replies and records what it was given."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.tools_seen = []

    def name(self):
        return "scripted"

    def chat(self, messages, tools=None, temperature=0.7, max_tokens=4096):
        self.tools_seen.append(tools)
        return self.replies.pop(0)


def call(tool, call_id="c1", **arguments):
    return ChatMessage(role="assistant", content="",
                       tool_calls=[{"id": call_id, "name": tool, "arguments": arguments}])


def say(text):
    return ChatMessage(role="assistant", content=text)


def tool_outputs(agent):
    return [r["output"] for m in agent.history for r in (m.tool_results or [])]


# ---- tools -----------------------------------------------------------------

def test_arguments_are_validated_and_coerced():
    registry = ToolRegistry()
    registry.register("read_file", "read", READ_FILE_SCHEMA, read_file)
    cleaned, error = registry.validate("read_file", {"path": "a.py", "start_line": "3"})
    assert error is None and cleaned["start_line"] == 3
    _, error = registry.validate("read_file", {"line_start": 1})
    assert "unknown argument 'line_start'" in error
    assert "missing required argument 'path'" in error
    assert "start_line" in error  # tells the model the right name


def test_large_files_are_paged(tmp_path):
    big = tmp_path / "big.txt"
    big.write_text("".join(f"line {i}\n" for i in range(1, 5001)), encoding="utf-8")
    first = read_file(str(big))
    assert len(first) < 11000
    assert "Call read_file with start_line=" in first
    assert "line 5000" in read_file(str(big), start_line=4990)


def test_repo_map_outlines_code(tmp_path):
    (tmp_path / "m.py").write_text("class A:\n    def run(self, x):\n        pass\n\ndef go(y): pass\n")
    (tmp_path / ".env").write_text("KEY=1")
    out = repo_map(str(tmp_path))
    assert "class A  :1" in out and "def run(x)  :2" in out and "def go(y)  :5" in out
    assert ".env" not in out


def test_memory_saves_facts_and_refuses_secrets(tmp_path):
    memory = ProjectMemory(tmp_path)
    assert memory.remember("Tests run with python -m pytest -q").startswith("Remembered")
    assert memory.remember("Tests run with python -m pytest -q") == "Already remembered."
    assert memory.remember("api_key = abcdef1234567890").startswith("Error")
    assert "pytest" in ProjectMemory(tmp_path).load()


# ---- permissions -----------------------------------------------------------

def test_secrets_are_denied_even_with_relative_paths(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    pm = PermissionManager(workspace_root=str(tmp_path), auto_allow_edits=True)
    for tool in ("read_file", "write_file", "edit_file"):
        allowed, _ = pm.check_permission(tool, {"path": ".env"}, auto_approve=True)
        assert not allowed, f"{tool} must not touch .env"
    assert pm.check_permission("read_file", {"path": ".env.example"})[0]


def test_risk_tiers(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.chdir(project)
    prompts = []
    monkeypatch.setattr("builtins.input", lambda *a: prompts.append(a) or "n")
    pm = PermissionManager(workspace_root=str(project), auto_allow_edits=True)

    assert pm.check_permission("edit_file", {"path": "app.py"})[0]       # edit inside worktree
    assert pm.check_permission("read_file", {"path": "app.py"})[0]       # read inside project
    assert not prompts
    assert not pm.check_permission("edit_file", {"path": "../x.py"})[0]  # outside: asks
    assert not pm.check_permission("run_command", {"command": "pip install x"})[0]  # asks
    assert len(prompts) == 2


# ---- loop exit rules -------------------------------------------------------

def fake_tests(results):
    return lambda command=None, timeout=120: results.pop(0)


def test_tests_can_rerun_after_an_edit_and_failures_ask_for_reflection(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.py").write_text("x = 1\n")
    provider = ScriptedProvider([
        call("run_tests"),
        call("edit_file", path="a.py", old_string="x = 1", new_string="x = 2"),
        call("run_tests"),
        say("fixed"),
    ])
    agent = AgentLoop(provider, enable_permissions=False)
    results = ["Exit code: 1\nboom", "Exit code: 0\n1 passed"]
    agent.tools.tools["run_tests"].handler = fake_tests(results)

    assert agent.run("fix it") == "fixed"
    assert not results, "the second test run must really execute"
    assert "Test failure 1 of 4" in tool_outputs(agent)[0]


def test_hands_back_after_repeated_test_failures(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    provider = ScriptedProvider([call("run_tests"), call("run_tests"), say("could not fix it")])
    agent = AgentLoop(provider, enable_permissions=False, max_test_failures=2)
    agent.tools.tools["run_tests"].handler = fake_tests(["Exit code: 1\na", "Exit code: 1\nb"])

    assert agent.run("fix it") == "could not fix it"
    assert provider.tools_seen[-1] is None, "no tools once an exit rule triggers"


def test_model_errors_are_not_reported_as_success(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    broken = ChatMessage(role="assistant", content="API error 500", error=True)
    AgentLoop(ScriptedProvider([broken]), enable_permissions=False).run("hi")
    printed = capsys.readouterr().out
    assert "task not completed" in printed and "Task complete" not in printed


# ---- isolated worktree -----------------------------------------------------

def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


@pytest.fixture
def repo(tmp_path, monkeypatch):
    project = tmp_path / "repo"
    project.mkdir()
    git(project, "init", "-q")
    git(project, "config", "user.email", "test@example.com")
    git(project, "config", "user.name", "test")
    (project / "app.py").write_text("value = 1\n")
    git(project, "add", ".")
    git(project, "commit", "-qm", "init")
    (project / "app.py").write_text("value = 2\n")    # uncommitted work
    (project / "notes.txt").write_text("untracked\n")  # untracked file
    monkeypatch.chdir(project)
    return project


def run_in_worktree(answer, monkeypatch):
    prompts = []
    monkeypatch.setattr("builtins.input", lambda *a: prompts.append(a) or answer)
    provider = ScriptedProvider([
        call("edit_file", path="app.py", old_string="value = 2", new_string="value = 3"),
        say("done"),
    ])
    AgentLoop(provider, enable_worktree=True).run("change the value")
    return prompts


def test_worktree_applies_changes_and_keeps_uncommitted_work(repo, monkeypatch):
    prompts = run_in_worktree("y", monkeypatch)
    assert len(prompts) == 1, "only the final review should prompt"
    assert (repo / "app.py").read_text() == "value = 3\n"
    assert (repo / "notes.txt").read_text() == "untracked\n"
    assert len(git(repo, "worktree", "list").strip().splitlines()) == 1


def test_worktree_discard_leaves_project_untouched(repo, monkeypatch):
    run_in_worktree("n", monkeypatch)
    assert (repo / "app.py").read_text() == "value = 2\n"
    assert len(git(repo, "worktree", "list").strip().splitlines()) == 1


# ---- Claude request format -------------------------------------------------

def test_claude_thinking_blocks_and_final_turn():
    from anthropic.types.beta import BetaThinkingBlock, BetaToolUseBlock
    from agent.models.anthropic_provider import ClaudeProvider

    claude = ClaudeProvider(api_key="test-key")
    reply = claude._parse_response(SimpleNamespace(
        stop_reason="tool_use",
        content=[
            BetaThinkingBlock(type="thinking", thinking="", signature="sig"),
            BetaToolUseBlock(type="tool_use", id="toolu_1", name="read_file", input={"path": "a"}),
        ],
    ))
    assert reply.tool_calls[0]["id"] == "toolu_1"
    history = [
        ChatMessage(role="user", content="go"),
        reply,
        ChatMessage(role="user", content="", tool_results=[
            {"tool_call_id": "toolu_1", "name": "read_file", "output": "x"}]),
    ]
    tools = [{"name": "read_file", "description": "read", "input_schema": {"type": "object"}}]

    first = claude._build_request(history, tools, 4096)
    assert first["messages"][1]["content"][0]["type"] == "thinking", "sent back unchanged"
    assert "temperature" not in first and first["max_tokens"] >= 16000

    final = claude._build_request(history, None, 4096)
    assert final["tools"] == first["tools"] and final["tool_choice"] == {"type": "none"}

    trimmed = ContextManager._strip_thinking(history)
    assert [b["type"] for b in trimmed[1].raw_content] == ["tool_use"]
