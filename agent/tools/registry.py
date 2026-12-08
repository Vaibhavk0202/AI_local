"""
Tool registry with JSON Schema definitions.
"""

from typing import Any, Callable, Dict, List, Optional, Tuple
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
    
    def validate(
        self, name: str, arguments: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], Optional[str]]:
        """
        Check a tool call against the tool's schema.

        Returns (cleaned_arguments, None) when valid, or (arguments, error_message).
        Harmless type slips such as "30" for an integer are converted.
        """
        tool = self.get(name)
        if not tool:
            return arguments, f"Error: Tool '{name}' not found. Available: {', '.join(self.tools)}"
        if not isinstance(arguments, dict):
            return {}, f"Error: arguments for {name} must be an object"

        properties = tool.input_schema.get("properties", {})
        required = tool.input_schema.get("required", [])
        cleaned, problems = {}, []

        for key, value in arguments.items():
            if key not in properties:
                problems.append(f"unknown argument '{key}'")
                continue
            if value is None and key not in required:
                continue
            expected = properties[key].get("type")
            ok, value = _coerce(value, expected)
            if ok:
                cleaned[key] = value
            else:
                problems.append(f"'{key}' must be of type {expected}")

        problems += [f"missing required argument '{k}'" for k in required if k not in arguments]

        if problems:
            valid = ", ".join(
                f"{k} ({v.get('type', 'any')}{', required' if k in required else ''})"
                for k, v in properties.items()
            )
            return arguments, (f"Error: invalid call to {name}: {'; '.join(problems)}. "
                               f"Valid arguments: {valid}")
        return cleaned, None

    def execute(self, name: str, arguments: Dict[str, Any]) -> str:
        """Validate and execute a tool, returning a size-capped result."""
        arguments, error = self.validate(name, arguments)
        if error:
            return error

        tool = self.get(name)
        if not tool.handler:
            return f"Error: Tool '{name}' has no handler"

        try:
            result = tool.handler(**arguments)
            return cap_output(str(result))
        except Exception as e:
            return f"Error executing {name}: {str(e)}"


MAX_OUTPUT_CHARS = 12000


def cap_output(text: str, limit: int = MAX_OUTPUT_CHARS) -> str:
    """Keep one tool result from flooding the context: keep the start and the end."""
    if len(text) <= limit:
        return text
    head = int(limit * 0.7)
    return (
        text[:head]
        + f"\n... [{len(text) - limit} characters cut. Ask for less: read_file with "
          f"start_line/end_line, or search_code with file_glob.] ...\n"
        + text[-(limit - head):]
    )


def _coerce(value: Any, expected: Optional[str]) -> Tuple[bool, Any]:
    """Return (is_acceptable, possibly_converted_value)."""
    if expected == "string":
        return isinstance(value, str), value
    if expected == "integer":
        if isinstance(value, bool):
            return False, value
        if isinstance(value, int):
            return True, value
        if isinstance(value, float) and value.is_integer():
            return True, int(value)
        if isinstance(value, str) and value.strip().lstrip("-").isdigit():
            return True, int(value)
        return False, value
    if expected == "boolean":
        if isinstance(value, bool):
            return True, value
        if isinstance(value, str) and value.lower() in ("true", "false"):
            return True, value.lower() == "true"
        return False, value
    return True, value
