"""
Tool registry with JSON Schema definitions.
"""

from typing import Any, Callable, Dict, List, Optional
from pydantic import BaseModel


class Tool(BaseModel):
    """A tool that the agent can use."""
    name: str
    description: str
    input_schema: Dict[str, Any]
    handler: Optional[Callable] = None
    
    class Config:
        arbitrary_types_allowed = True


class ToolRegistry:
    """
    Central registry for all agent tools.
    
    Tools are defined with JSON Schema and registered with handler functions.
    """
    
    def __init__(self):
        self.tools: Dict[str, Tool] = {}
    
    def register(
        self,
        name: str,
        description: str,
        input_schema: Dict[str, Any],
        handler: Callable
    ) -> None:
        """Register a new tool."""
        tool = Tool(
            name=name,
            description=description,
            input_schema=input_schema,
            handler=handler
        )
        self.tools[name] = tool
    
    def get(self, name: str) -> Optional[Tool]:
        """Get a tool by name."""
        return self.tools.get(name)
    
    def list_schemas(self) -> List[Dict[str, Any]]:
        """
        Return all tools as JSON Schema for the LLM.
        
        This is what gets passed to the model's tools parameter.
        """
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.input_schema
            }
            for tool in self.tools.values()
        ]
    
    def execute(self, name: str, arguments: Dict[str, Any]) -> str:
        """Execute a tool and return the result."""
        tool = self.get(name)
        if not tool:
            return f"Error: Tool '{name}' not found"
        
        if not tool.handler:
            return f"Error: Tool '{name}' has no handler"
        
        try:
            result = tool.handler(**arguments)
            return str(result)
        except Exception as e:
            return f"Error executing {name}: {str(e)}"
