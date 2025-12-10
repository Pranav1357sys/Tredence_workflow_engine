"""Sample workflow: Code Review Mini-Agent (Option A).

Steps:
1. Extract functions
2. Check complexity
3. Detect basic issues
4. (Optional) Async external analysis
5. Suggest improvements
6. Loop until quality_score >= threshold
"""

from typing import Dict, Any
import asyncio

from app.engine.registry import tool_registry


def extract_functions(state: Dict[str, Any]) -> Dict[str, Any]:
    """Very naive function extractor: count 'def ' occurrences."""
    code: str = state.get("code", "")
    num_functions = code.count("def ")
    return {
        "num_functions": num_functions,
    }


def check_complexity(state: Dict[str, Any]) -> Dict[str, Any]:
    """Assign a simple complexity score based on lines and functions."""
    code: str = state.get("code", "")
    num_lines = len(code.splitlines())
    num_functions = state.get("num_functions", 0)

    # toy heuristic complexity
    complexity_score = num_lines * 0.1 + num_functions * 1.5
    return {
        "complexity_score": complexity_score,
    }


def detect_basic_issues(state: Dict[str, Any]) -> Dict[str, Any]:
    """Detect a few rule-based issues (very simplified)."""
    code: str = state.get("code", "")
    issues = []

    if "TODO" in code:
        issues.append("Contains TODOs")
    if len(code) > 2000:
        issues.append("File is quite large")
    if state.get("complexity_score", 0) > 25:
        issues.append("High complexity score")

    return {
        "issues": issues,
        "issue_count": len(issues),
    }


async def async_external_analysis(state: Dict[str, Any]) -> Dict[str, Any]:
    """Simulate a long-running async external analysis.

    This demonstrates that the engine can await async tools for
    long-running operations such as calling external APIs or services.
    """
    await asyncio.sleep(1.0)  # simulate latency
    # produce a small signal that can influence quality
    return {"external_quality_signal": 1.0}


def suggest_improvements(state: Dict[str, Any]) -> Dict[str, Any]:
    """Generate a naive quality score and suggestions, loop until threshold met.

    This node can request another loop over the pipeline by setting _next or
    can stop the workflow if the quality threshold is met.
    """
    threshold = state.get("quality_threshold", 8)
    issue_count = state.get("issue_count", 0)
    complexity_score = state.get("complexity_score", 0)
    external_signal = state.get("external_quality_signal", 0.0)

    # Start from 10, subtract penalties, add bonus for external signal
    quality_score = 10.0
    quality_score -= min(issue_count * 1.5, 5)
    quality_score -= min(complexity_score / 20.0, 3)
    quality_score += min(external_signal, 2.0)

    suggestions = []
    if issue_count > 0:
        suggestions.append("Resolve detected issues.")
    if complexity_score > 25:
        suggestions.append("Refactor large or complex functions.")
    if len(suggestions) == 0:
        suggestions.append("Looks good overall. Consider adding docstrings / tests if missing.")

    control: Dict[str, Any] = {}
    if quality_score < threshold:
        # Ask engine to repeat from the first node in the graph.
        control["_next"] = "extract"
    else:
        control["_stop"] = True

    return {
        "quality_score": quality_score,
        "suggestions": suggestions,
        **control,
    }


# Register tools in the global registry
tool_registry.register("extract_functions", extract_functions)
tool_registry.register("check_complexity", check_complexity)
tool_registry.register("detect_basic_issues", detect_basic_issues)
tool_registry.register("async_external_analysis", async_external_analysis)
tool_registry.register("suggest_improvements", suggest_improvements)
