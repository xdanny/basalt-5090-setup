# Local Coding on a Single RTX 5090 (Basalt + `pi`)

A plain-English, reproducible setup for running **NemoChonk 95B**, **Muse Glimmer 1.5 30B (NVFP4 & STQ-3.50)**, and **Qwen4-35B-A3B** on **one stock 575 W RTX 5090** (Windows 11 with your desktop monitor plugged in, shared **1M context**, **4 concurrent slots**, zero overclocking).

![Basalt speedup progression on RTX 5090](assets/speedup-progression.png)

---

## Live Performance (Stock 575 W · Windows 11 · 1M Shared Context · 4 Slots)

| Model Alias | Format / KV | Single-Stream | 4-Slot Peak (`warm4`) | Prefill (`PP16K`) | 128-Test Coding Suite (4 Slots) |
|---|---|---:|---:|---:|---|
| **`nemochonk-nano-95b`** / **`nemochonk-concise`** | 95B-A7B MXFP4 · `fp8` KV · `#5179` | `382 tok/s` | **`624 tok/s`** | `18,903` *(PP64K)* | **`127/128`** in **`12.3 min`** (`527 t/s` live, `4.02×` vs Dec 20) |
| **`muse-glimmer-1.5-30b`** | 30B NVFP4 · `int8` KV · `auto` tree | `350 tok/s` | **`630 tok/s`** | **`15,141`** (`998 ms` TTFT) | **`127/128`** in **`4.6 min`** (`643 t/s` live, `6.65×` vs Dec 20) |
| **`muse-glimmer-1.5-30b-stq`** | 30B STQ-3.50 (`−41.5%` KLD) · `int8` KV | `311 tok/s` | **`585 tok/s`** | `10,141` | **`126/128`** in **`5.7 min`** (`590 t/s` live; `48/48` Best-of-4) |
| **`qwen4-35b-a3b`** | 35B-A3B NVFP4 · `nvfp4` KV | **`731 tok/s`** | **`1,425 tok/s`** | **`39,895`** | Fast everyday utility / chat (`173/200` on 200-test gauntlet) |

**Which model to pick:**
- **Fast daily coding & edits:** `muse-glimmer-1.5-30b` (NVFP4) or `muse-glimmer-1.5-30b-stq` (sharper accuracy, `15.4 GiB` free VRAM).
- **Hard architecture, systems bugs & 95B knowledge:** `nemochonk-concise` (`0 ms` swap LoRA, `−41%` thinking tokens) or `nemochonk-nano-95b` (full deep thinking).

---

## Tested Hardware

| Part | Configuration |
|---|---|
| **GPU** | NVIDIA GeForce RTX 5090 (32 GiB GDDR7, stock **575.00 W**, no OC/UV, Windows display attached) |
| **CPU & RAM** | AMD Ryzen 7 9850X3D (96 MiB L3) · 96 GB DDR5-6400 |
| **OS & Toolchain** | Windows 11 (WDDM) · NVIDIA driver `621.47` · VS 2022 x64 + Ninja · Portable **CUDA 13.2.2** (`sm_120a`) |

---

## 10-Minute Setup Guide

### Step 1 — Apply Windows 11 OS & Large-Page Tweaks (Admin PowerShell)
Fixes Windows 11 timer/power throttling, enables 2 MB large pages (`SeLockMemoryPrivilege`), turns off EcoQoS throttling, sets `AboveNormal` priority, and adds Defender exclusions. Cuts cold startup from `31.4s → 13.9s` and adds `+8.5%` on 4-slot throughput.

```powershell
.\scripts\apply_win11_basalt_tweaks.ps1
# Reboot once so Windows applies "Lock pages in memory" (SeLockMemoryPrivilege).
```

### Step 2 — Build Basalt with Portable CUDA 13.2.2
Choose either **stock upstream [`jesdga95/basalt`](https://github.com/jesdga95/basalt)** (zero maintenance) or **our thin fork [`xdanny/basalt`](https://github.com/xdanny/basalt)** (tracked declaratively in [`stack.toml`](stack.toml) for the RTX 5090 kernel & routing patches).

From an **x64 Native Tools Command Prompt for VS 2022**:

```powershell
.\scripts\rebuild_basalt.ps1 -RepoDir E:\Basalt\basalt -CudaPath E:\Basalt\cuda-13.2
```

*(For fast kernel development without rebuilding all 3 models, use `.\scripts\dev_kernel_gate.ps1`.)*

### Step 3 — Configure the Multi-Model Router & `0 ms`-Swap `nemochonk-concise` LoRA
1. Copy [`configs/basalt_config_multi.template.json`](configs/basalt_config_multi.template.json) to `E:\Basalt\basalt_config_multi.json` and point the `.basalt` and `32 GiB` NVMe cache paths to your drive.
2. **Dual `0 ms`-swap NemoChonk:** `nemochonk-concise` layers a `2.2 MB` BF16 LoRA (`#4231`, 5 filtered layers from `rdsm`'s concise-think adapter at `scale: 0.85`, plus `thinking-max-codeblocks: 6`) directly onto `nemochonk-nano-95b`'s loaded weights — **`0 ms` swap**, no reload, `−41%` reasoning tokens.
3. Keep `conversation-cache-page-lock: "off"` across all models, validate with `basalt.exe config check`, and expose privately over Tailscale (leaving `:443` free for other services):

```powershell
tailscale serve --bg --https=8443 http://127.0.0.1:8080
```

### Step 4 — Connect Your Mac `pi` Coding Client
1. Copy [`configs/pi-models.template.json`](configs/pi-models.template.json) to `~/.pi/agent/models.json` and replace the tailnet hostname (pre-wired for phase-split sampling: `temperature: 0.0` for code/tool calls, `thinking_temperature: 0.6–0.7` for reasoning).
2. Install [`configs/pi-basalt-hygiene.ts`](configs/pi-basalt-hygiene.ts) so your system prompt stays `100%` prefix-cache-safe (`95–99%` KV cache hit rate between turns).
3. Optional prefix-safe extensions: `pi-cache-compact`, `rtk` + `pi-rtk-optimizer` (`readCompaction: false`), `pi-lsp-extension` (`pyright`, `gopls`, `tsserver`, `rust-analyzer`), and [`configs/fresh-critic.template.json`](configs/fresh-critic.template.json) (`defaultMode: "off"`).

---

## Documentation & Receipts

| Document | What’s Inside |
|---|---|
| **[`docs/TIMELINE.md`](docs/TIMELINE.md)** | Clean chronological timeline (`Dec 18 → Dec 29+`) & status table of completed, active, and upcoming optimizations |
| **[`docs/FORK-MAINTENANCE.md`](docs/FORK-MAINTENANCE.md)** | Declarative [`stack.toml`](stack.toml) + [`scripts/sync_stack.py`](scripts/sync_stack.py) workflow to keep our fork clean against upstream `v0.12.0` |
| **[`docs/RLVR-GRPO-ROADMAP.md`](docs/RLVR-GRPO-ROADMAP.md)** | Custom `W2-E` LoRA training, RTX 5090 verifiable rollout harvesting, and off-policy GRPO architecture |
| **[`docs/BENCHMARKS.md`](docs/BENCHMARKS.md)** | Full synthetic (`basalt-bench`) & real coding receipts (`128-test`, `200-test`, SWE-bench Pro, Late-2026 PRs) + methodology |
| **[`docs/DEAD-ENDS.md`](docs/DEAD-ENDS.md)** | Every experiment and PR we tested and rejected, plus 32 GB Windows WDDM hardware limits |
| **[`data/benchmarks.json`](data/benchmarks.json)** | Raw machine-readable JSON benchmark receipts (`uv run --with matplotlib scripts/generate_charts.py`) |

*No model weights, private Tailscale hostnames, or credentials are stored in this repository.*
