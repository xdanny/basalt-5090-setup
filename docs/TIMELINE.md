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
| **Dec 29 · Clean Fork System (`stack.toml` → `v0.12.0`)** | 🟡 In Progress | `xdanny/basalt` | Declarative `stack.toml` + `sync_stack.py` live; porting 20 retained commits onto `v0.12.0` (`#5204` auto-dropped) | [`docs/FORK-MAINTENANCE.md`](FORK-MAINTENANCE.md) |
| **Dec 29 · Custom `W2-E` LoRA (Stage-1 SFT → Stage-2 DPO)** | 🟡 In Progress | NemoChonk 95B | 40-matrix `4.02 MiB` BF16 LoRA (`val_loss < 0.500`, `h_last_cos = 0.9549` MTP-safe) training on Colab | `xdanny/basalt-nemochonk-lora` |
| **Next · Stage 3–4 RLVR Trace Harvest + Off-Policy GRPO** | 🔵 Planned | NemoChonk `W2-E` | Harvest `G=4` verifiable coding rollouts on 5090 (`527 tok/s`), run verified DPO → clipped GRPO on Colab G4 | [`docs/RLVR-GRPO-ROADMAP.md`](RLVR-GRPO-ROADMAP.md) |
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
- **Dec 29+ (Active & Next):**
  - Migrate `xdanny/basalt` to **`v0.12.0`** via `stack.toml` + `scripts/sync_stack.py`, retiring 9 stale branches into one `live-5090` branch.
  - Finish custom **`W2-E` SFT → DPO** LoRA training, then graduate to **RTX 5090 RLVR trace harvesting + off-policy GRPO** ([`docs/RLVR-GRPO-ROADMAP.md`](RLVR-GRPO-ROADMAP.md)).
