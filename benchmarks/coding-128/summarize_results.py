#!/usr/bin/env python3
"""Print a Markdown summary table and per-task failures from basalt-eval JSON receipts."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def load_receipt(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text())
    except Exception:
        return None
    if "summary" not in data or "tasks" not in data:
        return None
    return data


def fmt_min(seconds: float) -> str:
    return f"{seconds / 60.0:.1f} min ({seconds:.1f} s)"


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Summarize one or more basalt-eval JSON receipts into a Markdown table."
    )
    ap.add_argument(
        "files",
        nargs="*",
        help="Receipt JSON files or directories (default: ./bench_runs)",
    )
    ap.add_argument(
        "--tasks",
        action="store_true",
        help="Also print a per-task breakdown for each receipt",
    )
    ap.add_argument(
        "--failures",
        action="store_true",
        help="Also print failed/incomplete task details and pytest tails",
    )
    args = ap.parse_args()

    targets: list[Path] = []
    inputs = [Path(f) for f in args.files] if args.files else [Path(__file__).parent / "bench_runs"]
    for item in inputs:
        if item.is_dir():
            targets.extend(sorted(item.glob("bench_*.json")))
        elif item.exists():
            targets.append(item)

    receipts: list[tuple[Path, dict]] = []
    for path in targets:
        rec = load_receipt(path)
        if rec is not None:
            receipts.append((path, rec))

    if not receipts:
        print("No basalt-eval receipts found.")
        return

    print("| Run / Model | Score | Wall Time | Eff. tok/s | Per-Slot tok/s | Output Tokens | Turns / Tools | Cache Hit |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for path, rec in receipts:
        s = rec["summary"]
        model = rec.get("model", path.stem)
        run_id = rec.get("run_id", path.stem)
        label = f"`{model}` ({run_id})"
        score = f"`{s.get('hidden_passed', 0)}/{s.get('hidden_total', 0)}` ({s.get('pass_rate_pct', 0.0):.1f}%)"
        wall = fmt_min(float(s.get("makespan_s", 0.0)))
        eff = f"{float(s.get('effective_makespan_tok_s', 0.0)):.1f}"
        slot = f"{float(s.get('aggregate_llm_tok_s', 0.0)):.1f}"
        out_tok = f"{int(s.get('total_output_tokens', 0)):,}"
        turns = f"{int(s.get('total_turns', 0))} / {int(s.get('total_tool_calls', 0))}"
        cache = f"{float(s.get('prefix_cache_hit_pct', 0.0)):.2f}%"
        print(f"| {label} | {score} | {wall} | {eff} | {slot} | {out_tok} | {turns} | {cache} |")

    if args.tasks:
        for path, rec in receipts:
            print(f"\n### Per-Task: `{rec.get('model', path.stem)}` ({rec.get('run_id', path.stem)})\n")
            print("| Task | Score | rc | Wall Time | LLM / Tools | Output Tokens | Per-Slot tok/s | Turns |")
            print("|---|---:|---:|---:|---|---:|---:|---:|")
            for t in sorted(rec["tasks"], key=lambda x: x["task"]):
                print(
                    f"| `{t['task']}` | `{t['hidden_passed']}/{t['hidden_total']}` | {t['returncode']} "
                    f"| {t['elapsed_s']:.1f} s | {t['llm_active_s']:.1f} s / {t['tool_total_s']:.1f} s "
                    f"| {t['output_tokens']:,} | {t['llm_tok_s']:.1f} | {t['turns']} |"
                )

    if args.failures:
        for path, rec in receipts:
            bad = [
                t for t in rec["tasks"]
                if t.get("hidden_passed", 0) < t.get("hidden_total", 0) or t.get("returncode", 0) != 0
            ]
            if not bad:
                continue
            print(f"\n### Missed / Non-Zero Exit Tasks: `{rec.get('model', path.stem)}` ({rec.get('run_id', path.stem)})")
            for t in bad:
                print(f"\n- **`{t['task']}`**: `{t['hidden_passed']}/{t['hidden_total']}` (rc={t['returncode']}, wall={t['elapsed_s']}s)")
                tail = (t.get("grade_tail") or "").strip()
                if tail:
                    print("```text")
                    print(tail[-800:])
                    print("```")


if __name__ == "__main__":
    main()
