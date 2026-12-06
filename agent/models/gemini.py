"""
Google Gemini provider implementation.
"""

import os
from typing import Any, Dict, List, Optional
import json

try:
    import google.generativeai as genai
except ImportError:
    raise ImportError("Install google-genai: pip install google-genai")

from .base import Provider, ChatMessage, ToolCall


class GeminiProvider(Provider):
    """
    Gemini 2.0 Flash provider (free tier).
    """
    
    def __init__(self, api_key: Optional[str] = None, model_name: str = "gemini-2.0-flash-exp"):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "GEMINI_API_KEY not found. Set it in .env or pass to constructor."
            )
        
        genai.configure(api_key=self.api_key)
        self.model_name = model_name
        self.model = genai.GenerativeModel(model_name)
    
    def chat(
        self,
        messages: List[ChatMessage],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> ChatMessage:
        """
        Call Gemini with conversation history and optional tools.
        """
        # Convert our message format to Gemini's format
        gemini_messages = self._convert_messages(messages)
        
        # Build generation config
        config = genai.GenerationConfig(
            temperature=temperature,
            max_output_tokens=max_tokens,
        )
        
        # Convert tools to Gemini's function calling format
        gemini_tools = None
        if tools:
            gemini_tools = self._convert_tools(tools)
        
        try:
            # Start chat session
            chat = self.model.start_chat(history=gemini_messages[:-1])
            
            # Send the last message
            response = chat.send_message(
                gemini_messages[-1]["parts"],
                generation_config=config,
                tools=gemini_tools,
            )
            
            # Parse response
            return self._parse_response(response)
            
        except Exception as e:
            # Return error as assistant message
            return ChatMessage(
                role="assistant",
                content=f"Error calling Gemini: {str(e)}"
            )
    
    def name(self) -> str:
        return self.model_name
    
    def _convert_messages(self, messages: List[ChatMessage]) -> List[Dict[str, Any]]:
        """Convert our message format to Gemini's."""
        gemini_messages = []
        
        for msg in messages:
            # Skip system messages (Gemini handles them differently)
            if msg.role == "system":
                continue
            
            # Map roles
            role = "model" if msg.role == "assistant" else "user"
            
            parts = [msg.content] if msg.content else []
            
            # Add tool calls if present
            if msg.tool_calls:
                for tc in msg.tool_calls:
                    parts.append({
                        "function_call": {
                            "name": tc["name"],
                            "args": tc["arguments"]
                        }
                    })
            
            # Add tool results if present
            if msg.tool_results:
                for tr in msg.tool_results:
                    parts.append({
                        "function_response": {
                            "name": tr["name"],
                            "response": {"output": tr["output"]}
                        }
                    })
            
            gemini_messages.append({
                "role": role,
                "parts": parts
            })
        
        return gemini_messages
    
    def _convert_tools(self, tools: List[Dict[str, Any]]) -> List[Any]:
        """Convert JSON Schema tools to Gemini function declarations."""
        function_declarations = []
        
        for tool in tools:
            func = {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["input_schema"]
            }
            function_declarations.append(func)
        
        return [genai.protos.Tool(function_declarations=function_declarations)]
    
    def _parse_response(self, response) -> ChatMessage:
        """Parse Gemini response into our message format."""
        # Check for function calls
        if hasattr(response.candidates[0].content, "parts"):
            parts = response.candidates[0].content.parts
            
            tool_calls = []
            text_content = []
            
            for part in parts:
                # Text content
                if hasattr(part, "text"):
                    text_content.append(part.text)
                
                # Function call
                if hasattr(part, "function_call"):
                    fc = part.function_call
                    tool_calls.append({
                        "id": f"call_{len(tool_calls)}",
                        "name": fc.name,
                        "arguments": dict(fc.args)
                    })
            
            # Return with tool calls if present
            if tool_calls:
                return ChatMessage(
                    role="assistant",
                    content=" ".join(text_content) if text_content else "",
                    tool_calls=tool_calls
                )
        
        # Regular text response
        return ChatMessage(
            role="assistant",
            content=response.text if hasattr(response, "text") else str(response)
        )
