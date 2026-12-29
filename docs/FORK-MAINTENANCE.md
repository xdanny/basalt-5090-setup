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

### `v0.12.0` Migration Sequence
1. Tag current live production `exp/dec28-wave5-muse` (`af07d8c05`) as `5090-2026-12-28-wave5`.
2. Run `sync_stack.py --replay` against `v0.12.0` (`09a63c289`), resolving conflicts in `#5179`, `#4889`, `#4164`, `mtp-sam-bridge`, and `kv-tail-64k` (and regenerating `data/flags.toml` outputs via `tools/flags/gen.py`).
3. Split local glue hunks from the 7 tracked upstream PRs into clean custom commits so upstream PRs become 100% auto-droppable.
4. Run Windows SM120 Release build (`scripts/rebuild_basalt.ps1`), targeted CTest + parity, 4-slot smoke, and our Rust `basalt-eval` canary.
5. Promote to `live-5090`, tag `5090-2026-12-29`, and prune the 8 retired `perf/*` and `exp/*` branches.
