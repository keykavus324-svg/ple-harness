# keykavus-engineering — PLE harness

Plan → Work → Verify agent harness for Physical-Engineering's Last Exam.

## Roles
1. **Planner** (10% time): inspects project files, writes deliverable plan
2. **Worker** (65% time): executes plan, writes deliverables, recomputes with code
3. **Verifier** (fresh context): checks paths, formats, key numbers; feeds gaps back (≤2 fix rounds)

## Model
`google-cloud/claude-opus-5-5` (see submission.yaml)

## Run
```bash
uv run python -m kit check .
uv run python eval/run.py .
```
