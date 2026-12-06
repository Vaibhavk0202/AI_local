"""
Abstract provider interface for LLM models.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class ChatMessage(BaseModel):
    """A single message in the conversation."""
    role: str  # "user", "assistant", "system"
    content: str
    tool_calls: Optional[List[Dict[str, Any]]] = None
    tool_results: Optional[List[Dict[str, Any]]] = None


class ToolCall(BaseModel):
    """A tool invocation request from the model."""
    id: str
    name: str
    arguments: Dict[str, Any]


class ToolResult(BaseModel):
    """The result of executing a tool."""
    tool_call_id: str
    output: str
    error: Optional[str] = None


class Provider(ABC):
    """
    Abstract interface for LLM providers.
    
    This ensures the agent core never depends on a specific provider.
    Swap Gemini for Claude by changing one line in loop.py.
    """
    
    @abstractmethod
    def chat(
        self,
        messages: List[ChatMessage],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> ChatMessage:
        """
        Send messages to the model and get a response.
        
        Args:
            messages: Conversation history
            tools: Available tools in JSON Schema format
            temperature: Sampling temperature
            max_tokens: Maximum tokens in response
            
        Returns:
            ChatMessage with either text content or tool calls
        """
        pass
    
    @abstractmethod
    def name(self) -> str:
        """Return the provider name (e.g., 'gemini-2.0-flash')."""
        pass
