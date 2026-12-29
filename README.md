# Local Coding on a Single RTX 5090 (Basalt + `pi`)

Run **NemoChonk 95B**, **Muse Glimmer 1.5 30B (NVFP4 & STQ-3.50)**, and **Qwen4-35B-A3B** on **one stock 575 W RTX 5090**. Everything runs on Windows 11 with your desktop monitor plugged in, **1M shared context**, **4 concurrent slots**, and zero overclocking.

![Basalt speedup progression on RTX 5090](assets/speedup-progression.png)

---

## What You Get (Live `v0.12.0` on Stock 575 W RTX 5090)

| Model Alias | Format / KV | Single-Stream | 4-Slot Peak (`warm4`) | Prefill (`PP16K`) | Cold Load | 128-Test Coding Suite (4 Slots) |
|---|---|---:|---:|---:|---:|---|
| **`nemochonk-nano-95b`** / **`nemochonk-concise`** | 95B-A7B MXFP4 · `fp8` KV · `#5179` | `365–382 tok/s` | **`642 tok/s`** (`99.4%` VRAM) | `15,457` *(18.9K @ 64K)* | `18.0 s` | **`127/128`** in **`12.3 min`** (`527 t/s` live, `4.02×` vs Dec 20) |
| **`muse-glimmer-1.5-30b`** | 30B NVFP4 · `int8` KV · `auto` tree | `311–350 tok/s` | **`630 tok/s`** | **`15,644`** | **`3.8 s`** | **`127/128`** in **`4.6 min`** (`643 t/s` live, `6.65×` vs Dec 20) |
| **`muse-glimmer-1.5-30b-stq`** | 30B STQ-3.50 (`−41.5%` KLD) · `int8` KV | `320 tok/s` | **`585 tok/s`** | `10,189` | `~4.0 s` | **`126/128`** in **`5.7 min`** (`590 t/s`; **`105/105`** on `harder_v2`) |
| **`qwen4-35b-a3b`** | 35B-A3B NVFP4 · `nvfp4` KV | **`731 tok/s`** | **`1,425 tok/s`** | **`39,895`** | — | Fast utility / chat (`173/200` on 200-test gauntlet) |

**Which model to pick:**
- **Fast daily coding & edits:** `muse-glimmer-1.5-30b` (NVFP4) or `muse-glimmer-1.5-30b-stq` (`15.4 GiB` free VRAM, `105/105` on our harder systems suite in `8.4 min`).
- **Hard architecture, systems bugs & 95B knowledge:** `nemochonk-concise` (`0 ms` swap LoRA, `−41%` thinking tokens) or `nemochonk-nano-95b` (full deep thinking).

---

## Quick Start (Full Walkthrough in [`docs/SETUP.md`](docs/SETUP.md))

Pick one of two paths on Windows 11 + RTX 5090 (Ryzen 7 9850X3D · 96 GB DDR5-6400 · NVIDIA `621.47`):

- **Fastest (~10 min, no compiling):** Use prebuilt upstream [`jesdga95/basalt`](https://github.com/jesdga95/basalt/releases) `v0.12.0+` binaries + our Windows tweaks & config templates.
- **Full 5090 Fork (~20 min, builds from source):** Clone [`xdanny/basalt`](https://github.com/xdanny/basalt) (`live-5090`, based on `v0.12.0`) for our RTX 5090 kernel stack (PCIe 5.0 SM-UVA, STQ Split-K, HOBBIT cold IQ3, `#5179` lossy routing).

### The 5 Commands That Matter

```powershell
# 1. Windows 11 OS & 2 MB large-page tweaks (Admin PowerShell, then reboot once)
.\scripts\apply_win11_basalt_tweaks.ps1

# 2. (Fork path only) Build live-5090 with portable CUDA 13.2.2 in VS 2022 x64 Native Tools prompt
.\scripts\rebuild_basalt.ps1 -RepoDir E:\Basalt\basalt -CudaPath E:\Basalt\cuda-13.2

# 3. Build the 0 ms-swap nemochonk-concise LoRA (2.29 MB filtered BF16 from rdsm)
uv run scripts/prepare_concise_lora.py --out E:\Basalt\adapters\nemochonk-concise-think-lora-filtered

# 4. Validate your copy of configs/basalt_config_multi.template.json and start Basalt
#    (On live-5090, HOBBIT cold-RAM IQ3_XXS, PCIe 5.0 SM-UVA, and STQ FP4 prefill are ON by default)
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
| **[`docs/TIMELINE.md`](docs/TIMELINE.md)** | Chronological progress (`Dec 18 → Dec 29+`) & live status board of completed, active, and planned work |
| **[`docs/FORK-MAINTENANCE.md`](docs/FORK-MAINTENANCE.md)** | Declarative [`stack.toml`](stack.toml) + [`scripts/sync_stack.py`](scripts/sync_stack.py) workflow keeping `live-5090` clean on `v0.12.0` |
| **[`docs/BENCHMARKS.md`](docs/BENCHMARKS.md)** | Full synthetic (`basalt-bench`) & real coding receipts (`128-test`, `harder_v2`, `200-test`, SWE-bench Pro, Late-2026 PRs) |
| **[`docs/RLVR-GRPO-ROADMAP.md`](docs/RLVR-GRPO-ROADMAP.md)** | 3-host RSI loop (AOOSTAR Podman factory + 5090 rollouts + Colab `W2-E` LoRA), Gen 0 pilot receipts & Gen 1 multilingual plan |
| **[`docs/DEAD-ENDS.md`](docs/DEAD-ENDS.md)** | Every experiment and PR we tested and rejected, plus 32 GB Windows WDDM hardware limits |
| **[`data/benchmarks.json`](data/benchmarks.json)** | Raw machine-readable JSON benchmark receipts (`uv run --with matplotlib scripts/generate_charts.py`) |

*No model weights, private Tailscale hostnames, or credentials are stored in this repository.*
