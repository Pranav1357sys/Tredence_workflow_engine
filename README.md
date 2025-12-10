# Tredence AI Engineering Assignment – Workflow Engine
## Project Structure

```text
tredence_workflow_engine/
│── app/
│   ├── main.py                # FastAPI app + REST + WebSocket endpoints
│   ├── engine/
│   │   ├── graph_engine.py    # Core graph / workflow engine
│   │   ├── models.py          # Pydantic models for graphs and runs
│   │   └── registry.py        # Tool registry + async-aware tool caller
│   └── workflows/
│       └── code_review.py     # Example workflow: Code Review Mini-Agent
│── requirements.txt
│── README.md
```

---

## How to Run This Project :

### 1. Install Python

Install from https://www.python.org/ and ensure **“Add Python to PATH”** is checked.

Verify installation:

```bash
python --version
```

You should see Python 3.9+.

---

### 2. Create and Activate a Virtual Environment

From inside the project folder (`tredence_workflow_engine`):

```bash
python -m venv venv
```

Activate:

- **Windows:**

  ```bash
  venv\Scripts\activate
  ```

- **macOS / Linux:**

  ```bash
  source venv/bin/activate
  ```

---

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

---

### 4. Start the FastAPI Server

```bash
uvicorn app.main:app --reload
```

If successful, you should see:

```text
Uvicorn running on http://127.0.0.1:8000
```

---

### 5. Open the Interactive API Docs

Open your browser and visit:

👉 `http://127.0.0.1:8000/docs`

This is the Swagger UI where you can try all endpoints.

---

## Using the Workflow Engine (HTTP APIs)

### Step 1: Create a Graph

Endpoint: **`POST /graph/create`**

Example body to create the Code Review Mini-Agent workflow:

```json
{
  "nodes": {
    "extract": "extract_functions",
    "complexity": "check_complexity",
    "issues": "detect_basic_issues",
    "async_analysis": "async_external_analysis",
    "suggest": "suggest_improvements"
  },
  "edges": {
    "extract": "complexity",
    "complexity": "issues",
    "issues": "async_analysis",
    "async_analysis": "suggest"
  },
  "start_node": "extract",
  "description": "Code Review Mini-Agent with async external analysis"
}
```

Click **Execute** and copy the returned `graph_id`.

---

### Step 2: Run the Graph (HTTP)

Endpoint: **`POST /graph/run`**

Example request:

```json
{
  "graph_id": "PASTE_GRAPH_ID_HERE",
  "initial_state": {
    "code": "def add(a, b):\n    return a + b\n# TODO: improve error handling\n",
    "quality_threshold": 8
  }
}
```

The response (`RunResponse`) contains:

- `run_id` – identifier of this execution
- `final_state` – final state dict after workflow completes
- `logs` – array of step logs (node name, tool, state snapshot, result)

---

### Step 3: Fetch Run State Later

Endpoint: **`GET /graph/state/{run_id}`**

Path parameter: `run_id` (from the `/graph/run` response).

This returns a `RunRecord`:

- `status` – `"completed"` in this synchronous implementation
- `state` – latest state snapshot
- `logs` – full execution log

---

### Helper: List Registered Tools

Endpoint: **`GET /tools`**

Returns the available tools and their docstrings.

---

##  WebSocket: Streaming Logs Step-by-Step 

To demonstrate the optional WebSocket feature from the assignment:

Endpoint: **`GET /ws/graph/run`** (WebSocket)

Protocol:

1. Client connects to:

   ```text
   ws://127.0.0.1:8000/ws/graph/run
   ```

2. After connecting, client sends a single JSON message:

   ```json
   {
     "graph_id": "PASTE_GRAPH_ID_HERE",
     "initial_state": {
       "code": "def add(a, b):\n    return a + b\n# TODO: improve error handling\n",
       "quality_threshold": 8
     }
   }
   ```

3. The server streams messages for each step in the workflow:

   ```json
   {
     "type": "step",
     "step": 0,
     "node": "extract",
     "tool": "extract_functions",
     "state": { "...": "..." },
     "result": { "...": "..." }
   }
   ```

4. When the workflow completes:

   ```json
   {
     "type": "completed",
     "run_id": "some-run-id",
     "final_state": { "...": "..." }
   }
   ```

5. On error:

   ```json
   {
     "type": "error",
     "detail": "error message"
   }
   ```

### Example Using `websocat` or `wscat`

If you have `wscat` installed:

```bash
wscat -c ws://127.0.0.1:8000/ws/graph/run
```

Then paste:

```json
{"graph_id": "PASTE_GRAPH_ID_HERE", "initial_state": {"code": "def add(a, b):\n    return a + b\n", "quality_threshold": 8}}
```

You will see step-by-step logs as the workflow executes.

---

## How the Engine Works

### Nodes

- Logical names like `"extract"`, `"complexity"`, `"issues"`, `"async_analysis"`, `"suggest"`.
- Each node maps to a registered tool function name via `GraphDefinition.nodes`.
- Tools are plain Python functions (or async functions) that:
  - Receive the shared `state: Dict[str, Any]`
  - Return a dict with:
    - regular keys → merged into shared state
    - control keys (starting with `_`) → influence graph flow

### State

- A mutable dictionary passed through the workflow.
- Each node can read and update shared state.
- Snapshots per step are stored in `StepLog.state_snapshot`.

### Edges

- `GraphDefinition.edges[node] = next_node` defines default transitions.
- Nodes can override the next node by returning:

  ```python
  {"_next": "some_other_node"}
  ```

  This implements **branching**.

### Looping

- A node can instruct the engine to:
  - Re-run itself via `{"_repeat": True}`, or
  - Jump back to an earlier node via `{"_next": "extract"}`.
- In the Code Review Mini-Agent, `suggest_improvements` loops back to `"extract"` while `quality_score < quality_threshold`.

### Stopping

- A node can stop the workflow early via:

  ```python
  {"_stop": True}
  ```

---

## Example Workflow Implemented – Code Review Mini-Agent (Option A)

Implements:

1. `extract_functions`
2. `check_complexity`
3. `detect_basic_issues`
4. `async_external_analysis` (async, long-running simulation)
5. `suggest_improvements`
6. Loop until `quality_score >= quality_threshold`

State fields:

- `code`: source code string
- `num_functions`: counted `def` occurrences
- `complexity_score`: simple heuristic based on lines + functions
- `issues`: list of detected issues
- `issue_count`: number of issues
- `external_quality_signal`: result of async external analysis
- `quality_score`: final quality score
- `quality_threshold`: threshold to stop looping (defaults to 8 if not provided)

---

##  What I Would Improve With More Time

- **Persistent storage**  
  Store graphs and runs in SQLite/Postgres (e.g., via SQLAlchemy), including timestamps and simple querying.

- **Richer graph model**  
  - Explicit conditional edges (true/false branches)
  - Parallel branches and joins

- **CLI / tooling**  
  - Command-line runner for workflows  
  - Static validation of graph definitions

- **Richer analysis for the sample workflow**  
  - Use Python's `ast` module for real function parsing
  - More realistic code quality rules and scoring

---

##  Summary

This submission covers:

- All **core requirements** from the assignment:
  - Graph engine with nodes, edges, shared state
  - Branching & looping
  - Tool registry
  - FastAPI endpoints
  - Example agent workflow
- Plus both **optional enhancements**:
  - WebSocket endpoint for streaming logs step-by-step
  - Async execution of a long-running tool

It is structured, documented, and ready to be run and reviewed.