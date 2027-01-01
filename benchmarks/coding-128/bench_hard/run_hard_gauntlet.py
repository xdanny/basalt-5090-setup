#!/usr/bin/env python3
"""Run and grade the 4-task Hard Coding Gauntlet (48 hidden tests) for a model via pi CLI."""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path


def _kill_process_tree(proc: subprocess.Popen[str], *, graceful: bool = False) -> None:
    if os.name == "nt":
        if proc.poll() is None:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            try:
                proc.kill()
            except OSError:
                pass
        return
    sigs = (signal.SIGTERM, signal.SIGKILL) if graceful else (signal.SIGKILL,)
    for sig in sigs:
        try:
            os.killpg(proc.pid, sig)
        except ProcessLookupError:
            break
        if graceful and sig == signal.SIGTERM:
            time.sleep(1.0)


def run_with_pgroup(
    cmd: list[str],
    *,
    cwd: str,
    timeout: int,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    popen_kwargs: dict = {
        "cwd": cwd,
        "env": env,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
    }
    if os.name == "nt":
        popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        popen_kwargs["start_new_session"] = True
    proc = subprocess.Popen(cmd, **popen_kwargs)
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
        return subprocess.CompletedProcess(cmd, proc.returncode, stdout, stderr)
    except subprocess.TimeoutExpired:
        _kill_process_tree(proc, graceful=True)
        stdout, stderr = proc.communicate()
        raise subprocess.TimeoutExpired(cmd, timeout, output=stdout, stderr=stderr)
    finally:
        _kill_process_tree(proc, graceful=False)

ROOT = Path(__file__).parent

TASKS = [
    (
        "hard1_crdt_rga",
        "Read README.md, crdt.py, and tests/test_basic.py in the current directory. "
        "Implement RGADocument in crdt.py to satisfy every Strong Eventual Consistency, causal delivery, "
        "tombstone, and RGA ordering requirement in README.md, write thorough fuzz tests, "
        "and verify with `PYTHONPATH=. python3 -m pytest`. "
        "Do not access any files outside this directory. Reply concisely when done.",
    ),
    (
        "hard2_bytecode_vm",
        "Read README.md, vm.py, and tests/test_basic.py in the current directory. "
        "Implement the compiler and iterative bytecode VM (with lexical closures/upvalues, proper tail-call "
        "optimization, and cross-frame try/catch unwinding) in vm.py per README.md, add thorough tests, "
        "and verify with `PYTHONPATH=. python3 -m pytest`. "
        "Do not access any files outside this directory. Reply concisely when done.",
    ),
    (
        "hard3_mvcc_txdb",
        "Read README.md, mvcc_db.py, and tests/test_basic.py in the current directory. "
        "Implement MVCCDatabase and Transaction (Snapshot Isolation, SSI write-skew & phantom detection, "
        "savepoints, and GC) in mvcc_db.py per README.md, add thorough tests, "
        "and verify with `PYTHONPATH=. python3 -m pytest`. "
        "Do not access any files outside this directory. Reply concisely when done.",
    ),
    (
        "hard4_sat_cdcl",
        "Read README.md, sat.py, and tests/test_basic.py in the current directory. "
        "Implement a fast pure-Python CDCL SAT solver (two-watched literals, 1-UIP clause learning, "
        "non-chronological backjumping, VSIDS, phase saving, restarts) in sat.py per README.md, "
        "add thorough tests (including pigeonhole and N-queens), and verify with `PYTHONPATH=. python3 -m pytest`. "
        "Do not access any files outside this directory. Reply concisely when done.",
    ),
]


def grade_task(ws_dir: Path, task_name: str) -> dict:
    hidden_test = ROOT / "hidden_tests" / f"test_hidden_{task_name}.py"
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ws_dir)
    try:
        proc = run_with_pgroup(
            [sys.executable, "-m", "pytest", "-v", "--tb=short", str(hidden_test)],
            cwd=str(ws_dir),
            env=env,
            timeout=90,
        )
        out = proc.stdout + "\n" + proc.stderr
        rc = proc.returncode
    except subprocess.TimeoutExpired:
        out = "PYTEST TIMEOUT (>90s)"
        rc = -9
    m_pass = re.search(r"(\d+)\s+passed", out)
    m_fail = re.search(r"(\d+)\s+failed", out)
    m_err = re.search(r"(\d+)\s+error", out)
    passed = int(m_pass.group(1)) if m_pass else 0
    failed = int(m_fail.group(1)) if m_fail else 0
    errors = int(m_err.group(1)) if m_err else 0
    return {
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "total": 12,
        "exit_code": rc,
        "output_tail": out[-2500:],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace-key", required=True)
    ap.add_argument("--provider", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--thinking", default="high")
    ap.add_argument("--timeout", type=int, default=720)
    ap.add_argument("--grade-only", action="store_true")
    args = ap.parse_args()

    ws_base = ROOT / "workspaces" / args.workspace_key
    out_file = ROOT / f"results_{args.workspace_key}.json"
    results = []

    for tname, prompt in TASKS:
        cwd = ws_base / tname
        if not args.grade_only:
            print(f"\n=== [HARD:{args.workspace_key}] {args.provider}/{args.model} ({args.thinking}) -> {tname} ===", flush=True)
            t0 = time.perf_counter()
            try:
                proc = run_with_pgroup(
                    [
                        "pi",
                        "-p",
                        "--no-session",
                        "--no-extensions",
                        "--no-mcp",
                        "--provider",
                        args.provider,
                        "--model",
                        args.model,
                        "--thinking",
                        args.thinking,
                        prompt,
                    ],
                    cwd=str(cwd),
                    timeout=args.timeout,
                )
                elapsed = round(time.perf_counter() - t0, 2)
                rc = proc.returncode
                stdout = proc.stdout[-4000:]
                stderr = proc.stderr[-2000:]
            except subprocess.TimeoutExpired as e:
                elapsed = round(time.perf_counter() - t0, 2)
                rc = -9
                stdout = (e.stdout or "")[-2000:] if isinstance(e.stdout, str) else ""
                stderr = f"TIMEOUT after {args.timeout}s"
        else:
            elapsed, rc, stdout, stderr = 0.0, 0, "", ""

        grade = grade_task(cwd, tname)
        print(
            f"[HARD:{args.workspace_key}/{tname}] rc={rc} elapsed={elapsed}s "
            f"hidden={grade['passed']}/{grade['total']} (failed={grade['failed']} err={grade['errors']})",
            flush=True,
        )
        results.append(
            {
                "task": tname,
                "returncode": rc,
                "elapsed_s": elapsed,
                "hidden_passed": grade["passed"],
                "hidden_failed": grade["failed"],
                "hidden_errors": grade["errors"],
                "hidden_total": grade["total"],
                "grade_exit": grade["exit_code"],
                "grade_tail": grade["output_tail"],
                "stdout_tail": stdout,
                "stderr_tail": stderr,
            }
        )
        total_pass = sum(r["hidden_passed"] for r in results)
        total_tests = sum(r["hidden_total"] for r in results)
        payload = {
            "workspace_key": args.workspace_key,
            "provider": args.provider,
            "model": args.model,
            "thinking": args.thinking,
            "summary": {
                "tasks_completed": len(results),
                "tasks_perfect": sum(1 for r in results if r["hidden_passed"] == r["hidden_total"]),
                "hidden_passed": total_pass,
                "hidden_total": total_tests,
                "pass_rate_pct": round(100.0 * total_pass / total_tests, 2) if total_tests else 0.0,
                "total_elapsed_s": round(sum(r["elapsed_s"] for r in results), 2),
            },
            "tasks": results,
        }
        out_file.write_text(json.dumps(payload, indent=2))

    print(f"\nSaved Hard Gauntlet results to {out_file}", flush=True)


if __name__ == "__main__":
    main()
