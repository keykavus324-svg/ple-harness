#!/usr/bin/env python3
"""PLE self-hosted model runner (keykavus/ple-dev-run-gpu-vllm-local-runner).

Runs the kit's local_eval/run_task.py against the mounted task set while a vLLM
server (installed at runtime) serves a self-hosted open model as the OPENAI
backend for entry/serve.py (the PLANNER/WORKER agent loop).

The entry image has no GPU deps, so vLLM is installed first (CPU wheel would be
useless - we need CUDA); deps come from the official PyPI mirror.

Dataset: keykavus/ple-local-run (tasks + entry + local_eval, published from the
submission repo keykavus324-svg/ple-harness).
"""
import glob
import json
import os
import shutil
import signal
import subprocess
import sys
import time

MODEL = "Qwen/Qwen2.5-14B-Instruct"
TOOL_PARSER = "qwen2_json"   # vLLM parser for the model family (auto-detected below)
PORT = 8000
HOST = "0.0.0.0"
RUN_DIR = "/kaggle/working/ple_out"
TIMEOUT_SEC = 1800           # per task (kit default 1800s)
MAX_MODEL_LEN = int(os.environ.get("PLE_MAX_LEN", "16384"))


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def main():
    # ------------------------------------------------------------------ layout
    src = "/kaggle/input/datasets/keykavus/ple-local-run"
    work = "/kaggle/working"
    for name in ("tasks", "entry", "local_eval"):
        dst = os.path.join(work, name)
        if not os.path.isdir(dst):
            shutil.copytree(os.path.join(src, name), dst)
    os.makedirs(RUN_DIR, exist_ok=True)

    # ------------------------------------------------- tool-parser family detect
    # qwen3 releases ship a qwen3_json parser; qwen2.5 uses qwen2_json.
    fam = TOOL_PARSER
    try:
        import huggingface_hub as hfh
        tag = hfh.model_info(MODEL).config.get("_name_or_path", MODEL).lower()
        if "qwen3" in tag or "/qwen3" in MODEL.lower():
            fam = "qwen3_json"
        elif "qwen2.5" in tag or "qwen2-5" in MODEL.lower():
            fam = "qwen2_json"
        log(f"model config tag={tag!r} -> parser={fam}")
    except Exception as exc:  # offline/config missing -> keep default
        log(f"family detect skipped ({exc}) -> parser={fam}")

    # ------------------------------------------------------------- vLLM install
    log("installing vLLM (CUDA build, official PyPI mirror)...")
    t0 = time.time()
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--no-cache-dir", "vllm"],
        check=True,
    )
    log(f"vLLM installed in {time.time()-t0:.0f}s")

    # ---------------------------------------------------------- model pre-fetch
    log(f"pre-downloading {MODEL}")
    subprocess.run(
        [sys.executable, "-c",
         f"from huggingface_hub import snapshot_download; "
         f"snapshot_download('{MODEL}')"],
        check=True,
    )
    log("model cached")

    # ------------------------------------------------------------- vLLM server
    # --disable-log-requests: keep the log stream readable for retries.
    log(f"launching vllm server for {MODEL} on :{PORT}")
    server = subprocess.Popen(
        [
            sys.executable, "-m", "vllm", "entrypoints", "openai.api_server",
            "--model", MODEL,
            "--host", HOST, "--port", str(PORT),
            "--max-model-len", str(MAX_MODEL_LEN),
            "--tool-call-parser", fam,
            "--enable-auto-tool-choice",
            "--disable-log-requests",
            "--enforce-eager",           # CUDA graphs would reserve 3GB of the 16GB
        ],
        stdout=open(os.path.join(RUN_DIR, "vllm_server.log"), "w"),
        stderr=subprocess.STDOUT,
    )
    # wait for readiness
    import urllib.request
    ok = False
    for _ in range(360):  # up to 18 min (weight load on T4)
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/v1/models", timeout=3)
            ok = True
            break
        except Exception:
            if server.poll() is not None:
                break
            time.sleep(3)
    if not ok:
        log("vLLM server failed to start")
        server.send_signal(signal.SIGKILL)
        sys.exit(1)
    log("server ready")

    # ----------------------------------------------------------- run the tasks
    # Only the tasks we actually have task.toml for (the kit has 12 task dirs
    # without task.toml which run_task.py cannot stage - it errors them fast).
    tasks = sorted(
        os.path.basename(os.path.dirname(p))
        for p in glob.glob("/kaggle/working/tasks/*/task.toml")
    )
    log(f"tasks to run: {len(tasks)} -> {tasks}")

    env = dict(os.environ)
    env.update({
        "OPENAI_API_KEY": "local",
        "OPENAI_BASE_URL": f"http://127.0.0.1:{PORT}/v1",
        "MODEL": MODEL,
        "PLE_VLLM": "1",
        "PYTHONUNBUFFERED": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1",
    })

    results = []
    for i, tid in enumerate(tasks, 1):
        out_dir = os.path.join(RUN_DIR, tid)
        os.makedirs(out_dir, exist_ok=True)
        log(f"=== [{i}/{len(tasks)}] {tid}")
        t1 = time.time()
        try:
            proc = subprocess.run(
                [
                    sys.executable, "local_eval/run_task.py", tid,
                    "--root", "/kaggle/working",
                    "--output", out_dir,
                    "--timeout", str(TIMEOUT_SEC),
                    "--agent-timeout", str(TIMEOUT_SEC),
                ],
                cwd=work, env=env,
                capture_output=True, text=True,
                timeout=TIMEOUT_SEC + 300,
            )
            rc = proc.returncode
            tail = (proc.stdout or "")[-400:] + (proc.stderr or "")[-400:]
        except subprocess.TimeoutExpired as exc:
            rc = -9
            tail = f"outer timeout: {(exc.stderr or b'')[-300:]!r}"
        mins = (time.time() - t1) / 60
        log(f"    -> rc={rc} in {mins:.1f}m | {tail[:180].replace(chr(10), ' ')}")
        results.append({"task": tid, "rc": rc, "min": round(mins, 1), "tail": tail})

    with open(os.path.join(RUN_DIR, "results.jsonl"), "w") as f:
        for r in results:
            f.write(json.dumps(r) + "\n")

    server.send_signal(signal.SIGTERM)
    try:
        server.wait(timeout=20)
    except subprocess.TimeoutExpired:
        server.send_signal(signal.SIGKILL)

    n_ok = sum(1 for r in results if r["rc"] == 0)
    log(f"batch complete; outputs in {RUN_DIR} ({n_ok}/{len(results)} rc=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
