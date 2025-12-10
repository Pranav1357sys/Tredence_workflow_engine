from typing import Dict, Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect

from app.engine.models import GraphDefinition, RunRequest, RunResponse, RunRecord
from app.engine.graph_engine import GraphEngine
from app.engine.registry import tool_registry  # noqa: F401 (imported for /tools)
from app.workflows import code_review  # noqa: F401 (registers tools on import)


app = FastAPI(
    title="Tredence AI Engineering Workflow Engine",
    version="1.1.0",
    description=(
        "Minimal agent workflow engine with FastAPI. "
        "Supports sync/async tools, branching, looping, and WebSocket log streaming."
    ),
)

engine = GraphEngine()


@app.post("/graph/create")
async def create_graph(graph_def: GraphDefinition) -> Dict[str, str]:
    """Create and register a new workflow graph.

    Returns a graph_id that can be used with /graph/run.
    """
    graph_id = engine.create_graph(graph_def)
    return {"graph_id": graph_id}


@app.post("/graph/run", response_model=RunResponse)
async def run_graph(request: RunRequest) -> RunResponse:
    """Run a graph end-to-end with an initial state (synchronous HTTP).

    Returns:
      - run_id: identifier for this execution
      - final_state: state after execution
      - logs: simple step-by-step execution log
    """
    try:
        run_record, final_state = await engine.run_graph(
            request.graph_id, request.initial_state
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return RunResponse(
        run_id=run_record.run_id,
        final_state=final_state,
        logs=run_record.logs,
    )


@app.get("/graph/state/{run_id}", response_model=RunRecord)
async def get_graph_state(run_id: str) -> RunRecord:
    """Return the current / final state of a workflow run."""
    run = engine.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@app.get("/tools")
async def list_tools() -> Dict[str, Any]:
    """Simple helper endpoint to introspect available tools."""
    from app.engine.registry import tool_registry as _registry  # local import for clarity

    return {"tools": _registry.list_tools()}


# ---------------- WebSocket: step-by-step log streaming ----------------


@app.websocket("/ws/graph/run")
async def websocket_run_graph(websocket: WebSocket) -> None:
    """Run a graph and stream logs step-by-step over WebSocket.

    Protocol:
      1. Client connects to ws://.../ws/graph/run
      2. Client sends a single JSON message:
         {
           "graph_id": "...",
           "initial_state": { ... }
         }
      3. Server streams messages for each step:
         { "type": "step", "step": ..., "node": "...", "tool": "...", "state": {...}, "result": {...} }
      4. When finished:
         { "type": "completed", "run_id": "...", "final_state": {...} }
      5. On error:
         { "type": "error", "detail": "..." }
    """
    await websocket.accept()
    try:
        first_message = await websocket.receive_json()
        graph_id = first_message["graph_id"]
        initial_state = first_message.get("initial_state", {})

        async def step_callback(step_log, state_snapshot):
            await websocket.send_json(
                {
                    "type": "step",
                    "step": step_log.step,
                    "node": step_log.node,
                    "tool": step_log.tool,
                    "state": state_snapshot,
                    "result": step_log.result,
                }
            )

        run_record, final_state = await engine.run_graph(
            graph_id, initial_state, step_callback=step_callback
        )

        await websocket.send_json(
            {
                "type": "completed",
                "run_id": run_record.run_id,
                "final_state": final_state,
            }
        )
    except WebSocketDisconnect:
        # client disconnected; nothing special to do
        return
    except Exception as exc:
        await websocket.send_json({"type": "error", "detail": str(exc)})
        await websocket.close()
