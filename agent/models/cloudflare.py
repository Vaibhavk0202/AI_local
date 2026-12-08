"""
Cloudflare Workers AI provider (OpenAI-compatible chat completions endpoint).
"""

import json
import os
from typing import Any, Dict, List, Optional

import requests

from .base import Provider, ChatMessage


class CloudflareProvider(Provider):
    """Workers AI provider. Needs CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID."""

    def __init__(
        self,
        api_token: Optional[str] = None,
        account_id: Optional[str] = None,
        model_name: Optional[str] = None,
        timeout: int = 120,
    ):
        self.api_token = api_token or os.getenv("CLOUDFLARE_API_TOKEN")
        self.account_id = account_id or os.getenv("CLOUDFLARE_ACCOUNT_ID")
        if not self.api_token or not self.account_id:
            raise ValueError(
                "CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID must be set in .env"
            )
        self.model_name = (
            model_name
            or os.getenv("CLOUDFLARE_MODEL")
            or "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
        )
        self.timeout = timeout
        self.url = (
            f"https://api.cloudflare.com/client/v4/accounts/"
            f"{self.account_id}/ai/v1/chat/completions"
        )

    def name(self) -> str:
        return self.model_name

    def chat(
        self,
        messages: List[ChatMessage],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> ChatMessage:
        payload: Dict[str, Any] = {
            "model": self.model_name,
            "messages": self._convert_messages(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t["name"],
                        "description": t["description"],
                        "parameters": t["input_schema"],
                    },
                }
                for t in tools
            ]

        try:
            resp = requests.post(
                self.url,
                headers={"Authorization": f"Bearer {self.api_token}"},
                json=payload,
                timeout=self.timeout,
            )
        except requests.RequestException as e:
            return ChatMessage(role="assistant", content=f"Cloudflare request failed: {e}", error=True)

        if resp.status_code != 200:
            return ChatMessage(
                role="assistant",
                content=f"Cloudflare API error {resp.status_code}: {resp.text[:500]}", error=True,
            )
        return self._parse_response(resp.json())

    def _convert_messages(self, messages: List[ChatMessage]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for msg in messages:
            if msg.tool_results:
                for tr in msg.tool_results:
                    out.append({
                        "role": "tool",
                        "tool_call_id": tr["tool_call_id"],
                        "content": str(tr["output"]),
                    })
                continue
            entry: Dict[str, Any] = {"role": msg.role, "content": msg.content or ""}
            if msg.tool_calls:
                entry["tool_calls"] = [
                    {
                        "id": tc["id"],
                        "type": "function",
                        "function": {
                            "name": tc["name"],
                            "arguments": json.dumps(tc["arguments"]),
                        },
                    }
                    for tc in msg.tool_calls
                ]
            out.append(entry)
        return out

    def _parse_response(self, data: Dict[str, Any]) -> ChatMessage:
        # Some responses are wrapped as {"result": {...}}
        data = data.get("result", data)
        choices = data.get("choices") or []
        if not choices:
            return ChatMessage(role="assistant", content="No response from model", error=True)

        message = choices[0].get("message", {})
        tool_calls = []
        for i, tc in enumerate(message.get("tool_calls") or []):
            fn = tc.get("function", {})
            args = fn.get("arguments", {})
            if isinstance(args, str):
                try:
                    args = json.loads(args) if args else {}
                except json.JSONDecodeError:
                    args = {}
            tool_calls.append({
                "id": tc.get("id") or f"call_{i}",
                "name": fn.get("name", ""),
                "arguments": args,
            })

        return ChatMessage(
            role="assistant",
            content=message.get("content") or "",
            tool_calls=tool_calls or None,
        )
