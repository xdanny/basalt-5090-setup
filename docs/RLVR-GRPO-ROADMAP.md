# RLVR Trace Generation & Off-Policy GRPO Roadmap (`W2-E` LoRA)

How we take our `0 ms`-swap NemoChonk LoRA past supervised fine-tuning: **use the local RTX 5090 as a free verifiable rollout engine (`527–624 tok/s`), and Google Colab G4 (96 GB Blackwell) as the policy learner.**

---

## 1. Adapter Architecture (`W2-E`, `4.02 MiB` BF16)

Instead of training a brand-new adapter format, we update the verified **`W2-E`** PEFT adapter in place (`xdanny/basalt-nemochonk-lora` — 40 target matrices across layers `29–39`, rsLoRA, zero dropout, frozen base & frozen MTP head):

| Target Module | Basalt Layers | Matrices | Rank / α |
|---|---|---:|---|
| Routed latent `up` / `down` | 32–34, 36–37 | 10 | `16/8` (up), `8/8` (down) |
| Shared FFN `w1` / `w2` | 32–34, 36–37 | 10 | `8/8` |
| GDP output | 29–31, 33–35, 37–39 | 9 | `8/8` |
| SDSA `Q/K/V/O` | 32, 36 | 8 | `8/8` (`K α=4`) |
| Dense FFN | 38 `w1/w2`, 39 `w2` | 3 | `8/6` (`39 α=4`) |

- **Basalt `v0.12.0` compatibility:** Every `W2-E` target is supported natively by Basalt `#4231` on a single RTX 5090 (`0 ms` swap). For Muse STQ-3.50, `v0.12.0` also merged `#4533`/`#4947` for standalone runtime LoRAs.
- **Hard MTP constraint:** At Stage-1 Step 440, `val_loss = 0.49804` and `h_last_cos = 0.95487` — leaving only **`0.00487`** headroom above our **`0.950`** floor for keeping NemoChonk's 3-step MTP speculative decoding fast.

---

## 2. Two-Step RL Graduation Path

### Step A — Iterative Execution-Verified DPO (Zero Basalt C++ Edits Required)
1. Harvest **`G = 4` independent rollouts per prompt** (`128` distinct short-to-medium coding tasks fitting `<= 4,096` rendered tokens initially, targeting 20–80% pass rates) on the local RTX 5090 via our 4-slot Rust collector (`basalt-eval --collect-rlvr`).
2. Grade every trajectory deterministically with trusted hidden tests (`pytest` / `go test` / `cargo test`).
3. Score each rollout with a **pass-gated efficiency reward** (shorter failures get zero efficiency bonus; efficiency saturates at the task-family median `L_0, B_0` to prevent brevity collapse):

$$E_i = 0.75\min(1, L_0 / L_i) + 0.25\min(1, B_0 / \max(1, B_i))$$
$$R_i = 0.9\,p_i + 0.1\,\mathbf{1}[p_i = 1]\,E_i$$

4. Build preference pairs (passing winner vs. failing loser, plus capped winner-vs-winner efficiency pairs when savings exceed 20%) and run smoothed DPO on Colab G4 (`β = 0.1`, `LR = 1e-6`, frozen previous generation as reference).

### Step B — Clipped Off-Policy GRPO (Once Exact Behavior Logprobs Are Captured)
- **Why not jump straight to GRPO:** Basalt reports **raw pre-temperature logprobs** and strips some framing tokens in `serve/api/logprobs.py`. For true off-policy GRPO at `T = 0.7`, we first add exact post-sampler selected-token logprob capture inside Basalt (or calibrate at `T = 1.0`, `top_k = 0`, `top_p = 1`).
- **Off-policy stabilization (5090 MXFP4 rollouts → Colab BF16/QLoRA learner):** Separate quantization mismatch $w_t = \min(2, \exp(\log \pi_k - \log \mu))$ from policy staleness $r_t = \exp(\log \pi_\theta - \log \pi_k)$ with leave-one-out group advantages $A_i = R_i - \frac{1}{G-1}\sum_{j \ne i} R_j$ and tight clipping `[0.9, 1.1]`. Keep `#5179` lossy routing **OFF** during RL rollouts, then evaluate it separately afterward.
- **Explicit MTP & KL protection (both DPO & GRPO):**
  $$\mathcal{L} = -J + 0.04\,\overline{D_{\text{KL}}(\pi_{\text{base}} \Vert \pi_\theta)} + 0.08\,\overline{(1 - c_t)} + 5\,\overline{[0.955 - c_t]_+^2}$$

---

## 3. Phased Timeline & Compute Budget

| Stage | Work | Est. Compute | Go / No-Go Gate |
|---|---|---:|---|
| **Stage 1 · SFT** *(finishing now)* | 8,084 examples, 506 steps (`W2-E`) | 3.7–4.2 h A100 | `val_loss <= 0.50`, `h_last_cos >= 0.950` |
| **Stage 2 · DPO** *(next)* | 1,182 pairs, 148 steps w/ MTP cosine penalty | 1.5–2.0 h A100 | Pref win-rate up, `h_last_cos >= 0.950`, live MTP within 3% |
| **Stage 3 · 5090 RLVR Harvest** | 128 prompts × `G=4` via Rust `basalt-eval --collect-rlvr` | 0.6–1.2 h RTX 5090 | `>= 40` mixed-success groups, exact trace replay |
| **Stage 4a · Verified DPO** | 40–128 execution-verified pairs | 0.25–0.75 h Colab G4 | Beat Stage 2 on disjoint dev tasks |
| **Stage 4b · Clipped GRPO Pilot** | 512 trajectories, `<= 32` updates, 2 policy gens | 1.5–3.0 h Colab G4 | Raw ESS/N `>= 0.80`, `w>2` fraction `<= 2%`, `h_last_cos >= 0.950` |
| **Stage 5 · Blind Promotion Gate** | Existing 128-test + SWE-bench Pro + **100 unseen harder tasks** | 1.3–2.0 h RTX 5090 | Match existing suites + **`>= +3 pp`** unseen pass rate (or `>= 10%` faster wall at non-inferior quality) |

*Note: Our existing 128-test (`127/128`) and 8-task SWE-bench Pro (`8/8`) suites are saturated — keep them as regression gates and reserve 100 unseen harder tasks for promotion claims.*
