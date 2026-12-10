#!/usr/bin/env python3
"""Grade one PLE dev task locally, without Docker.

Mirrors the verifier container: /filesystem holds the task's files (or the
exported artifacts tree), /tests is the task's tests/ folder, /logs/verifier
receives reward.txt/reward.json/metrics.json, then `bash /tests/test.sh` runs
the frozen grader chain (harbor_adapter -> run_grade -> paper_score).

Usage:
  python3 grade_local.py <task_id> <files_dir_or_zip>

  <files_dir_or_zip>  an artifacts/<task>/files directory (its content is
                      copied to /) OR a submission.zip (placed at the task's
                      primary artifact path from task.toml)

Prints a JSON line: {"task": ..., "reward": float|None, "status": str}
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

TASKS = pathlib.Path("/home/user/comp/ple/tasks")
VENV = pathlib.Path("/home/user/comp/ple/local_eval/venv")


SUDO = [] if os.geteuid() == 0 else ["sudo"]


def sh(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=False, text=True, capture_output=True, **kw)


def ensure_venv(requirements: pathlib.Path) -> None:
    marker = VENV / f".req-{hash(str(requirements) + str(requirements.stat().st_mtime)) & 0xFFFFFFFF:08x}"
    if marker.exists():
        return
    if not (VENV / "bin" / "python").exists():
        sh([sys.executable, "-m", "venv", str(VENV)])
    pip = str(VENV / "bin" / "pip")
    r = sh([pip, "install", "-q", "-r", str(requirements)])
    if r.returncode != 0:
        print(f"[deps] pip failed:\n{r.stdout}\n{r.stderr}", file=sys.stderr)
        sys.exit(2)
    marker.write_text("ok")


def stage(files_dir: pathlib.Path | None, zip_path: pathlib.Path | None, task_dir: pathlib.Path) -> str:
    """Populate /filesystem (and clean /logs/verifier). Returns artifact path."""
    uid, gid = os.getuid(), os.getgid()
    sh(SUDO + ["rm", "-rf", "/filesystem", "/logs/verifier"])
    sh(SUDO + ["mkdir", "-p", "/filesystem", "/logs/verifier"])
    sh(SUDO + ["chown", "-R", f"{uid}:{gid}", "/filesystem", "/logs/verifier"])
    if files_dir is not None:
        r = sh(SUDO + ["cp", "-a", str(files_dir) + "/.", "/"])
        if r.returncode != 0:
            raise RuntimeError(f"stage copy failed: {r.stderr}")
    # primary artifact path from task.toml
    toml_txt = (task_dir / "task.toml").read_text()
    m = re.search(r'^artifacts\s*=\s*\[\s*"([^"]+)"', toml_txt, re.M)
    art = m.group(1) if m else None
    if zip_path is not None:
        if not art:
            raise RuntimeError("task.toml declares no artifacts path")
        dst = pathlib.Path("/" + art.lstrip("/")).parent
        sh(SUDO + ["mkdir", "-p", str(dst)])
        sh(SUDO + ["chown", "-R", f"{os.getuid()}:{os.getgid()}", str(dst)])
        sh(SUDO + ["cp", str(zip_path), str(dst / "submission.zip")])
    if not art:
        art = "/filesystem/output/submission.zip"
    return art


def main() -> None:
    task_id = sys.argv[1]
    src = pathlib.Path(sys.argv[2])
    task_dir = TASKS / task_id
    if not task_dir.is_dir():
        sys.exit(f"no such task: {task_dir}")

    zip_path = None
    files_dir = None
    if src.is_file() and src.suffix == ".zip":
        zip_path = src
    elif src.is_dir():
        # accept either .../files or the artifacts/<task> dir containing files/
        files_dir = src / "files" if (src / "files").is_dir() else src
    else:
        sys.exit(f"bad source: {src}")

    art = stage(files_dir, zip_path, task_dir)

    tests = task_dir / "tests"
    req = tests / "requirements.txt"
    if req.exists():
        ensure_venv(req)

    # /tests -> this task's tests (absolute, like the verifier container)
    sh(SUDO + ["rm", "-f", "/tests"])
    r = sh(SUDO + ["ln", "-s", str(tests), "/tests"])
    if r.returncode != 0:
        raise RuntimeError(r.stderr)

    env = dict(os.environ)
    env["PATH"] = f"{VENV}/bin:" + env["PATH"]
    t0 = time.time()
    proc = subprocess.run(
        ["bash", "/tests/test.sh"],
        cwd="/filesystem",
        env=env,
        text=True,
        capture_output=True,
        timeout=5400,
    )
    dt = time.time() - t0
    logdir = pathlib.Path("/logs/verifier")
    reward = None
    status = "NO_REWARD"
    for name in ("reward.json", "reward.txt"):
        p = logdir / name
        if p.exists():
            txt = p.read_text().strip()
            try:
                obj = json.loads(txt)
                if isinstance(obj, dict):
                    reward = obj.get("reward", obj.get("score"))
                    status = obj.get("status", status)
                else:
                    reward = float(obj)
                    status = "OK"
            except ValueError:
                reward = float(txt) if re.fullmatch(r"[0-9.eE+-]+", txt) else None
            break
    metrics = {}
    mp = logdir / "metrics.json"
    if mp.exists():
        try:
            metrics = json.loads(mp.read_text())
        except ValueError:
            metrics = {}
    out = {
        "task": task_id,
        "reward": reward,
        "status": status,
        "exec_status": metrics.get("exec_status", metrics.get("status")),
        "combined_score": metrics.get("combined_score"),
        "wall_sec": round(dt, 1),
        "test_exit": proc.returncode,
        "stdout_tail": (proc.stdout or "")[-500:],
        "stderr_tail": (proc.stderr or "")[-500:],
    }
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
