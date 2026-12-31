# Optimization Timeline & Roadmap

Production runs Basalt `live-5090` at `630b76c40f88ee0802049e51a903b93739e1e3fb` (PRs #1–#7). The manifest records `5090-2026-12-31-c13-pr7` as the live tag and `5090-2026-12-29-v0120` as the rollback tag.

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
| **Dec 29 · Clean Fork (`v0.12.0` `live-5090`)** | ✅ Done | `xdanny/basalt` | Rebased 20 commits onto `v0.12.0` (`#5204` dropped), pruned 8 stale branches, `14/14` tests PASS; Nemo **`642 tok/s` `warm4`** with `#5179 (0.05/0.05)`, Muse NVFP4 **`15.6K` PP16K / `3.8s` load** | `5090-2026-12-29-v0120` |
| **Dec 29 · `bench_harder_v2` (105 Hidden Tests)** | ✅ Done | Muse STQ / Nemo | 8 new hard systems tasks (`0` starter, `105/105` ref); Muse STQ **`105/105`** in **`8.4m`** (`537 t/s`), Nemo-Concise **`103/105`** in `17.7m` | [`docs/BENCHMARKS.md`](BENCHMARKS.md) |
| **Dec 29 · Gen 0 AOOSTAR RLVR Factory + Live Pilot** | ✅ Done | AOOSTAR + 5090 | `128` train / `32` disjoint dev Python tasks (`0` firewall leaks); live `12×4=48` pilot in **`4m 41s`** (`37/48` pass, `33.3%` mixed, **`13` DPO pairs**, `48/48` `integrity_ok`) | [`docs/RLVR-GRPO-ROADMAP.md`](RLVR-GRPO-ROADMAP.md) |
| **Dec 29 · Multilingual Gen 1 Factory (Go/Rust/TS/C++)** | 🟡 In Progress | AOOSTAR Podman | Expanding the RLVR factory beyond Python using `Multi-SWE-RL-Verified` alongside `SWE-smith-py` | [`docs/RLVR-GRPO-ROADMAP.md`](RLVR-GRPO-ROADMAP.md) |
| **Dec 30 · Mistral 5 batched drafts, expert cache, CPU misses** | ✅ Shipped | Basalt PRs #1–#3 | C1 `573.1`, C2 `608.7`, C4 `682.8 tok/s` Warm-4. C4 kept all `7,598` flexible copy slots. | [`stack.toml`](../stack.toml) |
| **Dec 30 · C10/C13 verify graphs** | ✅ Shipped | Basalt PRs #4–#5 | Live pure bit-exact lossless Warm-4 `728–739 tok/s`. Live `#5179 (0.05/0.05)` Warm-4 `835–841 tok/s`. C13 replays `98%` of long-context verify graphs. | [Benchmark receipts](BENCHMARKS.md) |
| **Dec 30–31 · Think-phase fix and RAM-reclaim wait** | ✅ Live | Basalt PRs #6–#7 | Base scored `128/128` with pure bit-exact lossless in `15:06.0` and with `#5179 (0.05/0.05)` in `14:03.1`. The startup guard waits for host RAM to settle. | `5090-2026-12-31-c13-pr7` |
| **Dec 29–31 · Kestrel workbench, Spatial Studio, and Harvester** | ✅ Shipped | Kestrel PRs #1–#6 | Matched C22 run reached `16.17` verified tasks/h and `212.95 tok/s` live decode on PR #4. PR #6 reduced makespan by `10.8%` and grade-queue wait to `0 s`. | [Kestrel receipts](BENCHMARKS.md#4-kestrel-harvester-matched-c22-runs) |
| **Dec 30 · Custom `w2e` LoRA gauntlet** | Held | NemoChonk 95B | With PR #6 and `think_temp=0.6`, `scale=1.0` scored `116/128` and `scale=0.85` scored `127/128`. The base alias is the production choice. | [Dead ends](DEAD-ENDS.md#dec-3031-pruned-and-held-candidates) |
| **Next · Full Gen 0/1 Overnight Harvest + Verified DPO/GRPO** | 🔵 Planned | NemoChonk RSI | `~50 min` for full Gen 0 (`512` rollouts) / `~6.5 h` overnight for Gen 1 (`1,000` multilingual tasks) at `$0` API cost | [`docs/RLVR-GRPO-ROADMAP.md`](RLVR-GRPO-ROADMAP.md) |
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
  - Migrated `xdanny/basalt` onto upstream `v0.12.0`, dropped merged `#5204`, pruned 8 retired branches into one `live-5090` branch (`14/14` tests PASS). NemoChonk hit an all-time record **`642.4 tok/s`** 4-slot `warm4` with `#5179 (0.05/0.05)` (`99.4%` VRAM hit rate, `18.0 s` cold load); Muse NVFP4 hit **`15,644` PP16K** and **`3.8 s` cold load (`-32%`)**.
  - Built & live-baselined **`bench_harder_v2`** (8 hard systems tasks, 105 hidden tests): Muse STQ-3.50 swept **`105/105`** in `8.4 min` (`537 tok/s`), NemoChonk-Concise scored **`103/105`** in `17.7 min` (`558 tok/s`) — proving clean greenfield specs saturate at `98–100%` and real open-source repos are the right RLVR frontier.
  - Built the **AOOSTAR Gen 0 Podman RLVR factory** (`128` train / `32` disjoint dev repos, `0` firewall leaks) and completed the **first live `12×4 = 48` rollout harvest** across AOOSTAR + RTX 5090 in **`4m 41s`** (`37/48` passed, `33.3%` mixed frontier, **`13` verified DPO pairs**, `48/48` `integrity_ok`, `0` infra errors). This started the multilingual Gen 1 expansion to Go, Rust, TypeScript/JS, and C/C++.
- **Dec 30 (Basalt C1–C13 candidate series):** C1 captured batched MTP drafts, C2 reduced UVA miss ranks within a warp and doubled the batched heat half-life to `512`, and C4 made CPU misses the AVX-512 default when cold IQ3 is off. Warm-4 rose from `573.1` to `608.7` to `682.8 tok/s`. Arm5/H9 `W*=7` measured `705.0 tok/s`. [Basalt PR #1](https://github.com/xdanny/basalt/pull/1), [PR #2](https://github.com/xdanny/basalt/pull/2), [PR #3](https://github.com/xdanny/basalt/pull/3)
  - C10 added short verify graphs with staged per-row KV and index tables (`+13.9%` pure bit-exact lossless, `+20.5%` with `#5179 (0.05/0.05)`). C13 extended them past `top_k = 2048` (`98%` replay, `+14.9%` at 4–8k and `+14.4%` at ~16k, bit-exact). C3, C5, C6, C7, C8, C11, and C12 were pruned or held. [Basalt PR #4](https://github.com/xdanny/basalt/pull/4), [PR #5](https://github.com/xdanny/basalt/pull/5), [Candidate dispositions](DEAD-ENDS.md#dec-3031-pruned-and-held-candidates)
  - Basalt PR #6 restored `thinking_temperature` and `think_close` on Mistral 5 pass 0, recovering `hard3_mvcc_txdb` and bringing both base gauntlet runs to `128/128`. [Basalt PR #6](https://github.com/xdanny/basalt/pull/6)
- **Dec 31 (Basalt `630b76c40f`):** PR #7 added the Windows `GlobalMemoryStatusEx` probe and a Windows/Linux RAM-reclaim wait before engine launch. This guards against the fast-restart move from `3,973` fixed GPU slots to `1,561` mid-decode after startup saw only `48.4 GiB` available RAM. [Basalt PR #7](https://github.com/xdanny/basalt/pull/7)

### Kestrel RSI Workbench (Dec 29–31)

| PR | Merge SHA | What Shipped |
|---|---|---|
| [#1](https://github.com/xdanny/kestrel/pull/1) | `b96bf818a55b1e8437051b078abf62feff787912` | Rust/WASM/DuckDB RLVR workbench, budgeted Harvester, and Shift-Left RSI. |
| [#2](https://github.com/xdanny/kestrel/pull/2) | `36922c8170365697e377d2ddaa91fc85de1d5f04` | Run up to four consecutive read-only Harvester tool calls concurrently. |
| [#3](https://github.com/xdanny/kestrel/pull/3) | `ff539b01a6d1a85ffe4e838cf990d46524332a3a` | Feed live trial logs and measured results back into the DSPy research loop. |
| [#4](https://github.com/xdanny/kestrel/pull/4) | `f75bdc868297e088dd05fe0774602bf9bda2974e` | Configurable research targets and reuse of successful read-only tool results within a rollout until the next mutation. |
| [#5](https://github.com/xdanny/kestrel/pull/5) | `ec6b52380a6b209f8b7690f07eeab5d98e777e95` | Spatial Studio with an experiment tracking graph, stacking strip, and Kestrel UX judge target. |
| [#6](https://github.com/xdanny/kestrel/pull/6) | `299aab40bf55b98d9cef6416bc69ad6b0550245c` | GradeCache deduplicates identical patch grades. Persistent workers reuse fast tool processes. The matched run with three graders reached `199.5` rollouts/h. |
