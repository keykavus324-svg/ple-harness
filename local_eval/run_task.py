#!/usr/bin/env python3
"""Docker-less PLE task runner: stages a dev task, drives serve.py over the
serve protocol (v1) as the evaluator, exports artifacts, grades locally.

Usage:
  python3 run_task.py <task_id> [--serve-only] [--grade-only]
      [--model NAME] [--base-url URL] [--api-key KEY] [--effort LEVEL]

Requires root-ish writes to /filesystem, /tests, /logs (uses sudo).
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import time
import uuid

TASKS = pathlib.Path(os.environ.get("PLE_TASKS", "/home/user/comp/ple/tasks"))
ENTRY = pathlib.Path(os.environ.get("PLE_ENTRY", "/home/user/comp/ple/entry"))
PLE_LOCAL = pathlib.Path(os.environ.get("PLE_LOCAL", "/home/user/comp/ple/local_eval"))
ARTRoot = ENTRY / "artifacts"
MAX_OUT = 100_000
MAX_WRITE = 10_000_000
MAX_FRAME = 16 << 20


SUDO = [] if os.geteuid() == 0 else ["sudo"]


def log(*a):
    print(f"[{time.strftime('%H:%M:%S')}]", *a, flush=True)


def sh(cmd, **kw):
    return subprocess.run(cmd, check=False, text=True, capture_output=True, **kw)


def parse_toml(path: pathlib.Path) -> dict:
    try:
        import tomllib
    except ModuleNotFoundError:
        import tomli as tomllib  # type: ignore
    with open(path, "rb") as f:
        return tomllib.load(f)


# ---------------------------------------------------------------- staging
def stage_task(task_dir: pathlib.Path) -> tuple[str, str]:
    """Creates /filesystem (+ variants) from environment/, returns (workdir, agent_timeout)."""
    env_dir = task_dir / "environment"
    dockerfile = (env_dir / "Dockerfile").read_text() if (env_dir / "Dockerfile").exists() else ""
    # COPY filesystem/ <dest>/  (or COPY files/ <dest>/ for the complex layout)
    m = re.search(r"^COPY\s+(?:filesystem|files)/?\s+(\S+)/?\s*$", dockerfile, re.M)
    dest = (m.group(1) if m else "/filesystem").rstrip("/")
    if not dest.startswith("/"):
        dest = "/" + dest
    uid, gid = os.getuid(), os.getgid()
    # source tree: environment/filesystem/ (simple) or environment/files/ (complex)
    src_tree = env_dir / "filesystem"
    if not src_tree.exists():
        src_tree = env_dir / "files"
    # wipe the previous task's tree
    for p in ("/filesystem", "/app", "/workspace"):
        sh(SUDO + ["rm", "-rf", p])
    sh(SUDO + ["mkdir", "-p", dest])
    if src_tree.exists():
        r = sh(SUDO + ["cp", "-a", str(src_tree) + "/.", dest + "/"])
        if r.returncode != 0:
            raise RuntimeError(f"copy failed: {r.stderr}")
    else:
        log("no source tree for", task_dir.name, "- staging empty", dest)
    sh(SUDO + ["chown", "-R", f"{uid}:{gid}", dest])
    # Dockerfile symlinks (ln -s X /workspace etc.)
    for lm in re.finditer(r"^RUN\s+ln\s+-s\s+(\S+)\s+(\S+)\s*$", dockerfile, re.M):
        target, link = lm.group(1), lm.group(2)
        if link.startswith("/"):
            sh(SUDO + ["rm", "-rf", link])
            sh(SUDO + ["ln", "-s", target, link])
    # pip requirements (agent-visible python environment)
    req = env_dir / "requirements.txt"
    if req.exists():
        log("pip install task requirements...")
        pr = sh([sys.executable, "-m", "pip", "install", "-q", "-r", str(req)])
        if pr.returncode != 0:
            log("pip warning:", (pr.stderr or "")[-400:])
    # /tests + /logs/verifier for later grading
    tests = task_dir / "tests"
    sh(SUDO + ["rm", "-f", "/tests"])
    sh(SUDO + ["ln", "-s", str(tests), "/tests"])
    sh(SUDO + ["rm", "-rf", "/logs/verifier"])
    sh(SUDO + ["mkdir", "-p", "/logs/verifier"])
    sh(SUDO + ["chown", "-R", f"{uid}:{gid}", "/logs/verifier"])

    cfg = parse_toml(task_dir / "task.toml")
    workdir = cfg.get("environment", {}).get("workdir") or dest
    agent_timeout = cfg.get("agent", {}).get("timeout_sec") or 21600
    # Dev-batch budget: cap per-task agent time so all tasks fit the GPU
    # session (default30min; override with PLE_TASK_TIMEOUT env, seconds).
    cap = int(os.environ.get("PLE_TASK_TIMEOUT", "1800"))
    agent_timeout = min(int(agent_timeout), cap)
    return workdir, int(agent_timeout)


# ---------------------------------------------------------------- evaluator
class Evaluator:
    def __init__(self, workdir: str, agent_timeout: int, exec_timeout: int):
        self.workdir = workdir
        self.agent_timeout = agent_timeout
        self.exec_timeout = exec_timeout
        self.usage: dict[str, int] = {}
        self.logs: list[str] = []
        self.trace: list[dict] = []
        self.final_message = ""
        self.end_reason = ""
        self.exec_count = 0

    async def handle(self, msg: dict) -> dict | None:
        """Returns a result frame, or None for one-way messages."""
        t = msg.get("type")
        rid = msg.get("id")
        if t == "exec":
            return await self._exec(msg)
        if t == "read_file":
            return self._read(msg)
        if t == "write_file":
            return self._write(msg)
        if t == "http":
            return {"type": "result", "id": rid, "ok": False,
                    "error": "no mcp servers in local runner"}
        if t == "log":
            self.logs.append(msg.get("text", ""))
            return None
        if t == "usage":
            for k in ("input_tokens", "output_tokens", "cache_read_tokens"):
                self.usage[k] = self.usage.get(k, 0) + int(msg.get(k) or 0)
            return None
        if t == "done":
            self.final_message = msg.get("final_message", "")
            self.end_reason = "done"
            return None
        if t == "error":
            self.end_reason = f"error: {msg.get('message', '')}"
            return None
        # malformed / unknown
        return {"type": "result", "id": rid, "ok": False, "error": f"unknown type {t!r}"}

    async def _exec(self, msg: dict) -> dict:
        rid = msg.get("id")
        cmd = msg.get("command") or ""
        if not cmd:
            return {"type": "result", "id": rid, "ok": False, "error": "empty command"}
        req_to = msg.get("timeout_sec") or 120
        left = self.agent_timeout - (time.time() - self.t0) if self.agent_timeout else None
        timeout = min(int(req_to), self.exec_timeout)
        if left is not None:
            timeout = max(1, min(timeout, int(left) - 2))
        self.exec_count += 1
        t_start = time.time()
        try:
            proc = await asyncio.create_subprocess_exec(
                "bash", "-c", cmd,
                cwd=self.workdir,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                env=self.env(),
            )
            try:
                out, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
                timed_out = False
                exit_code = proc.returncode
            except asyncio.TimeoutError:
                proc.kill()
                out, _ = await asyncio.communicate()
                timed_out = True
                exit_code = 124
        except Exception as exc:  # noqa: BLE001
            return {"type": "result", "id": rid, "ok": False, "error": str(exc)}
        text = out.decode("utf-8", "replace")
        truncated = False
        if len(text.encode()) > MAX_OUT:
            b = text.encode()
            head, tail = b[: MAX_OUT // 2], b[-MAX_OUT // 2:]
            text = head.decode("utf-8", "replace") + "\n...[truncated]...\n" + tail.decode("utf-8", "replace")
            truncated = True
        self.trace.append({
            "i": self.exec_count, "cmd": cmd[:400], "exit": exit_code,
            "sec": round(time.time() - t_start, 1), "timed_out": timed_out,
        })
        return {"type": "result", "id": rid, "exit_code": exit_code,
                "output": text, "truncated": truncated, "timed_out": timed_out}

    def env(self) -> dict:
        e = dict(os.environ)
        e.pop("OPENAI_API_KEY", None)
        return e

    def _resolve(self, path: str) -> pathlib.Path | None:
        p = pathlib.Path(path)
        if not p.is_absolute():
            p = pathlib.Path(self.workdir) / p
        return p

    def _read(self, msg: dict) -> dict:
        rid = msg.get("id")
        p = self._resolve(msg.get("path") or "")
        try:
            if not p or not p.is_file():
                return {"type": "result", "id": rid, "ok": False, "error": "not a regular file"}
            b = p.read_bytes()
            truncated = len(b) > 10_000_000
            b = b[:10_000_000]
            return {"type": "result", "id": rid, "ok": True,
                    "content_b64": base64.b64encode(b).decode(),
                    "size": len(b), "truncated": truncated}
        except Exception as exc:  # noqa: BLE001
            return {"type": "result", "id": rid, "ok": False, "error": str(exc)}

    def _write(self, msg: dict) -> dict:
        rid = msg.get("id")
        p = self._resolve(msg.get("path") or "")
        try:
            b = base64.b64decode(msg.get("content_b64") or "")
            if len(b) > MAX_WRITE:
                return {"type": "result", "id": rid, "ok": False, "error": "payload too large"}
            p.parent.mkdir(parents=True, exist_ok=True)
            if msg.get("append"):
                with open(p, "ab") as f:
                    f.write(b)
            else:
                p.write_bytes(b)
            return {"type": "result", "id": rid, "ok": True, "size": len(b)}
        except Exception as exc:  # noqa: BLE001
            return {"type": "result", "id": rid, "ok": False, "error": str(exc)}

    t0 = 0.0


async def drive(port: int, ev: Evaluator, instruction: str, workdir: str,
                agent_timeout: int, mcp_servers: list) -> None:
    import websockets
    url = f"ws://127.0.0.1:{port}"
    # wait for the server to accept connections
    ws = None
    for _ in range(120):
        try:
            ws = await websockets.connect(url, max_size=MAX_FRAME, ping_interval=None)
            break
        except Exception:  # noqa: BLE001
            await asyncio.sleep(1)
    if ws is None:
        raise RuntimeError("serve.py did not come up on port %d" % port)
    ev.t0 = time.time()
    async with ws:
        await ws.send(json.dumps({
            "type": "task", "protocol": 1, "session": uuid.uuid4().hex[:16],
            "instruction": instruction, "workdir": workdir,
            "limits": {"agent_timeout_sec": agent_timeout,
                       "exec_timeout_sec": ev.exec_timeout,
                       "max_output_bytes": MAX_OUT, "max_write_bytes": MAX_WRITE},
            "mcp_servers": mcp_servers,
        }))
        while True:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=max(60, agent_timeout + 600))
            except asyncio.TimeoutError:
                ev.end_reason = ev.end_reason or "evaluator: no frames (timeout)"
                break
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            res = await ev.handle(msg)
            if res is not None:
                await ws.send(json.dumps(res))
            if ev.end_reason:
                break


# ---------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("task_id")
    ap.add_argument("--model", default=os.environ.get("MODEL_NAME", "qwen2.5-14b-instruct"))
    ap.add_argument("--base-url", default=os.environ.get("OPENAI_BASE_URL", "http://127.0.0.1:8000/v1"))
    ap.add_argument("--api-key", default=os.environ.get("OPENAI_API_KEY", "local"))
    ap.add_argument("--effort", default=os.environ.get("REASONING_EFFORT", ""))
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8765")))
    ap.add_argument("--no-grade", action="store_true")
    args = ap.parse_args()

    task_dir = TASKS / args.task_id
    workdir, agent_timeout = stage_task(task_dir)
    log("staged", args.task_id, "workdir", workdir, "timeout", agent_timeout)

    instruction = (task_dir / "instruction.md").read_text()
    cfg = parse_toml(task_dir / "task.toml")
    mcp_servers = []  # dev tasks served none in the official runs we inspected

    env = dict(os.environ)
    env.update({
        "MODEL_NAME": args.model,
        "OPENAI_BASE_URL": args.base_url,
        "OPENAI_API_KEY": args.api_key,
        "PORT": str(args.port),
    })
    if args.effort:
        env["REASONING_EFFORT"] = args.effort
    serve = subprocess.Popen(
        [sys.executable, str(ENTRY / "serve.py")],
        cwd=str(ENTRY), env=env,
        stdout=open(os.environ.get("TMPDIR", "/tmp") + "/serve_%s.log" % args.task_id, "w"),
        stderr=subprocess.STDOUT,
    )
    ev = Evaluator(workdir, agent_timeout, exec_timeout=600)
    try:
        asyncio.run(drive(args.port, ev, instruction, workdir, agent_timeout, mcp_servers))
    finally:
        serve.send_signal(signal.SIGTERM)
        try:
            serve.wait(timeout=15)
        except subprocess.TimeoutExpired:
            serve.kill()
    log("ended:", ev.end_reason or "(no end frame)", "| execs:", ev.exec_count,
        "| usage:", ev.usage)

    # ---- export artifacts
    out_dir = ARTRoot / args.task_id
    if out_dir.exists():
        shutil.rmtree(out_dir)
    files_root = out_dir / "files"
    # copy every path the task declares as an artifact (plus the whole workdir
    # tree under /filesystem and /app for inspection, capped)
    declared = cfg.get("artifacts") or []
    for art in declared:
        src = pathlib.Path(art)
        if not src.is_absolute():
            src = pathlib.Path(workdir) / art
        if src.exists():
            dst = files_root / art.lstrip("/")
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dst)
    # keep a compact view of any other top-level outputs the agent wrote
    for base in ("/filesystem", "/app"):
        b = pathlib.Path(base)
        if b.exists():
            # only output/ dirs to stay under the512MiB artifact cap
            for outp in b.glob("*/output"):
                rel = outp.relative_to("/")
                dst = files_root / rel
                if not dst.exists():
                    shutil.copytree(outp, dst, dirs_exist_ok=True)
    (out_dir / "final_message.md").write_text(ev.final_message or "")
    (out_dir / "local_trace.json").write_text(json.dumps({
        "task": args.task_id, "model": args.model, "end": ev.end_reason,
        "execs": ev.exec_count, "usage": ev.usage,
        "logs": ev.logs[-200:], "trace": ev.trace,
    }, indent=1))
    log("artifacts ->", out_dir)

    if not args.no_grade:
        g = subprocess.run(
            [sys.executable, str(PLE_LOCAL / "grade_local.py"),
             args.task_id, str(out_dir)],
            text=True, capture_output=True, timeout=5400,
        )
        print(g.stdout)
        if g.returncode != 0:
            print(g.stderr, file=sys.stderr)


if __name__ == "__main__":
    main()
