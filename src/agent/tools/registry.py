# -*- coding: utf-8 -*-
"""
Tool Registry - Agent tool registration and lookup
"""
import inspect
import logging
from typing import Callable, Dict, List, Optional, Any

logger = logging.getLogger(__name__)


class ToolRegistry:
    """Registry for agent tools with OpenAI-compatible tool format."""

    def __init__(self):
        self._tools: Dict[str, Callable] = {}
        self._tool_schemas: Dict[str, Dict[str, Any]] = {}

    def register(self, tool_fn: Callable, schema: Optional[Dict[str, Any]] = None) -> None:
        """Register a tool function with optional OpenAI schema."""
        name = getattr(tool_fn, "name", None) or tool_fn.__name__
        self._tools[name] = tool_fn
        if schema:
            self._tool_schemas[name] = schema
        else:
            # Auto-generate schema from function signature
            self._tool_schemas[name] = self._auto_schema(tool_fn, name)
        logger.debug("Registered tool: %s", name)

    def _auto_schema(self, fn: Callable, name: str) -> Dict[str, Any]:
        """Generate OpenAI tool schema from function signature."""
        sig = inspect.signature(fn)
        params = sig.parameters

        properties = {}
        required = []
        for pname, param in params.items():
            if pname in ("self", "cls"):
                continue
            if param.annotation == inspect.Parameter.empty:
                param_type = "string"
            elif param.annotation in (int, "int"):
                param_type = "integer"
            elif param.annotation in (float, "float"):
                param_type = "number"
            elif param.annotation in (bool, "bool"):
                param_type = "boolean"
            elif param.annotation in (list, List, "list"):
                param_type = "array"
            elif param.annotation in (dict, Dict, "dict"):
                param_type = "object"
            else:
                param_type = "string"

            properties[pname] = {"type": param_type}
            if param.default == inspect.Parameter.empty:
                required.append(pname)

        docstring = inspect.getdoc(fn) or ""
        description = docstring.split("\n")[0].strip()

        return {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        }

    def register_schema(self, name: str, schema: Dict[str, Any]) -> None:
        """Register a tool schema by name."""
        self._tool_schemas[name] = schema

    def get(self, name: str) -> Optional[Callable]:
        """Get a tool by name."""
        return self._tools.get(name)

    def list_tools(self) -> List[str]:
        """List all registered tool names."""
        return list(self._tools.keys())

    def to_openai_tools(self) -> List[Dict[str, Any]]:
        """Return tools in OpenAI function-calling format."""
        result = []
        for name, schema in self._tool_schemas.items():
            result.append({
                "type": "function",
                "function": {
                    "name": schema.get("name", name),
                    "description": schema.get("description", ""),
                    "parameters": schema.get("parameters", {
                        "type": "object",
                        "properties": {},
                        "required": [],
                    }),
                }
            })
        return result

    def call(self, name: str, **kwargs) -> Any:
        """Call a tool by name."""
        tool = self.get(name)
        if tool is None:
            raise ValueError(f"Tool not found: {name}")
        return tool(**kwargs)

    def execute(self, name: str, **kwargs) -> Any:
        """Execute a tool by name (alias for call)."""
        return self.call(name, **kwargs)
