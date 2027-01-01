#!/usr/bin/env python3
"""Create fresh 8-task coding benchmark workspaces for all models + hidden test suites."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).parent
OLD_BENCH = ROOT.parent / "bench"
sys.path.insert(0, str(OLD_BENCH))
sys.path.insert(0, str(ROOT))

import setup_coding_bench as old_bench  # noqa: E402
import tasks_4_to_8 as t48  # noqa: E402

MODELS = ["nemochonk", "qwen4", "muse"]

BUILDERS = {
    "task1_async_cache": old_bench.build_task1,
    "task2_mini_sql": old_bench.build_task2,
    "task3_ledger_repo": old_bench.build_task3,
    "task4_myers_patch": t48.build_task4,
    "task5_http11_parser": t48.build_task5,
    "task6_raft_lite": t48.build_task6,
    "task7_rbac_middleware": t48.build_task7,
    "task8_deep_100k_bug_hunt": t48.build_task8,
}

HIDDEN = {
    "task1_async_cache": old_bench.TASK1_HIDDEN_TEST,
    "task2_mini_sql": old_bench.TASK2_HIDDEN_TEST,
    "task3_ledger_repo": old_bench.TASK3_HIDDEN_TEST,
    **t48.HIDDEN_TESTS_4_TO_8,
}


def setup_all(models: list[str] | None = None, only_tasks: set[str] | None = None) -> None:
    targets = models or MODELS
    ws_root = ROOT / "workspaces"
    hidden_root = ROOT / "hidden_tests"
    hidden_root.mkdir(parents=True, exist_ok=True)

    for tname, code in HIDDEN.items():
        (hidden_root / f"test_hidden_{tname}.py").write_text(code)

    for model in targets:
        m_dir = ws_root / model
        if only_tasks is None:
            if m_dir.exists():
                shutil.rmtree(m_dir)
            selected_builders = BUILDERS.items()
        else:
            selected_builders = [(k, v) for k, v in BUILDERS.items() if k in only_tasks]
        for tname, builder in selected_builders:
            tdir = m_dir / tname
            if tdir.exists():
                shutil.rmtree(tdir)
            builder(tdir)

    if only_tasks is None:
        t3_kb = sum(p.stat().st_size for p in (ws_root / targets[0] / "task3_ledger_repo").rglob("*.py")) / 1024
        t8_kb = sum(p.stat().st_size for p in (ws_root / targets[0] / "task8_deep_100k_bug_hunt").rglob("*.py")) / 1024
        print(f"Created 8-task workspaces for {targets}")
        print(f"  task3_ledger_repo Python size: {t3_kb:.1f} KiB (~{t3_kb*256:,.0f} tokens)")
        print(f"  task8_deep_100k_bug_hunt Python size: {t8_kb:.1f} KiB (~{t8_kb*256:,.0f} tokens)")
    else:
        print(f"Reset {len(only_tasks)} extended task workspace(s) for {targets}")


if __name__ == "__main__":
    setup_all(sys.argv[1:] or None)
