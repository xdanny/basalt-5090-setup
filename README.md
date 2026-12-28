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
| **Toolkit / Driver** | Portable **CUDA 13.2.2** (`nvcc 13.2.86`, PTX `9.2`, cuBLAS `13.4.1`, `BASALT_CVT_BF16X2_NARROW=1`; side-by-side with `cuda-13.0.2`) · NVIDIA driver `621.47` (max CUDA `13.5`) · VS 2022 x64 Release (`-DBASALT_MODELS="mistral5;qwen4exp;museglimmer"`) |
| **Serving** | Single auto-swapping Basalt multi-model router (`1,048,576` max context, `4` concurrent slots, dynamic vision + FFmpeg 8 video + `--media-cache` + `32 GiB`/model NVMe conversation cache) |

### Hardware & OS Settings (Applied vs. Untouched)

**Applied on Windows 11 (always-on stability & full native instruction set):**
- **Windows power & PCIe Link State (`powercfg`):** Disabled AC sleep, hibernate, hybrid sleep, and PCIe Link State Power Management (ASPM) so the RTX 5090 stays at full PCIe Gen 5 ×16 and the server stays reachable:
  ```powershell
  powercfg /change standby-timeout-ac 0
  powercfg /change hibernate-timeout-ac 0
  powercfg /setacvalueindex SCHEME_CURRENT SUB_SLEEP HYBRIDSLEEP 0
  powercfg /setacvalueindex SCHEME_CURRENT SUB_PCIEXPRESS ASPM 0
  powercfg /setactive SCHEME_CURRENT
  ```
- **Native Blackwell & Zen 5 Release build:** Built with CUDA 13.0.2 targeting `sm_120a` (Blackwell FP4/TMA/PTX kernels) and AVX-512 MXFP4 CPU pool kernels for the Ryzen 7 9850X3D.
- **NVMe conversation cache (`32 GiB` / model):** Parked prompts stay on NVMe so swapping models restores `9,125 / 9,126` prompt tokens in `~32 ms`.

**Intentionally left untouched (strict stock baseline):**
- **Stock GPU power & clocks:** RTX 5090 left at its default **575.00 W** limit (no overclocking, no undervolting, no VBIOS changes).
- **Display on the 5090:** Active Windows 11 desktop remains attached to the RTX 5090 (no iGPU display swap).
- **Untested optional knobs (left at defaults):** Checking in BIOS/CPU-Z whether DDR5-6400 runs UCLK **1:1 (`3,200 MHz`)** instead of **1:2 (`1,600 MHz`)** (can cut off-card CPU expert wait by a few percent without overclocking), and A/B testing Windows Hardware-Accelerated GPU Scheduling (HAGS) on vs. off.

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

### Dec 22 Live Production Benchmark (`perf/dec22-5090-max-3233` @ `76173c9c4`, tag `5090-dec22`)

Direct two-run paired `basalt-bench.exe` benchmark on the live production **`76173c9c4`** binary (`--seed 42` for NemoChonk & Muse, `--seed 3217` for Qwen4, matching Stage A’s exact archived seeds and fixture SHA-256s). Live `76173c9c4` improved **25 of 28 throughput metrics** over Dec 20 Stage A with **0 `VirtualLock 1453` warnings** across all 32 logs, **14 / 14** focused stack tests passing, and **13,048 / 13,048** fixed-placement parity tokens matched on Dec 22 `main`.

| Model (`1M ctx · 4 slots · 575 W`) | Dec 20 Stage A (`4dfab98c0`) | Dec 22 `main` | **Live Combined `76173c9c4` (`5090-dec22`)** | Delta vs Stage A |
|---|---:|---:|---:|---:|
| **NemoChonk FP8** — Conv / Struct / Prose | `284.9 / 500.1 / 274.8` | `251.3 / 521.4 / 261.8` (`196/512`) | **`309.5 / 546.2 / 299.9`** (`259–262/512`) | **`+8.6% / +9.2% / +9.1%`** *(**+61.7%** conv vs `v0.9.0` 1M)* |
| **NemoChonk FP8** — Warm-4 / PP16K / PP1K | `359.8 / 18,106 / 1,581` | `296.7 / 18,570 / 1,379` | **`426.9`** / `17,696` / `1,124`\* | **`+18.7%`** / `-2.3%` / `-28.9%`\* |
| **Muse NVFP4** — Conv / Struct / Prose | `302.2 / 1,048.7 / 207.2` | `328.6 / 1,153.5 / 224.3` | **`330.7 / 1,151.4 / 226.1`** | **`+9.4% / +9.8% / +9.1%`** |
| **Muse NVFP4** — @64K / Warm-4 / PP1K | `249.0 / 511.3 / 10,450` | `225.1 / 565.5 / 15,709` | **`272.2 / 567.0 / 15,605`** | **`+9.3% / +10.9% / +49.3%`** |
| **Muse INT8\*\*** — Conv / @64K / Warm-4 | `275.2 / 272.3 / 506.1` | `304.3 / 287.5 / 566.5` | **`303.7 / 298.7 / 566.5`** | **`+10.3% / +9.7% / +11.9%`** |
| **Qwen4 NVFP4** — Conv / Struct / Warm-4 | `689.4 / 1,370.5 / 1,174.6` | `704.9 / 1,413.0 / 1,232.0` | **`702.4 / 1,411.7 / 1,229.7`** | **`+1.9% / +3.0% / +4.7%`** |

*\*NemoChonk prefill showed substantial desktop-VRAM run-to-run variance on Windows 11: Run 1 opened with `25,888 MiB` free VRAM (`259/512` experts) and ran `654.8 PP1K / 16,148 PP16K`; Run 2 opened with `26,177 MiB` free (`262/512` experts) and ran **`1,594.0 PP1K / 19,244 PP16K`** (beating Stage A on both). Both runs are kept in the reported average.*  
*\*\*Muse INT8 used `--max-context 524288` (`512K`).*

#### Exact Dec 22 Upstream Windows / CUDA 13.0.2 CTest Failures (`384 pass · 4 fail · 9 skip`, waived)

| CTest | Raw `-V` error on Windows 11 / CUDA 13.0.2 | Status on Dec 20 |
|---|---|---|
| `mistral5_kernels_parity` | `FAIL gdp_gate_norm: q8_1 codes are native_quantize_q8_1's bits` (upstream `#3658`) | Already failed |
| `mistral5_sdsa_parity` | `fmt=0 H=8 max_abs=6.84e-02 max_rel=3.07e-02 bf16_rel=6.01e-02` (`0.0307` vs `0.0300`) | Passed |
| `prefill_width_test` | Eight differing batches; worst FP16 `6.48e-05`, BF16 `4.58e-05` (upstream `#1506`/`#3536`) | Already failed |
| `prefill_native_bf16_test` | `cublasLtMatmul: cuBLAS status 15` (unused by MXFP4 / NVFP4 packs) | Absent |

### Live Production Upgrade: SAM + 96 KiB JSON-Escaped Shadow Suffix (`perf/dec22-5090-sam` @ `ea9d7017f`, tag `5090-dec22-sam`)

![SAM + 96 KiB JSON shadow and 128-test pi coding benchmark](assets/sam-and-128-coding-bench.png)

On top of `5090-dec22` (`76173c9c4`), we ported a **bounded online Suffix Automaton (`SAM`) + 96 KiB JSON-escaped shadow index + sampled-safe wider verification** (`ea9d7017f`, `0 MiB` VRAM delta, `1.45 ms` median 64 KiB admission, `2.27 MiB` host RAM, **12,987 / 12,987 exact fixed-placement parity tokens** with `0.0` max sampled logprob diff, and neutral `−0.17%` to `+0.40%` on Qwen4 & Muse):

- **Paired ABBA HTTP coding (NemoChonk 95B, `1M · 4 slots · 575 W`):**
  - **Structured (`basalt-bench`):** `567.4 → 1,324.2 tok/s` (**`+133.4%`**)
  - **4-file 61 KiB multi-file refactor editing File #1:** **`+68.4%`** decode (`1.40×` wall: `6.89s → 4.94s`, `temp=0`) and **`+55.0%`** decode (`1.33×` wall: `6.79s → 5.11s`, `temp=0.2`)
  - **Full-file JSON `write`:** **`+68.2%`** decode (**`1.49×` wall**: `5.08s → 3.42s`)
  - **Targeted 29-line `edit` hunk:** **`+12.5%` / `+15.1%`** decode (`temp=0` / `0.2`)
  - **Standard bench & trade-off disclosure:** `conv +0.34%` (`0` false wide probes), `prose +2.86%`, pooled 100-batch `warm-4 +0.05%` (`428.6 → 428.8`, though a 5-batch run dipped `−0.94%`), greenfield `−0.6%` to `−1.3%`, and long free-form technical prose `−4.4%` when repeated phrases trigger a weaker wide probe.
- **End-to-end 128-test `pi` coding re-run (`perf/dec22-5090-sam` + [configs/pi-basalt-hygiene.ts](configs/pi-basalt-hygiene.ts)):**
  - **Score:** **`128 / 128` (`100.0%`)** vs `127 / 128` (`99.2%`) Dec 20 baseline (flipped `hard3_mvcc_txdb` from `11/12 → 12/12`)
  - **Total wall time:** **`32.6 min` (`1,956.7s`)** vs **`49.5 min` (`2,968.3s`)** → **`1.52×` faster end-to-end (`16.9 min` saved)**: Extended 80 tests `15.9m vs 25.0m` (`1.57×`), Hard 48 tests `16.7m vs 24.4m` (`1.47×`)
  - **Live throughput & prefix cache:** **`294.5 tok/s`** aggregate over Tailscale across **`526,511` output tokens** (vs `~210–229 tok/s` live HTTP on Dec 20 and `162–190 tok/s` on Day 1 `v0.9.0`), with **`98.76%` prefix KV cache hit rate** (`11.81M` cached vs `148.9K` uncached prompt tokens).
  - **Tokens, tools, and code-volume check:** Total generated Python LOC stayed virtually identical (**`21,458` baseline vs `21,234` live**, `−1.0%`), confirming the wall-time speedup came from throughput (`~1.35×` faster live decode) and cleaner multi-file tool batching (`1.92–2.83` tools/turn on `task2`, `task3`, `task7`, `task8`; `277` tools across `226` turns overall) rather than shorter code. *(Note: the Dec 20 baseline ran plain text `pi -p --no-session`, so per-task baseline token and tool counts were not logged.)*

<details>
<summary>Per-task 128-test breakdown (tokens, turns, tool batching, prefix hit %, and wall time)</summary>

| Task | Score | Turns | Tools | Tools/Turn | Output Tok | Prefix Hit % | Live tok/s | Wall (Base → Live) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `task1_async_cache` | 12/12 | 13 | 14 | 1.08 | 43,191 | 97.3% | 325.3 | `227.4s → 134.5s` (**1.69×**) |
| `task2_mini_sql` | 9/9 | 8 | 16 | **2.00** | 12,356 | 88.1% | 318.9 | `69.0s → 39.7s` (**1.74×**) |
| `task3_ledger_repo` | 6/6 | 6 | 17 | **2.83** | 12,330 | 84.3% | 292.5 | `41.4s → 43.0s` (0.96×) |
| `task4_myers_patch` | 12/12 | 26 | 27 | 1.04 | 63,960 | 98.9% | 292.0 | `539.6s → 223.3s` (**2.42×**) |
| `task5_http11_parser` | 12/12 | 21 | 23 | 1.10 | 67,571 | 99.0% | 308.2 | `301.1s → 222.0s` (**1.36×**) |
| `task6_raft_lite` | 10/10 | 6 | 7 | 1.17 | 28,792 | 92.4% | 312.3 | `121.6s → 92.9s` (**1.31×**) |
| `task7_rbac_middleware` | 10/10 | 9 | 20 | **2.22** | 24,730 | 93.3% | 287.5 | `102.9s → 87.0s` (**1.18×**) |
| `task8_deep_100k_bug_hunt` | 9/9 | 13 | 25 | **1.92** | 32,025 | 95.8% | 285.4 | `98.6s → 114.2s` (0.86×) |
| `hard1_crdt_rga` | 12/12 | 16 | 17 | 1.06 | 27,771 | 96.1% | 274.6 | `142.8s → 106.7s` (**1.34×**) |
| `hard2_bytecode_vm` | 12/12 | 78 | 79 | 1.01 | 110,804 | **99.8%** | 294.4 | `720.0s → 389.4s` (**1.85×**) |
| `hard3_mvcc_txdb` | **12/12** | 10 | 11 | 1.10 | 65,735 | 97.5% | 276.1 | `206.1s → 239.4s` (0.86×) |
| `hard4_sat_cdcl` | 12/12 | 20 | 21 | 1.05 | 37,246 | 98.7% | 287.3 | `398.1s → 264.6s` (**1.50×**) |
| **Total** | **128/128** | **226** | **277** | **1.23** | **526,511** | **98.8%** | **294.5** | **`49.5m → 32.6m` (`1.52×`)** |

</details>

- **Same 128-test `pi` re-run on Muse Glimmer 1.5 30B NVFP4 (`perf/dec22-5090-sam` + `pi-basalt-hygiene.ts`):**
  - **Score:** **`128 / 128` (`100.0%`)** vs `126 / 128` (`98.4%`) Dec 20 baseline (flipped both `hard2_bytecode_vm` and `hard3_mvcc_txdb` from `11/12 → 12/12`, zero hangs)
  - **Total wall time:** **`15.2 min` (`913.2s`)** vs **`30.6 min` (`1,833.1s`)** baseline (**`2.01×` faster**) — and **`2.14×` faster wall / `3.24×` less pure LLM time** than NemoChonk (`9.2 min` vs `29.8 min` LLM active time; `hard4_sat_cdcl` spent `345s` running local Python SAT fuzz tests and only `65s` on LLM)
  - **Why Muse flew on Standard + Hard:** **`334.0 tok/s`** live over Tailscale (`100%` VRAM-resident, `299–405 tok/s` across tasks), **`2.86×` fewer output tokens** (`184,095` vs `526,511`), **`136` turns / `173` tools** (`1.27` tools/turn), and **`95.43%` prefix cache hit rate**.
  - **Where NemoChonk 95B still beats Muse 30B:** Brutal systems/compiler tier (**`71/72` · `98.6%`** vs Muse **`59/72` · `81.9%`** — Muse timed out `0/12` on `brutal4_pikevm_regex`, missed `11/12` on Hindley-Milner, and hit `900s` on SSA register allocation), faster algorithmic code quality on `hard4_sat_cdcl` (`135s` vs `345s` local Python runtime), **`1.48×` faster cold `PP16K`** (`19.2K` vs `13.0K` tok/s), and lossless native MXFP4 + 95B world knowledge.
- **Real-world `ScaleAI/SWE-bench_Pro` (`hard` split · 8 gold-verified Python & Go PRs via `pi`):**
  - Sampled 8 real multi-file PRs across `ansible/ansible` (Python), `flipt-io/flipt` (Go), and `future-architect/vuls` (Go) in leak-proof `git archive` checkouts (zero future git history), graded against the official hidden `test_patch` unit tests (`822` tests total).
  - **NemoChonk Nano 95B:** **`8 / 8` (`100.0%` RESOLVED)** in **`25.0 min` wall (`20.4 min` LLM)** · `292.5 tok/s` · `358.9K` output tokens · `339` turns / `503` tools · **`98.31%` prefix cache hit**.
  - **Muse Glimmer 1.5 30B NVFP4:** **`7 / 8` (`87.5%` RESOLVED)** in **`9.9 min` wall (`7.3 min` LLM — `2.52×` faster wall / `2.81×` less LLM time)** · `303.5 tok/s` · `132.6K` output tokens (`2.71×` leaner) · `191` turns / `217` tools · **`96.17%` prefix cache hit**.
  - **Separating task (`ansible_mount_facts`, 653L new module, 48 tests, 22K-char spec):** NemoChonk solved **`48/48`** (`427s`), while Muse rushed through in `137s` and missed 6 edge cases (`42/48`). On the other 7 real-world Python & Go PRs, Muse solved all 7 in **`2.0×–4.5×`** less wall time.
  - *Honest caveats:* Base commits are from `2022–2025` (pre-cutoff for late-2026 models), prompts included ScaleAI's official `requirements` + `interface` fields alongside `problem_statement`, and grading ran the official unit-test targets rather than Docker-only external service integration tests.
- **Zero-memorization Late-2026 raw GitHub PRs (10 PRs merged Dec 4 – Dec 22, 2026, raw issues only — zero `requirements`):**
  - Harvested 10 gold-verified PRs merged **0–18 days before testing** across `sympy/sympy` (3 Python PRs: polycyclic free-group, hyperexponential Risch, hypergeometric at $z=1$), `prometheus/prometheus` (1 Go), `nats-io/nats-server` (4 Go concurrency/JetStream/config PRs), and `cli/cli` (2 Go PRs), giving models **only the raw GitHub issue** in leak-proof `git archive` checkouts.
  - **NemoChonk Nano 95B:** **`2 / 10` (`20.0%` overall · `2 / 8` = `25.0%` on the 8 clean non-signature-coupled PRs)** — resolved `nats-io/nats-server#9008` (`Dec 18`, `UNSUB` teardown race, `491s` wall / `138s` LLM) and `cli/cli#15407` (`Dec 22`, absolute-path git cred helper, `38.3s` wall / `30.8s` LLM). Totals: `33.7 min` wall (`14.2 min` LLM @ `249.9 tok/s`, `212.6K` tok, `97.6%` prefix hit).
  - **Muse Glimmer 1.5 30B NVFP4:** **`1 / 10` (`10.0%` overall · `1 / 8` = `12.5%` clean)** — resolved `nats-io/nats-server#9008` in just **`117s` wall / `50s` LLM (`4.19×` faster)**, missed `cli/cli#15407`. Totals: `29.1 min` wall (`10.4 min` LLM @ `284.2 tok/s`, `177.2K` tok, `98.1%` prefix hit).
  - *Failure audit:* Both models went `0/3` on the Dec 2026 SymPy symbolic-math PRs and `0/3` on NATS `#9031`/`#9040`/`#8903` (genuine test failures/deadlocks); two PRs (`prometheus#20798` and `cli#15238`) also coupled hidden tests to private internal Go signatures/fields changed in the upstream PR.

### Live Production Upgrade: Basalt `v0.11.0` + 5090 SAM Stack (`perf/dec23-v0110-5090-sam` @ `9f33c8760`, tag `5090-dec23-v0110-sam`)

Rebased our four RTX 5090 performance commits (KV-tail lending beyond 64K, Muse decode attention tile-sharing, and the tuned SAM + 96 KiB JSON-escaped shadow suffix drafter; unused Qwen4 PEFT LoRA dropped) onto upstream Basalt **`v0.11.0`** (`b9aacfdb5`, 181 commits ahead of Dec 22 `b7d92292e`, adding `#3827` SM120 SDSA + AVX-512 sparse `W_down`, `#4079` 240 MiB two-stage verify output head, `#4017` MTP step-0 RAM fallback, `#4035`/`#4047`/`#4029` long-prompt & follow-up TTFT fixes, `#4132` Mistral 5 tool-call header guard, and `#4113` Windows commit separation).

**Paired ABBA `basalt-bench` comparison (`575 W` RTX 5090, INT8 KV, 2 runs/build):**

| Model & Fixture | Dec 22 SAM (`ea9d7017f`) | **Live `v0.11.0` SAM (`9f33c8760`)** | Delta |
|---|---:|---:|---:|
| **NemoChonk 95B (`1M · spec 4`)** — Conv | 308.55 | **320.85** | **`+3.99%`** |
| **NemoChonk 95B (`1M · spec 4`)** — Struct JSON | 1,203.88 | **1,350.05** | **`+12.14%`** |
| **NemoChonk 95B (`1M · spec 4`)** — Prose | 305.55 | **335.29** | **`+9.73%`** |
| **NemoChonk 95B (`1M · spec 4`)** — Warm-4 (4 slots) | 428.52 | 425.13 | `−0.79%` |
| **NemoChonk 95B (`1M · spec 4`)** — PP16K / PP64K | `17,115 / 18,658` | **`17,066 / 18,856`** | `−0.29% / +1.06%` |
| **Muse Glimmer 1.5 30B (`512K · spec 16`)** — Conv / Struct / Prose / PP16K | `303.1 / 1,134.8 / 226.6 / 12,927` | **`304.3 / 1,134.0 / 226.4 / 13,013`** | `+0.40% / −0.07% / −0.07% / +0.66%` |

- **Production residency & live verification:** `260/512` avg GPU experts/layer (`7,540` total vs `7,598`, trading 2 experts/layer for `#4079`'s 240 MiB 2-stage verify head), `30,620 MiB` total VRAM (`1,432 MiB` free at `1M` context / 4 slots / dynamic vision), live chat smoke **`343.8 tok/s`**, tool-call smoke **`298.0 tok/s`**.
- **Test & parity disclosure:** 18/20 tests passed (including 52/52 `attn_decode_parity`, `kv_ensure_test`, `suffix_drafter_test`, and 3/3 exact Muse greedy match); the same two pre-existing upstream Windows CUDA 13.0.2 `sm_120` test tolerances (`mistral5_kernels_parity` `#3658` and `mistral5_sdsa_parity` `0.0307 vs 0.0300`) were waived, and NemoChonk greedy strings differ from Dec 22 as expected per the `v0.11.0` kernel updates.

### Live Production Upgrade: Dec 26 `main` + 3-Commit 5090 Stack + Win11 OS Tweaks (`perf/dec26-5090-sam` @ `61b1c47b6`, tag `5090-dec26-sam`)

Rebased onto Dec 26 upstream `main` (`ede07d306`, **821 commits** ahead of Dec 23 `b9aacfdb5`), dropping `eb73600e9` (upstreamed in `#3438`) and porting our 3 remaining custom wins cleanly:
1. `570d221e0` — 4-slot KV-tail lending beyond 64K (reclaims `~6 GiB` idle VRAM vs clean `main`'s `195/512`, lifting startup residency to **`262/512`** + `#4801` `DecodeCopies`).
2. `fcdcd0340` — Bounded online SAM + 96 KiB JSON-escaped shadow suffix drafter atop upstream `#4314`/`#4590`/`#4681`/`#4824` (restoring `struct` from clean `main`'s `540` → **`1,346 tok/s`**).
3. `61b1c47b6` — Fixed `#4164` for Muse Glimmer 4-slot lone-slot 32/64-row wide lookup with `++sh_->blog_gen;` moved unconditionally into `Session::batch_stage()` (fixing a cached-batch-graph stale-logit bug; GPU `museglimmer_draft_test` + 3-slot replay test 100% pass).

Applied stock-safe Windows 11 scheduling & large-page tweaks via [scripts/apply_win11_basalt_tweaks.ps1](scripts/apply_win11_basalt_tweaks.ps1) (`SeLockMemoryPrivilege` 2 MB large pages with `0` error `1314` logs, `UseEcoQoS=0`, `CpuPriorityClass=6` `AboveNormal`, `BasaltServer` task Priority `4`, AC `CPMINCORES=100`, `TdrDelay=15`, Defender exclusions):

| Metric (`575 W` · 4 slots · dynamic vision) | Dec 23 (`9f33c8760`) | Dec 26 Pre-Tweaks (`61b1c47b6`) | **Dec 26 Live + Win11 Tweaks** | Total Lift vs Dec 23 |
|---|---:|---:|---:|---:|
| **NemoChonk 95B (`1M`)** — Cold `READY` | `31.43 s` | `14.82 s` | **`13.90 s`** *(live swap `13.6 s`)* | **`2.26×` faster** |
| **NemoChonk 95B (`1M`)** — Warm-4 (4 slots) | `425.1` | `471.7` | **`512.0`** *(+8.5% from OS tweaks alone!)* | **`+20.4%`** |
| **NemoChonk 95B (`1M`)** — Conv / Struct / Prose | `316 / 1,352 / 333` | `321.5 / 1,346.2 / 325.2` | **`318.8 / 1,336.0 / 327.6`** | flat / `+1%` |
| **NemoChonk 95B (`1M`)** — PP16K / PP64K | `17,017 / 17,903` | `17,375 / 18,890` | **`15,127` unprimed / `18,903`** | **`+5.6%`** PP64K (`+16.6%` unprimed PP16K) |
| **Muse Glimmer 1.5 (`4 slots · spec 16`)** — Struct / Warm-4 / PP16K | `1,151 / 540 / 13,013` | **`1,535.4 / 577.9 / 14,164`** | — | **`+33.4% / +7.0% / +8.8%`** |
| **Muse Glimmer 1.5 STQ-3.50 (`1M · int8 KV · 4 slots`)** — Conv / Struct / Prose / Warm-4 / PP16K | — | — | **`284.9 / 1,052.5 / 213.2 / 496.4 / 6,832`** | `−2.66 GiB` VRAM (`14,994 MiB` free), `−41.5%` code KLD vs NVFP4 |
| **Qwen4-35B-A3B (`main` `ede07d306`)** — Conv / Struct / Warm-4 | `702 / 1,412 / 1,230` | **`731 / 1,472 / 1,425`** | — | **`+4.1% / +4.3% / +15.9%`** |

- **Zero-fork specialized settings & adapters (`basalt_config_multi.json`, zero C++ fork edits):**
  - **`nemochonk-concise` (`#4231` zero-swap LoRA alias):** Filtered/transposed the 5 `mistral5`-supported `layers.{32,33,34,36,37}.ffn.shared_w2` BF16 pairs (`2.19 MiB`) from `rdsm/NemoChonk-Nano-95B-A7B-Preview-concise-think-lora` (`adaf3e59f5abb512a13f424e07a01f0f0677a647`, verified `3/3` replies differ, `6/6` mixed-batch `IDENTICAL`, `0.0000` max TV over 9 cuts). Costs `+2.2 MiB` VRAM, **`0 ms` swap latency**, **`−0.3%` decode delta** (`401.1` vs `402.2 tok/s`), and cut coding-prompt reasoning **`4,615 → 2,722` (`−41.0%`)** / wall **`15.61s → 11.55s` (`−26.0%`)** while passing `3/3 unittest` (`scale: 0.85`). Paired with server-side `thinking-max-codeblocks: 3`, `reasoning-wrap-up: "bare"`, and `thinking-loop-tokens: 128` on both `nemochonk-nano-95b` and `nemochonk-concise`.
  - **Muse Glimmer 1.5 NVFP4 `--kv int8` (switched live as default):** Fits full `1,048,576` context × 4 slots (`11.45 GiB` KV pool, `1,738,661` pooled positions, **`12,544 MiB` free VRAM** vs `12,262 MiB` on `nvfp4`), cutting code KLD **`−14%`** while jumping `struct` **`1,535.4 → 1,922.0 tok/s` (`+25.2%`)**, `pp16k` **`+1.6%`** (`14,388`), `prose +0.6%` (`229.2`), and holding `warm-4` flat at **`576.2 tok/s`** (`−0.3%`).
  - **All aliases:** `conversation-cache-page-lock: "off"` across all 5 entries; `E:\Basalt\serve\`, `flags.toml`, and `tokenizer.py` synced to match the Dec 26 `61b1c47b67` binary.
  - **Measured & rejected/skipped:** Ryzen 7 9850X3D `0x5555` physical-core pinning regressed `tg conv −2.68%` (`539.5 → 525.1`) and `warm-4 −7.52%` (`456.3 → 422.0`, CPU BW `61.5 → 54.5 GB/s`) because Basalt already auto-sizes `7` AVX-512 workers and pinning forces CUDA/OS threads onto the same 8 logical CPUs (kept default `0xFFFF`). `nvidia-smi dmon` confirmed the RTX 5090 stays locked in **P0** (`2,865–2,932 MHz`, `13,801 MHz` mem, `51–52 °C`) throughout MoE CPU waits. Hesitation-token `logit_bias: -3.5` returns HTTP `400` on pooled `mistral5` slots (`slot_logit_bias()` not overridden upstream) and was left off the fork to stay minimal.

- **Client-side `pi 1.12.0` coding harness (`configs/pi-models.template.json`, `configs/pi-basalt-hygiene.ts`, `configs/fresh-critic.template.json`):**
  - **Phase-split sampling + per-`/thinking`-level budgets:** `temperature: 0.0` (greedy code/tool calls) + `thinking_temperature: 0.6` (NemoChonk/Qwen4) or `0.7` (Muse), with NemoChonk budgets `low=1536`, `medium=3072`, `high=6144`, `xhigh/max=0` (live single-stream test hit **`471.4 tok/s`** with `0.046s` cached TTFT and zero swap).
  - **Prefix-cache-safe extensions (all verified zero per-turn prompt mutation):** [configs/pi-basalt-hygiene.ts](configs/pi-basalt-hygiene.ts), `pi-cache-compact` (prefix-preserving compaction), `rtk` + `pi-rtk-optimizer` (compacts verbose `pytest`/`go test`/build/`git` bash outputs with `readCompaction: false`), `pi-lsp-extension` + `pyright-langserver` / `gopls` / `typescript-language-server` / `rust-analyzer` (automatic max-10-line post-edit error feedback + Tree-sitter `ast_search` & `code_overview`), and `fresh-critic` (`defaultMode: "off"` for on-demand `/critic now` cross-family local audits without surprise swaps).

- **Dec 26 End-to-End Real-Coding Validation & Full 128-Test Re-Run (`pi 1.12.0` full harness over Tailscale):**
  - **Targeted separating-task check (`fast_val`):**
    - **Muse KLD → accuracy ladder on `ansible_mount_facts` (SWE-bench Pro Hard, 48 hidden tests):** `NVFP4 + nvfp4 KV` `42/48` (`6` fail, `137.5s`) → `NVFP4 + int8 KV` **`44/48`** (`4` fail, `150.7s`, `325.9 tok/s`) → `STQ-3.50-Attn4.00 + int8 KV` **`46/48`** (`2` fail, `137.9s`, `271.1 tok/s`, fewer turns `20` vs `34` & fewer tokens `34.4K` vs `42.0K`), plus STQ fixed `TestHelperIsOurs/ours` on `cli/cli#15407` (still missed the two `!`-less relative/Windows-drive cases).
    - **NemoChonk-Concise on hardest 128-test tasks:** `hard3_mvcc_txdb` `12/12` in `173.8s` (`1.38×`, `-26.2%` tok, `349.1 tok/s`, `99.07%` KV hit); `hard2_bytecode_vm` `12/12` in `305.5s` (`1.27×`, `-14.0%` tok, `384.2 tok/s`, `99.78%` KV hit). Late-2026 `nats_8903_config_check_dir` remained unresolved (`457.8s`, `NewTicker` zero-interval panic).
  - **Full 128-hidden-test comparison (Dec 20 → Dec 22 SAM → Dec 26 full stack):**

| Model & Stack (`pi --thinking high` over Tailscale) | Score | Wall Time | Pure LLM Active Time | Live LLM tok/s | Output Tokens | Turns | Prefix KV Hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| **NemoChonk 95B** — Dec 20 Baseline | `127/128` (`99.2%`) | `49.5 min` (`2,968.3 s`) | — | `~210–229` | — | — | — |
| **NemoChonk 95B** — Dec 22 `5090-sam` | **`128/128`** (`100%`) | `32.6 min` (`1,956.7 s`) | `29.8 min` (`1,787.7 s`) | `294.5` | `526,511` | `226` | `98.76%` |
| **NemoChonk-Concise** — Dec 26 Full Stack | `127/128` (`99.2%`)* | `28.8 min` (`1,725.8 s`, `1.72×` vs Dec 20) | `22.6 min` (`1,353.9 s`, `1.32×` vs Dec 22) | `355.0` (`+20.5%`) | `480,613` (`−8.7%`) | `574`\* | `99.04%` |
| **NemoChonk-Concise** — **Dec 27 Wave 3 + CU13.2** | `127/128` (`99.2%`) | `24.5 min` (`1,472.4 s`, `2.02×` vs Dec 20) | `19.7 min` (`1,182.2 s`, `1.51×` vs Dec 22) | `415.9` (`+41.2%`) | `491,684` (`−6.6%`) | `422` | `98.86%` |
| **NemoChonk-Concise** — **Dec 28 Wave 4 + `#5179` (4-slot Rust LPT)** | **`127/128`** (`99.2%`) | **`12.3 min` (`738.8 s`, `4.02×` vs Dec 20!)** | `38.0 min` sum / `4` slots (`3.88×` eff.) | **`527.0`** eff. makespan | `389,384` (`−26.0%`) | `373` | **`98.84%`** |
| **Muse Glimmer 1.5** — Dec 20 Baseline | `126/128` (`98.4%`) | `30.6 min` (`1,833.1 s`) | — | — | — | — | — |
| **Muse NVFP4 (`nvfp4` KV)** — Dec 22 `5090-sam` | **`128/128`** (`100%`) | `15.2 min` (`913.2 s`) | `9.2 min` (`551.2 s`) | `334.0` | `184,095` | `136` | `95.43%` |
| **Muse NVFP4 (`int8` KV)** — Dec 26 Full Stack | **`128/128`** (`100%`) | `15.9 min` (`951.6 s`)\*\* | `7.6 min` (`454.9 s`, `1.21×` vs Dec 22) | `368.2` (`+10.2%`) | **`167,483`** (`−9.0%`) | **`130`** | `93.42%` |
| **Muse NVFP4 (`int8` KV)** — **Dec 27 Wave 3 + CU13.2** | `126/128` (`98.4%`) | `8.9 min` (`531.9 s`, `3.45×` vs Dec 20) | `6.9 min` (`416.3 s`, `1.32×` vs Dec 22) | `429.0` (`+28.4%`) | `178,614` (`−3.0%`) | `146` | `95.27%` |
| **Muse NVFP4 (`int8` KV)** — **Dec 28 Wave 5 (4-slot Rust LPT)** | **`127/128`** (`99.2%`) | **`4.6 min` (`275.5 s`, `6.65×` vs Dec 20!)** | `13.9 min` sum / `4` slots (`3.82×` eff.) | **`642.6`** eff. makespan | `177,030` (`−3.8%`) | `135` | **`97.36%`** |
| **Muse STQ-3.50 (`int8` KV)** — **Dec 27 Wave 3 + CU13.2** | `127/128` (`99.2%`) | `13.2 min` (`793.1 s`, `1.15×` vs Dec 22 NVFP4) | `9.3 min` (`558.5 s`) | `361.0` | `201,597` | `165` | `96.11%` |
| **Muse STQ-3.50 (`int8` KV)** — **Dec 28 Wave 5 (4-slot Rust LPT)** | `126/128` (`98.4%`) | **`5.7 min` (`343.5 s`, `2.31×` vs Dec 27!)** | `20.2 min` sum / `4` slots (`3.85×` eff.) | **`589.6`** eff. makespan | `202,542` | `138` | **`97.07%`** |

*\*NemoChonk-Concise missed 1 subtle 3-tx SSI test (`test_ssi_read_only_anomaly_3tx_blocked_or_safe` on `hard3`) and jumped from `226 → 574` turns (`+3.4 min` non-LLM tool overhead), while Muse on the identical `pi-lsp-extension` + `pi-rtk-optimizer` harness dropped from `136 → 130` turns — isolating `thinking-max-codeblocks: 3` as overly aggressive for greenfield planning (subsequently relaxed to `8` on `nemochonk-nano-95b` and `6` on `nemochonk-concise`).*  
*\*\*Muse's `hard4_sat_cdcl` LLM time dropped `66.0s → 52.9s` (`1.25×` faster), while local Python SAT fuzz execution took `404.5s` vs `345.0s` on Dec 22 (`+59.5s` non-LLM time).*

### Live Production Upgrade: Wave 1 + Wave 2 Cross-Engine Kernels (`exp/dec26-wave2-kernels` @ `292bc514b`, 100% Lossless)

Auditing Basalt's `mistral5`, `museglimmer`, `stq_dense`, and `pool_groups` source against `KTransformers`, `ExLlamaV3`, `Fiddler`, `SVIP`, and `sm_120` hardware specs unlocked **8 clean lossless commits** deployed live at stock **575.00 W** (**8/8 targeted GPU tests PASS**, `0` failures):

1. **WDDM SM-UVA PCIe 5.0 ×16 hardware gate (`bench_wddm_uva.cu`):** Simultaneous 7-core Zen 5 AVX-512 + 24 RTX 5090 CTAs (`ld.global.nc.v4.u32` over `cudaHostAllocMapped`) hit **`90.14 GB/s` peak / `86.02 GB/s` sustained** vs `58.8–62.5 GB/s` CPU-alone (**`+44% to +46%`**), tapping the ~26–28 GB/s of cIOD DDR5-6400 bandwidth stranded behind Zen 5's single-CCD GMI3 wall with zero WDDM Copy Engine stalls.
2. **Wave 1 (`346517f51`, 4 commits):** Muse STQ multi-slot `T=64` wide-lookup unlock (`model.hpp:48`) + wave-aware gate+up prompt strips (`2048 → 3328` killing the `512 = 3×170+2` 170-SM cliff); NemoChonk `experts.cpp` `learn()` accepted-row filter (fixing rejected-draft cache pollution); dead-code `MTP → SAM` bridge fix (`slot_window.cpp`); and **lossless `min(1, p/q)` speculative sampling** (`mx_screen_sample` → `drawn_pick`) for `mistral5` MTP at `T > 0`.
3. **Wave 2 (`292bc514b`, 4 commits):**
   - `9da2a2e9e`: **NemoChonk in-graph 24-CTA PCIe 5.0 SM-UVA spillover** (`mxfp4_uva.cuh`, `38%` GPU UVA / `62%` CPU AVX-512 miss partition on `uva_stream`, `0.8 MiB` scratch, zero CUDA graph breaks).
   - `8547652ac`: **Muse STQ-3.50 170-SM 1-Wave Split-K** (`ks=3`/`2`, `624`/`544` CTAs with ordered reduction, bitwise `T=1..64` parity; `ffn_down -27%` & `attn_qgkv -32%` at `T=1`, peaking at **`1,770 GB/s`** = `98.8%` of RTX 5090 GDDR7 peak).
   - `b92c9ade9`: **NemoChonk SVIP per-step dynamic MTP (`K ≤ 6`)** + **single-CCD `G==1` L3 warming** (`pool_groups.cpp`).
   - `292bc514b`: **Muse Glimmer GPU `tree_verify_sample`** for `T > 0` DFlash-2 tree verification.

| Model (`1M · 4 slots · stock 575 W`) | Dec 26 Baseline (`61b1c47b6`) | Wave 1 (`346517f51`) | **Wave 2 Live (`292bc514b`)** | Cumulative Gain |
|---|---:|---:|---:|---:|
| **NemoChonk 95B (`fp8` KV · `spec 4`)** — Live `conv` (`T=0.6`) | `318.8` | `358.1` | **`378.5`** | **`+18.7%`** *(~`2.0×` vs `v0.9.0`)* |
| **NemoChonk 95B** — Live `prose` (`T=0.6`) / `prime4` / `warm4` | `327.6 / 327.4 / 512.0` | `331.4 / 341.3 / 516.1` | **`350.3 / 390.2 / 528.4`** | **`+6.9% / +19.2% / +3.2%`** |
| **Muse STQ-3.50 (`int8` KV · `spec 16`)** — Live `conv` (`T=0.6`) | `284.9` | `291.6` | **`324.5`** | **`+13.9%`** *(matches NVFP4 w/ `−41.5%` KLD!)* |
| **Muse STQ-3.50** — `struct` / `warm4` / `pp16k` | `1,052.5 / 496.4 / 6,832` | `1,485.3 / 552.1 / 7,080` | **`1,514.9 / 541.5 / 7,276`** | **`+43.9% / +9.1% / +6.5%`** |
| **Muse NVFP4 (`int8` KV · `spec 16`)** — Live `conv` / `prose` / `warm4` | `305.9 / 229.2 / 576.2` | — | **`326.4 / 243.9 / 618.0`** | **`+6.7% / +6.4% / +7.3%`** |

- **4-Slot Execution-Verified Best-of-4 (`warm-4` on live Wave 2 `muse-glimmer-1.5-30b-stq`):**
  - **`swepro/ansible_mount_facts` (`46/48` solo):** `slot3` (`alt_hypothesis`) flipped to **`48/48` RESOLVED (`100%` — `8/8` SWE-bench Pro Hard!)** in **`302.0 s` (`5.0 min`)** across all 4 parallel `pi` agents at **`492.6 tok/s` aggregate live over Tailscale** — still **`1.41×` faster than a single NemoChonk 95B run (`427.1 s`)**.
  - **`late2026/cli_15407_git_cred_helper`:** `0/4` solved (`154.2 s` total, `286.0 agg tok/s`), confirming a genuine 30B vs 95B capacity boundary where NemoChonk 95B resolves on Pass@1 (`38.3 s`) — validating a 2-tier **Muse STQ Best-of-4 → NemoChonk 95B escalation** workflow.

### Live Production Upgrade: Wave 3 Heavyweight Kernels (`exp/dec26-wave3-kernels` @ `3842a1be1`, 10/10 Tests PASS)

Stacked 3 clean commits atop Wave 2 (`292bc514b`) at stock **575.00 W** (leaving `17.31 GiB` free physical RAM / `16.74 GiB` free commit and `1,574 MiB` free VRAM):
1. `59f82bf72`: **Muse STQ-3.50 `PAIR1 → NVFP4` Hadamard-rotated prompt prefill (`BASALT_STQ_PROMPT_FP4`, default ON):** Feeds `fp4_dense` (`mxf4nvf4.m16n8k64`) while keeping 100% of decode exact STQ-3.50 — jumping STQ `pp16k` **`7,275.6 → 9,852.8 tok/s` (`+35.4%`, `+44.2%` vs Dec 26)**, cutting `pp16k` TTFT **`-534 ms` (`2,060 → 1,526 ms`)**, lifting `prime4` **`+26.3%`** (`170.7 → 215.5`), and trimming `conv`/`prose` TTFT **`-17.8%` to `-28.1%`**.
2. `5eeb18d79`: **CUDA-graphed multi-slot `draft_batch` + `draft_commit` (100% bit-exact):** Lifted Muse NVFP4 `conv` **`+2.4%`** (`310.3` / `328.8` drawn), `prose` **`+2.4%`** (`233.9` / `246.8` drawn), `struct` **`1,920.9`**, and **`warm4` `624.0 tok/s`** (`+8.3%` vs Dec 26). *(Note: `window_gemm_nvfp4` FP16-accum MMA was benchmarked and reverted cleanly after BF16→FP16 conversion + 255-reg pressure proved slower; Muse 2-bit L2 screen was skipped because 202K rows = `400.8 MiB`, 4.2× larger than RTX 5090's 96 MB L2.)*
3. `3842a1be1`: **NemoChonk 95B HOBBIT asymmetric cold-RAM `IQ3_XXS` CPU `up` mirror (`BASALT_COLD_IQ3`, default ON):** Mirrors only dense `up` (`16.08 GiB` host RAM, quantized on GPU in `4.2–4.7 s`, `-27.9%` GMI3 bytes) while keeping VRAM experts, SM-UVA spillover (`28%`), and sparse `down` **100% bit-exact MXFP4**. Lifted CPU pool effective bandwidth **`56.3 → 74.9 GB/s` (`+33.0%`)**, pushing NemoChonk **`warm4` to an all-time record `555.3 tok/s` (`+5.1%` vs Wave 2, `+30.6%` vs Dec 23)**, `pp16k` decode **`+6.9%`** (`207.0`), `prose` **`+2.8%`** (`325.9`), and `conv_t0` **`366.9`** (`374.0` / `373.3` drawn in isolated A/B).
4. **Portable CUDA `13.2.2` (`V13.2.86`) + cuBLAS `13.4.1` rebuild (0 LOC, 11/11 tests PASS including `narrow_bf16_parity`):** Verified `2,176` native `cvt.rn.bf16x2.e2m1x2` + `272` `cvt.rn.bf16x2.e4m3x2` (`0` legacy `f16x2` fallbacks) in `window_gemm_nvfp4.cu` (`fatbin 278.2 → 272.6 MB`). Pushed **Muse NVFP4** to **`1,951.1` struct (`+1.57%`) / `630.2` warm4 (`+0.98%`) / `366.7` drawn conv / `14,660` pp16k**, **Muse STQ-3.50** to **`9,921.2` pp16k / `1,503.2` struct / `533.1` warm4**, and **NemoChonk** to **`372.0` `conv_t0` / `370.4` drawn conv** (`-4.8%` step time on `struct`, `-2.2%` on `prose`).

### Live Production Upgrade: Wave 4 Dec 28 PRs + `#5179` Lossy Routing (`exp/dec28-wave4-prs` @ `6a95d696d`, 13/13 Tests PASS)

Stacked 3 clean upstream PRs atop Wave 3 (`3842a1be1`) with portable CUDA `13.2.2` at stock **575.00 W** (`#5194` predictive spin-then-sleep drain was dropped after `sync_yield_test` failed 6/6 timing assertions on Windows's ~15.6 ms timer tick):
1. `ec4077e2c` (`#5185`): Compact STQ `PAIR1` W16 1/2/3-word bit-window loads (wired into Wave 2 Split-K and Wave 3 STQ FP4 prefill; Muse STQ `conv_t06_drawn` **`+3.9%`**).
2. `7e1697ba6` (`#5204`): Single-card Muse prompt buffer sharing — freed **`+229 MiB`** VRAM on Muse STQ (`15,260 MiB` free) and **`+168 MiB`** on Muse NVFP4 (`12,615 MiB` free).
3. `6a95d696d` (`#5179`): Opt-in `mistral5` lossy MoE routing (`route-tail-skip-share: 0.05`, `route-substitution-gap: 0.05`, enabled live on `nemochonk-nano-95b` after passing canary + full 128-test verification):
   - Avoids **`85.1%`** of off-card RAM expert misses (`98.8%` VRAM hit rate), jumping NemoChonk 4-slot `warm4` **`541.5 → 624.0 tok/s` (`+15.2%`)** — matching Muse 30B NVFP4 (`624.4 tok/s`) on a 95B model — and `conv_t06_drawn` to **`382.4 tok/s`**.
   - **Full 128-hidden-test coding verification via 4-slot Rust LPT runner (`basalt-eval --suite full --models nemo --jobs 4`):** **`127 / 128` (`99.22%`, zero accuracy loss)** in **`12.3 min` (`738.8 s`, `4.02×` faster than Dec 20!)** at **`527.0 tok/s`** effective live makespan throughput (`3.88×` parallel efficiency, `98.84%` KV hit).

### Live Production Upgrade: Wave 5 Muse Glimmer PRs (`exp/dec28-wave5-muse` @ `af07d8c05`, 15/15 Tests PASS)

Stacked 4 clean upstream `museglimmer` PRs (`#5068` packed short STQ reads, `#5024` faster NVFP4 `int8` prefill, `#5116` FP16 global prompt attention, `#4889` adaptive `--tree-nodes auto`) atop Wave 4 (`6a95d696d`) at stock **575.00 W**:
- **Muse STQ-3.50 (`int8` KV, `spec 16`):** `warm4` jumped **`524.3 → 585.1 tok/s` (`+11.6%`)**, `pp16k` broke 10K (**`10,141 tok/s`, `+3.3%`**), `prose +5.5%`, `conv` **`303.5`** (`311.2` w/ `auto`), **`15,421 MiB`** free VRAM (`+161 MiB`). Full 4-slot Rust 128-test suite: **`126/128` in `5.7 min` (`343.5 s`) at `589.6 tok/s`** effective (`3.85×` parallel efficiency, `97.1%` KV hit).
- **Muse NVFP4 (`int8` KV, `spec 16`):** `pp16k` broke 15K with sub-1s TTFT (**`15,141 tok/s`, `+4.1%`, `998 ms`**), `prose +5.8%`, `conv` **`341.9`** (`350.2` w/ `auto`), **`12,773 MiB`** free VRAM (`+158 MiB`). Full 4-slot Rust 128-test suite: **`127/128` (`99.2%`) in `4.6 min` (`275.5 s`, `6.65×` vs Dec 20!) at `642.6 tok/s`** effective (`3.82×` parallel efficiency, `97.4%` KV hit).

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
| **Blackwell `L2::evict_first` PTX on MXFP4 decode** | **NO-GO** | Clean 10-line bit-exact PTX patch (`1,536/1,536` parity) gained only `+0.50–0.87%` single-stream while regressing `warm-4` `−0.79%` and `PP1K` `−1.89%` (`−0.05%` geomean across 6 workloads; 4 concurrent slots reuse hot L2 experts). |
| **3-Tap EAGLE-3 + HASS (`209 MB` sidecar, `spark.cu v7`)** | **NO-GO** | Pinned safetensors audit proved it overlays non-expert MTP weights while keeping all **512 routed MTP experts** (`0 MiB` VRAM freed, `+54 MiB` BF16 fusion matrix). On a verified bit-exact evaluator (`6.39M/6.39M` logits), fastest `K=3` projected only **`+2.50%`** (`392.0 → 401.8 tok/s`); `K=5` (`+6.39%` vs stock `K=5`) was still slower than stock `K=3` (`384.4` vs `392.0`) due to 32 GB spilled-MoE verify cost. |
| **9850X3D `0x5555` physical-core affinity & `logit_bias`** | **Rejected / Skipped** | Pinning `basalt.exe` to 8 physical cores (`0x5555`) contended with Basalt's auto-sized 7 AVX-512 workers + CUDA/OS threads (`tg conv −2.68%`, `warm-4 −7.52%`, CPU BW `61.5 → 54.5 GB/s`); RTX 5090 `dmon` confirmed P0 lock (`2.9 GHz`) already holds. Pooled `mistral5` refuses `logit_bias` with HTTP 400 (`slot_logit_bias()` unset upstream); skipped to keep fork minimal. |
| **Rejected Basalt PRs (ABBA/single-pass tested)** | **Reverted / Held** | `#4487` (`+4.1%` warm-4 on 9850X3D, but `moe_ring` split overhead regressed single-slot conv `−1.8%`, struct `−1.9%`, prose `−1.6%`, PP16K `−9.8%`); `#4089` (pre-merge: flat PP64K, `4.9×` worse mid-prefill short TTFT); `#4028` (pre-merge: `2×` warm PP1K, but 0/14 cold routed & `−8.9%` concurrent decode); `#3406`; `#3086` (`+85%` KLD, only `+1.8` startup experts w/ KV-tail lend); `#3658`; `#3128`; `#3529`; `#3663`; `#3239`; `#3431`; `#3519`; `#3324`. |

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

- **Synthetic seeded fixtures (`basalt-bench`):** Stage A and Live `5090-dec22` used `--seed 42` (NemoChonk & Muse) and `--seed 3217` (Qwen4) on fixed token-ID corpora (`~1K` prompt, `1,200` decode tokens unless labeled `@64K` or `PP16K`; the initial Dec 18 `v0.9.0` 1M check used `--seed 1`). They isolate engine regressions cleanly via paired runs, but real multi-turn agentic sessions have different speculative acceptance rates and KV-cache eviction patterns.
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
   - Current tracked refs & verified SHAs on `xdanny/basalt`:
     - `exp/dec26-wave3-kernels` → **`3842a1be1`** (**live production**: Wave 2 `292bc514b` + Muse STQ `PAIR1 → NVFP4` prompt prefill + CUDA-graphed `draft_batch`/`draft_commit` + NemoChonk HOBBIT cold-RAM `IQ3_XXS` `up` mirror)
     - `exp/dec26-wave2-kernels` → **`292bc514b`** (Wave 2 100% lossless stack: NemoChonk SM-UVA PCIe5 spillover + Muse STQ 170-SM Split-K + SVIP dynamic MTP/L3 warming + Muse GPU `tree_verify_sample`; verified rollback)
     - `exp/dec26-wave1-breakthroughs` → **`346517f51`** (Wave 1 lossless stack: STQ 64-row lookup & 3328 strips + `learn()` accepted-row fix + `MTP→SAM` bridge + `mistral5` lossless `min(1, p/q)` speculative sampling)
     - `perf/dec26-5090-sam` / tag `5090-dec26-sam` → **`61b1c47b6`** (Dec 26 `main` `ede07d306` + 4-slot KV-tail lending + SAM & 96 KiB JSON shadow + fixed `#4164`; verified rollback)
     - `perf/dec23-v0110-5090-sam` / tag `5090-dec23-v0110-sam` → **`9f33c8760`** (previous verified rollback: upstream `v0.11.0` `b9aacfdb5` + 4-commit 5090 stack)
     - `perf/dec22-5090-sam` / tag `5090-dec22-sam` → **`ea9d7017f`** (previous verified rollback: `5090-dec22` + SAM & 96 KiB JSON-escaped shadow suffix drafter)
     - `perf/dec22-5090-max-3233` / tag `5090-dec22` → **`76173c9c4`** (Dec 22 `main` + `#3233` + `#3438` Blackwell port + `#3620` LoRA; verified rollback)
     - `perf/dec22-5090-max` / tag `5090-dec22-rc` → **`88b6eae6b`** (Dec 22 `main` + `#3438` + `#3620`, without `#3233`)
     - `perf/dec20-5090-max` / tag `5090-dec20` → **`4dfab98c0`** (previous verified rollback snapshot)
   - Always test rebases in a disposable `git worktree`, run CTest + ABBA benchmarks, and drop each cherry-pick the moment upstream merges it.
2. **This repo (`basalt-5090-setup`):**
   - Stores sanitized templates (`configs/`, including the Basalt-scoped `pi` hygiene extension `configs/pi-basalt-hygiene.ts`), Windows rebuild/sync scripts (`scripts/`), raw benchmark receipts (`data/benchmarks.json`), and reproducible charts (`assets/`).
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
