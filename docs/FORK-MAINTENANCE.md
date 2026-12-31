# Clean Fork Maintenance System (`stack.toml` + `sync_stack.py`)

Upstream [`jesdga95/basalt`](https://github.com/jesdga95/basalt) merges 30–50 commits/day. Maintaining 9 ad-hoc `perf/*` and `exp/*` branches manually creates drift and mystery conflicts.

Instead, we manage our fork declaratively from **`basalt-5090-setup`** using ordinary Git, a single manifest ([`stack.toml`](../stack.toml)), and [`scripts/sync_stack.py`](../scripts/sync_stack.py).

---

## Core Policy

1. **One maintained branch:** Keep **`main`** as an untouched upstream mirror and **`live-5090`** as the single rolling release branch.
2. **Immutable rollback tags:** Tag every promoted build (`5090-2026-12-31-c13-pr7`, `5090-2026-12-29-v0120`) and retire old `perf/*` / `exp/*` branches once archived by tag.
3. **Never touch live binaries during sync:** All replays happen in a disposable `git worktree` and only promote after Windows SM120 build, CTest, and 4-slot smoke checks pass.
4. **Auto-drop merged PRs:** Track open upstream PRs separately from custom 5090 patches so `sync_stack.py --check` flags them the moment upstream merges them (e.g., `#5204` merged into `v0.12.0` on Dec 28 and is already dropped from `stack.toml`).

---

## Quick Commands

Set `BASALT_REPO` to your local Basalt checkout before replaying. The checkout needs the pinned commits listed in the manifest.

```bash
# 1. Check live GitHub status of all tracked upstream PRs (flags MERGED / HEAD-MOVED / CLOSED)
uv run scripts/sync_stack.py --check

# 2. Replay the manifest onto upstream v0.12.0 in a fresh disposable worktree
uv run scripts/sync_stack.py --replay "$BASALT_REPO" --base v0.12.0
```

---

## Historical 21-Commit Audit (`exp/dec28-wave5-muse` @ `af07d8c05` vs `v0.12.0`)

| Bucket | Count | Entries |
|---|---:|---|
| **DROP (already in `v0.12.0`)** | **1** | `#5204` (`7e1697ba6`, merged Dec 28 as `c73c7bd7a`) |
| **UPSTREAM-PR (auto-drop when merged)** | **7** | `#4164`, `#5185`, `#5179`, `#5068`, `#5024`, `#5116`, `#4889` *(each has a `review_if_different` note in `stack.toml` for local glue fixes to split out during port)* |
| **CUSTOM-5090 (our core RTX 5090 stack)** | **13** | `kv-tail-64k`, `sam-json-96k`, `stq-wide-lookup`, `accepted-row-learning`, `mtp-sam-bridge`, `mtp-sampling`, `pcie5-sm-uva`, `stq-split-k`, `svip-l3`, `gpu-tree-verify`, `stq-fp4-prefill`, `muse-draft-graphs`, `cold-iq3` |

### Drop Rules
| Upstream PR State | Action |
|---|---|
| `OPEN` | Keep pinned fork SHA; report if upstream PR head moved |
| `MERGED`, not in pinned base | Keep until `upstream_ref` advances |
| `MERGED`, in base & equivalent | Omit the equivalent patch from the manifest before replay |
| `MERGED`, in base & divergent | Preserve local additions (split into a small custom commit) and review |
| `CLOSED` without merge | Decide to retire or move to `[[custom_patches]]` |

### Dec 29 `v0.12.0` Migration and Rollback

The Dec 29 migration set `live-5090` to `23de2d6f0a5799da69a9e0ef07cd0a3aa1475ca0` on upstream `v0.12.0` (`09a63c28966a905ba28752d74fd99a7ce970c961`). It dropped merged PR `#5204`, kept 20 manifest entries, and added the MSVC `NOMINMAX` fix at the deployed tip. The Windows SM120 build passed `14/14` targeted parity and unit tests and `tools/flags/gen.py --check`. The Dec 29 build is the rollback point, `5090-2026-12-29-v0120`.

### Dec 31 Production Stack

`xdanny/basalt` `live-5090` moved to `630b76c40f88ee0802049e51a903b93739e1e3fb`. The manifest records `5090-2026-12-31-c13-pr7` as the live release tag. The fork remote advertises the branch tip, so use the pinned commit for checkout until the tag appears there. The manifest has 29 replay entries: 22 custom patches and 7 tracked upstream PR patches. Orders 22–30 pin the nine non-merge commits from Basalt PRs #1–#7. The seven tracked PR entries refer to `jesdga95/basalt`. [Manifest](../stack.toml)

The Dec 30 base coding gauntlet passed `128/128` in `15:06.0` with pure bit-exact lossless settings and `128/128` in `14:03.1` with `#5179 (0.05/0.05)`. The release adds the fast-restart RAM-reclaim guard from Basalt PR #7. [Benchmark receipts](BENCHMARKS.md), [Basalt PR #7](https://github.com/xdanny/basalt/pull/7)

### Next Rebase Sequence (When `v0.13.0` Ships)
1. Run `uv run scripts/sync_stack.py --check` to see which of the 7 tracked upstream PRs merged.
2. Run `uv run scripts/sync_stack.py --replay "$BASALT_REPO" --base "$NEW_TAG"` in a fresh disposable worktree.
3. Build with `scripts/rebuild_basalt.ps1`, run targeted CTest + parity + Rust `basalt-eval` canary, tag the new build, and promote to `live-5090`.
