# -*- coding: utf-8 -*-
"""
Tool Registry - Agent tool registration and lookup
"""
import logging
from typing import Callable, Dict, List, Optional, Any

logger = logging.getLogger(__name__)


class ToolRegistry:
    """Registry for agent tools."""

    def __init__(self):
        self._tools: Dict[str, Callable] = {}

    def register(self, tool_fn: Callable) -> None:
        """Register a tool function."""
        name = getattr(tool_fn, "name", None) or tool_fn.__name__
        self._tools[name] = tool_fn
        logger.debug("Registered tool: %s", name)

    def get(self, name: str) -> Optional[Callable]:
        """Get a tool by name."""
        return self._tools.get(name)

    def list_tools(self) -> List[str]:
        """List all registered tool names."""
        return list(self._tools.keys())

    def call(self, name: str, **kwargs) -> Any:
        """Call a tool by name."""
        tool = self.get(name)
        if tool is None:
            raise ValueError(f"Tool not found: {name}")
        return tool(**kwargs)
