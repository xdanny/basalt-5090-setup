# Clean Fork Maintenance System (`stack.toml` + `sync_stack.py`)

Upstream [`jesdga95/basalt`](https://github.com/jesdga95/basalt) merges 30–50 commits/day. Maintaining 9 ad-hoc `perf/*` and `exp/*` branches manually creates drift and mystery conflicts.

Instead, we manage our fork declaratively from **`basalt-5090-setup`** using ordinary Git, a single manifest ([`stack.toml`](../stack.toml)), and [`scripts/sync_stack.py`](../scripts/sync_stack.py).

---

## Core Policy

1. **One maintained branch:** Keep **`main`** as an untouched upstream mirror and **`live-5090`** as the single rolling release branch.
2. **Immutable rollback tags:** Tag every promoted build (`5090-2026-12-28-wave5`, `5090-2026-12-29`, …) and retire old `perf/*` / `exp/*` branches once archived by tag.
3. **Never touch live binaries during sync:** All replays happen in a disposable `git worktree` and only promote after Windows SM120 build, CTest, and 4-slot smoke checks pass.
4. **Auto-drop merged PRs:** Track open upstream PRs separately from custom 5090 patches so `sync_stack.py --check` flags them the moment upstream merges them (e.g., `#5204` merged into `v0.12.0` on Dec 28 and is already dropped from `stack.toml`).

---

## Quick Commands

```bash
# 1. Check live GitHub status of all tracked upstream PRs (flags MERGED / HEAD-MOVED / CLOSED)
uv run scripts/sync_stack.py --check

# 2. Replay all 20 patches onto upstream v0.12.0 in a fresh disposable worktree
uv run scripts/sync_stack.py --replay /path/to/basalt --base v0.12.0
```

---

## Exact 21-Commit Audit (`exp/dec28-wave5-muse` @ `af07d8c05` vs `v0.12.0`)

| Bucket | Count | Entries |
|---|---:|---|
| **DROP (already in `v0.12.0`)** | **1** | `#5204` (`7e1697ba6`, merged Dec 28 as `c73c7bd7a`) |
| **UPSTREAM-PR (auto-drop when merged)** | **7** | `#4164`, `#5185`, `#5179`, `#5068`, `#5024`, `#5116`, `#4889` *(each has a `review_if_different` note in `stack.toml` for local glue fixes to split out during port)* |
| **CUSTOM-5090 (our core RTX 5090 stack)** | **13** | `kv-tail-64k`, `sam-json-96k`, `stq-wide-lookup`, `accepted-row-learning`, `mtp-sam-bridge`, `mtp-sampling`, `pcie5-sm-uva`, `stq-split-k`, `svip-l3`, `gpu-tree-verify`, `stq-fp4-prefill`, `muse-draft-graphs`, `cold-iq3` |

### Drop Rules (`sync_stack.py`)
| Upstream PR State | Action |
|---|---|
| `OPEN` | Keep pinned fork SHA; report if upstream PR head moved |
| `MERGED`, not in pinned base | Keep until `upstream_ref` advances |
| `MERGED`, in base & equivalent | Auto-omit from replay |
| `MERGED`, in base & divergent | Preserve local additions (split into a small custom commit) and review |
| `CLOSED` without merge | Decide to retire or move to `[[custom_patches]]` |

### `v0.12.0` Migration Status (Completed Dec 29)
- **Live branch:** `xdanny/basalt` `live-5090` @ **`23de2d6f0a`** (based cleanly on upstream `v0.12.0` `09a63c289`, `#5204` dropped, 20 retained commits + tiny MSVC `NOMINMAX` fix `23de2d6f0`).
- **Immutable tags:** `5090-2026-12-29-v0120` (live) and `5090-2026-12-28-wave5` (Wave 5 rollback).
- **Branch cleanup:** All 8 retired `perf/*` and `exp/*` remote branches were pruned; only `main` and `live-5090` remain.
- **Verification gate:** Built Release with portable CUDA 13.2.2 + Ninja (`sm_120`), **`14/14` targeted parity/unit tests PASS**, `tools/flags/gen.py --check` PASS, live 4-slot benchmarks beat Wave 5 (`NemoChonk 642.4 tok/s warm4`, `Muse NVFP4 15,644 PP16K / 3.81s load`).

### Next Rebase Sequence (When `v0.13.0` Ships)
1. Run `uv run scripts/sync_stack.py --check` to see which of the 7 tracked upstream PRs merged.
2. Run `uv run scripts/sync_stack.py --replay /path/to/basalt --base <new-tag>` in a fresh disposable worktree.
3. Build with `scripts/rebuild_basalt.ps1`, run targeted CTest + parity + Rust `basalt-eval` canary, tag the new build, and promote to `live-5090`.
