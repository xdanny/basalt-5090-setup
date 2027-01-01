# Local Coding on a Single RTX 5090 (Basalt + `pi`)

Run **NemoChonk 95B**, **Muse Glimmer 1.5 30B (NVFP4 & STQ-3.50)**, and **Qwen4-35B-A3B** on **one stock 575 W RTX 5090**. Everything runs on Windows 11 with your desktop monitor plugged in, **1M shared context**, **4 concurrent slots**, and zero overclocking.

![Basalt speedup progression on RTX 5090](assets/speedup-progression.png)

---

## What You Get on `live-5090` (`630b76c40f`, PRs #1–#7)

| Model Alias | Format / KV | Single-Stream | 4-Slot `warm4` | Prefill (`PP16K`) | Cold Load | 128-Test Coding Suite (4 Slots) |
|---|---|---:|---:|---:|---:|---|
| **`nemochonk-nano-95b`**, live default | 95B-A7B MXFP4 · `fp8` KV · `#5179 (0.05/0.05)` | — | **`835–841 tok/s` avg** (`862.7` peak, `98.9%` VRAM expert hit) | — | — | **`128/128` (`100%`) in `14:03`** (`843.1 s`, `686.7` eff. tok/s, `198.5 tok/s` per slot) |
| **`nemochonk-nano-95b`**, pure bit-exact lossless | 95B-A7B MXFP4 · `fp8` KV · `#5179` off | — | **`728–739 tok/s` avg** (`789.5` peak) | — | — | **`128/128` (`100%`) in `15:06`** (`906.0 s`, `591.0` eff. tok/s, `172.0 tok/s` per slot, `203.6 s` median task) |
| **`muse-glimmer-1.5-30b`** | 30B NVFP4 · `int8` KV · `auto` tree | `311–350 tok/s` | **`630 tok/s`** | **`15,644`** | **`3.8 s`** | **`127/128`** in **`4.6 min`** (`643 t/s` live, `6.65×` vs Dec 20) |
| **`muse-glimmer-1.5-30b-stq`** | 30B STQ-3.50 (`−41.5%` KLD) · `int8` KV | `320 tok/s` | **`585 tok/s`** | `10,189` | `~4.0 s` | **`126/128`** in **`5.7 min`** (`590 t/s`; **`105/105`** on `harder_v2`) |
| **`qwen4-35b-a3b`** | 35B-A3B NVFP4 · `nvfp4` KV | **`731 tok/s`** | **`1,425 tok/s`** | **`39,895`** | — | Fast utility / chat (`173/200` on 200-test gauntlet) |

On the **bit-exact lossless** path, four-slot coding decode averages **`755–774 tok/s`** at 4–8k context (`819.2` peak) and **`747–763 tok/s`** at ~16k. C13 replays **`98%`** of verification graphs past sparse attention `top_k = 2048`.

The **`#5179 (0.05/0.05)`** coding run recorded `3.96×` parallel efficiency, `99.11%` prefix-cache hits, `429` tool calls, `98.79%` VRAM expert hits, and `0` tier resizes. The Muse and Qwen4 figures come from earlier runs. [Benchmark receipts](docs/BENCHMARKS.md)

- **Fast daily coding and edits:** `muse-glimmer-1.5-30b` (NVFP4) or `muse-glimmer-1.5-30b-stq` (`15.4 GiB` free VRAM and `105/105` on the harder systems suite in `8.4 min`).
- **Hard architecture and systems bugs:** Use base `nemochonk-nano-95b`. With PR #6 and `think_temp=0.6`, the `#5179 (0.05/0.05)` base run scored `128/128` in `14:03` with `429` tool calls. The `w2e` LoRA scored `116/128` with `962` calls at `scale=1.0`, and `127/128` in `14:43.5` with `843` calls at `scale=0.85`.

---

## What Makes This Setup Fast

The Dec 31 [`live-5090` build](https://github.com/xdanny/basalt/commit/630b76c40f88ee0802049e51a903b93739e1e3fb) includes Basalt PRs #1–#7 on top of upstream `v0.12.0`. The manifest records `5090-2026-12-31-c13-pr7` as the live release tag and `5090-2026-12-29-v0120` for rollback. Use the linked commit to reproduce the live build.

| Optimization | Setting | Effect |
|---|---|---|
| **Accepted-row expert learning and C2 cache update** | Built in (PR #2) | Learns from accepted speculative rows, keeps batched expert heat for a 512-row half-life, and reduces UVA miss ranks within a warp. |
| **Cold-RAM IQ3 mirror** | Set `BASALT_COLD_IQ3=0` in the RTX 5090 launcher | In the C4 `UVA=0%` comparison with `#5179 (0.05/0.05)`, native MXFP4 averaged `700.4 tok/s` versus `697.8` with IQ3 (`+0.37%`). Turning the mirror off saves `16.08 GiB` RAM and `~4.5 s` at startup and skips IQ3 quantization. |
| **CPU-only cold misses (C4)** | `BASALT_UVA_PCT=0` by default on AVX-512 when IQ3 is off (PR #3) | Keeps all `7,598/7,598` flexible copy slots and avoids PCIe UVA contention. Warm-4 rose `12.2%` from C2 to C4. |
| **Batched draft and verify CUDA graphs (C1, C10, C13)** | On by default (PRs #1, #4, #5) | Staged per-row KV and index tables let verification graphs replay within and past `top_k = 2048`. Long-context replay rose from `0%` to `98%` with bit-exact parity. |
| **Mistral 5 pass-0 think-phase fix** | On by default (PR #6) | Upstream `v0.12.0` silently dropped `thinking_temperature` and `think_close` on pass 0. The fix restored the missed `hard3_mvcc_txdb` case (`11/12` before) and returned the gauntlet to `128/128`. |
| **OS RAM-reclaim startup guard** | On by default (PR #7) | Waits for Windows or Linux to reclaim host RAM before launching the engine. A fast restart used to see `48.4 GiB` available, choose `3,973` fixed GPU slots, then shrink to `1,561` mid-decode and lose `25%` throughput. Windows uses `GlobalMemoryStatusEx`. |
| **Lossy MoE routing (`#5179 (0.05/0.05)`)** | Enabled in the production NemoChonk template | Drops or substitutes small cold expert contributions. Set both routing values to `0` for the pure bit-exact lossless path. |
| **Muse STQ 170-SM Split-K and FP4 prefill** | On by default | `98.8%` of GDDR7 bandwidth on decode and `+35%` STQ prompt prefill (`10.2K` PP16K). |

---

## Quick Start (Full Walkthrough in [`docs/SETUP.md`](docs/SETUP.md))

Pick one of two paths on Windows 11 + RTX 5090 (Ryzen 7 9850X3D · 96 GB DDR5-6400 · NVIDIA `621.47`):

- **Fastest (~10 min, no compiling):** Use prebuilt upstream [`jesdga95/basalt`](https://github.com/jesdga95/basalt/releases) `v0.12.0+` binaries + our Windows tweaks & config templates.
- **Full 5090 Fork (~20 min, builds from source):** Clone [`xdanny/basalt`](https://github.com/xdanny/basalt) (`live-5090`, based on `v0.12.0`) for batched Mistral 5 CUDA graphs, C4 CPU-only cold misses, the pass-0 think-phase fix, and the RAM-reclaim guard.

### Five Setup Steps

```powershell
# 1. Windows 11 OS & 2 MB large-page tweaks (Admin PowerShell, then reboot once)
.\scripts\apply_win11_basalt_tweaks.ps1

# 2. (Fork path only) Build live-5090 with portable CUDA 13.2.2 in VS 2022 x64 Native Tools prompt
.\scripts\rebuild_basalt.ps1 -RepoDir E:\Basalt\basalt -CudaPath E:\Basalt\cuda-13.2

# 3. Optional: build the concise adapter. Remove its alias from the config if you skip this.
uv run scripts/prepare_concise_lora.py --out E:\Basalt\adapters\nemochonk-concise-think-lora-filtered

# 4. Copy configs/basalt_config_multi.template.json to E:\Basalt\basalt_config_multi.json.
#    Validate your copy and start Basalt in the same PowerShell session.
#    On stock v0.12.0, remove the two #5179 routing keys before checking the config.
#    Set this in the live-5090 launcher before starting Basalt.
$env:BASALT_COLD_IQ3 = "0"
E:\Basalt\bin\basalt.exe config check E:\Basalt\basalt_config_multi.json
E:\Basalt\bin\basalt.exe serve --config E:\Basalt\basalt_config_multi.json

# 5. Expose privately to your Mac/Linux client over Tailscale (keeps :443 free)
tailscale serve --bg --https=8443 http://127.0.0.1:8080
```

Then copy [`configs/pi-models.template.json`](configs/pi-models.template.json) to `~/.pi/agent/models.json` and install [`configs/pi-basalt-hygiene.ts`](configs/pi-basalt-hygiene.ts) so your client keeps **`95–99%`** KV prefix-cache hit rates.

👉 **First time setting this up?** Follow **[`docs/SETUP.md`](docs/SETUP.md)** for exact prerequisites, directory layout, checkpoints at every step, and troubleshooting.

---

## Documentation & Receipts

| Document | What’s Inside |
|---|---|
| **[`docs/SETUP.md`](docs/SETUP.md)** | Complete zero-guesswork setup guide (Path A stock `v0.12.0` vs Path B `live-5090` fork, checkpoints, troubleshooting) |
| **[`docs/TIMELINE.md`](docs/TIMELINE.md)** | Chronological progress (`Dec 18 → Dec 31`) & live status board of completed, active, and planned work |
| **[`docs/FORK-MAINTENANCE.md`](docs/FORK-MAINTENANCE.md)** | Declarative [`stack.toml`](stack.toml) + [`scripts/sync_stack.py`](scripts/sync_stack.py) workflow keeping `live-5090` clean on `v0.12.0` |
| **[`docs/BENCHMARKS.md`](docs/BENCHMARKS.md)** | Full synthetic (`basalt-bench`) & real coding receipts (`128-test`, `harder_v2`, `200-test`, SWE-bench Pro, Late-2026 PRs) |
| **[`benchmarks/coding-128/README.md`](benchmarks/coding-128/README.md)** | Self-contained 12-task / 128-hidden-test coding benchmark (`setup.sh`, Rust 4-slot LPT runner `basalt-eval`, serial Python runners, and `summarize_results.py`) to replicate our Basalt results |
| **[`docs/RLVR-GRPO-ROADMAP.md`](docs/RLVR-GRPO-ROADMAP.md)** | 3-host RSI loop (AOOSTAR Podman factory + 5090 rollouts + Colab `W2-E` LoRA), Gen 0 pilot, Kestrel Harvester, and Gen 1 multilingual plan |
| **[`docs/DEAD-ENDS.md`](docs/DEAD-ENDS.md)** | Every experiment and PR we tested and rejected, plus 32 GB Windows WDDM hardware limits |
| **[`data/benchmarks.json`](data/benchmarks.json)** | Raw machine-readable JSON benchmark receipts (`uv run --with matplotlib scripts/generate_charts.py`) |

*No model weights, private Tailscale hostnames, or credentials are stored in this repository.*
