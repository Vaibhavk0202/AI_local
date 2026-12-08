"""
Google Gemini provider implementation.
"""

import os
from typing import Any, Dict, List, Optional
import json

try:
    from google import genai
except ImportError:
    raise ImportError("Install google-genai: pip install google-genai")

from .base import Provider, ChatMessage, ToolCall


class GeminiProvider(Provider):
    """
    Gemini 2.0 Flash provider (free tier).
    """
    
    def __init__(self, api_key: Optional[str] = None, model_name: str = "gemini-3.8-flash"):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "GEMINI_API_KEY not found. Set it in .env or pass to constructor."
            )
        
        # Create client - let it use default timeout
        self.client = genai.Client(api_key=self.api_key)
        self.model_name = model_name
    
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
        from google.genai import types
        
        # Convert our message format to Gemini's format
        contents = self._convert_messages(messages)
        
        # Convert tools to Gemini's function calling format
        gemini_tools = None
        if tools:
            gemini_tools = self._convert_tools(tools)
        
        # Build config using types.GenerateContentConfig
        config_params = {
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }
        
        # Add tools if present
        if gemini_tools:
            config_params["tools"] = gemini_tools
            # Disable automatic function calling to avoid thought_signature requirement
            config_params["automatic_function_calling"] = types.AutomaticFunctionCallingConfig(
                disable=True
            )
        
        config = types.GenerateContentConfig(**config_params)
        
        try:
            # Generate content with timeout
            import time
            start_time = time.time()
            
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=contents,
                config=config,
            )
            
            elapsed = time.time() - start_time
            print(f"  API call took {elapsed:.2f}s")
            
            # Parse response
            return self._parse_response(response)
            
        except Exception as e:
            # Return error as assistant message
            error_msg = f"Error calling Gemini: {str(e)}"
            print(f"  ❌ {error_msg}")
            return ChatMessage(
                role="assistant",
                content=error_msg, error=True
            )
    
    def name(self) -> str:
        return self.model_name
    
    def _convert_messages(self, messages: List[ChatMessage]) -> List[Dict[str, Any]]:
        """Convert our message format to Gemini's."""
        contents = []
        
        for msg in messages:
            # Skip system messages for now (can be added as first user message)
            if msg.role == "system":
                # Could prepend to first user message
                continue
            
            # Map roles
            role = "model" if msg.role == "assistant" else "user"
            
            parts = []
            if msg.content:
                parts.append({"text": msg.content})
            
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
            
            contents.append({
                "role": role,
                "parts": parts
            })
        
        return contents
    
    def _convert_tools(self, tools: List[Dict[str, Any]]) -> List[Any]:
        """Convert JSON Schema tools to Gemini function declarations."""
        from google.genai import types
        
        function_declarations = []
        
        for tool in tools:
            # Create function declaration
            func_decl = types.FunctionDeclaration(
                name=tool["name"],
                description=tool["description"],
                parameters_json_schema=tool["input_schema"]
            )
            function_declarations.append(func_decl)
        
        # Wrap in Tool object
        return [types.Tool(function_declarations=function_declarations)]
    
    def _parse_response(self, response) -> ChatMessage:
        """Parse Gemini response into our message format."""
        try:
            # Check if response has candidates
            if not response.candidates:
                return ChatMessage(
                    role="assistant",
                    content="No response from model"
                )
            
            candidate = response.candidates[0]
            
            # Check for content parts
            if hasattr(candidate.content, "parts") and candidate.content.parts:
                parts = candidate.content.parts
                
                tool_calls = []
                text_content = []
                
                for part in parts:
                    # Text content
                    if hasattr(part, "text") and part.text:
                        text_content.append(part.text)
                    
                    # Function call
                    if hasattr(part, "function_call") and part.function_call:
                        fc = part.function_call
                        tool_calls.append({
                            "id": f"call_{len(tool_calls)}",
                            "name": fc.name,
                            "arguments": dict(fc.args) if hasattr(fc, "args") else {}
                        })
                
                # Return with tool calls if present
                if tool_calls:
                    return ChatMessage(
                        role="assistant",
                        content=" ".join(text_content) if text_content else "",
                        tool_calls=tool_calls
                    )
                
                # Return text content
                if text_content:
                    return ChatMessage(
                        role="assistant",
                        content=" ".join(text_content)
                    )
            
            # Fallback: try to get text directly
            if hasattr(response, "text"):
                return ChatMessage(
                    role="assistant",
                    content=response.text
                )
            
            # Last resort
            return ChatMessage(
                role="assistant",
                content=str(response)
            )
            
        except Exception as e:
            return ChatMessage(
                role="assistant",
                content=f"Error parsing response: {str(e)}", error=True
            )
