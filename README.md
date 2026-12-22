# Basalt on a Single RTX 5090 (Windows 11)

Reproducible configuration, fork workflow, and transparent benchmark receipts for running **NemoChonk Nano 95B**, **Muse Glimmer 1.5 30B**, and **Qwen4-35B-A3B** with 1M context and 4 concurrent slots on a single **32 GB RTX 5090** using [`jesdga95/basalt`](https://github.com/jesdga95/basalt) and a thin rebase-and-drop fork at [`xdanny/basalt`](https://github.com/xdanny/basalt).

Everything here stays **100% stock power (575 W, no overclocking)**, **zero quality degradation** (same `.basalt` weights, bit-exact fixed-placement greedy parity), and **active Windows 11 desktop display on the 5090** (no iGPU display swap). Model weight files and private network hosts are not stored in this repository.

---

## Hardware & Software Environment

| Component | Exact tested configuration |
|---|---|
| **GPU** | NVIDIA GeForce RTX 5090 (32 GiB GDDR7, stock **575.00 W** limit, no OC, Windows display attached) |
| **CPU** | AMD Ryzen 7 9850X3D (96 MiB L3, ~64 GB/s GMI3 memory bandwidth) |
| **System RAM** | 96 GB DDR5-6400 |
| **OS / Driver Model** | Windows 11 (WDDM — NVIDIA excludes GeForce from TCC; AC sleep, hibernate, hybrid sleep, and PCIe ASPM disabled) |
| **Toolkit** | CUDA 13.0.2 + VS 2022 x64 Release build (`-DBASALT_MODELS="mistral5;qwen4exp;museglimmer"`) |
| **Serving** | Single auto-swapping Basalt multi-model router (`1,048,576` max context, `4` concurrent slots, dynamic vision + FFmpeg 8 video + `--media-cache` + `32 GiB`/model NVMe conversation cache) |

---

## Speedup Progression (`v0.9.0` → Dec 20 Stage A → Dec 22)

![Basalt speedup progression on RTX 5090](assets/speedup-progression.png)

### Live Deployed Baseline (`perf/dec20-5090-max` @ `4dfab98c0`, Dec 20 `main` `150352e06` + `#3233`, `#3438`, `#3695`, `#3620`)

| Model (`1M ctx · 4 slots · 575 W`) | KV / Spec | GPU Residency | Conv | Struct | Prose | PP16K / @64K | Warm-4 (4 slots total) |
|---|---|---|---:|---:|---:|---:|---:|
| **NemoChonk Nano 95B** (lossless MXFP4) | `fp8` / `--spec 4` MTP | **262 / 512** experts/layer (elastic; 512/512 in RAM) | **284.9** (`+48.9%` vs `v0.9.0`) | **500.1** | **274.8** | `18,106` PP16K | **359.8** |
| **Muse Glimmer 1.5 30B** (native NVFP4) | `nvfp4` / `--spec 16` DFlash-2 | **100% GPU** (`~19.6 GiB` total) | **302.2** (`+85%` vs `llama.cpp`) | **1,048.7** | **207.2** | `249.0` @64K (`272.3` INT8*) | **511.3** |
| **Qwen4-35B-A3B** (NVFP4) | `nvfp4` / `--spec 8` DFlash-2 | **256 / 256** experts (RAM PLE) | **689.4** | **1,370.5** | **531.3** | `39,895` PP16K | **1,174.6** |

*\*Muse INT8 @64K used `--max-context 524288` rather than `1048576`.*

### Dec 22 Upstream Jump (`b7d92292e` + ABBA-tested PR ports)
- **Clean Dec 22 `main`** (adding `#3979` mixed-RAM/GPU MXFP4 down-weight packing, `dd86b9364` `cp.async` MXFP4 grouped decode, Blackwell `cvt.rn.f16x2.e2m1x2` FP4 KV decode PTX, `59b6c3a7e` chunked VMM tail-VRAM reclaim, and Muse `#3649`/`#3605`/`#3653`/`#3537`) jumped:
  - **NemoChonk (196/512 GPU experts, before `#3233`):** `200.9 → 251.3` conv (`+25%`), `420.2 → 521.5` struct, `234.8 → 296.7` warm-4, `16,299 → 18,570` PP16K.
  - **Muse Glimmer 1.5:** `302.2 → 328.6` conv (`+8.7%`), `511.3 → 565.6` warm-4 (`+10.6%`), `182.1 → 225.1` NVFP4 @64K (`+23.6%`), `272.3 → 287.5` INT8 @64K.
- **Stacking `#3233` (4-slot elastic residency, 262/512 GPU experts) on Dec 22 `main`:** pushed NemoChonk **`+22.9%` conv (`~309 tok/s`)** and **`+46.5%` warm-4 (`436.6 tok/s`)** with **3,832 / 3,832** fixed-placement greedy tokens matched — **with a real trade-off:** cold `PP16K` dropped `-7.5%` (`18.6K → ~17.2K`) and `PP1K` dropped `-34.3%` because keeping 262 experts resident forced `6.40 GiB` of expert lending during prompt allocation.
- **Stacking `#3438` (ported to Blackwell FP4 KV PTX) on Dec 22 `main`:** pushed Muse `NVFP4 @64K` **`224.7 → 275.7 tok/s` (`+22.7%`)** and `INT8 @64K` **`287.6 → 299.1 tok/s`**, matching **3,200 / 3,200** greedy tokens in each KV format.

---

## What Failed on a Single 32 GB RTX 5090 (Transparent Dead Ends)

![Hardware limits and DFlash-2 silicon gate](assets/hardware-and-drafter-limits.png)

We tested and **rejected** every optimization that lost speed, broke bit-exact parity, or failed on 32 GB Windows WDDM silicon:

| Experiment / PR | Result | Why it failed on this rig |
|---|---|---|
| **TensorFold DFlash-2 (922M BF16 & NVFP4)** | **NO-GO** | Admission & NVFP4 quantization passed (`97.5%` first-proposal retention), but acceptance decayed too fast past Slot 1 (`conv 1.86`, `coding 2.06`, `struct 2.52`, `prose 1.82` tok/rd). On 32 GB VRAM (~46% spilled DDR5 MoE), `T=16` verify spikes to `16–21 ms`, forcing `T=4`. Even at **0.00 ms** draft time, every single-session workload lost to native MTP. |
| **Self-trained 449M NVFP4 DFlash-2** | **NO-GO** | Even assuming equal acceptance to 922M at `0.46×` core latency (`1.21 ms` @ `B=8`), it still trails Stage A MTP on every single-session workload (`198` conv / `230` coding / `291` struct / `200` prose). |
| **WDDM CE-only PCIe 5 ×16 prefetch split** | **HARD NO-GO** | A spinning CUDA Graph on `stream_` never observed `fetch_stream_` completion flags within `50 ms` under Windows 11 WDDM with an active display. |
| **Zen 5 shadow-copy sparse `W_down` (`+11.33 GiB`)** | **NO-GO** | With NemoChonk loaded (`44.6 GiB` RAM tier), 96 GB Windows had only `5.17 GiB` of free commit headroom; safely refused before OOM. |
| **All-VRAM EXL3 (`≤ 2.09 bpw`) for NemoChonk** | **NO-GO** | Double-quantizing native MXFP4 explodes KLD (`0.006 → 0.077`), still overflows 32 GB at 1M context, and Blackwell trellis dequant eats most of the CPU-wait gain. |
| **NemoChonk Flash 422B** | **NO-GO** | `24.1B` active parameters over ~64–68 GB/s dual-channel DDR5 + NVMe spill runs `<5–10 tok/s`. |
| **Rejected Basalt PRs (ABBA-tested)** | **Reverted** | `#3406` (`+11.3%` conv, but shifted greedy tokens via FP32 vs Q8_0 CPU `W_down` + `-3.6%` PP16K); `#3086` (`--kv fp8` conv dipped `-2.15%`); `#3658` (dropped conv `283.9 → 267.8` & shifted greedy); `#3128` (prose greedy mismatch); `#3529` (`-4.5%` conv); `#3663` (regressed PP16K); `#3239` (`-1.5%` warm-4); `#3431` (flat `+0.19%`); `#3519` (lost to `#3438` alone); `#3324` (`+3.1%` warm-4 but dipped PP1K). |

---

## Coding Quality vs. Speed Across the 3-Model Router

![Coding quality vs speed across the 3-model router](assets/coding-quality-vs-speed.png)

All three models were evaluated live through `pi --thinking high` over Tailscale on the same **18-task / 200-hidden-test** coding gauntlet (80 Standard + 48 Hard + 72 Brutal systems/compiler/ReDoS/196K-bug-hunt tests):

- **NemoChonk Nano 95B (`198 / 200` · `99.0%`):** Zero timeouts; swept `71 / 72` on Brutal (missed one empty-left-table edge case in the 196K 5-bug hunt).
- **Muse Glimmer 1.5 30B (`185 / 200` · `92.5%`):** Beat NemoChonk on the 196K 5-bug hunt (`12/12` in 63s vs `11/12` in 256s), but hung on `brutal4_pikevm_regex` (`59/72` strict, `63/72` per-test).
- **Qwen4-35B-A3B (`173 / 200` · `86.5%`):** Fastest everyday workhorse (`689 conv / 1,175 warm-4`), strong on Standard/Hard (`126/128`), collapsed on Hindley-Milner & SSA register allocation (`47/72` strict, `53/72` per-test).

---

## Hardware & Engine Limitations

1. **32 GB VRAM spilled-MoE ceiling (NemoChonk):** Only `262 / 512` experts/layer fit in VRAM at idle (and shrink dynamically toward `~126–196 / 512` during massive 300K–1M prompts as the elastic tier lends VRAM to the `~6.4 GiB` shared 1M FP8 KV pool). Every RAM expert miss is bounded by Ryzen 7 9850X3D's ~64 GB/s GMI3 / dual-channel DDR5 bus, capping effective verify width to `T = 4..6`.
2. **Windows 11 WDDM overhead & commit limits:** GeForce cards do not support NVIDIA TCC mode on Windows. Active desktop display consumes ~1–2 GiB VRAM, blocks cross-stream spinning-graph tricks, and leaves tight Windows commit headroom (`~5 GiB` free) alongside NemoChonk's `44.6 GiB` RAM tier.
3. **Auto-swap latency:** Only one model sits resident in VRAM at a time; switching aliases takes `~11 s` (`Qwen4 → Muse`) to `~27–30 s` (`NemoChonk ↔ Qwen4/Muse`). NVMe conversation caching (`32 GiB`/model) mitigates re-prefill cost (`9,125 / 9,126` prompt tokens restored in `32 ms`).
4. **Upstream `main` churn & CTest caveat:** Basalt merges 30–50 commits/day; clean Dec 22 `origin/main` had 4 failing CTests out of 395 on Windows (`mistral` kernel/SDSA parity, prefill width, native BF16 prefill), so production stays gated on full test + parity verification before switching branches.

---

## Benchmark Limitations & Methodology Disclosure

Read every number above with these limits in mind:

- **Synthetic seeded fixtures (`basalt-bench --seed 1`):** `conv`, `struct`, `prose`, and `warm-4` use fixed token-ID corpora (`~1K` prompt, `1,200` decode tokens unless labeled `@64K` or `PP16K`). They isolate engine regressions cleanly via **ABBA (`A → B → B → A`)** ordering, but real multi-turn agentic sessions have different speculative acceptance rates and KV-cache eviction patterns.
- **No Linux dual-boot A/B:** All numbers were measured on a single Windows 11 desktop. Community Linux RTX 5090 runs often differ in CPU, context length, KV precision, and power limit, so this repo does **not** claim an isolated Windows-vs-Linux delta.
- **Fixed-placement parity vs. automatic placement:** Bit-exact greedy checks lock GPU expert placement so routing/reduction order is deterministic. Under live automatic placement, `PP16K` and `T=16` timings show measurable run-to-run variance on Windows.
- **Muse INT8 context exception:** Muse `INT8 @64K` was benchmarked at `--max-context 524288` (512K), while NemoChonk, Muse NVFP4, and Qwen4 ran at `1,048,576` (1M).
- **Custom coding benchmark (`n = 18` tasks / 200 tests):** Our coding shootout was authored specifically to stress agentic coding under `pi --thinking high`. It is useful for comparing these three local models head-to-head on our rig, **not** comparable to public leaderboards like SWE-bench Verified or LiveCodeBench.
- **Unmodified reproducibility:** Regenerate all three PNG charts from raw JSON anytime with:
  ```bash
  uv run --with matplotlib scripts/generate_charts.py
  ```

---

## Git Tracking & Thin-Fork Workflow

Instead of maintaining a diverging fork of `jesdga95/basalt`, we split tracking into two clean repositories:

1. **[`xdanny/basalt`](https://github.com/xdanny/basalt) (thin rebase-and-drop fork):**
   - `origin` = `https://github.com/jesdga95/basalt.git` (upstream)
   - `fork` = `https://github.com/xdanny/basalt.git` (your backup/tag remote)
   - Keep a single rolling branch (`perf/5090-max`) plus immutable tags for verified builds (`5090-dec20`, `5090-dec22`). Always test rebases in a disposable `git worktree`, run CTest + ABBA benchmarks, and drop each cherry-pick the moment upstream merges it.
2. **This repo (`basalt-5090-setup`):**
   - Stores sanitized templates (`configs/`), Windows rebuild/sync scripts (`scripts/`), raw benchmark receipts (`data/benchmarks.json`), and reproducible charts (`assets/`).
   - Never commit private Tailscale hostnames, tokens, or `.basalt` packs.

### Quick Start on Windows 11
```powershell
# 1. Rebuild Basalt Release binaries from an x64 VS 2022 Developer Prompt
.\scripts\rebuild_basalt.ps1 -RepoDir E:\Basalt\basalt -CudaPath E:\Basalt\cuda-13.0.2

# 2. Copy configs\basalt_config_multi.template.json -> E:\Basalt\basalt_config_multi.json
#    and adjust model/cache paths as needed.

# 3. Expose privately on your tailnet (leaving any existing :443 service untouched)
tailscale serve --bg --https=8443 http://127.0.0.1:8080
```
