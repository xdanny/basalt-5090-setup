# Transparent Dead Ends & Hardware Limits

![Hardware limits and DFlash-2 silicon gate](../assets/hardware-and-drafter-limits.png)

We tested and **rejected** every optimization that lost speed, broke parity, or hit 32 GB Windows WDDM limits:

| Experiment / PR | Verdict | Why It Failed on This Rig |
|---|---|---|
| **TensorFold DFlash-2 (922M BF16 & NVFP4)** | **NO-GO** | Acceptance decayed too fast past Slot 1 (`conv 1.86`, `coding 2.06` tok/rd). On 32 GB VRAM (~46% spilled DDR5 MoE), `T=16` verify spikes to `16–21 ms`. Even at `0.00 ms` draft time, every single-session workload lost to native MTP. |
| **Self-trained 449M NVFP4 DFlash-2** | **NO-GO** | Even assuming 922M acceptance at `0.46×` latency (`1.21 ms`), it still trails native MTP on every single-session workload. |
| **WDDM CE-only PCIe 5 ×16 prefetch split** | **HARD NO-GO** | A spinning CUDA Graph on `stream_` never observed `fetch_stream_` completion flags within `50 ms` under Windows 11 WDDM with an active display. |
| **Zen 5 shadow-copy sparse `W_down` (`+11.33 GiB`)** | **NO-GO** | Alongside NemoChonk's `44.6 GiB` RAM tier, 96 GB Windows had only `5.17 GiB` free commit headroom; safely refused before OOM. |
| **All-VRAM EXL3 (`<= 2.09 bpw`) for NemoChonk** | **NO-GO** | Double-quantizing native MXFP4 explodes KLD (`0.006 → 0.077`), still overflows 32 GB at 1M context, and Blackwell trellis dequant eats most of the CPU-wait gain. |
| **NemoChonk Flash 422B** | **NO-GO** | `24.1B` active parameters over ~64 GB/s dual-channel DDR5 + NVMe spill runs `< 5–10 tok/s`. |
| **Blackwell `L2::evict_first` PTX on MXFP4 decode** | **NO-GO** | Gained `+0.5–0.9%` single-stream while regressing `warm-4 −0.79%` and `PP1K −1.89%` (`−0.05%` geomean). |
| **3-Tap EAGLE-3 + HASS (`209 MB` sidecar)** | **NO-GO** | Kept all 512 routed MTP experts (`0 MiB` VRAM freed, `+54 MiB` fusion matrix); fastest `K=3` projected only `+2.5%`. |
| **9850X3D `0x5555` physical-core pinning & `logit_bias`** | **Rejected** | Pinning `basalt.exe` to 8 physical cores contended with Basalt's 7 AVX-512 workers + CUDA/OS threads (`warm-4 −7.52%`, CPU BW `61.5 → 54.5 GB/s`). Pooled `mistral5` rejects `logit_bias` with HTTP 400. |
| **Muse FP16-accum NVFP4 MMA & 2-bit L2 draft screen** | **Reverted / Skipped** | `F16_ACC` hit 255-register pressure + BF16→FP16 conversion overhead (`struct 1,794 vs 1,934`). Full 202K-row 2-bit LM head is `400.8 MiB` (`4.2×` larger than RTX 5090's 96 MB L2). |
| **PR `#5194` predictive spin-then-sleep GPU drain** | **Dropped** | Failed `6/6` `sync_yield_test` timing assertions on Windows because `predictive_sleep()` calls `sleep_for` without checking Windows' ~15.6 ms timer tick. |
| **Other rejected upstream PRs** | **Reverted / Held** | `#4487` (`+4.1%` warm-4 but regressed single-slot conv `−1.8%`, struct `−1.9%`, PP16K `−9.8%`); `#4089` (`4.9×` worse mid-prefill TTFT); `#4028` (`−8.9%` concurrent decode); `#3086` (`+85%` KLD); `#3406`, `#3658`, `#3128`, `#3529`, `#3663`, `#3239`, `#3431`, `#3519`, `#3324`. |

---

## Hardware & Engine Limits

1. **32 GB VRAM spilled-MoE ceiling (NemoChonk):** `262 / 512` experts/layer fit in VRAM at idle and shrink dynamically during huge 300K–1M prompts as the elastic tier lends VRAM to the `~6.4 GiB` shared 1M FP8 KV pool.
2. **Windows 11 WDDM & commit limits:** GeForce cards do not support TCC on Windows; active desktop display uses ~1–2 GiB VRAM and blocks cross-stream spinning-graph tricks.
3. **Auto-swap latency:** One model sits in VRAM at a time (`~6–13 s` swap between models; `32 GiB` NVMe conversation cache restores `9,125 / 9,126` prompt tokens in `~32 ms`).
