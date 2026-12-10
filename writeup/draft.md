# Failure Modes and Fixes: Replaying the PLE Agent Harness on Self-Hosted Open Models

## 1. The official result, and why replay matters

The official leaderboard entry for this team scored **0.759** across the 12 scored tasks
of the development bundle (`rewards.json` in our published artifacts) — the same
`checks`-based protocol that Stage 1 will run against. On top of that, we re-ran the
whole task set through the harness on self-hosted open models — twice — and got a very
different picture. The gap between "runs fine" and "scores points" is the subject of
this writeup.

## 2. Failure mode 1 — context overflow kills the session (v11)

Our first replay batch (`v11`, `logs/v11_run.log`) served `Qwen/Qwen2.5-14B-Instruct`
on a single Kaggle T4x2 slot with vLLM at an 8192-token limit. All 17 tasks exited
cleanly, but six completed in under three minutes and the served log shows, verbatim:

```
INFO ... HTTP Request: POST http://127.0.0.1:8000/v1/chat/completions ... 400 Bad Request
ERROR: '400 Client Error: ...' ... ValueError: The output length ... exceeds the maximum length
```

Each 400 killed the agent loop; `serve.py` then returned a graceful (but empty)
`done` frame, so `run_task.py` recorded `rc=0` while no deliverable existed —
`exec_status=null`. The task never had a chance: **the plumbing looked healthy and the
session was already dead.**

**Fix:** raise the served context (`--max-model-len 16384`) *and* make `serve.py`
compress what it replays — a `shorten()` helper now drops old tool outputs (keeping
head and tail) and falls back to compacting the whole transcript at the last resort.
A second failure in the same family: a worker trying to `cat` a reference PDF dumped
binary noise into the context, so we also forbid dumping binaries in the WORKER
prompt and cap tool output at 100 KB. v12 (same model, same tasks) then produced real
submissions on tasks v11 never touched.

## 3. Failure mode 2 — the worker answers instead of delivering (all batches)

v12 completed all 17 tasks with real tool activity, yet six `checks` tasks still
scored `0.0`. Reading the v12 transcripts shows why: the worker understood the task,
even produced the right numbers, but wrote them into a *chat reply* instead of the
required file — e.g. for `foundation-strategy` the plan file that `tests/test.sh`
checks was never created; for `cooling-water-flush-plan` the answer text ends at
"Provide the exact pump curve" and stops. The grading protocol only sees files on
disk (`tests/test.sh` runs against `/filesystem`), so a perfect conversational answer
is worth nothing.

**Fix (prompt-level):** the WORKER prompt now states the deliverable contract
explicitly — "write outputs first, then reply briefly; a chat-only answer scores
zero" — and asks for a final self-check that the required paths exist. This is the
cheapest high-yield change we found: same model, same budget, deliverables appear.

## 4. Failure mode 3 — protocol drift between parser families (v12 → v1.6/v1.7)

vLLM's tool parser is not portable across model families: `Qwen2.5` needs
`qwen2_json`, `Qwen3` needs `qwen3_json`, `Llama-3.1` needs `llama3_json` — and
vLLM rejects a wrong parser at startup. We now auto-detect the family from the model
config. A subtler one appeared with Llama: its chat template **rejects replayed
assistant messages containing more than one tool call** ("This model only supports
single tool-calls at once!", HTTP 400), which silently killed seven sessions in our
first Llama batch while the other ten ran to completion. One flag fixes it:
`parallel_tool_calls=false` forces single-call responses. Both fixes are in the
published `entry/serve.py`.

## 5. Cross-model replay results (same 17 tasks, same prompts, same budget)

| model | served on | wall time | checks tasks (12) | failures |
|---|---|---|---|---|
| Claude Opus 5.5 (official) | official | — | **0.759 total** (mean 0.063) | 4 zeros, 1 division |
| Qwen2.5-14B-Instruct (self-hosted) | T4x2 | 4.7 h | 0.0 | ctx-400 (v11), chat-only answers (v12) |
| Llama-3.1-8B-Instruct-AWQ (self-hosted) | T4x2 | 3.7 h | 0.0 | 7× no submission (multi-tool 400s), 4 real-but-wrong files |

Two independent failure families explain the collapse: **protocol failures**
(context overflow, parser mismatch, single-tool template limits) that prevent any
submission, and **capability failures** where a submission exists but the engineering
judgment behind it is wrong. Separating them matters: the first family is fully
fixable by harness work (and largely is, in this repo), the second is the model-size
gap the Stage 1 rubric wants us to measure honestly.

## 6. Efficiency and what we ship

- **API cost of our replays: $0** — both open models ran on one Kaggle T4x2 slot;
  wall time 3.7–4.7 h for all 17 tasks (≈13–16 min/task median), with prompt caching
  keeping vLLM's throughput above 1k tok/s after warm-up.
- The harness (`entry/serve.py`, `local_eval/run_task.py`, `grade_local.py`) is
  model-agnostic: swapping `MODEL` plus the auto-detected parser is the only change
  between rows of the table above.
- Artifacts in `artifacts/` include both replay logs, the full task transcripts, the
  rewards/score JSON, and a `verify.py` that re-checks the published scores offline.

## 7. What we would do next

The remaining `0.0` rows are dominated by deliverable-contract violations rather
than model limits — a verifier pass that *tests the required paths before the worker
replies* is the highest-leverage next change, and the fix from §2/§3 is already the
right shape for it. Beyond that, the protocol failures we catalogued are exactly the
kind of silent degradation that would eat a Stage 2 submission budget, which is why
we log every 400 and every empty `done` frame instead of trusting `rc=0`.
