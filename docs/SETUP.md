# Step-by-Step Setup Guide (Windows 11 + Single RTX 5090)

This guide takes a stock Windows 11 machine with one **RTX 5090 (32 GiB)** from zero to a working, multi-model local coding server with **1M shared context**, **4 concurrent slots**, and a Mac `pi` client over Tailscale.

No overclocking, no undervolting, and your desktop monitor can stay plugged into the 5090.

---

## Before You Start (Prerequisites)

| Requirement | Minimum Tested | Notes |
|---|---|---|
| **GPU** | RTX 5090 (32 GiB, stock `575 W`) | NVIDIA driver `621.47` or newer (supports CUDA 13.2+) |
| **System RAM** | 64–96 GB DDR5 | `64 GB` runs Muse 30B and Qwen4 35B. **`96 GB`** is recommended for NemoChonk 95B and its host expert tier. |
| **Fast NVMe Disk** | ~150 GB free | `.basalt` model packs + `32 GiB` NVMe KV prompt cache per model |
| **Client (optional)** | macOS / Linux with `pi` + Tailscale | Or any OpenAI-compatible client pointed at `http://127.0.0.1:8080/v1` |

### Choose Your Install Path

- **Path A: Stock Upstream `v0.12.0` (Fastest, ~10 min, zero compiling).** Download a prebuilt Windows release from [`jesdga95/basalt`](https://github.com/jesdga95/basalt/releases). It supports automatic model swapping and `0 ms`-swap LoRAs.
- **Path B: Our RTX 5090 Fork `live-5090` (~20 min, builds from source).** Clone [`xdanny/basalt`](https://github.com/xdanny/basalt) (`live-5090` branch, based on `v0.12.0`) and compile with portable CUDA 13.2.2. The Dec 31 build (`630b76c40f`, PRs #1–#7, manifest tag `5090-2026-12-31-c13-pr7`) has batched Mistral 5 CUDA graphs, CPU-only cold misses with the launcher setting below, the pass-0 think-phase fix, and the fast-restart RAM guard. Roll back with `5090-2026-12-29-v0120`.

### NemoChonk on the Dec 31 Build

| Base `nemochonk-nano-95b` (4 slots) | `warm4` average / peak | 128-test coding gauntlet | Effective / per-slot decode |
|---|---:|---|---:|
| `#5179 (0.05/0.05)` live default | `835–841` / `862.7 tok/s` (`98.9%` VRAM expert hit) | `128/128` (`100%`) in `14:03` (`843.1 s`) | `686.7` / `198.5 tok/s` |
| Pure bit-exact lossless (`#5179` off) | `728–739` / `789.5 tok/s` | `128/128` (`100%`) in `15:06` (`906.0 s`, `203.6 s` median task) | `591.0` / `172.0 tok/s` |

The `#5179 (0.05/0.05)` gauntlet recorded `3.96×` parallel efficiency, `99.11%` prefix-cache hits, `429` tool calls, `98.79%` VRAM expert hits, and `0` tier resizes. Pure bit-exact lossless coding decode reached `755–774 tok/s` at 4–8k (`819.2` peak) and `747–763 tok/s` at ~16k, with `98%` CUDA graph replay past `top_k = 2048`. [Full benchmark receipts](BENCHMARKS.md)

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

4. To reproduce the Dec 31 release after the branch advances, use commit `630b76c40f88ee0802049e51a903b93739e1e3fb`. Open **x64 Native Tools Command Prompt for VS 2022** and run the build.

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
3. For Path B, keep the production settings in the `nemochonk-nano-95b` entry. It uses a shared FP8 KV pool with `1,048,576` context tokens, `spec=4`, `max-running=4`, and `fit-max-tokens=true`. Idle conversations leave VRAM after `180 s`. The cache budgets `512 MiB` of RAM for parked conversations, keeps `3,584 MiB` of physical RAM free when parking, and evicts by `value`. Disk parks stream from the session, and the RAM cache uses pageable memory (`conversation-cache-page-lock=off`).
   - The template enables `#5179 (0.05/0.05)` through `route-tail-skip-share` and `route-substitution-gap`. On Path B, set both values to `0` for pure bit-exact lossless runs. On stock upstream `v0.12.0` (Path A), delete both keys before validating.
   - For Path B on this RTX 5090, put the following line in the PowerShell launcher before `basalt.exe serve`. This keeps all cold experts in native MXFP4.

```powershell
$env:BASALT_COLD_IQ3 = "0"
```

4. **Optional: Build the `0 ms`-swap `nemochonk-concise` LoRA (`−41%` thinking tokens in the earlier tests).**
   Basalt's Mistral5 runtime LoRA loader (`#4231`) mounts adapters on shared FFN weights (`shared_w2`) without touching individual routed experts. Run our helper script to download [`rdsm/NemoChonk-Nano-95B-A7B-Preview-concise-think-lora`](https://huggingface.co/rdsm/NemoChonk-Nano-95B-A7B-Preview-concise-think-lora) (`@adaf3e59`) and filter it down to the 5 supported MoE layers (`32, 33, 34, 36, 37` = 10 BF16 tensors, **`2.29 MB`**):

```powershell
uv run scripts/prepare_concise_lora.py --out E:\Basalt\adapters\nemochonk-concise-think-lora-filtered
```

   In `basalt_config_multi.json`, `nemochonk-concise` mounts that folder at `"scale": 0.85` with `"thinking-max-codeblocks": 6` directly onto `nemochonk-nano-95b` in memory (`0 ms` swap, zero reload). If you skip the adapter, remove the `nemochonk-concise` block from your JSON.

**Checkpoint:** Validate the config before starting the server (note: `config check` takes the path positionally, without `--config`):

```powershell
E:\Basalt\bin\basalt.exe config check E:\Basalt\basalt_config_multi.json
```

It must exit `0` with no unknown keys.

---

## Step 4: Use the `live-5090` Production Settings

Keep `$env:BASALT_COLD_IQ3 = "0"` in the RTX 5090 launcher and leave `BASALT_UVA_PCT` unset so the fork can select CPU-only misses on AVX-512. An explicit `BASALT_UVA_PCT` value overrides that default.

| Setting | Default or recommendation | Effect |
|---|---|---|
| **Accepted-row expert learning and C2 cache update** | Built in (PR #2) | Learns from accepted speculative rows, keeps batched expert heat for a 512-row half-life, and reduces UVA miss ranks within a warp. |
| **`BASALT_COLD_IQ3`** | Set `0` on this 5090. The fork can build the mirror when the setting is unset and RAM allows it. | In the C4 `UVA=0%` comparison with `#5179 (0.05/0.05)`, native MXFP4 averaged `700.4 tok/s` versus `697.8` with IQ3 (`+0.37%`). Setting `0` saves `16.08 GiB` of host RAM and `~4.5 s` of startup, with zero IQ3 quantization. |
| **`BASALT_UVA_PCT` (C4)** | `0` on AVX-512 with IQ3 disabled (PR #3) | Uses the CPU for cold expert misses. The 5090 kept `7,598/7,598` flexible copy slots and improved Warm-4 by `12.2%` from C2 while avoiding PCIe UVA contention. |
| **Batched draft and verify CUDA graphs (C1, C10, C13)** | On by default (PRs #1, #4, #5) | Staged per-row KV and index tables let verify graphs work within and past sparse-attention `top_k = 2048`. Long-context replay went from `0%` to `98%`, with bit-exact parity. |
| **Mistral 5 pass-0 think-phase fix** | On by default (PR #6) | Preserves `thinking_temperature` and `think_close` on pass 0. Upstream `v0.12.0` dropped both. The fix restored the missed `hard3_mvcc_txdb` case (`11/12` before) and brought the suite back to `128/128`. |
| **OS RAM-reclaim startup guard** | On by default (PR #7) | Waits for host RAM to settle after a fast restart before launching the engine. Uses `GlobalMemoryStatusEx` on Windows and a host RAM probe on Linux. |
| **Lossy MoE routing (`#5179 (0.05/0.05)`)** | Enabled in the production NemoChonk template | Drops or substitutes small cold expert contributions. Set both routing values to `0` when collecting pure bit-exact lossless rollouts. |
| **`BASALT_STQ_PROMPT_FP4`** | `1` for Muse STQ | Uses Hadamard-rotated NVFP4 for `+35%` STQ prefill (`7.3K → 10.2K tok/s` PP16K) with exact STQ-3.50 decode. Set `0` for MXFP8 prefill. |

For coding, use the base `nemochonk-nano-95b` alias. With PR #6 and `think_temp=0.6`, the base `#5179 (0.05/0.05)` run passed `128/128` in `14:03` with `429` tool calls. The `w2e` adapter at `scale=1.0` passed `116/128` with `962` calls. At `scale=0.85` it passed `127/128` in `14:43.5` with `843` calls.

---

## Step 5: Start the Server and Expose Over Tailscale

Start Basalt locally on `127.0.0.1:8080`. For Path B, run the launcher setting before `serve`.

```powershell
$env:BASALT_COLD_IQ3 = "0"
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

## Step 6: Connect Your Mac or Linux `pi` Client

1. Copy [`configs/pi-models.template.json`](../configs/pi-models.template.json) to `~/.pi/agent/models.json` and replace `<your-tailnet-host>` with your Windows machine's Tailscale MagicDNS name.
   - The template sets `temperature: 0.0` for code and tool calls and `thinking_temperature: 0.6` for NemoChonk reasoning. Remove the `nemochonk-concise` entry in `pi` if you skipped the adapter.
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
| NemoChonk uses an extra `16.08 GiB` of RAM and spends `~4.5 s` building an IQ3 mirror | Launcher leaves the cold IQ3 mirror enabled | Set `$env:BASALT_COLD_IQ3 = "0"` before `serve` and leave `BASALT_UVA_PCT` unset on AVX-512. |
| A fast restart makes NemoChonk decode `25%` slower | The old engine started with only `48.4 GiB` of available host RAM, chose `3,973` fixed GPU slots, and resized to `1,561` mid-decode | Use `live-5090` commit `630b76c40f`. On older builds, wait for the OS to reclaim host RAM before relaunching. |
| Cold startup takes `>30 s` on NemoChonk | `SeLockMemoryPrivilege` not active yet | Reboot once after running `apply_win11_basalt_tweaks.ps1`. |
| Another tagged Tailscale server (e.g. a Linux homelab box) times out reaching `:8443` | Default Tailscale grants block `tag:* → personal device` | Add a narrow grant allowing `tag:homelab` → `<windows-tailscale-ip>` on `tcp:8443` only. |
| Prefix KV cache hit rate drops below `50%` | Dynamic text injected into system prompt every turn | Enable [`configs/pi-basalt-hygiene.ts`](../configs/pi-basalt-hygiene.ts) and set `readCompaction: false` if using `pi-rtk-optimizer`. |
