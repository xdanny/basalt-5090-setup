# Step-by-Step Setup Guide (Windows 11 + Single RTX 5090)

This guide takes a stock Windows 11 machine with one **RTX 5090 (32 GiB)** from zero to a working, multi-model local coding server with **1M shared context**, **4 concurrent slots**, and a Mac `pi` client over Tailscale.

No overclocking, no undervolting, and your desktop monitor can stay plugged into the 5090.

---

## Before You Start (Prerequisites)

| Requirement | Minimum Tested | Notes |
|---|---|---|
| **GPU** | RTX 5090 (32 GiB, stock `575 W`) | NVIDIA driver `621.47` or newer (supports CUDA 13.2+) |
| **System RAM** | 64–96 GB DDR5 | `64 GB` runs Muse 30B & Qwen4 35B easily; **`96 GB`** recommended for NemoChonk 95B (`16 GiB` cold IQ3 mirror + host experts) |
| **Fast NVMe Disk** | ~150 GB free | `.basalt` model packs + `32 GiB` NVMe KV prompt cache per model |
| **Client (optional)** | macOS / Linux with `pi` + Tailscale | Or any OpenAI-compatible client pointed at `http://127.0.0.1:8080/v1` |

### Choose Your Install Path

- **Path A: Stock Upstream `v0.12.0` (Fastest, ~10 min, zero compiling).** Download a prebuilt Windows release from [`jesdga95/basalt`](https://github.com/jesdga95/basalt/releases). You get `90%+` of the speed, automatic model swapping, `0 ms`-swap LoRAs, and zero fork maintenance.
- **Path B: Our RTX 5090 Fork `live-5090` (~20 min, builds from source).** Clone [`xdanny/basalt`](https://github.com/xdanny/basalt) (`live-5090` branch, based on `v0.12.0`) and compile with portable CUDA 13.2.2. Adds PCIe 5.0 SM-UVA expert spillover, STQ 170-SM Split-K, HOBBIT cold-RAM `IQ3`, and `#5179` lossy routing (`642 tok/s` 4-slot NemoChonk).

---

## Step 1: Apply Windows 11 OS and Large-Page Tweaks

Windows 11 throttles background processes (`EcoQoS`) and disables 2 MB large pages by default. On our rig, fixing those settings cut NemoChonk cold startup from **`31.4 s → 13.9 s`** and raised 4-slot throughput by **`+8.5%`**.

Open **PowerShell as Administrator** inside this repo and run:

```powershell
.\scripts\apply_win11_basalt_tweaks.ps1
```

**Reboot once** after the script finishes so Windows activates `SeLockMemoryPrivilege` (*Lock pages in memory*).

**Checkpoint:** After reboot, run `whoami /priv` in an elevated PowerShell and confirm `SeLockMemoryPrivilege` is listed.

---

## Step 2: Get `basalt.exe` (Pick Path A or Path B)

Create a clean folder for your binaries, models, and caches (for example `E:\Basalt\`).

### Path A: Prebuilt Stock Upstream (No Compiler Needed)
1. Download the latest Windows `v0.12.0+` release zip from [`jesdga95/basalt/releases`](https://github.com/jesdga95/basalt/releases).
2. Extract `basalt.exe`, `basalt-bench.exe`, and the `cublas*.dll` files into `E:\Basalt\bin\`.
3. Skip straight to **Step 3**.

### Path B: Build Our RTX 5090 `live-5090` Fork from Source
1. Install **Visual Studio 2022** (*Desktop development with C++* workload) and **Ninja** (`winget install Ninja-build.Ninja`).
2. Install **CUDA 13.2.2** (either the standard NVIDIA toolkit or a portable side-by-side folder at `E:\Basalt\cuda-13.2`).
3. Clone the fork's single rolling branch:

```powershell
git clone --branch live-5090 https://github.com/xdanny/basalt.git E:\Basalt\basalt
```

4. Open **x64 Native Tools Command Prompt for VS 2022** and run:

```powershell
.\scripts\rebuild_basalt.ps1 -RepoDir E:\Basalt\basalt -CudaPath E:\Basalt\cuda-13.2
```

*(Building just one model for quick iteration? Use `.\scripts\dev_kernel_gate.ps1` instead of rebuilding all three.)*

**Checkpoint (both paths):** Run the built-in health check:

```powershell
E:\Basalt\bin\basalt.exe doctor
```

You should see your RTX 5090 (`sm_120`), cuBLAS `13.4+` (or `13.1+` on stock), and zero fatal errors.

---

## Step 3: Add Your Models and Config

1. Put your `.basalt` model packs in `E:\Basalt\models\`:
   - `NemoChonk-Nano-95B-A7B.basalt` (95B-A7B MXFP4)
   - `Muse-Glimmer-1.5-30B-NVFP4.basalt` (30B dense NVFP4)
   - `Muse-Glimmer-1.5-30B-STQ-3.50bpw-Attn4.00.basalt` (30B dense STQ-3.50, `−41.5%` code KLD)
   - `Qwen4-35B-A3B-NVFP4.basalt` (35B-A3B NVFP4, optional fast utility model)
2. Copy [`configs/basalt_config_multi.template.json`](../configs/basalt_config_multi.template.json) to `E:\Basalt\basalt_config_multi.json` and update any drive letters if you are not using `E:\`.
3. **(Optional, Path B `live-5090` only)** To enable PR `#5179` lossy MoE routing on NemoChonk (`+15%` 4-slot speed, `99.4%` VRAM hit rate), add these two lines inside the `nemochonk-nano-95b` model entry:

```json
"route-tail-skip-share": 0.05,
"route-substitution-gap": 0.05,
```

*(Leave these two lines out if you are using stock upstream `v0.12.0`.)*

4. **(Optional) `0 ms`-swap `nemochonk-concise` LoRA:** Place the filtered `2.2 MB` BF16 concise-think LoRA folder at `E:\Basalt\adapters\nemochonk-concise-think-lora-filtered`. Basalt mounts it directly onto `nemochonk-nano-95b` in memory (`0 ms` swap, `−41%` thinking tokens). If you don't have the adapter yet, remove the `nemochonk-concise` block from the JSON.

**Checkpoint:** Validate the config before starting the server:

```powershell
E:\Basalt\bin\basalt.exe config check --config E:\Basalt\basalt_config_multi.json
```

It must exit `0` with no unknown keys.

---

## Step 4: Start the Server and Expose Over Tailscale

Start Basalt locally on `127.0.0.1:8080`:

```powershell
E:\Basalt\bin\basalt.exe serve --config E:\Basalt\basalt_config_multi.json
```

Verify it is healthy:

```powershell
curl.exe -s http://127.0.0.1:8080/health
```

Expected output includes `"status":"ok"` and `"loaded":true`.

To reach your Windows 5090 securely from a MacBook or Linux machine on your tailnet (without colliding with anything on port `:443`):

```powershell
tailscale serve --bg --https=8443 http://127.0.0.1:8080
```

---

## Step 5: Connect Your Mac or Linux `pi` Client

1. Copy [`configs/pi-models.template.json`](../configs/pi-models.template.json) to `~/.pi/agent/models.json` and replace `your-windows-host.tailnet.ts.net` with your Windows machine's Tailscale MagicDNS name.
   - Pre-configured with **phase-split sampling**: `temperature: 0.0` for code/tool calls and `thinking_temperature: 0.6–0.7` for reasoning.
2. Copy [`configs/pi-basalt-hygiene.ts`](../configs/pi-basalt-hygiene.ts) into your `pi` extensions directory. This stops dynamic timestamps or volatile tool headers from busting Basalt's KV prefix cache (keeps prefix cache hits at **`95–99%`** between turns).
3. Test from your Mac:

```bash
curl -s https://your-windows-host.tailnet.ts.net:8443/health
```

You can now switch between `muse-glimmer-1.5-30b`, `muse-glimmer-1.5-30b-stq`, `nemochonk-concise`, and `nemochonk-nano-95b` directly inside `pi`. Basalt auto-swaps models in `3.8–18 s` (and `0 ms` between `nemochonk-nano-95b` and `nemochonk-concise`).

---

## Troubleshooting & Common Gotchas

| Symptom | Cause | Fix |
|---|---|---|
| Server hangs or OOMs on large contexts on Windows 11 | `conversation-cache-page-lock` left `"on"` | Keep `"conversation-cache-page-lock": "off"` in every model entry (`configs/basalt_config_multi.template.json` already sets this). |
| `basalt.exe config check` rejects `route-tail-skip-share` | Running stock upstream `v0.12.0` instead of `live-5090` | Remove `route-tail-skip-share` and `route-substitution-gap`, or switch to Path B (`live-5090`). |
| Cold startup takes `>30 s` on NemoChonk | `SeLockMemoryPrivilege` not active yet | Reboot once after running `apply_win11_basalt_tweaks.ps1`. |
| Another tagged Tailscale server (e.g. a Linux homelab box) times out reaching `:8443` | Default Tailscale grants block `tag:* → personal device` | Add a narrow grant allowing `tag:homelab` → `<windows-tailscale-ip>` on `tcp:8443` only. |
| Prefix KV cache hit rate drops below `50%` | Dynamic text injected into system prompt every turn | Enable [`configs/pi-basalt-hygiene.ts`](../configs/pi-basalt-hygiene.ts) and set `readCompaction: false` if using `pi-rtk-optimizer`. |
