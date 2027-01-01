# Reproducing the 128-Hidden-Test Coding Benchmark (`basalt-eval` + `pi`)

This directory contains everything needed to replicate our **12-task / 128-hidden-test agentic coding benchmark** against a local **Basalt** server using [`pi`](https://pi.dev).

Every task gives `pi` a fresh, isolated directory containing a `README.md` specification, starter code, and basic smoke tests. After `pi` finishes, an external hidden `pytest` suite grades the workspace out of **128 hidden tests** total.

---

## 1. What Is in the 128-Test Suite?

| Suite | Task | Focus | Hidden Tests | Timeout |
|---|---|---|---:|---:|
| Extended | `task1_async_cache` | Async LRU+TTL cache with singleflight coalescing & SWR | 12 | 600 s |
| Extended | `task2_mini_sql` | Fix 4 subtle SQL lexer/parser/evaluator/engine bugs | 9 | 600 s |
| Extended | `task3_ledger_repo` | Find & fix 3 production bugs in a multi-module billing repo (~35K tokens) | 6 | 600 s |
| Extended | `task4_myers_patch` | True Myers shortest-edit diff, unified diff generation, and patch application | 12 | 600 s |
| Extended | `task5_http11_parser` | Incremental streaming HTTP/1.1 parser (chunked, keep-alive, security edge cases) | 12 | 600 s |
| Extended | `task6_raft_lite` | Raft consensus node (elections, log replication, safety invariants) | 10 | 600 s |
| Extended | `task7_rbac_middleware` | RBAC, token-bucket rate limiter, audit logging, and router wiring | 10 | 600 s |
| Extended | `task8_deep_100k_bug_hunt` | Find & fix 3 production bugs inside a ~100K-token multi-module repo | 9 | 600 s |
| Hard | `hard1_crdt_rga` | RGA collaborative text CRDT with causal delivery, tombstones, and SEC fuzzing | 12 | 720 s |
| Hard | `hard2_bytecode_vm` | Compiler + iterative bytecode VM (closures/upvalues, TCO, cross-frame try/catch) | 12 | 720 s |
| Hard | `hard3_mvcc_txdb` | MVCC transactional DB (Snapshot Isolation, SSI write-skew/phantom checks, savepoints, GC) | 12 | 720 s |
| Hard | `hard4_sat_cdcl` | Pure-Python CDCL SAT solver (2-watched literals, 1-UIP learning, VSIDS, Luby restarts) | 12 | 720 s |
| **Total** | **12 tasks** | **8 Extended (80 tests) + 4 Hard Gauntlet (48 tests)** | **128** | — |

---

## 2. Prerequisites

- **Linux or macOS** (Linux with `systemd --user` automatically enables per-worker cgroup v2 memory caps).
- **Python 3.10+** (`uv` optional; `setup.sh` falls back to `python3 -m venv`).
- **Node.js 20+** and the **`pi` coding agent CLI**:
  ```bash
  npm install -g --ignore-scripts @earendil-works/pi-coding-agent
  pi --version
  ```
- **Rust / Cargo** *(optional, recommended)*: needed to build the 4-slot parallel LPT runner (`basalt-eval`). Without Cargo, you can still run all 12 tasks serially with the pure-Python runners.

---

## 3. One-Command Setup

From `benchmarks/coding-128/`:

```bash
chmod +x setup.sh
./setup.sh
```

What `setup.sh` does:
1. Creates `.venv/` and installs `pytest`.
2. Generates the 12-task starter workspaces and all **128 hidden tests** under `bench_extended/hidden_tests/` (80 tests) and `bench_hard/hidden_tests/` (48 tests), and verifies `pytest --collect-only` sees exactly `128`.
3. Builds `./target/release/basalt-eval` (if `cargo` is on `PATH`; pass `--no-build` to skip).
4. Verifies `pi` is installed on `PATH`.

---

## 4. Configure `pi` for Basalt

Copy [`../../configs/pi-models.template.json`](../../configs/pi-models.template.json) to `~/.pi/agent/models.json`, set `providers.basalt.baseUrl`, and verify:

- **Same machine as Basalt (no Tailscale needed):** set `"baseUrl": "http://127.0.0.1:8080/v1"`
- **Remote client over Tailscale:** set `"baseUrl": "https://<your-tailnet-host>:8443/v1"`

```bash
pi --list-models
```

---

## 5. Run the Benchmark

Always put `.venv/bin` first on `PATH` so both `pi`'s `bash` tool (`PYTHONPATH=. python3 -m pytest`) and the hidden grader find `pytest`.

### Same Machine as Basalt (Localhost, No Tailscale)

If `basalt` is running on the same RTX 5090 machine:

- **Linux (same box):** Start `basalt serve` on `http://127.0.0.1:8080` in one terminal, then run `basalt-eval` in another with `--base-url http://127.0.0.1:8080`. Keep `--worker-memory-max 3G` (the default) so 4 concurrent workers stay bounded and never compete with Basalt's host-RAM expert cache.
- **Windows 11 + WSL2 (recommended on Windows):** Run `basalt.exe serve --config E:\Basalt\basalt_config_multi.json` in PowerShell, then run `./setup.sh` and `basalt-eval` inside WSL2. With WSL2 mirrored networking (or default localhost forwarding), `http://127.0.0.1:8080` reaches the Windows Basalt server directly (if WSL2 NAT blocks `127.0.0.1`, use the Windows host IP from `ip route show | awk '/default/ {print $3}'` and bind Basalt to `0.0.0.0:8080`).
- **Native Windows PowerShell (without WSL):**
  ```powershell
  cd benchmarks\coding-128
  py -3 -m venv .venv
  .\.venv\Scripts\python.exe -m pip install pytest
  .\.venv\Scripts\python.exe bench_extended\setup_extended_bench.py local
  .\.venv\Scripts\python.exe bench_hard\setup_hard_gauntlet.py local

  # Put .venv\Scripts first on PATH so pi's shell and the grader find pytest
  $env:PATH = "$PWD\.venv\Scripts;$env:PATH"
  python bench_extended\run_extended_bench.py --workspace-key local --provider basalt --model nemochonk-nano-95b --thinking high
  python bench_hard\run_hard_gauntlet.py --workspace-key local --provider basalt --model nemochonk-nano-95b --thinking high
  ```
  *(Or build the Rust runner with `cargo build --release` and run `.\target\release\basalt-eval.exe --suite full --base-url http://127.0.0.1:8080 --models nemo_full --jobs 4 --no-restore`.)*

### Parallel 4-Slot Rust LPT Runner (Recommended)

`basalt-eval` orders tasks Longest-Processing-Time-first (LPT), runs up to `--jobs` concurrent `pi --mode json` workers, tracks per-turn LLM vs. tool timing, token counts, and prefix cache hits, and saves incremental JSON receipts to `bench_runs/` after every completed task.

**Start with the 2-task canary (~2–5 min) to verify your stack:**

```bash
PATH="$PWD/.venv/bin:$PATH" ./target/release/basalt-eval \
  --suite canary \
  --base-url http://127.0.0.1:8080 \
  --models muse_nvfp4 \
  --thinking high \
  --jobs 2 \
  --no-restore
```

**Run the full 12-task / 128-hidden-test suite against a 4-slot Basalt server:**

```bash
PATH="$PWD/.venv/bin:$PATH" ./target/release/basalt-eval \
  --suite full \
  --base-url http://127.0.0.1:8080 \
  --models nemo_full,muse_nvfp4 \
  --thinking high \
  --jobs 4 \
  --no-restore \
  --run-id basalt_5090_run1 \
  --stack "Basalt live-5090 (4-slot LPT)"
```

*(If running from a separate Mac/Linux client over Tailscale, replace `--base-url http://127.0.0.1:8080` with `--base-url https://<your-tailnet-host>:8443`.)*

Useful flags:
- `--models`: Comma-separated Basalt model presets (`nemo_full`, `nemo`, `w2e`, `muse_nvfp4`, `muse_stq`) or any `<provider>/<model-id>` pair.
- `--suite`: `canary` (2 tasks), `canary3` (3 tasks), or `full` (all 12 tasks / 128 hidden tests).
- `--tasks`: Run an explicit comma-separated subset (e.g. `--tasks hard3_mvcc_txdb,hard4_sat_cdcl`).
- `--jobs`: Concurrent `pi` workers (`4` matches a 4-slot Basalt server; use `1` for serial latency).
- `--thinking`: Thinking level passed to `pi --thinking` (default: `high`).
- `--worker-memory-max`: Per-worker cgroup v2 memory cap via `systemd-run --user --scope` on Linux (default: `3G`, with `MemorySwapMax=0`, `TasksMax=256`, and `OOMPolicy=continue` so a runaway generated `pytest` loop is killed inside the worker without impacting host RAM; automatically bypassed on macOS or containers without `systemd --user`; pass `none` to disable).
- `--skip-warm-swap` / `--no-restore`: Skip Basalt HTTP warm-swap requests before each arm or restoring `nemochonk-nano-95b` at the end.

### Serial Pure-Python Runners (No Rust Required)

If you skipped the Rust build (`./setup.sh --no-build`), run the two suites back-to-back:

```bash
PATH="$PWD/.venv/bin:$PATH" python3 bench_extended/run_extended_bench.py \
  --workspace-key local \
  --provider basalt \
  --model nemochonk-nano-95b \
  --thinking high

PATH="$PWD/.venv/bin:$PATH" python3 bench_hard/run_hard_gauntlet.py \
  --workspace-key local \
  --provider basalt \
  --model nemochonk-nano-95b \
  --thinking high
```

Results are written to `bench_extended/results_<workspace-key>.json` (out of 80) and `bench_hard/results_<workspace-key>.json` (out of 48).

---

## 6. How to Get & Compare Results

### Where results are saved

- **Rust parallel LPT runner (`basalt-eval`):** Writes an atomic JSON receipt after every completed task to:
  ```text
  benchmarks/coding-128/bench_runs/bench_<run-id>_<model-key>.json
  ```
  (Because receipts are saved incrementally, you can inspect progress mid-run or resume an interrupted run by reusing the same `--run-id`.)
- **Serial Python runners:** Write results to:
  ```text
  benchmarks/coding-128/bench_extended/results_<workspace-key>.json   # 8 tasks / 80 tests
  benchmarks/coding-128/bench_hard/results_<workspace-key>.json       # 4 tasks / 48 tests
  ```

### Print a comparison table & failure report

Run [`summarize_results.py`](summarize_results.py) against `bench_runs/` or specific receipt files:

```bash
# Summarize every run in bench_runs/
python3 summarize_results.py

# Compare specific runs with per-task breakdown and failed-test tails
python3 summarize_results.py \
  bench_runs/bench_basalt_5090_run1_nemo_full.json \
  bench_runs/bench_basalt_5090_run1_muse_nvfp4.json \
  --tasks --failures
```

### Key fields in each JSON receipt (`bench_*.json`)

| Field | Meaning |
|---|---|
| `summary.hidden_passed` / `summary.hidden_total` | Hidden `pytest` assertions passed out of `128` |
| `summary.makespan_s` | Total wall-clock time from first task launch to last task graded |
| `summary.parallel_efficiency_x` | `sum_task_elapsed_s / makespan_s` (ideal `~4.0×` at `--jobs 4`) |
| `summary.effective_makespan_tok_s` | `total_output_tokens / makespan_s` (effective end-to-end throughput) |
| `summary.aggregate_llm_tok_s` | `total_output_tokens / sum_llm_active_s` (average per-slot decode speed) |
| `summary.total_output_tokens` / `total_turns` / `total_tool_calls` | Conciseness and agent loop efficiency |
| `summary.prefix_cache_hit_pct` | `cache_read_tokens / (input_tokens + cache_read_tokens)` across all turns |
| `tasks[].grade_tail` / `tasks[].stderr_tail` | Exact `pytest` failure output and any CLI/stderr errors per task |

### Reference 4-Slot LPT Results on RTX 5090 Basalt (`--thinking high`, 128 Hidden Tests)

| Model & Stack | Score | Wall Time | Effective tok/s | Per-Slot tok/s | Output Tokens | Turns / Tools | Prefix Cache Hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Muse NVFP4 (`int8` KV)** — Wave 5 | `127/128` (`99.2%`) | **`4.6 min`** | `642.6` | `~211` | `177,030` | `135` turns | `97.36%` |
| **Muse STQ-3.50 (`int8` KV)** — Wave 5 | `126/128` (`98.4%`) | `5.7 min` | `589.6` | — | `202,542` | `138` turns | `97.07%` |
| **NemoChonk-Concise** — Wave 4 `#5179` | `127/128` (`99.2%`) | `12.3 min` | `527.0` | — | `389,384` | `373` turns | `98.84%` |
| **NemoChonk 95B `#5179`** — C13 + PR #6 | **`128/128`** (`100%`) | `14.0 min` (`843.1 s`) | **`686.7`** | `198.5` | `578,943` | `371 / 429` | **`99.11%`** |
| **NemoChonk 95B lossless** — C13 + PR #6 | **`128/128`** (`100%`) | `15.1 min` (`906.0 s`) | `591.0` | `172.0` | — | — | — |

See [`../../docs/BENCHMARKS.md`](../../docs/BENCHMARKS.md) for the full local progression and caveats.
