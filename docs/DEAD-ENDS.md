# Transparent Dead Ends & Hardware Limits

![Hardware limits and DFlash-2 silicon gate](../assets/hardware-and-drafter-limits.png)

These experiments lost speed, broke parity, or hit the 32 GB Windows WDDM limits.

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

## Dec 30–31 Pruned and Held Candidates

| Candidate | Verdict | What We Tested or Observed |
|---|---|---|
| **C3 · 1,024-row heat half-life** | Pruned | Tried retaining expert-cache heat twice as long as C2. The live stack uses C2's `512`-row half-life. |
| **C5 · 109-slot rebalance** | Pruned | Tried redistributing `109` expert-cache slots. The live stack uses C4's `7,598/7,598` flexible copy slots. |
| **C6 · 56-group MXFP4 UP grid** | Hold | Tested a 56-group launch grid for the MXFP4 UP projection. |
| **C7 · Batched MTP expert/attention overlap** | Hold | Tested overlapping the batched drafter's expert and attention work. |
| **C8 · Adaptive 3→2 drafts** | Pruned | Tested reducing the draft width from three to two adaptively. |
| **H10 · Fourth and fifth shared-head MTP drafts** | Pruned | Tested two more draft positions using shared heads. |
| **C11 · Wider MXFP4 DOWN tiles** | Pruned | Tested a wider tile shape for the DOWN projection. |
| **C12 · GDP expert-stream overlap** | Pruned | Tested running GDP concurrently with the expert stream. |
| **C14 · Early sparse CPU DOWN prefetch** | Pruned | Tested fetching sparse DOWN data earlier on the CPU path. |
| **C15 · Fused router and latent path for 9–16 rows** | Hold | Measured `+0.4%–1.5%`. |
| **`w2e` LoRA after Basalt PR #6 (`think_temp=0.6`)** | Held for production | At `scale=1.0`, it scored `116/128` with `962` tool calls. At `scale=0.85`, it scored `127/128` in `14:43.5` with `843` calls. Base with `#5179 (0.05/0.05)` scored `128/128` in `14:03.1` with `429` calls. |
| **Cold IQ3 mirror as the 5090 default** | Disable in launcher | With C4 `UVA=0%` and `#5179 (0.05/0.05)`, native MXFP4 averaged `700.4 tok/s` versus `697.8` with cold IQ3 (`+0.37%`). Setting `BASALT_COLD_IQ3=0` saves `16.08 GiB` host RAM and `~4.5 s` startup. |
| **Fast restart before RAM reclaim settles** | Fixed by Basalt PR #7 | The engine saw only `48.4 GiB` available, chose `3,973` fixed GPU slots, then resized to `1,561` mid-decode and lost `25%` throughput. Startup now waits for OS RAM reclaim on Windows and Linux. |

---

## Hardware & Engine Limits

1. **32 GB VRAM spilled-MoE ceiling (NemoChonk):** `262 / 512` experts/layer fit in VRAM at idle and shrink dynamically during huge 300K–1M prompts as the elastic tier lends VRAM to the `~6.4 GiB` shared 1M FP8 KV pool.
2. **Windows 11 WDDM & commit limits:** GeForce cards do not support TCC on Windows; active desktop display uses ~1–2 GiB VRAM and blocks cross-stream spinning-graph tricks.
3. **Auto-swap latency:** One model sits in VRAM at a time (`~6–13 s` swap between models; `32 GiB` NVMe conversation cache restores `9,125 / 9,126` prompt tokens in `~32 ms`).
