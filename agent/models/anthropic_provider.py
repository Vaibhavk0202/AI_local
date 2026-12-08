"""
Anthropic Claude provider (Messages API with tool use).
"""

import os
from typing import Any, Dict, List, Optional

try:
    import anthropic
except ImportError:
    raise ImportError("Install the Anthropic SDK: pip install anthropic")

from .base import Provider, ChatMessage

DEFAULT_MODEL = "claude-opus-5-5"
# Models that take an effort setting and server-side fallback after a refusal
CURRENT_MODELS = (
    "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5",
    "claude-fable-5-1", "claude-fable-5-2",
)
FALLBACK_BETA = "server-side-fallback-2026-07-01"
MIN_MAX_TOKENS = 16000  # thinking counts against max_tokens, so leave room


class ClaudeProvider(Provider):
    """
    Claude via the Anthropic API. Needs ANTHROPIC_API_KEY.
    CLAUDE_MODEL picks the model, CLAUDE_EFFORT (low/medium/high/xhigh/max) how hard it thinks.
    """

    def __init__(self, api_key: Optional[str] = None, model_name: Optional[str] = None):
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY not found. Set it in .env (get one at https://console.anthropic.com)."
            )
        self.model_name = model_name or os.getenv("CLAUDE_MODEL") or DEFAULT_MODEL
        self.effort = os.getenv("CLAUDE_EFFORT") or "medium"
        self.client = anthropic.Anthropic(api_key=self.api_key)
        self._tools: Optional[List[Dict[str, Any]]] = None

    def name(self) -> str:
        return self.model_name

    def chat(
        self,
        messages: List[ChatMessage],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,  # not sent: current Claude models reject it
        max_tokens: int = 4096,
    ) -> ChatMessage:
        params = self._build_request(messages, tools, max_tokens)
        try:
            if self.model_name in CURRENT_MODELS:
                response = self.client.beta.messages.create(
                    betas=[FALLBACK_BETA], fallbacks="default",
                    output_config={"effort": self.effort}, **params
                )
            else:
                response = self.client.messages.create(**params)
        except anthropic.AuthenticationError:
            raise ValueError("ANTHROPIC_API_KEY was rejected by the API. Check the key in .env.")
        except anthropic.RateLimitError as e:
            return self._error(f"Claude rate limit reached, try again shortly: {e}")
        except anthropic.APIStatusError as e:
            return self._error(f"Claude API error {e.status_code}: {e.message}")
        except anthropic.APIConnectionError as e:
            return self._error(f"Could not reach the Claude API: {e}")

        return self._parse_response(response)

    def _build_request(self, messages, tools, max_tokens) -> Dict[str, Any]:
        system, converted = self._convert_messages(messages)
        params: Dict[str, Any] = {
            "model": self.model_name,
            "max_tokens": max(max_tokens, MIN_MAX_TOKENS),
            "messages": converted,
            "cache_control": {"type": "ephemeral"},  # cheaper repeated history
        }
        if system:
            params["system"] = system
        if tools:
            self._tools = [
                {"name": t["name"], "description": t["description"], "input_schema": t["input_schema"]}
                for t in tools
            ]
            params["tools"] = self._tools
        elif self._tools:
            # Final-answer turn: the history has tool blocks, so keep the same tool
            # list and only forbid new calls
            params["tools"] = self._tools
            params["tool_choice"] = {"type": "none"}
        return params

    def _convert_messages(self, messages: List[ChatMessage]):
        """Return (system_prompt, anthropic_messages). Consecutive same-role turns are merged."""
        system_parts: List[str] = []
        out: List[Dict[str, Any]] = []

        def add(role: str, blocks: List[Dict[str, Any]]):
            if not blocks:
                return
            if out and out[-1]["role"] == role:
                out[-1]["content"].extend(blocks)
            else:
                out.append({"role": role, "content": list(blocks)})

        for msg in messages:
            if msg.role == "system":
                if msg.content:
                    system_parts.append(msg.content)
                continue

            if msg.role == "assistant":
                if msg.raw_content:
                    add("assistant", msg.raw_content)  # exactly as Claude sent it
                    continue
                blocks: List[Dict[str, Any]] = []
                if msg.content and msg.content.strip():
                    blocks.append({"type": "text", "text": msg.content})
                for tc in (msg.tool_calls or []):
                    blocks.append({
                        "type": "tool_use",
                        "id": tc["id"],
                        "name": tc["name"],
                        "input": tc.get("arguments") or {},
                    })
                add("assistant", blocks)
                continue

            # user turn: tool results must come first, then any text
            blocks = []
            for tr in (msg.tool_results or []):
                blocks.append({
                    "type": "tool_result",
                    "tool_use_id": tr["tool_call_id"],
                    "content": str(tr.get("output", "")) or "(no output)",
                })
            if msg.content and msg.content.strip():
                blocks.append({"type": "text", "text": msg.content})
            add("user", blocks)

        # tool_result blocks must precede text inside one merged user turn
        for m in out:
            if m["role"] == "user":
                m["content"].sort(key=lambda b: 0 if b["type"] == "tool_result" else 1)

        return "\n\n".join(system_parts), out

    @staticmethod
    def _error(text: str) -> ChatMessage:
        return ChatMessage(role="assistant", content=text, error=True)

    def _parse_response(self, response) -> ChatMessage:
        if response.stop_reason == "refusal":
            category = getattr(getattr(response, "stop_details", None), "category", None)
            return self._error(f"Claude declined this request (category: {category or 'not given'}).")

        blocks = [block.to_dict() for block in response.content]

        # After a fallback to another model, drop the declined model's thinking and tool calls
        boundary = max((i for i, b in enumerate(blocks) if b["type"] == "fallback"), default=None)
        if boundary is not None:
            internal = ("thinking", "redacted_thinking", "tool_use")
            blocks = [b for i, b in enumerate(blocks) if i >= boundary or b["type"] not in internal]

        text = "\n".join(b["text"] for b in blocks if b["type"] == "text")
        tool_calls = [
            {"id": b["id"], "name": b["name"], "arguments": b.get("input") or {}}
            for b in blocks if b["type"] == "tool_use"
        ]

        if response.stop_reason == "max_tokens" and tool_calls:
            return self._error("Claude's reply was cut off at the token limit, so its tool call was not run.")
        if not text and not tool_calls:
            return self._error(f"Claude returned no answer (stop reason: {response.stop_reason}).")

        return ChatMessage(
            role="assistant",
            content=text,
            tool_calls=tool_calls or None,
            raw_content=blocks,
        )
