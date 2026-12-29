# Long-Term RSI Architecture: 3-Host RLVR + Off-Policy GRPO (`W2-E` LoRA)

How we turn this rig into a **non-overfitting Recursive Self-Improvement (RSI) loop** for `NemoChonk-Nano-95B` (`W2-E` `4.02 MiB` BF16 LoRA) — never training on our eval benchmarks, scaling to `1,000–5,000+` verifiable coding environments, and preserving `h_last_cos >= 0.950` MTP speculative decoding speed.

---

## 1. Core RSI Insight: Never Train on Eval Benchmarks

Collecting RLVR traces on 8–12 benchmark tasks causes immediate repository/verifier memorization and gradient starvation. Frontier 2025–2026 coding RLVR results (**SWE-Growth** Dec 2026 `arXiv:2611.23876`, **SWE-smith** `arXiv:2504.21798`, **R2E-Gym**, **Cross-Benchmark Transfer** `arXiv:2610.00890`, **SPROUT** `arXiv:2610.14405`, **DAPO** `arXiv:2503.14476`, **Dr. GRPO** `arXiv:2503.20783`, and Thinking Machines' *LoRA Without Regret*) establish four rules we enforce:

1. **Strict Train / Eval Contamination Firewall:**
   - **Sealed Eval Vault (NEVER touched by training):** `128-test`, `bench_harder_v2` (8 tasks / 105 hidden tests), `SWE-bench Pro`, and a rolling **fresh monthly GitHub PR holdout** (merged in the last 30 days).
   - **Our Rust collector (`basalt-eval --collect-rlvr`) refuses to run on eval suites by default** (requires a disjoint training manifest from AOOSTAR).
2. **Continuously Replenished Task Portfolio (Not One Static Dataset):**
   - **`40%`** fresh real-world repo tasks (**SWE-smith** ~50K MIT, **R2E-Gym** 8.1K Apache-2.0, **Multi-SWE-RL-Verified** 4.7K Go/Rust/TS, **DeepCoder-Preview** 24K MIT).
   - **`30%`** procedural bug mutations near the solver's frontier (`c/G` = **1–3 passes out of 4**, filtering on solved fraction rather than `pass@4`).
   - **`15%`** previously all-fail tasks unlocked via teacher demonstrations.
   - **`15%`** retention & diverse replay mix.
   - Freeze the proposer initially (procedural mutations + separate teacher); never let the solver control its own reward function.
3. **Pass-Gated Verifiable Reward (No Brevity Hacking or Test Tampering):**
   - Run grading in an isolated, read-only test mount after the solver exits.
   - Efficiency bonus ONLY applies when `100%` of hidden tests pass and saturates at per-family baseline medians `L_0, B_0`:
     $$E_i = 0.75\min(1, L_0 / L_i) + 0.25\min(1, B_0 / \max(1, B_i)), \quad R_i = 0.9\,p_i + 0.1\,\mathbf{1}[p_i = 1]\,E_i$$
4. **Equal-Compute Control:** Always compare adaptive RSI task generation against a static task reservoir at equal compute — only claim recursive improvement if adaptive beats static across successive generations.

---

## 2. Three-Host Hardware Topology

| Host | Hardware | Single Responsibility |
|---|---|---|
| **AOOSTAR (`xdlink`)** | 16 CPUs · 30 GiB RAM · 224 GiB free · rootless Podman | **24/7 Verifiable Task Factory & Firewall** — mines/synthesizes repo-disjoint tasks, grades patches in isolated containers, tracks dataset lineage & contamination checks |
| **Windows RTX 5090 (`DESKTOP-T2U70RR`)** | 32 GiB GDDR7 (stock 575 W) · `527–624 tok/s` 4-slot | **Free Overnight Rollout Engine** — runs `G=4` independent trajectories per task via Rust `basalt-eval --collect-rlvr` with `#5179` OFF during RL rollouts |
| **Google Colab G4 / A100** | 96 GB Blackwell / 80 GB A100 | **Policy Learner** — updates the 40-matrix `4.02 MiB` `W2-E` LoRA via Stage 4a Verified DPO → Stage 4b Clipped Off-Policy GRPO/DAPO, preserving `h_last_cos >= 0.950` |

---

## 3. Two-Step Learner Graduation (`W2-E` Adapter)

- **Step A — Iterative Execution-Verified DPO (Ready Immediately, Zero Basalt C++ Edits):**
  - Build preference pairs from mixed-success groups (`1–3` passes out of `4`): passing winner vs. failing loser, plus capped (`<= 20%`) winner-vs-winner efficiency pairs when savings exceed `20%`.
  - Smoothed DPO (`β=0.1`, `LR=1e-6`) with explicit MTP hidden-state cosine + KL anchors:
    $$\mathcal{L} = -J + 0.04\,\overline{D_{\text{KL}}(\pi_{\text{base}} \Vert \pi_\theta)} + 0.08\,\overline{(1 - c_t)} + 5\,\overline{[0.955 - c_t]_+^2}$$
- **Step B — Clipped Off-Policy GRPO / DAPO (Once Exact Post-Sampler Logprobs Are Captured):**
  - Basalt currently reports raw pre-temperature logprobs and strips framing tokens in `serve/api/logprobs.py`. Once exact selected-token behavior logprobs $\mu$ are captured, separate quantization mismatch $w_t = \min(2, \exp(\log \pi_k - \log \mu))$ from policy staleness $r_t = \exp(\log \pi_\theta - \log \pi_k)$ with leave-one-out advantages $A_i = R_i - \frac{1}{G-1}\sum_{j \ne i} R_j$, Clip-Higher, and Dr. GRPO token-level PG loss.
  - Suspend GRPO and fall back to verified DPO if raw importance `ESS/N < 0.80` or `w_raw > 2` exceeds `2%`.

---

## 4. Multi-Generation RSI Scaling Plan (`Gen 0 → Gen 3`)

| Generation | Verified Disjoint Tasks | Expected Mixed Groups (`c/G ∈ {1,2,3}`) | Est. 5090 Rollout Hours | Est. Colab Learner Hours | Promotion Gate |
|---|---:|---:|---:|---:|---|
| **Gen 0 (Pilot)** | `128` | `~45` | `1.9 h` | `0.5–1 h` | Collector integrity + beat Stage-2 DPO on disjoint dev split + `h_last_cos >= 0.950` |
| **Gen 1 (Transfer)** | `1,000` | `~350` | `14.8 h` | `1–3 h` | Measurable pass@1 gain on unseen repos + live MTP within 3% of champion |
| **Gen 2 (Adaptive)** | `2,500` | `~875` | `37.0 h` | `3–6 h` | Adaptive frontier beats equal-compute static reservoir control |
| **Gen 3 (Compounding)** | `5,000` | `~1,750` | `74.1 h` | `6–12 h` | Previously all-fail task families unlocked + feature/terminal transfer + Pareto wall-time win |

*Planning assumptions: 300 agg tok/s sustained, 4,000 generated tokens/attempt, 35% mixed groups. Full specification archived in `RSI-3-HOST.md`.*

---

## 5. Gen 0 Live Pilot Receipts (Dec 29 · AOOSTAR + RTX 5090)

We validated the end-to-end 3-host loop on **12 real-world Python repo tasks × `G=4` = 48 rollouts** (`oauthlib/oauthlib`, `pallets/click`, `tkrajina/gpxpy` from `SWE-bench/SWE-smith-py`; `0` overlap with our 7 sealed eval repos and `0` overlap with the 32-task disjoint dev split):

| Metric | Live Measured Result (`nemochonk-concise`, 4 slots) |
|---|---|
| **Total wall time** | **`4m 41s`** (`280.9 s`; `23.3 s` mean rollout, `1.94 s` mean rootless Podman grade) |
| **Throughput & volume** | **`141.4 tok/s`** aggregate (`39,713` completion tokens, `2.27M` prompt tokens) |
| **Rollouts passed** | **`37 / 48`** (`77.1%`) |
| **Solve distribution (`c/4`)** | **`1`** all-fail (`0/4`) · **`4`** mixed frontier (`1–3/4` = **`33.3%`**) · **`7`** all-pass (`4/4`) |
| **Verified DPO pairs harvested** | **`13`** execution-verified pairs across the 4 mixed tasks |
| **Integrity & cleanup** | **`48 / 48` `integrity_ok`**, **`0`** tamper flags, **`0`** infra errors, **`0`** leaked containers |

**Key findings from the pilot:**
- **Signal quality:** `100%` (`11/11`) of failed rollouts hit `max_turns=8` (3 explored without editing, 4 produced partial fixes, only 1 broke a regression test) — giving DPO clean contrast between decisive winners and over-exploring losers on the exact same repo.
- **Observed scaling:** At `23.4 s`/task (`4.7 min` per 12 tasks), a full **128-task Gen 0 harvest (`512` rollouts)** takes **~50 minutes** on the 5090, and a **1,000-task multilingual Gen 1 harvest** fits in **~6.5 hours overnight** at `$0` API cost.
- **Next step (in progress):** Expanding the AOOSTAR factory beyond Python to **Go, Rust, TypeScript/JS, and C/C++** via `PrimeIntellect/Multi-SWE-RL-Verified` before running the full overnight harvest.
