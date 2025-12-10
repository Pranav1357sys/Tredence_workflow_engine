from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field


class GraphDefinition(BaseModel):
    """Definition of a workflow graph.

    nodes: mapping from node name in the graph to a registered tool name.
    edges: mapping from node name to next node name (default transition).
    start_node: entry node name.
    description: optional description for documentation.
    """
    nodes: Dict[str, str]
    edges: Dict[str, str]
    start_node: str
    description: Optional[str] = None


class RunRequest(BaseModel):
    graph_id: str
    initial_state: Dict[str, Any] = Field(default_factory=dict)


class StepLog(BaseModel):
    step: int
    node: str
    tool: str
    state_snapshot: Dict[str, Any]
    result: Dict[str, Any]


class RunRecord(BaseModel):
    run_id: str
    graph_id: str
    status: str
    state: Dict[str, Any] = Field(default_factory=dict)
    logs: List[StepLog] = Field(default_factory=list)


class RunResponse(BaseModel):
    run_id: str
    final_state: Dict[str, Any]
    logs: List[StepLog]
