"""
Context management for the agent.

Handles:
- AGENTS.md configuration loading
- Conversation history trimming
- Token counting and budget management
- Context injection
"""

import os
from pathlib import Path
from typing import List, Optional, Dict, Any
from dataclasses import dataclass
import re

from ..models.base import ChatMessage


@dataclass
class AgentConfig:
    """Configuration loaded from AGENTS.md."""
    system_prompt: Optional[str] = None
    rules: List[str] = None
    tools: List[str] = None
    task_description: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 4096
    
    def __post_init__(self):
        if self.rules is None:
            self.rules = []
        if self.tools is None:
            self.tools = []


class ContextManager:
    """
    Manages conversation context and history.
    
    Features:
    - Load configuration from AGENTS.md
    - Trim history when token budget exceeded
    - Keep important messages (system prompt, task)
    - Compress or summarize middle messages
    """
    
    def __init__(
        self,
        agents_file: Optional[str] = "AGENTS.md",
        max_history_tokens: int = 24000,
        workspace_dir: Optional[str] = None
    ):
        """
        Initialize context manager.
        
        Args:
            agents_file: Path to AGENTS.md configuration file
            max_history_tokens: Maximum tokens for conversation history
            workspace_dir: Workspace directory (default: current)
        """
        self.agents_file = agents_file
        self.max_history_tokens = max_history_tokens
        self.workspace_dir = workspace_dir or os.getcwd()
        self.notes: List[str] = []  # working notes that survive history trimming
        
        # Load config if file exists
        self.config = self._load_config()
    
    def _load_config(self) -> AgentConfig:
        """Load configuration from AGENTS.md."""
        agents_path = Path(self.workspace_dir) / self.agents_file
        
        if not agents_path.exists():
            # Return default config
            return AgentConfig()
        
        try:
            with open(agents_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            return self._parse_agents_md(content)
        
        except Exception as e:
            print(f"⚠️  Warning: Could not load {self.agents_file}: {e}")
            return AgentConfig()
    
    def _parse_agents_md(self, content: str) -> AgentConfig:
        """
        Parse AGENTS.md content.
        
        Format:
        # Agent Configuration
        
        ## System Prompt
        You are an expert Python developer...
        
        ## Rules
        - Rule 1
        - Rule 2
        
        ## Tools
        - tool_name_1
        - tool_name_2
        
        ## Task
        Description of the task...
        
        ## Settings
        temperature: 0.7
        max_tokens: 4096
        """
        config = AgentConfig()
        
        # Split by sections
        sections = {}
        current_section = None
        section_content = []
        
        for line in content.split('\n'):
            # Check for section headers (## Header)
            if line.startswith('## '):
                # Save previous section
                if current_section:
                    sections[current_section] = '\n'.join(section_content).strip()
                
                # Start new section
                current_section = line[3:].strip().lower()
                section_content = []
            else:
                section_content.append(line)
        
        # Save last section
        if current_section:
            sections[current_section] = '\n'.join(section_content).strip()
        
        # Parse sections
        if 'system prompt' in sections:
            config.system_prompt = sections['system prompt']
        
        if 'rules' in sections:
            rules_text = sections['rules']
            # Extract bullet points
            config.rules = [
                line.strip('- ').strip()
                for line in rules_text.split('\n')
                if line.strip().startswith('-')
            ]
        
        if 'tools' in sections:
            tools_text = sections['tools']
            # Extract tool names
            config.tools = [
                line.strip('- ').strip()
                for line in tools_text.split('\n')
                if line.strip().startswith('-')
            ]
        
        if 'task' in sections:
            config.task_description = sections['task']
        
        if 'settings' in sections:
            settings_text = sections['settings']
            # Parse key: value pairs
            for line in settings_text.split('\n'):
                if ':' in line:
                    key, value = line.split(':', 1)
                    key = key.strip().lower()
                    value = value.strip()
                    
                    if key == 'temperature':
                        try:
                            config.temperature = float(value)
                        except ValueError:
                            pass
                    elif key == 'max_tokens':
                        try:
                            config.max_tokens = int(value)
                        except ValueError:
                            pass
        
        return config
    
    def build_system_prompt(self) -> str:
        """
        Build the system prompt from config.
        
        Includes custom system prompt plus rules.
        """
        parts = []
        
        # Custom system prompt or default
        if self.config.system_prompt:
            parts.append(self.config.system_prompt)
        else:
            parts.append(("You are a helpful AI agent that can read files, write files, and run commands to complete tasks. "
                         "Only use tools when the task actually requires them. For greetings, questions, and chat, "
                         "reply directly in plain text without calling any tool."))
        
        # Add rules if present
        if self.config.rules:
            parts.append("\n\n## Rules\n")
            for rule in self.config.rules:
                parts.append(f"- {rule}")
        
        # Add available tools if specified
        if self.config.tools:
            parts.append("\n\n## Available Tools\n")
            for tool in self.config.tools:
                parts.append(f"- {tool}")
        
        return '\n'.join(parts)
    
    def trim_history(
        self,
        messages: List[ChatMessage],
        keep_first: int = 2,
        keep_last: int = 4
    ) -> List[ChatMessage]:
        """
        Trim conversation history when it gets too long.
        
        Strategy:
        - Always keep first N messages (system prompt, task)
        - Always keep last N messages (recent context)
        - Compress or drop middle messages
        
        Args:
            messages: Full conversation history
            keep_first: Number of messages to keep from start
            keep_last: Number of messages to keep from end
        
        Returns:
            Trimmed message list
        """
        total_tokens = self._count_tokens(messages)

        if total_tokens <= self.max_history_tokens:
            return messages

        print(f"\n📉 Trimming history: {total_tokens} tokens → target {self.max_history_tokens}")

        # Drop the previous notes message; it is rebuilt below from self.notes
        msgs = [m for m in messages if not self._is_notes(m)]

        if len(msgs) <= (keep_first + keep_last):
            print(f"   ⚠️  Cannot trim: only {len(msgs)} messages")
            return messages

        head = msgs[:keep_first]
        body = msgs[keep_first:]

        # Keep the last N messages, but never split a tool call from its result:
        # if the tail would start with a tool result, pull its assistant message in too.
        tail_start = max(0, len(body) - keep_last)
        while tail_start > 0 and body[tail_start].tool_results:
            tail_start -= 1
        old, tail = body[:tail_start], body[tail_start:]

        # Step 1: shrink old tool outputs but keep the conversation structure
        shrunk = [self._shrink_message(m) for m in old]
        candidate = head + ([self._notes_message()] if self.notes else []) + shrunk + tail
        candidate = self._strip_thinking(candidate)
        if self._count_tokens(candidate) <= self.max_history_tokens:
            print(f"   ✓ Shortened old tool outputs ({self._count_tokens(candidate)} tokens)")
            return candidate

        # Step 2: drop old messages, but remember what happened as working notes
        self._record_notes(old)
        kept = self._strip_thinking(head + [self._notes_message()] + tail)
        print(f"   ✓ Trimmed to {len(kept)} messages ({self._count_tokens(kept)} tokens), "
              f"{len(old)} earlier messages summarised into notes")
        return kept

    # ---- working notes (what the agent already did, kept after trimming) ----

    NOTES_PREFIX = "[Working notes"
    MAX_NOTES = 60

    @staticmethod
    def _strip_thinking(messages: List[ChatMessage]) -> List[ChatMessage]:
        """
        Claude's thinking blocks are only valid in the conversation that produced them,
        and trimming edits that conversation, so remove all of them after a trim.
        """
        cleaned = []
        for msg in messages:
            if msg.raw_content:
                blocks = [b for b in msg.raw_content
                          if b.get("type") not in ("thinking", "redacted_thinking")]
                msg = msg.model_copy(update={"raw_content": blocks or None})
            cleaned.append(msg)
        return cleaned

    def _is_notes(self, msg: ChatMessage) -> bool:
        return bool(msg.content) and msg.content.startswith(self.NOTES_PREFIX)

    def _notes_message(self) -> ChatMessage:
        lines = self.notes[-self.MAX_NOTES:]
        return ChatMessage(
            role="user",
            content=(
                f"{self.NOTES_PREFIX} - earlier steps were removed from the conversation to save space. "
                "These are the things you already did. Do not repeat them unless you need the full "
                "content again.]\n" + "\n".join(lines)
            )
        )

    def _shrink_message(self, msg: ChatMessage, limit: int = 300) -> ChatMessage:
        """Shorten long tool outputs in a message (structure is unchanged)."""
        if not msg.tool_results:
            return msg
        results = []
        for tr in msg.tool_results:
            out = str(tr.get("output", ""))
            if len(out) > limit:
                out = out[:limit] + f"\n... [{len(out) - limit} more characters removed to save space]"
            results.append({**tr, "output": out})
        return msg.model_copy(update={"tool_results": results})

    def _record_notes(self, old: List[ChatMessage]) -> None:
        """Turn dropped messages into one-line notes: tool(args) -> result snippet."""
        calls = {}
        for m in old:
            for tc in (m.tool_calls or []):
                calls[tc.get("id")] = tc
            for tr in (m.tool_results or []):
                tc = calls.get(tr.get("tool_call_id"), {})
                name = tr.get("name") or tc.get("name", "tool")
                args = ", ".join(f"{k}={str(v)[:60]!r}" for k, v in (tc.get("arguments") or {}).items())
                snippet = " ".join(str(tr.get("output", "")).split())[:160]
                line = f"- {name}({args}) -> {snippet}"
                if line not in self.notes:
                    self.notes.append(line)
            if m.role == "assistant" and m.content and not m.tool_calls:
                line = f"- you said: {' '.join(m.content.split())[:160]}"
                if line not in self.notes:
                    self.notes.append(line)
        self.notes = self.notes[-self.MAX_NOTES:]

    def _count_tokens(self, messages: List[ChatMessage]) -> int:
        """
        Estimate token count for messages.
        
        Uses rough approximation: ~4 characters per token.
        For more accurate counting, could use tiktoken library.
        """
        total_chars = 0
        
        for msg in messages:
            # Count content
            if msg.content:
                total_chars += len(msg.content)
            
            # Count tool calls
            if msg.tool_calls:
                for tc in msg.tool_calls:
                    total_chars += len(str(tc))
            
            # Count tool results
            if msg.tool_results:
                for tr in msg.tool_results:
                    total_chars += len(str(tr))
        
        # Rough estimate: 4 chars per token
        return total_chars // 4
    
    def compress_message(self, message: ChatMessage, max_length: int = 500) -> ChatMessage:
        """
        Compress a long message by truncating or summarizing.
        
        Args:
            message: Message to compress
            max_length: Maximum character length
        
        Returns:
            Compressed message
        """
        if not message.content or len(message.content) <= max_length:
            return message
        
        # Truncate and add marker
        compressed_content = message.content[:max_length] + f"\n... [truncated {len(message.content) - max_length} chars]"
        
        return ChatMessage(
            role=message.role,
            content=compressed_content,
            tool_calls=message.tool_calls,
            tool_results=message.tool_results
        )
    
    def should_trim(self, messages: List[ChatMessage]) -> bool:
        """Check if history should be trimmed."""
        return self._count_tokens(messages) > self.max_history_tokens
    
    def get_task_description(self) -> Optional[str]:
        """Get task description from AGENTS.md if present."""
        return self.config.task_description
    
    def get_temperature(self) -> float:
        """Get temperature setting from config."""
        return self.config.temperature
    
    def get_max_tokens(self) -> int:
        """Get max_tokens setting from config."""
        return self.config.max_tokens
    
    def save_config(self, output_path: Optional[str] = None) -> None:
        """
        Save current config to AGENTS.md format.
        
        Args:
            output_path: Path to save (default: self.agents_file)
        """
        output_path = output_path or (Path(self.workspace_dir) / self.agents_file)
        
        lines = ["# Agent Configuration\n"]
        
        # System Prompt
        if self.config.system_prompt:
            lines.append("\n## System Prompt\n")
            lines.append(self.config.system_prompt)
            lines.append("\n")
        
        # Rules
        if self.config.rules:
            lines.append("\n## Rules\n")
            for rule in self.config.rules:
                lines.append(f"- {rule}\n")
        
        # Tools
        if self.config.tools:
            lines.append("\n## Tools\n")
            for tool in self.config.tools:
                lines.append(f"- {tool}\n")
        
        # Task
        if self.config.task_description:
            lines.append("\n## Task\n")
            lines.append(self.config.task_description)
            lines.append("\n")
        
        # Settings
        lines.append("\n## Settings\n")
        lines.append(f"temperature: {self.config.temperature}\n")
        lines.append(f"max_tokens: {self.config.max_tokens}\n")
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        
        print(f"✓ Saved configuration to {output_path}")


class TokenCounter:
    """
    More accurate token counting using character-based estimation.
    
    For production, consider using tiktoken library for exact counts.
    """
    
    @staticmethod
    def count(text: str) -> int:
        """
        Count tokens in text.
        
        Uses rough approximation: ~4 characters per token.
        """
        return len(text) // 4
    
    @staticmethod
    def count_messages(messages: List[ChatMessage]) -> int:
        """Count total tokens in message list."""
        total = 0
        
        for msg in messages:
            if msg.content:
                total += TokenCounter.count(msg.content)
            
            if msg.tool_calls:
                total += TokenCounter.count(str(msg.tool_calls))
            
            if msg.tool_results:
                total += TokenCounter.count(str(msg.tool_results))
        
        return total
