#!/usr/bin/env python3
"""Generate transparent light-theme PNG charts from data/benchmarks.json.

Run with:
    uv run --with matplotlib scripts/generate_charts.py
"""
from __future__ import annotations

import json
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / "data" / "benchmarks.json").read_text(encoding="utf-8"))
ASSETS = ROOT / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)

# Clean, light, colorblind-safe palette
BG = "#ffffff"
CARD = "#f8fafc"
BORDER = "#e2e8f0"
TEXT = "#0f172a"
MUTED = "#475569"
BLUE = "#2563eb"
TEAL = "#0d9488"
AMBER = "#d97706"
CORAL = "#e11d48"
SLATE = "#64748b"
PURPLE = "#7c3aed"

plt.rcParams.update({
    "figure.facecolor": BG,
    "axes.facecolor": CARD,
    "axes.edgecolor": BORDER,
    "axes.linewidth": 0.9,
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Helvetica", "Arial"],
    "text.color": TEXT,
    "axes.labelcolor": TEXT,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "grid.color": BORDER,
    "grid.linestyle": "--",
    "grid.linewidth": 0.7,
})


def style_ax(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", alpha=0.9, zorder=0)
    ax.set_axisbelow(True)


def make_speedup_chart():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 5.6), dpi=220,
                                   gridspec_kw={"width_ratios": [1.55, 1]})
    fig.patch.set_facecolor(BG)

    nc = DATA["nemochonk_progression"]
    warm4 = DATA["dec30_kestrel_rsi_c13_pr7"]["warm4_progression"]
    recent_stages = [warm4[key] for key in nc["dec30_warm4_stages"]]
    historical_labels = [
        f"{stage.splitlines()[0]}\n[{experts:g}/512 GPU]"
        for stage, experts in zip(nc["stages"], nc["gpu_experts_per_layer"], strict=True)
    ]
    labels = historical_labels + [stage["stage"] for stage in recent_stages]
    historical_x = np.arange(len(historical_labels))
    recent_x = len(historical_labels) + np.arange(len(recent_stages))
    width = 0.34

    historical_series = [
        (nc["conv_tok_s"], -width / 2, BLUE, "Dec 18–22 conv (1 slot)"),
        (nc["warm4_tok_s"], width / 2, SLATE, "Dec 20–22 Warm-4"),
    ]
    for values, offset, color, label in historical_series:
        heights = [value if value is not None else 0 for value in values]
        bars = ax1.bar(historical_x + offset, heights, width=width, color=color, label=label, zorder=3)
        ax1.bar_label(bars, labels=[f"{v:.0f}" if v is not None else "" for v in values],
                      padding=3, fontsize=8, fontweight="bold", color=color)

    recent_series = [
        ("lossless", -0.23, TEAL, "Bit-exact lossless Warm-4"),
        ("pr_5179", 0.23, PURPLE, "#5179 (0.05/0.05) Warm-4"),
    ]
    for routing, offset, color, label in recent_series:
        averages = [stage[routing] for stage in recent_stages]
        ranges = [
            result["avg_tok_s_range"] if "avg_tok_s_range" in result
            else (result["avg_tok_s"], result["avg_tok_s"])
            for result in averages
        ]
        bars = ax1.bar(recent_x + offset, [high for low, high in ranges], width=width,
                       color=color, label=label, zorder=3)
        bar_labels = [f"{low:g}–{high:g}" if low != high else f"{high:g}" for low, high in ranges]
        ax1.bar_label(bars, labels=bar_labels, padding=3, fontsize=7.2, fontweight="bold", color=color)

    ax1.set_xticks(np.arange(len(labels)), labels, fontsize=8)
    ax1.set_ylim(0, 960)
    ax1.set_ylabel("Tokens / second (higher is better)", fontsize=9.5, fontweight="bold")
    ax1.set_title("NemoChonk Nano 95B (MXFP4, 1M ctx, 4 slots)", fontsize=11, fontweight="bold", pad=12)
    ax1.legend(frameon=True, facecolor=BG, edgecolor=BORDER, fontsize=8.5, loc="upper left", ncol=2)
    style_ax(ax1)

    # Panel 2: Muse Glimmer 1.5 30B progression
    ms = DATA["muse_progression"]
    x2 = np.arange(len(ms["stages"]))
    w2 = 0.26
    m_conv = ms["conv_tok_s"]
    m_64k = [v if v is not None else 0 for v in ms["nvfp4_64k_tok_s"]]
    m_w4 = [v if v is not None else 0 for v in ms["warm4_tok_s"]]

    c1 = ax2.bar(x2 - w2, m_conv, width=w2, color=BLUE, label="Conv decode (1 slot)", zorder=3)
    c2 = ax2.bar(x2, m_64k, width=w2, color=AMBER, label="NVFP4 @64K ctx decode", zorder=3)
    c3 = ax2.bar(x2 + w2, m_w4, width=w2, color=TEAL, label="Warm-4 total (4 slots)", zorder=3)

    for bars, col in [(c1, TEXT), (c2, AMBER), (c3, TEAL)]:
        for bar in bars:
            h = bar.get_height()
            if h > 0:
                ax2.text(bar.get_x() + bar.get_width() / 2, h + 8, f"{h:.0f}",
                         ha="center", va="bottom", fontsize=8, fontweight="bold", color=col)

    ax2.set_xticks(x2)
    ax2.set_xticklabels(ms["stages"], fontsize=8)
    ax2.set_ylim(0, 650)
    ax2.set_ylabel("Tokens / second (higher is better)", fontsize=9.5, fontweight="bold")
    ax2.set_title("Muse Glimmer 1.5 30B (Native NVFP4, 1M ctx · 4 slots)", fontsize=11, fontweight="bold", pad=12)
    ax2.legend(frameon=True, facecolor=BG, edgecolor=BORDER, fontsize=8.5, loc="upper left")
    style_ax(ax2)

    fig.suptitle("Basalt Throughput on a Single RTX 5090 (Stock 575 W, Windows 11)",
                 fontsize=13, fontweight="bold", y=0.98)
    fig.text(0.5, 0.01,
             "Source: basalt-bench on RTX 5090 32 GiB, Ryzen 7 9850X3D and 96 GB DDR5. "
             "Dec 30–31 Warm-4 bars show the upper end of measured averages. Live PR #7 is 630b76c40f.",
             ha="center", fontsize=8, color=MUTED)
    plt.tight_layout(rect=[0, 0.04, 1, 0.94])
    fig.savefig(ASSETS / "speedup-progression.png", dpi=220)
    plt.close(fig)


def make_limits_chart():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.2), dpi=220)
    fig.patch.set_facecolor(BG)

    df = DATA["dflash2_wall"]

    # Panel 1: Spilled-MoE T_verify(T) wall on 32 GB 5090 (274/512 GPU experts)
    t_vals = df["verify_t"]
    palette = {"Conv": CORAL, "Prose": AMBER, "Coding": BLUE, "Struct": TEAL}
    for name, ys in df["verify_ms_274_experts"].items():
        ax1.plot(t_vals, ys, marker="o", linewidth=2.3, markersize=5.5, color=palette[name], label=name, zorder=3)
        ax1.text(t_vals[-1] + 0.35, ys[-1], f"{ys[-1]:.1f} ms", va="center", fontsize=8, fontweight="bold", color=palette[name])

    ax1.axvspan(6, 16.8, color="#fee2e2", alpha=0.45, zorder=1)
    ax1.text(10.0, 22.0, "Spilled DDR5 MoE stall zone\n(~46% of 512 experts off-card)",
             ha="center", va="top", fontsize=8.2, color="#991b1b", fontweight="bold")
    ax1.set_xlim(0.5, 18.2)
    ax1.set_ylim(0, 23.8)
    ax1.set_xticks(t_vals)
    ax1.set_xticklabels([f"T={t}" for t in t_vals], fontsize=8.5)
    ax1.set_ylabel("Mean warm verify latency (ms / window)", fontsize=9.5, fontweight="bold")
    ax1.set_title("Why Wide Speculation (T=8..16) Stalls on 32 GB VRAM", fontsize=11, fontweight="bold", pad=10)
    ax1.legend(frameon=True, facecolor=BG, edgecolor=BORDER, fontsize=8.5, loc="upper left")
    style_ax(ax1)

    # Panel 2: Stage A MTP vs TensorFold DFlash-2 922M / 449M / 0 ms Ceiling
    x = np.arange(len(df["domains"]))
    w = 0.2
    s1 = ax2.bar(x - 1.5 * w, df["stage_a_mtp_tok_s"], width=w, color=BLUE, label="Dec 20 Stage A native MTP", zorder=3)
    s2 = ax2.bar(x - 0.5 * w, df["free_draft_0ms_tok_s"], width=w, color=PURPLE, alpha=0.72, label="DFlash-2 @ 0 ms free draft", zorder=3)
    s3 = ax2.bar(x + 0.5 * w, df["projected_449m_nvfp4_tok_s"], width=w, color=AMBER, label="449M NVFP4 (eq. acc)", zorder=3)
    s4 = ax2.bar(x + 1.5 * w, df["projected_922m_nvfp4_tok_s"], width=w, color=CORAL, label="TensorFold 922M NVFP4", zorder=3)

    for bars in [s1, s2, s3, s4]:
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h + 7, f"{h:.0f}",
                     ha="center", va="bottom", fontsize=7.2, fontweight="bold", color=TEXT)

    ax2.set_xticks(x)
    ax2.set_xticklabels(df["domains"], fontsize=9)
    ax2.set_ylim(0, 620)
    ax2.set_ylabel("Tokens / second (higher is better)", fontsize=9.5, fontweight="bold")
    ax2.set_title("Silicon Gate Result: DFlash-2 (NO-GO) vs Dec 20 Stage A MTP", fontsize=11, fontweight="bold", pad=10)
    ax2.legend(frameon=True, facecolor=BG, edgecolor=BORDER, fontsize=8, loc="upper left", ncol=2)
    style_ax(ax2)

    fig.suptitle("Single-5090 Hardware Limits: Spilled MoE Verification & Speculative Drafter Ceiling",
                 fontsize=13, fontweight="bold", y=0.98)
    fig.text(0.5, 0.01,
             "Measured on RTX 5090 (575 W, 274/512 GPU experts, FP8 KV, 1M ctx) using verified TensorFold BF16/NVFP4 weights (97.5% NVFP4 retention). "
             "Even at 0 ms draft time, DFlash-2 trails native MTP on every single-session workload.",
             ha="center", fontsize=8, color=MUTED)
    plt.tight_layout(rect=[0, 0.04, 1, 0.94])
    fig.savefig(ASSETS / "hardware-and-drafter-limits.png", dpi=220)
    plt.close(fig)


def make_quality_chart():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.0), dpi=220)
    fig.patch.set_facecolor(BG)

    models = DATA["coding_shootout"]["models"]
    names = [m["name"] for m in models]
    y = np.arange(len(names))

    # Panel 1: Stacked pass counts out of 200 hidden tests
    std = np.array([m["standard_80"] for m in models])
    hard = np.array([m["hard_48"] for m in models])
    brutal = np.array([m["brutal_72"] for m in models])

    ax1.barh(y, std, height=0.52, color="#93c5fd", label="Standard (80 tests)", zorder=3)
    ax1.barh(y, hard, left=std, height=0.52, color=BLUE, label="Hard (48 tests)", zorder=3)
    ax1.barh(y, brutal, left=std + hard, height=0.52, color=TEAL, label="Brutal (72 tests)", zorder=3)

    for i, m in enumerate(models):
        ax1.text(m["total_200"] + 3, i, f"{m['total_200']}/200 ({m['pct']:.1f}%)",
                 va="center", ha="left", fontsize=9.5, fontweight="bold", color=TEXT)

    ax1.set_yticks(y)
    ax1.set_yticklabels(names, fontsize=8.8, fontweight="bold")
    ax1.invert_yaxis()
    ax1.set_xlim(0, 255)
    ax1.set_xlabel("Hidden tests passed (out of 200 across 18 coding tasks)", fontsize=9.5, fontweight="bold")
    ax1.set_title("18-Task Agentic Coding Shootout (pi --thinking high)", fontsize=11, fontweight="bold", pad=26)
    ax1.legend(frameon=True, facecolor=BG, edgecolor=BORDER, fontsize=8.2,
               loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=3)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="x", alpha=0.9, zorder=0)
    ax1.set_axisbelow(True)

    # Panel 2: Quality vs Speed scatter (Stage A deployed speeds)
    colors = [BLUE, TEAL, AMBER]
    for i, m in enumerate(models):
        ax2.scatter(m["conv_tok_s"], m["pct"], s=210, color=colors[i], edgecolors=TEXT, linewidths=1.1, zorder=4)
        short = m["name"].split("\n")[0]
        dx = 16 if i < 2 else -18
        ha = "left" if i < 2 else "right"
        dy = -0.35 if i == 1 else 0.55
        ax2.annotate(
            f"{short}\n{m['conv_tok_s']:.0f} conv · {m['warm4_tok_s']:.0f} w4\n({m['vram_note']})",
            xy=(m["conv_tok_s"], m["pct"]),
            xytext=(m["conv_tok_s"] + dx, m["pct"] + dy),
            ha=ha, va="center", fontsize=8, fontweight="bold", color=TEXT,
            bbox=dict(boxstyle="round,pad=0.3", facecolor=BG, edgecolor=BORDER, alpha=0.95),
            zorder=5,
        )

    ax2.set_xlim(220, 760)
    ax2.set_ylim(83.5, 101.8)
    ax2.set_xlabel("Dec 20 Stage A Conv Decode Speed (tok/s, 1M ctx · 4 slots)", fontsize=9.5, fontweight="bold")
    ax2.set_ylabel("Hidden Coding Tests Passed (%)", fontsize=9.5, fontweight="bold")
    ax2.set_title("Quality vs. Speed Trade-off Across the 3-Model Router", fontsize=11, fontweight="bold", pad=10)
    style_ax(ax2)
    ax2.grid(axis="x", alpha=0.9, zorder=0)

    fig.suptitle("Local 3-Model Router on RTX 5090: Accuracy vs. Throughput (Custom 18-Task Coding Suite)",
                 fontsize=13, fontweight="bold", y=0.98)
    fig.text(0.5, 0.01,
             "Limitation: custom n=18 task / 200 hidden-test benchmark via pi CLI (--thinking high), not an official SWE-bench / LiveCodeBench score. "
             "Muse scored 59/72 strict (63/72 per-test) on Brutal; Qwen4 scored 47/72 strict (53/72 per-test).",
             ha="center", fontsize=8, color=MUTED)
    plt.tight_layout(rect=[0, 0.04, 1, 0.94])
    fig.savefig(ASSETS / "coding-quality-vs-speed.png", dpi=220)
    plt.close(fig)


def make_sam_coding_chart():
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(18.0, 5.8), dpi=220)
    fig.patch.set_facecolor(BG)

    # Panel 1: Wave 4 Paired ABBA decode deltas (ea9d7017f vs 76173c9c4)
    w4 = DATA["sam_json_suffix_wave4"]["workloads"]
    labels = [r["label"] for r in w4]
    deltas = [r["delta_pct"] for r in w4]
    y = np.arange(len(labels))
    colors = [TEAL if d >= 40 else (BLUE if d >= 5 else (SLATE if d >= 0 else CORAL)) for d in deltas]

    ax1.barh(y, deltas, height=0.62, color=colors, zorder=3)
    ax1.axvline(0, color=TEXT, linewidth=0.9, zorder=4)
    for i, d in enumerate(deltas):
        if d >= 0:
            ax1.text(d + 2.2, i, f"+{d:.1f}%", va="center", ha="left", fontsize=8, fontweight="bold", color=TEXT)
        else:
            ax1.text(d - 2.2, i, f"{d:.1f}%", va="center", ha="right", fontsize=8, fontweight="bold", color=CORAL)

    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontsize=8.2)
    ax1.invert_yaxis()
    ax1.set_xlim(-28, 160)
    ax1.set_xlabel("Paired ABBA decode throughput delta (%)", fontsize=9.2, fontweight="bold")
    ax1.set_title("Wave 4 Paired ABBA: SAM + 96 KiB JSON Shadow", fontsize=10.8, fontweight="bold", pad=10)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="x", alpha=0.9, zorder=0)
    ax1.set_axisbelow(True)

    # Panel 2: 12-task / 128-test end-to-end pi coding wall time
    c128 = DATA["pi_128_test_comparison"]
    tasks = c128["tasks"]
    tnames = [t["task"].replace("task", "T").replace("hard", "H") for t in tasks]
    base_s = [t["base_s"] for t in tasks]
    live_s = [t["live_s"] for t in tasks]
    y2 = np.arange(len(tnames))
    h = 0.36

    ax2.barh(y2 - h / 2, base_s, height=h, color="#cbd5e1", edgecolor=SLATE, linewidth=0.6,
             label=f"Dec 20 Baseline: 127/128 ({c128['baseline_total_s']/60:.1f} min)", zorder=3)
    ax2.barh(y2 + h / 2, live_s, height=h, color=BLUE,
             label=f"Live 5090-dec22-sam + pi hygiene: 128/128 ({c128['live_total_s']/60:.1f} min · 1.52×)", zorder=3)

    for i, (b, l) in enumerate(zip(base_s, live_s)):
        sp = b / l
        x_pos = max(b, l) + 12
        col = TEAL if sp >= 1.2 else (TEXT if sp >= 0.95 else AMBER)
        ax2.text(x_pos, i, f"{sp:.2f}×", va="center", ha="left", fontsize=8, fontweight="bold", color=col)

    ax2.set_yticks(y2)
    ax2.set_yticklabels(tnames, fontsize=8)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 830)
    ax2.set_xlabel("End-to-end task wall time in seconds (lower is better)", fontsize=9.2, fontweight="bold")
    ax2.set_title("128-Test pi Coding Run (294.5 tok/s · 98.8% Prefix Hit)", fontsize=10.5, fontweight="bold", pad=34)
    ax2.legend(frameon=True, facecolor=BG, edgecolor=BORDER, fontsize=7.6,
               loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=1)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="x", alpha=0.9, zorder=0)
    ax2.set_axisbelow(True)

    # Panel 3: End-to-end suite results through Dec 30
    runs = DATA["dec30_kestrel_rsi_c13_pr7"]["coding_gauntlet_128"]
    run_labels = [run["stage"].replace(" (live default)", "") for run in runs]
    run_labels[-2] += "\nBit-exact lossless"
    run_labels[-1] += "\n#5179 (0.05/0.05)"
    run_colors = {"lossless": TEAL, "pr_5179": PURPLE}
    bars = ax3.barh(run_labels, [run["wall_time_s"] for run in runs], height=0.56,
                    color=[run_colors.get(run.get("routing"), SLATE) for run in runs], zorder=3)
    captions = []
    for run in runs:
        minutes, seconds = divmod(run["wall_time_s"], 60)
        captions.append(f"{int(minutes)}:{seconds:04.1f} · {run['passed']}/128")
    ax3.bar_label(bars, labels=captions, padding=5, fontsize=8, color=TEXT)
    ax3.invert_yaxis()
    ax3.set_xlim(0, 2670)
    ax3.tick_params(axis="y", labelsize=8)
    ax3.set_xlabel("Suite wall time in seconds (lower is better)", fontsize=9.2, fontweight="bold")
    ax3.set_title("128-Test NemoChonk Runs Through Dec 30", fontsize=10.5, fontweight="bold", pad=10)
    ax3.spines["top"].set_visible(False)
    ax3.spines["right"].set_visible(False)
    ax3.grid(axis="x", alpha=0.9, zorder=0)
    ax3.set_axisbelow(True)

    fig.suptitle("NemoChonk 95B Coding Runs on RTX 5090 (Stock 575 W)",
                 fontsize=12.6, fontweight="bold", y=0.98)
    fig.text(0.5, 0.01,
             "Dec 22 SAM parity: 12,987/12,987 fixed tokens and 0.0 max sampled logprob difference. "
             "The suite progression includes the Dec 22 serial run and later four-slot runs.",
             ha="center", fontsize=8, color=MUTED)
    plt.tight_layout(rect=[0, 0.04, 1, 0.94])
    fig.savefig(ASSETS / "sam-and-128-coding-bench.png", dpi=220)
    plt.close(fig)


if __name__ == "__main__":
    make_speedup_chart()
    make_limits_chart()
    make_quality_chart()
    make_sam_coding_chart()
    print("Generated charts in", ASSETS)
