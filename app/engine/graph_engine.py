from __future__ import annotations

import uuid
from typing import Dict, Any, Tuple, Awaitable, Callable, Optional

from .models import GraphDefinition, RunRecord, StepLog
from .registry import tool_registry, call_tool


StepCallback = Callable[[StepLog, Dict[str, Any]], Awaitable[None]]


class GraphEngine:
    """In-memory workflow / graph engine.

    - Nodes are tools (Python callables) registered in the ToolRegistry.
    - State is a dict flowing through the graph.
    - Edges define default transitions between nodes.
    - Branching is achieved via the special '_next' key returned by a node.
    - Looping is achieved via the special '_repeat' key returned by a node.
    - '_stop' can be returned by a node to terminate the workflow early.

    A step callback can be passed to stream logs in real time (e.g. via WebSocket).
    """

    def __init__(self) -> None:
        self.graphs: Dict[str, GraphDefinition] = {}
        self.runs: Dict[str, RunRecord] = {}

    # ------- Graph management -------

    def create_graph(self, graph_def: GraphDefinition) -> str:
        graph_id = str(uuid.uuid4())
        self.graphs[graph_id] = graph_def
        return graph_id

    def get_graph(self, graph_id: str) -> GraphDefinition:
        try:
            return self.graphs[graph_id]
        except KeyError as exc:
            raise KeyError(f"Graph '{graph_id}' not found") from exc

    # ------- Execution -------

    async def run_graph(
        self,
        graph_id: str,
        initial_state: Dict[str, Any],
        step_callback: Optional[StepCallback] = None,
    ) -> Tuple[RunRecord, Dict[str, Any]]:
        graph = self.get_graph(graph_id)
        state: Dict[str, Any] = dict(initial_state)

        run_id = str(uuid.uuid4())
        run_record = RunRecord(
            run_id=run_id,
            graph_id=graph_id,
            status="running",
            state=state.copy(),
            logs=[],
        )
        self.runs[run_id] = run_record

        current_node = graph.start_node
        step_counter = 0

        while current_node is not None:
            if current_node not in graph.nodes:
                raise ValueError(f"Node '{current_node}' not defined in graph")

            tool_name = graph.nodes[current_node]
            tool_fn = tool_registry.get(tool_name)

            # Execute node
            result = await call_tool(tool_fn, state)

            # separate control keys
            control = {k: v for k, v in result.items() if k.startswith("_")}
            updates = {k: v for k, v in result.items() if not k.startswith("_")}

            # update shared state
            state.update(updates)

            # log step
            step_log = StepLog(
                step=step_counter,
                node=current_node,
                tool=tool_name,
                state_snapshot=state.copy(),
                result=result,
            )
            run_record.logs.append(step_log)
            run_record.state = state.copy()
            step_counter += 1

            # optional realtime callback (e.g. WebSocket streaming)
            if step_callback is not None:
                await step_callback(step_log, state.copy())

            # decide next node
            if control.get("_stop"):
                current_node = None
                break

            if control.get("_repeat"):
                # run same node again
                next_node = current_node
            else:
                # branch override or default edge
                next_node = control.get("_next") or graph.edges.get(current_node)

            current_node = next_node

        run_record.status = "completed"
        self.runs[run_id] = run_record
        return run_record, state

    # ------- Run inspection -------

    def get_run(self, run_id: str) -> Optional[RunRecord]:
        return self.runs.get(run_id)
