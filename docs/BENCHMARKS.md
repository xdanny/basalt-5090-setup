# Full Benchmark Receipts & Methodology

The Dec 31 build is `live-5090` at `630b76c40f88ee0802049e51a903b93739e1e3fb` (Basalt PRs #1–#7). See [`data/benchmarks.json`](../data/benchmarks.json) for the recorded measurements. Regenerate the charts with the following command.

```bash
uv run --with matplotlib scripts/generate_charts.py
```

---

## 1. End-to-End 128-Hidden-Test Coding Progression (`pi --thinking high` over Tailscale)

Replicate this suite on your own local Basalt server or any `pi`-supported API provider using [`benchmarks/coding-128/README.md`](../benchmarks/coding-128/README.md).

![SAM + 96 KiB JSON shadow, Dec 22 per-task speeds, and the 128-test coding progression through Dec 30](../assets/sam-and-128-coding-bench.png)

| Model & Stack | Score | Wall Time | Pure LLM / Parallel | Live tok/s | Output Tokens | Turns | Prefix KV Hit |
|---|---:|---:|---|---:|---:|---:|---:|
| **NemoChonk 95B** — Dec 20 Baseline | `127/128` (`99.2%`) | `49.5 min` | Serial | `~210–229` | — | — | — |
| **NemoChonk 95B** — Dec 22 `5090-sam` | **`128/128`** (`100%`) | `32.6 min` | `29.8 min` LLM (serial) | `294.5` | `526,511` | `226` | `98.76%` |
| **NemoChonk-Concise** — Dec 26 Full Stack | `127/128` (`99.2%`) | `28.8 min` | `22.6 min` LLM (serial) | `355.0` | `480,613` | `574` | `99.04%` |
| **NemoChonk-Concise** — Dec 27 Wave 3 + CU13.2 | `127/128` (`99.2%`) | `24.5 min` (`2.02×`) | `19.7 min` LLM (serial) | `415.9` | `491,684` | `422` | `98.86%` |
| **NemoChonk-Concise** — **Dec 28 Wave 4 + `#5179` (4-slot Rust LPT)** | **`127/128`** (`99.2%`) | **`12.3 min`** (`4.02×`) | `3.88×` parallel eff. | **`527.0`** eff. | `389,384` | `373` | **`98.84%`** |
| **Muse NVFP4** — Dec 20 Baseline | `126/128` (`98.4%`) | `30.6 min` | Serial | — | — | — | — |
| **Muse NVFP4 (`nvfp4` KV)** — Dec 22 `5090-sam` | **`128/128`** (`100%`) | `15.2 min` (`2.01×`) | `9.2 min` LLM (serial) | `334.0` | `184,095` | `136` | `95.43%` |
| **Muse NVFP4 (`int8` KV)** — Dec 27 Wave 3 + CU13.2 | `126/128` (`98.4%`) | `8.9 min` (`3.45×`) | `6.9 min` LLM (serial) | `429.0` | `178,614` | `146` | `95.27%` |
| **Muse NVFP4 (`int8` KV)** — **Dec 28 Wave 5 (4-slot Rust LPT)** | **`127/128`** (`99.2%`) | **`4.6 min`** (`6.65×`) | `3.82×` parallel eff. | **`642.6`** eff. | `177,030` | `135` | **`97.36%`** |
| **Muse STQ-3.50 (`int8` KV)** — Dec 27 Wave 3 + CU13.2 | `127/128` (`99.2%`) | `13.2 min` | `9.3 min` LLM (serial) | `361.0` | `201,597` | `165` | `96.11%` |
| **Muse STQ-3.50 (`int8` KV)** — **Dec 28 Wave 5 (4-slot Rust LPT)** | `126/128` (`98.4%`) | **`5.7 min`** (`2.31×`) | `3.85×` parallel eff. | **`589.6`** eff. | `202,542` | `138` | **`97.07%`** |

### Dec 22–30 NemoChonk 128-Test Gauntlet

| Run | Routing in receipt | Score | Wall time | Effective tok/s | Per-slot tok/s |
|---|---|---:|---:|---:|---:|
| Dec 22 plain (serial) | — | `128/128` | `32:36.7` | — | — |
| Dec 29 `w2e` | — | `128/128` | `14:24.3` | — | — |
| Dec 30 C1+C2+C4 base | — | `128/128` | `15:31.9` | — | — |
| Dec 30 +C10 MacBook | — | `127/128` | `16:22.9` | — | — |
| Dec 30 +C13 greedy | — | `127/128` | `14:37.4` | — | — |
| **Dec 30 +C13 + Basalt PR #6, base** | **Pure bit-exact lossless** | **`128/128`** (`100%`) | **`15:06.0`** (`906.0 s`) | **`591.0`** | **`172.0`** |
| **Dec 30 +C13 + Basalt PR #6, base** | **`#5179 (0.05/0.05)` live default** | **`128/128`** (`100%`) | **`14:03.1`** (`843.1 s`) | **`686.7`** | **`198.5`** |

Both final base `nemochonk-nano-95b` runs used four slots and `think_temp=0.6`. The pass-0 fix restored the missed test in `hard3_mvcc_txdb` (previously `11/12`). The pure bit-exact lossless run had a `203.6 s` median task time. The `#5179 (0.05/0.05)` run recorded `3.96×` parallel efficiency, `99.11%` prefix-cache hits, `429` tool calls, `98.79%` VRAM expert hits, and `0` tier resizes. [Basalt PR #6](https://github.com/xdanny/basalt/pull/6)

With PR #6 active and `think_temp=0.6`, `w2e` at `scale=1.0` scored `116/128` with `962` tool calls. At `scale=0.85` it scored `127/128` in `14:43.5` with `843` calls. The live base run passed every test in `14:03.1` with `429` calls.

---

## 2. Synthetic `basalt-bench` Progression (Stock 575 W · 1M Context · 4 Slots · Dynamic Vision)

| Model | Stage | Conv | Struct | Prose | 4-Slot `warm4` | `PP16K` / `PP64K` | Free VRAM |
|---|---|---:|---:|---:|---:|---:|---:|
| **NemoChonk 95B** (`fp8` KV, `spec 4`) | Dec 20 `main` | `201` | `420` | `201` | `235` | `16,299` | — |
| | Dec 26 `61b1c47b6` + Win11 | `319` | `1,336` | `328` | `512` | `18,903` *(64K)* | `1,404 MiB` |
| | Dec 27 Wave 3 + CU 13.2 (cold IQ3) | `372` | `1,269` | `348` | `551` | `14,176` | `1,518 MiB` |
| | Dec 28 Wave 4 + `#5179` (`0.05/0.05`) | **`382`** | `1,352` | `325` | `624` | `15,186` | `1,527 MiB` |
| | **Dec 29 `live-5090` (`23de2d6f0a`, `#5179 (0.05/0.05)`)** | `365` | **`1,362`** | `325` | **`642`** (`99.4%` VRAM) | **`15,457`** (`18.0s` load) | `1,627 MiB` |
| **Muse NVFP4** (`int8` KV, `spec 16`) | Dec 20 `main` | `285` | `1,013` | `196` | `471` | — | — |
| | Dec 27 Wave 3 + CU 13.2 | `367` | **`1,951`** | `247` | **`630`** | `14,660` | `12,447 MiB` |
| | Dec 28 Wave 5 (`af07d8c05`) | `350` *(auto)* | `1,873` | **`249`** | `596` | `15,141` (`998 ms`) | `12,773 MiB` |
| | **Dec 29 `v0.12.0` `live-5090` (`23de2d6f0a`)** | `311` | `1,920` | `247` | `618` | **`15,644`** (`3.8s` load) | **`12,773 MiB`** |
| **Muse STQ-3.50** (`int8` KV, `spec 16`) | Dec 26 Stock | `285` | `1,053` | `213` | `496` | `6,832` | `14,994 MiB` |
| | Dec 27 Wave 3 + CU 13.2 | `286` | `1,503` | `223` | `533` | `9,921` | `15,031 MiB` |
| | Dec 28 Wave 5 (`af07d8c05`) | `311` *(auto)* | **`1,506`** | `222` | **`585`** | `10,141` | `15,421 MiB` |
| | **Dec 29 `v0.12.0` `live-5090` (`23de2d6f0a`)** | **`320`** *(drawn)* | `1,503` | `222` | `580` | **`10,189`** | **`15,421 MiB`** |
| **Qwen4-35B-A3B** (`nvfp4` KV, `spec 8`) | Dec 26 `main` (`ede07d306`) | **`731`** | **`1,472`** | `535` | **`1,425`** | **`39,895`** | — |

### Dec 30–31 NemoChonk Warm-4

| Stage | Reported Warm-4 aggregate |
|---|---:|
| C1 batched MTP graphs | `573.1 tok/s` |
| C2 warp miss ranks and 512-row heat half-life | `608.7 tok/s` |
| C4 CPU-only cold misses | `682.8 tok/s` (`+12.2%` vs C2) |
| Arm5/H9 `W*=7` | `705.0 tok/s` |

The early stage receipts give one measurement per stage. The paired receipts below identify the routing setting for each result.

| Stage | Pure bit-exact lossless | `#5179 (0.05/0.05)` |
|---|---:|---:|
| C10 short verification graphs | `727.7 tok/s` avg (`+13.9%`) | `840.7 tok/s` avg (`+20.5%`) |
| C13 long-context verification graphs | `734–739 tok/s` avg | `835–838 tok/s` avg |
| **Live `630b76c40f`** | **`728–739 tok/s` avg**, `789.5` peak | **`835–841 tok/s` avg**, `862.7` peak, `98.9%` VRAM expert hit |

The C4 test with `UVA=0%` and `#5179 (0.05/0.05)` measured `700.4 tok/s` mean on native MXFP4 and `697.8 tok/s` with cold IQ3 (`+0.37%` for native MXFP4). Turning IQ3 off saved `16.08 GiB` RAM and `~4.5 s` at startup. C4 kept all `7,598/7,598` flexible copy slots. [Basalt PR #3](https://github.com/xdanny/basalt/pull/3)

### C13 Long-Context Coding (Pure Bit-Exact Lossless)

| Coding context | Four-slot average | Peak | Gain |
|---|---:|---:|---:|
| 4–8k | `755–774 tok/s` | `819.2 tok/s` | `+14.9%` |
| ~16k | `747–763 tok/s` | — | `+14.4%` |

C13 raised batched verification CUDA graph replay from `0%` to `98%` past sparse-attention `top_k = 2048` while preserving bit-exact output. [Basalt PR #5](https://github.com/xdanny/basalt/pull/5)

---

## 3. Coding Quality vs. Speed Shootouts

![Coding quality vs speed across the 3-model router](../assets/coding-quality-vs-speed.png)

- **200-Hidden-Test Brutal Gauntlet (80 Standard + 48 Hard + 72 Brutal systems/compiler/ReDoS/196K bug hunt):**
  - **NemoChonk 95B:** **`198 / 200` (`99.0%`)** — swept `71/72` on Brutal, zero timeouts.
  - **Muse Glimmer 1.5 30B:** **`185 / 200` (`92.5%`)** — beat NemoChonk on the 196K 5-bug hunt (`12/12` in 63s vs `11/12` in 256s), hung on `brutal4_pikevm_regex`.
  - **Qwen4-35B-A3B:** **`173 / 200` (`86.5%`)** — `126/128` on Standard/Hard, collapsed on Hindley-Milner & SSA register allocation (`47/72`).
- **Real-World `ScaleAI/SWE-bench_Pro` (`hard` split · 8 gold-verified Python & Go PRs, leak-proof `git archive`):**
  - **NemoChonk 95B:** **`8 / 8` (`100%`)** in `25.0 min` wall (`292.5 tok/s`, `98.3%` KV hit).
  - **Muse NVFP4 (solo):** `7 / 8` (`87.5%`) in `9.9 min` wall (`2.52×` faster); missed 6 edge cases on `ansible_mount_facts` (`42/48`).
  - **Muse KLD → accuracy ladder on `ansible_mount_facts` (48 tests):** `NVFP4 + nvfp4 KV` `42/48` → `NVFP4 + int8 KV` **`44/48`** → `STQ-3.50 + int8 KV` **`46/48`** → **4-slot Best-of-4 on `STQ-3.50`** **`48/48` RESOLVED in `5.0 min` (`492.6 tok/s` agg — `1.41×` faster than 1× NemoChonk 95B)**.
- **Harder Systems Suite `bench_harder_v2` (Dec 29 · 8 hard systems/compiler/concurrency tasks, 105 hidden tests, `v0.12.0` 4-slot Rust LPT):**
  - **Muse STQ-3.50 (`int8` KV):** **`105 / 105` (`100.0%`)** in **`8.4 min`** (`503.3 s`, `536.6 tok/s`, `270K` tokens, `189` turns, `98.87%` KV hit) — `2.12×` faster and `3.34×` fewer turns than NemoChonk.
  - **NemoChonk-Concise (`#5179` `0.05/0.05`):** **`103 / 105` (`98.1%`)** in **`17.7 min`** (`1,064.9 s`, `558.2 tok/s`, `594K` tokens, `631` turns, `99.48%` KV hit; missed 1 test on Hindley-Milner inference and 1 on Raft log compaction).
  - *Takeaway:* Even hard greenfield specs saturate at `98–100%`, confirming that real multi-file open-source repositories (AOOSTAR RLVR factory) are the right unsaturated frontier.
- **Zero-Memorization Late-2026 Raw GitHub PRs (10 PRs merged Dec 4–22, 2026, raw issues only):**
  - **NemoChonk 95B:** `2 / 10` (`2 / 8` non-signature-coupled: resolved `nats-server#9008` & `cli/cli#15407`).
  - **Muse NVFP4:** `1 / 10` (`1 / 8` clean: resolved `nats-server#9008` in `117s`, `4.19×` faster; `0/4` Best-of-4 on `cli#15407`, confirming the 30B → 95B escalation boundary).

---

## 4. Kestrel Harvester Matched C22 Runs

The C benchmark uses the same `22` tasks and `88` rollouts across the matched runs. Verified tasks per hour counts solved tasks. Rollouts per hour counts all attempts.

| Run | Verified tasks/h | Live decode tok/s | Solved | Verified DPO pairs counted |
|---|---:|---:|---:|---:|
| Wave 9/10 baseline | `13.78` | `138.6` | — | — |
| Dec 30 live Basalt stack (`#5179 (0.05/0.05)`) + Kestrel PR #4 | `16.17` | `212.95` | `8/22` | `12` |

| Kestrel PR #6 comparison | Kestrel PR #4 run | GradeCache + persistent tool worker + 3 graders | Change |
|---|---:|---:|---:|
| Makespan | `1,780.7 s` | `1,587.7 s` | `−10.8%` |
| Rollouts per hour | — | `199.5` | — |
| Total grade-queue wait | `2,335 s` | `0 s` | — |
| Total tool time | — | — | `−17.5%` |
| Median rollout time | — | — | `−26.9%` |
| Verified tasks solved | `8/22` | `6/22` | — |
| Verified DPO pairs counted | `12` | `6` | — |

The run summaries counted candidate training pairs in the groups. Their integrity gates recorded `3` violations for PR #4 and `2` for PR #6, so both jobs exported `0` DPO pairs. [Kestrel PR #4](https://github.com/xdanny/kestrel/pull/4), [Kestrel PR #6](https://github.com/xdanny/kestrel/pull/6)

---

## 5. Methodology & Benchmark Caveats

- **Synthetic fixtures (`basalt-bench`):** Isolate engine regressions via paired runs on fixed corpora; real multi-turn agentic sessions have different speculative acceptance and KV-eviction patterns.
- **No Linux dual-boot A/B:** The RTX 5090 inference measurements are on Windows 11 with an active display attached.
- **Custom 128-test & 200-test suites:** Designed to compare these local models head-to-head on our rig under `pi --thinking high`, not comparable to public leaderboards.
- **4-slot vs. serial runs:** Dec 28 `12.3m` / `4.6m` / `5.7m` runs execute 4 tasks simultaneously via our Rust LPT runner (`basalt-eval`) and report effective makespan throughput; the historical serial runs (`24.5m` / `8.9m` / `13.2m`) report single-user latency.
