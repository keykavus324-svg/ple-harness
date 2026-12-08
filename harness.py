"""Harness core for the PLE entry (serve.py hosts the WebSocket server).

The competition requires `serve.py` and `harness.py` in the repository root.
`serve.py` implements the evaluator's serve-protocol (v1) server and delegates
each task to the plan-work-verify loop; this module re-exports that core so the
agent logic can be imported and tested standalone:

    from harness import solve

Stages inside solve (time-budgeted):
  1. planner   - inspect the project, write a delivery plan (read-only)
  2. worker    - produce the deliverables from the plan (early complete zip)
  3. verifier  - fresh-context check -> PASS or a numbered gap list
  4. fix rounds - gaps fed back to the worker (<= MAX_FIX_ROUNDS)
"""

from serve import (  # noqa: F401
    agent,
    solve,
    PLANNER,
    WORKER,
    VERIFIER,
    PLAN_SHARE,
    CHECK_SHARE,
    MAX_FIX_ROUNDS,
    discover_mcp,
    mcp_tools,
)
