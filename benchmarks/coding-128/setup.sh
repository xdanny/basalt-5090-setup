#!/usr/bin/env bash
set -euo pipefail

# Setup script for the 12-task / 128-hidden-test coding benchmark suite.
# Creates a local Python venv with pytest, generates the hidden test suites
# and sample workspaces, and builds the optional Rust parallel LPT runner.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

BUILD_RUST=1
WORKSPACE_KEY="local"

usage() {
  cat <<'EOF'
Usage: ./setup.sh [options]

Options:
  --no-build              Skip building the Rust parallel runner (basalt-eval)
  --workspace-key <name>  Workspace folder name for serial Python runners (default: local)
  -h, --help              Show this help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-build)
      BUILD_RUST=0
      shift
      ;;
    --workspace-key)
      WORKSPACE_KEY="${2:?missing value for --workspace-key}"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

echo "==> Checking Python 3"
if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: python3 is required (Python 3.10+)." >&2
  exit 1
fi
python3 --version

echo "==> Creating .venv and installing pytest"
if [[ ! -x ".venv/bin/python3" ]]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv .venv
  else
    python3 -m venv .venv
  fi
fi

if ! .venv/bin/python3 -m pytest --version >/dev/null 2>&1; then
  if command -v uv >/dev/null 2>&1; then
    uv pip install --python .venv/bin/python3 pytest
  else
    .venv/bin/python3 -m pip install --upgrade pip pytest
  fi
fi
.venv/bin/python3 -m pytest --version

echo "==> Generating 12-task workspaces and 128 hidden tests (workspace key: ${WORKSPACE_KEY})"
.venv/bin/python3 bench_extended/setup_extended_bench.py "$WORKSPACE_KEY"
.venv/bin/python3 bench_hard/setup_hard_gauntlet.py "$WORKSPACE_KEY"

echo "==> Verifying 12 workspaces and 128 hidden tests"
TOTAL_COUNT="$(.venv/bin/python3 - "$WORKSPACE_KEY" <<'PY'
import ast, sys
from pathlib import Path

ws_key = sys.argv[1]
suites = [
    ("bench_extended", [
        "task1_async_cache", "task2_mini_sql", "task3_ledger_repo", "task4_myers_patch",
        "task5_http11_parser", "task6_raft_lite", "task7_rbac_middleware", "task8_deep_100k_bug_hunt",
    ]),
    ("bench_hard", [
        "hard1_crdt_rga", "hard2_bytecode_vm", "hard3_mvcc_txdb", "hard4_sat_cdcl",
    ]),
]

ext_total = 0
hard_total = 0
for suite, tasks in suites:
    for tname in tasks:
        ws_dir = Path(suite) / "workspaces" / ws_key / tname
        test_file = Path(suite) / "hidden_tests" / f"test_hidden_{tname}.py"
        if not (ws_dir / "README.md").is_file():
            print(f"ERROR: missing workspace {ws_dir}", file=sys.stderr)
            sys.exit(1)
        tree = ast.parse(test_file.read_text(), filename=str(test_file))
        n = sum(
            1 for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_")
        )
        if suite == "bench_extended":
            ext_total += n
        else:
            hard_total += n

print(f"    Extended suite: {ext_total} tests | Hard suite: {hard_total} tests | Total: {ext_total + hard_total} tests", file=sys.stderr)
print(ext_total + hard_total)
PY
)"
if [[ "$TOTAL_COUNT" -ne 128 ]]; then
  echo "ERROR: Expected 128 hidden tests, found ${TOTAL_COUNT}." >&2
  exit 1
fi

if [[ "$BUILD_RUST" -eq 1 ]]; then
  if command -v cargo >/dev/null 2>&1; then
    echo "==> Building Rust parallel LPT runner (basalt-eval)"
    cargo test --quiet
    cargo build --release
    echo "    Built: ${SCRIPT_DIR}/target/release/basalt-eval"
  else
    echo "==> Skipping Rust build (cargo not found on PATH; serial Python runners still work)"
  fi
fi

echo "==> Checking pi coding agent CLI"
if command -v pi >/dev/null 2>&1; then
  echo "    Found pi $(pi --version 2>&1 | head -n 1) at $(command -v pi)"
else
  echo "    WARNING: 'pi' CLI not found on PATH."
  echo "    Install with: npm install -g --ignore-scripts @earendil-works/pi-coding-agent"
fi

cat <<EOF

Setup complete! Next steps:

1. Configure your Basalt models in ~/.pi/agent/models.json (see ../../configs/pi-models.template.json)
   and verify:
     pi --list-models

2. Run the 128-test benchmark against your Basalt server (with .venv/bin first on PATH):
   # Parallel 4-slot Rust LPT runner (recommended):
   PATH="\$PWD/.venv/bin:\$PATH" ./target/release/basalt-eval \\
     --suite full \\
     --base-url http://127.0.0.1:8080 \\
     --models nemo_full,muse_nvfp4 \\
     --thinking high \\
     --jobs 4 \\
     --no-restore

   # Quick 2-task canary (~2-5 min):
   PATH="\$PWD/.venv/bin:\$PATH" ./target/release/basalt-eval \\
     --suite canary \\
     --base-url http://127.0.0.1:8080 \\
     --models muse_nvfp4 \\
     --thinking high \\
     --jobs 2 \\
     --no-restore

   # Or serial pure-Python runners (no Rust required):
   PATH="\$PWD/.venv/bin:\$PATH" python3 bench_extended/run_extended_bench.py \\
     --workspace-key ${WORKSPACE_KEY} --provider basalt --model nemochonk-nano-95b --thinking high
   PATH="\$PWD/.venv/bin:\$PATH" python3 bench_hard/run_hard_gauntlet.py \\
     --workspace-key ${WORKSPACE_KEY} --provider basalt --model nemochonk-nano-95b --thinking high

3. Summarize results into a Markdown table:
   python3 summarize_results.py --tasks --failures
EOF
