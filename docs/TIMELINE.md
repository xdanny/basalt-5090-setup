# Optimization Timeline & Roadmap

A single-page view of every optimization we shipped, what is running right now, and what is next for this single RTX 5090 rig.

---

## Live Status Board

| Milestone / Track | Status | Target | Headline Result | Reference |
|---|---|---|---|---|
| **Dec 18–20 · Basalt Multi-Model Baseline** | ✅ Done | All 3 models | `Nemo 285 conv / 360 warm4`; `Muse 302 / 511`; `Qwen4 689 / 1,175` | `5090-dec20` |
| **Dec 22 · 96 KiB JSON SAM + `pi` Hygiene** | ✅ Done | NemoChonk / Muse | Nemo `struct 567 → 1,324`; 128-test `49.5m → 32.6m` (`128/128`), Muse `30.6m → 15.2m` | `5090-dec22-sam` |
| **Dec 23 · Basalt `v0.11.0` Rebase** | ✅ Done | NemoChonk / Muse | SM120 SDSA + 2-stage verify head; Nemo `conv 321 / prose 335` | `5090-dec23-v0110-sam` |
| **Dec 26 · Win11 Tweaks + Concise LoRA + INT8 KV** | ✅ Done | All 3 models | Cold `READY 31.4s → 13.9s`; `warm4 +8.5%`; `0 ms`-swap LoRA (`−41%` thinking); Muse `int8` KV (`−14%` KLD) | `5090-dec26-sam` |
| **Dec 27 · Waves 1–3 Kernels + CUDA 13.2.2** | ✅ Done | NemoChonk / Muse | PCIe 5 SM-UVA (`90.1 GB/s`), HOBBIT cold `IQ3`, STQ 170-SM Split-K (`1,770 GB/s`) + FP4 prefill (`+45%`), native `cvt.rn.bf16x2` | `exp/dec26-wave3-kernels` |
| **Dec 28 · Wave 4 (`#5179`) + Rust 4-Slot Runner** | ✅ Done | NemoChonk / Muse | `#5179` (`0.05/0.05`) cuts `85.1%` RAM misses → **`624 tok/s`** 4-slot; 128-test in **`12.3 min`** (`127/128`) | `exp/dec28-wave4-prs` |
| **Dec 28 · Wave 5 (4 Muse PRs)** | ✅ Done | Muse NVFP4 / STQ | STQ `warm4 585 (+11.6%)`, `10.1K` PP16K; NVFP4 `15.1K` PP16K (`998 ms` TTFT); 128-test **`4.6m` NVFP4 / `5.7m` STQ** | `exp/dec28-wave5-muse` |
| **Dec 29 · Clean Fork (`v0.12.0` `live-5090`)** | ✅ Done | `xdanny/basalt` | Rebased 20 commits onto `v0.12.0` (`#5204` dropped), pruned 8 stale branches, `14/14` tests PASS; Nemo **`642 tok/s` `warm4`**, Muse NVFP4 **`15.6K` PP16K / `3.8s` load** | `5090-2026-12-29-v0120` |
| **Dec 29 · `bench_harder_v2` (105 Hidden Tests)** | ✅ Done | Muse STQ / Nemo | 8 new hard systems tasks (`0` starter, `105/105` ref); Muse STQ **`105/105`** in **`8.4m`** (`537 t/s`), Nemo-Concise **`103/105`** in `17.7m` | [`docs/BENCHMARKS.md`](BENCHMARKS.md) |
| **Dec 29 · Gen 0 AOOSTAR RLVR Factory + Live Pilot** | ✅ Done | AOOSTAR + 5090 | `128` train / `32` disjoint dev Python tasks (`0` firewall leaks); live `12×4=48` pilot in **`4m 41s`** (`37/48` pass, `33.3%` mixed, **`13` DPO pairs**, `48/48` `integrity_ok`) | [`docs/RLVR-GRPO-ROADMAP.md`](RLVR-GRPO-ROADMAP.md) |
| **Dec 29 · Multilingual Gen 1 Factory (Go/Rust/TS/C++)** | 🟡 In Progress | AOOSTAR Podman | Expanding `/home/codex/workspaces/rlvr-factory` beyond Python using `Multi-SWE-RL-Verified` alongside `SWE-smith-py` | [`docs/RLVR-GRPO-ROADMAP.md`](RLVR-GRPO-ROADMAP.md) |
| **Dec 29 · Custom `W2-E` LoRA (Stage-1 SFT → Stage-2 DPO)** | 🟡 In Progress | NemoChonk 95B | 40-matrix `4.02 MiB` BF16 LoRA (`val_loss = 0.4980`, `h_last_cos = 0.9549` MTP-safe) training on Colab | `xdanny/basalt-nemochonk-lora` |
| **Next · Full Gen 0/1 Overnight Harvest + Verified DPO/GRPO** | 🔵 Planned | NemoChonk `W2-E` | `~50 min` for full Gen 0 (`512` rollouts) / `~6.5 h` overnight for Gen 1 (`1,000` multilingual tasks) at `$0` API cost | [`docs/RLVR-GRPO-ROADMAP.md`](RLVR-GRPO-ROADMAP.md) |
| **Next · Custom Muse STQ Runtime LoRA** | 🔵 Planned | Muse STQ-3.50 | Upstream `v0.12.0` shipped `#4533`/`#4947` Muse STQ runtime LoRA — ready for a bespoke coding/concise adapter | `#4533` / `#4947` |

---

## Chronological Progression

- **Dec 18 (`v0.9.0`):** Day-1 baseline on stock 575 W RTX 5090 (`191.4 tok/s` NemoChonk 1M conv, `196/512` GPU experts).
- **Dec 20 (`Stage A` / `4dfab98c0`):** Multi-model auto-swapping router + KV-tail lending (`262/512` GPU experts). First 128-test coding baselines: `49.5 min` (NemoChonk), `30.6 min` (Muse NVFP4).
- **Dec 22 (`5090-dec22-sam` / `ea9d7017f`):** Bounded online **SAM + 96 KiB JSON-escaped shadow suffix drafter** (`0 MiB` VRAM, `struct 567 → 1,324 tok/s`) + prefix-cache-safe `pi-basalt-hygiene.ts`. 128-test suite hit **`128/128`** in `32.6 min` (Nemo) and `15.2 min` (Muse).
- **Dec 23 (`v0.11.0` / `9f33c8760`):** Rebased onto Basalt `v0.11.0` (+181 upstream commits: SM120 SDSA, 2-stage verify head).
- **Dec 26 (`5090-dec26-sam` / `61b1c47b6`):** 821-commit rebase + **Windows 11 OS tweaks** (`apply_win11_basalt_tweaks.ps1`, cold `READY 31.4s → 13.9s`, `warm4 +8.5%`) + **`0 ms`-swap `nemochonk-concise` LoRA** (`−41%` reasoning tokens) + **Muse `int8` KV** (`−14%` code KLD) + **Muse STQ-3.50** (`−41.5%` code KLD).
- **Dec 27 (Waves 1–3 + CUDA 13.2.2 / `3842a1be1`):**
  - *Wave 1:* STQ 64-row lookup & 3328 strips, accepted-row expert learning, `MTP→SAM` bridge, lossless `min(1, p/q)` speculative sampling.
  - *Wave 2:* In-graph 24-CTA **PCIe 5.0 SM-UVA spillover** (`90.1 GB/s` combined CPU+GPU host read), **STQ 170-SM Split-K** (`1,770 GB/s` = `98.8%` GDDR7 peak), SVIP dynamic MTP, GPU `tree_verify_sample` (4-slot Best-of-4 solved `48/48` `ansible_mount_facts` in `5.0 min`).
  - *Wave 3 + CUDA 13.2.2:* STQ `PAIR1 → NVFP4` Tensor Core prompt prefill (`+35%` PP16K), CUDA-graphed multi-slot draft, **HOBBIT cold-RAM `IQ3_XXS` `up`-only mirror** (`+33%` CPU pool BW, `warm4 555`), native `cvt.rn.bf16x2` PTX (`0` legacy fallbacks).
- **Dec 28 (Waves 4–5 + `#5179` + Rust 4-Slot Runner / `af07d8c05`):**
  - *Wave 4:* `#5185` compact STQ W16 loads, `#5204` Muse prompt buffer sharing, **`#5179` lossy MoE routing (`0.05/0.05`)** eliminating `85.1%` of off-card RAM misses (`warm4 624 tok/s`, `127/128` in **`12.3 min`** via our new Rust 4-slot LPT runner).
  - *Wave 5:* `#5068` + `#5024` + `#5116` + `#4889` (`--tree-nodes auto`) — Muse NVFP4 hit **`15,141` PP16K (`998 ms` TTFT) & `127/128` in `4.6 min`** (`643 t/s` live); Muse STQ hit **`585` `warm4` (+11.6%), `10,141` PP16K & `126/128` in `5.7 min`**.
- **Dec 29 (`v0.12.0` `live-5090` @ `23de2d6f0a` + `bench_harder_v2` + Gen 0 Live RLVR Pilot):**
  - Migrated `xdanny/basalt` onto upstream `v0.12.0`, dropped merged `#5204`, pruned 8 retired branches into one `live-5090` branch (`14/14` tests PASS). NemoChonk hit an all-time record **`642.4 tok/s`** 4-slot `warm4` (`99.4%` VRAM hit rate, `18.0 s` cold load); Muse NVFP4 hit **`15,644` PP16K** and **`3.8 s` cold load (`-32%`)**.
  - Built & live-baselined **`bench_harder_v2`** (8 hard systems tasks, 105 hidden tests): Muse STQ-3.50 swept **`105/105`** in `8.4 min` (`537 tok/s`), NemoChonk-Concise scored **`103/105`** in `17.7 min` (`558 tok/s`) — proving clean greenfield specs saturate at `98–100%` and real open-source repos are the right RLVR frontier.
  - Built the **AOOSTAR Gen 0 Podman RLVR factory** (`128` train / `32` disjoint dev repos, `0` firewall leaks) and completed the **first live `12×4 = 48` rollout harvest** across AOOSTAR + RTX 5090 in **`4m 41s`** (`37/48` passed, `33.3%` mixed frontier, **`13` verified DPO pairs**, `48/48` `integrity_ok`, `0` infra errors). Expanding now to **Multilingual Gen 1 (Go, Rust, TypeScript/JS, C/C++)** while custom `W2-E` finishes Stage-2 DPO.
