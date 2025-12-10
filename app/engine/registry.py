from typing import Callable, Dict, Any
import inspect


class ToolRegistry:
    """Simple in-memory registry for callable tools / node functions."""

    def __init__(self) -> None:
        self._tools: Dict[str, Callable[..., Any]] = {}

    def register(self, name: str, func: Callable[..., Any]) -> None:
        if not callable(func):
            raise ValueError("Tool must be callable")
        self._tools[name] = func

    def get(self, name: str) -> Callable[..., Any]:
        try:
            return self._tools[name]
        except KeyError as exc:
            raise KeyError(f"Tool '{name}' is not registered") from exc

    def list_tools(self) -> Dict[str, str]:
        return {name: getattr(fn, "__doc__", "") or "" for name, fn in self._tools.items()}


tool_registry = ToolRegistry()


async def call_tool(func, state: Dict[str, Any]) -> Dict[str, Any]:
    """Call a tool that may be sync or async.

    The tool receives the current mutable state dict and returns a dict
    with updates and optional control keys:
      _next   -> override next node (branching)
      _repeat -> re-run the same node (loop)
      _stop   -> stop the workflow
    """
    if inspect.iscoroutinefunction(func):
        result = await func(state)
    else:
        result = func(state)

    if result is None:
        return {}
    if not isinstance(result, dict):
        raise TypeError("Tool must return a dict (or None)")
    return result
