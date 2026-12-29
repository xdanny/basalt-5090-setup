#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
"""Manifest-driven Basalt patch-stack checker & disposable-worktree replay tool.

Reads `stack.toml` (13 custom RTX 5090 patches + 7 tracked upstream PRs) and:
  --check             Query GitHub (`gh pr view`) for every tracked upstream PR and
                      report which PRs merged, changed head, or closed.
  --replay <repo_dir> Replay the ordered stack onto `upstream_ref` inside a fresh
                      disposable git worktree (never touches live binaries or main).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = ROOT / "stack.toml"


def run_cmd(cmd: list[str], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=check)


def load_stack(path: Path) -> tuple[dict, list[dict]]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    items: list[dict] = []
    for p in data.get("custom_patches", []):
        items.append({"kind": "CUSTOM-5090", **p})
    for p in data.get("upstream_prs", []):
        items.append({"kind": "UPSTREAM-PR", **p})
    items.sort(key=lambda x: int(x["order"]))
    return data, items


def check_upstream_prs(data: dict, items: list[dict]) -> int:
    upstream = data["upstream"]
    print(f"Stack: {data['fork']} -> base {upstream}@{data['upstream_ref']} ({data['upstream_sha'][:9]})")
    print(f"Entries: {len(data.get('custom_patches', []))} custom patches, {len(data.get('upstream_prs', []))} tracked upstream PRs\n")

    rc = 0
    for item in items:
        if item["kind"] != "UPSTREAM-PR":
            continue
        num = item["number"]
        proc = run_cmd(
            ["gh", "pr", "view", str(num), "-R", upstream, "--json", "state,headRefOid,mergeCommit,title"],
            check=False,
        )
        if proc.returncode != 0:
            print(f"  [ERR]  #{num:<4} {item['name']:<20} gh failed: {proc.stderr.strip()}")
            rc = 2
            continue
        info = json.loads(proc.stdout)
        state = info.get("state", "UNKNOWN")
        head = info.get("headRefOid", "")
        obs = item.get("observed_head", "")
        note = ""
        if state == "MERGED":
            mc = (info.get("mergeCommit") or {}).get("oid", "")[:9]
            note = f"-> AUTO-DROP candidate (merged {mc}; check review_if_different!)"
        elif state == "CLOSED":
            note = "-> CLOSED without merge (retire or adopt as custom)"
        elif head and obs and head != obs:
            note = f"-> PR head moved ({obs[:9]} -> {head[:9]})"
        else:
            note = "-> unchanged"
        print(f"  [{state:<6}] #{num:<4} {item['name']:<20} {note}")
    return rc


def replay_stack(data: dict, items: list[dict], repo_dir: Path, base_ref: str) -> int:
    wt_dir = Path(tempfile.mkdtemp(prefix="basalt-stack-replay-"))
    print(f"[replay] Fetching remotes in {repo_dir} ...")
    run_cmd(["git", "fetch", "--all", "--tags"], cwd=repo_dir)

    print(f"[replay] Creating disposable worktree at {wt_dir} on {base_ref} ...")
    run_cmd(["git", "worktree", "add", "--detach", str(wt_dir), base_ref], cwd=repo_dir)

    for anc in data.get("required_ancestors", []):
        chk = run_cmd(["git", "merge-base", "--is-ancestor", anc, "HEAD"], cwd=wt_dir, check=False)
        if chk.returncode != 0:
            print(f"[FAIL] Required upstream ancestor {anc[:9]} is NOT in {base_ref}!", file=sys.stderr)
            return 1

    for idx, item in enumerate(items, 1):
        sha = item["sha"]
        label = f"#{item['order']:02d} {item['name']} ({sha[:9]})"
        proc = run_cmd(["git", "cherry-pick", sha], cwd=wt_dir, check=False)
        if proc.returncode != 0:
            print(f"\n[CONFLICT] Stopped at [{idx}/{len(items)}] {label}")
            print(proc.stderr.strip())
            print(f"\nInspect & resolve in: {wt_dir}")
            if item.get("review_if_different"):
                print(f"Review note: {item['review_if_different']}")
            return 1
        print(f"  [OK {idx:02d}/{len(items):02d}] {label}")

    tip = run_cmd(["git", "rev-parse", "--short=9", "HEAD"], cwd=wt_dir).stdout.strip()
    print(f"\n[PASS] Replayed all {len(items)} patches cleanly -> candidate HEAD {tip} in {wt_dir}")
    print(f"When done testing, remove worktree with: git -C {repo_dir} worktree remove --force {wt_dir}")
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description="Check or replay stack.toml against upstream Basalt")
    ap.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    ap.add_argument("--check", action="store_true", help="Check GitHub status of all tracked upstream PRs")
    ap.add_argument("--replay", type=Path, default=None, help="Path to local basalt git clone to replay stack in a disposable worktree")
    ap.add_argument("--base", default="", help="Override upstream_ref for --replay")
    args = ap.parse_args()

    data, items = load_stack(args.manifest)
    if args.check or args.replay is None:
        code = check_upstream_prs(data, items)
        if args.replay is None:
            raise SystemExit(code)
    if args.replay is not None:
        base_ref = args.base or data["upstream_ref"]
        raise SystemExit(replay_stack(data, items, args.replay, base_ref))


if __name__ == "__main__":
    main()
