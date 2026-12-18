# -*- coding: utf-8 -*-
"""
Task 6: Generate all 300 dpi Optical Engineering publication-grade figures
and copy clean original hardware/calibration/association visuals (READ-ONLY)
into C:\\lyk\\paper\\optical engineering\\figures\\.
"""

import csv
import json
import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# Read-only source image directory
SRC_IMG = Path(r"C:\lyk\paper\Applied Intelligence\Manuscript\images")
RES_DIR = Path(r"C:\lyk\paper\optical engineering\results")
FIG_DIR = Path(r"C:\lyk\paper\optical engineering\figures")

# Global SPIE / Optical Engineering publication styling
plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 10,
    "axes.titlesize": 10.5,
    "axes.labelsize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 8.5,
    "axes.linewidth": 0.9,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})


def copy_clean_originals():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    mapping = {
        "Figure1.png": "Fig1_hardware.png",
        "Figure2.png": "Fig2_workflow.png",
        "Figure5.png": "Fig5_sensing_samples.png",
        "Figure7.png": "Fig3_calibration_pairs.png",
        "Figure9.png": "Fig4_calibration_overlay.png",
        "Figure11.png": "Fig6_mixed_hot_object.png",
        "Figure12.png": "Fig7_mixed_imitation.png",
    }
    for src_name, dst_name in mapping.items():
        shutil.copy2(SRC_IMG / src_name, FIG_DIR / dst_name)
    print(f"Copied {len(mapping)} clean original figures to {FIG_DIR}")


def plot_fig8_benchmarks():
    """Grouped bar chart across all_372, strict_unseen_296, May 23, and Aug 8."""
    rows = list(csv.DictReader((RES_DIR / "local_benchmarks.csv").open(encoding="utf-8-sig")))
    data = {(r["subset"], r["method"]): float(r["AP50"]) for r in rows}

    subsets = [
        ("all_372", "All Labeled\n(n = 372)"),
        ("strict_unseen_296", "Strict Unseen\n(n = 296)"),
        ("2026_05_23_74", "May 23 (Shifted)\n(n = 74)"),
        ("2026_08_08_298", "Aug 8 (Aligned)\n(n = 298)"),
    ]
    methods = [
        ("RGB-only", "RGB-only", "#6c757d"),
        ("Naive D-S (with unmatched thermal)", "Naive D–S", "#d62728"),
        ("Selective D-S (two-sided, IoU)", "Two-Sided IoU D–S", "#ff7f0e"),
        ("Weighted Average", "Weighted Avg.", "#9467bd"),
        ("GIoU Decision Fusion", "GIoU Fusion (Sun 2025)", "#2ca02c"),
        ("Proposed Selective SSF-DS (RGB+Thermal)", "Proposed SSF-DS (RT)", "#1f77b4"),
        ("Proposed Selective SSF-DS + UV", "Proposed SSF-DS (+UV)", "#0b3d91"),
    ]

    x = np.arange(len(subsets))
    n_m = len(methods)
    width = 0.115

    fig, ax = plt.subplots(figsize=(9.2, 4.4))
    for idx, (m_key, m_lbl, color) in enumerate(methods):
        vals = [data[(s_key, m_key)] for s_key, _ in subsets]
        offset = (idx - (n_m - 1) / 2.0) * width
        bars = ax.bar(x + offset, vals, width=width * 0.92, label=m_lbl, color=color, edgecolor="black", linewidth=0.4)
        for bar, v in zip(bars, vals):
            if m_key in ("RGB-only", "Naive D-S (with unmatched thermal)", "GIoU Decision Fusion", "Proposed Selective SSF-DS + UV"):
                ax.text(
                    bar.get_x() + bar.get_width() / 2.0,
                    v + 1.0,
                    f"{v:.1f}",
                    ha="center",
                    va="bottom",
                    fontsize=7.2,
                    rotation=90,
                    fontweight="bold" if "Proposed" in m_key else "normal",
                )

    ax.set_ylabel("Detection AP50 (%)")
    ax.set_xticks(x)
    ax.set_xticklabels([lbl for _, lbl in subsets])
    ax.set_ylim(0, 99)
    ax.grid(axis="y", linestyle="--", alpha=0.45, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.19), frameon=False, fontsize=8.3)
    fig.tight_layout()
    out = FIG_DIR / "Fig8_benchmark_comparison.png"
    fig.savefig(out)
    plt.close(fig)
    print("Saved:", out)


def plot_fig9_shift_and_calibration():
    """Two-panel figure: (a) 0-15 px registration shift stress test; (b) 7-pt calibration LOO error."""
    shift_rows = list(csv.DictReader((RES_DIR / "local_shift_stress.csv").open(encoding="utf-8-sig")))
    cal = json.loads((RES_DIR / "calibration_audit.json").read_text(encoding="utf-8"))["calibration_7pt"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.4, 3.8))

    # Panel (a): shift stress test
    styles = [
        ("Proposed SSF-DS", "Proposed SSF-DS (RT)", "#1f77b4", "o", "-", 2.2),
        ("GIoU Fusion", "GIoU Fusion (Sun 2025)", "#2ca02c", "s", "--", 1.8),
        ("Two-Sided IoU D-S", "Two-Sided IoU D–S", "#ff7f0e", "^", "-.", 1.7),
        ("Naive D-S", "Naive D–S (unmatched inj.)", "#d62728", "v", ":", 1.8),
        ("RGB-only", "RGB-only baseline", "#555555", None, "--", 1.4),
    ]
    for m_key, lbl, col, mk, ls, lw in styles:
        sub = [r for r in shift_rows if r["method"] == m_key]
        xs = [float(r["shift_px"]) for r in sub]
        ys = [float(r["AP50"]) for r in sub]
        ax1.plot(xs, ys, label=lbl, color=col, marker=mk, linestyle=ls, linewidth=lw, markersize=5)

    ax1.axvline(2.48, color="#888888", linestyle=":", linewidth=1.1)
    ax1.text(2.75, 83.4, r"$\sigma_{\mathrm{reg}}=2.48$ px", fontsize=8.2, color="#444444")
    ax1.set_xlabel("Injected Registration Shift (pixels)")
    ax1.set_ylabel("AP50 on Strict Unseen Set (%)")
    ax1.set_title("(a) Registration Shift Stress Test (n = 296)")
    ax1.set_xlim(-0.5, 15.5)
    ax1.set_ylim(47, 86)
    ax1.grid(True, linestyle="--", alpha=0.4)
    ax1.legend(loc="lower left", frameon=True, framealpha=0.92, fontsize=7.8)

    # Panel (b): 7-point calibration fit vs LOO errors (6-DoF Affine vs 8-DoF Homography)
    pts = np.arange(1, 8)
    aff_loo = cal["lsq_affine"]["loo_errors_px"]
    hom_loo = cal["lsq_homography"]["loo_errors_px"]
    w = 0.36
    ax2.bar(pts - w / 2, aff_loo, width=w, label=f"6-DoF Affine (LOO RMSE = {cal['lsq_affine']['loo_rmse_px']:.2f} px)", color="#1f77b4", edgecolor="black", linewidth=0.5)
    ax2.bar(pts + w / 2, hom_loo, width=w, label=f"8-DoF Homography (LOO RMSE = {cal['lsq_homography']['loo_rmse_px']:.2f} px)", color="#ff7f0e", edgecolor="black", linewidth=0.5)
    ax2.set_xlabel("Calibration Correspondence Pair Index")
    ax2.set_ylabel("Leave-One-Out Reprojection Error (px)")
    ax2.set_title("(b) 7-Point Calibration Generalization Error")
    ax2.set_xticks(pts)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.legend(loc="upper right", frameon=True, framealpha=0.92, fontsize=7.8)

    for ax in (ax1, ax2):
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.tight_layout()
    out = FIG_DIR / "Fig9_shift_stress_test.png"
    fig.savefig(out)
    plt.close(fig)
    print("Saved:", out)


def plot_fig10_sensitivity():
    """4-panel hyperparameter sensitivity plot."""
    rows = list(csv.DictReader((RES_DIR / "sensitivity.csv").open(encoding="utf-8-sig")))
    params = [
        ("tau_g", r"(a) GIoU Match Threshold $\tau_g$", r"$\tau_g$"),
        ("alpha_max", r"(b) Thermal Discount Ceiling $\alpha_{\max}$", r"$\alpha_{\max}$"),
        ("d_R", r"(c) RGB Reliability $d_R$", r"$d_R$"),
        ("rho_UV", r"(d) UV Scene Evidence $\rho$", r"$\rho$"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(8.8, 5.6))
    for ax, (pkey, title, xlabel) in zip(axes.flat, params):
        sub = [r for r in rows if r["parameter"] == pkey]
        xs = [float(r["value"]) for r in sub]
        y_all = [float(r["AP50_all_372"]) for r in sub]
        y_uns = [float(r["AP50_strict_unseen_296"]) for r in sub]
        ax.plot(xs, y_uns, "-o", color="#1f77b4", linewidth=1.9, markersize=5, label="Strict Unseen (n = 296)")
        ax.plot(xs, y_all, "--s", color="#d62728", linewidth=1.7, markersize=4.5, label="All Labeled (n = 372)")
        ax.axhline(53.16, color="#666666", linestyle=":", linewidth=1.1, label="RGB-only (53.2%)")
        ax.set_title(title)
        ax.set_xlabel(xlabel)
        ax.set_ylabel("AP50 (%)")
        ax.set_ylim(50, 90)
        ax.grid(True, linestyle="--", alpha=0.4)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        if pkey == "tau_g":
            ax.legend(loc="lower right", frameon=True, framealpha=0.9, fontsize=7.8)

    fig.tight_layout()
    out = FIG_DIR / "Fig10_sensitivity.png"
    fig.savefig(out)
    plt.close(fig)
    print("Saved:", out)


def plot_fig11_controlled_sim():
    """4-panel controlled mechanism simulation (200 frames, seed=42, exact formula)."""
    rows = list(csv.DictReader((RES_DIR / "controlled_simulation.csv").open(encoding="utf-8-sig")))
    t = [int(r["frame"]) for r in rows]

    panels = [
        ("unw", "(a) Unweighted D–S (Disjoint, GIoU < 0)"),
        ("pcr", "(b) Unweighted D–S + PCR5 (Disjoint, GIoU < 0)"),
        ("disj", "(c) Proposed SSF-DS (Disjoint, w = 0)"),
        ("ov", "(d) Proposed SSF-DS (Overlapping, GIoU = 0.40)"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(8.8, 5.4), sharex=True, sharey=True)
    for ax, (prefix, title) in zip(axes.flat, panels):
        f_vals = [float(r[f"{prefix}_F"]) for r in rows]
        n_vals = [float(r[f"{prefix}_N"]) for r in rows]
        u_vals = [float(r[f"{prefix}_U"]) for r in rows]
        ax.plot(t, f_vals, color="#d62728", linewidth=1.4, label=r"$m(F)$ (Fire)")
        ax.plot(t, n_vals, color="#1f77b4", linewidth=1.2, linestyle="--", label=r"$m(N)$ (Non-Fire)")
        ax.plot(t, u_vals, color="#2ca02c", linewidth=1.2, linestyle=":", label=r"$m(\Theta)$ (Uncertainty)")
        ax.set_title(title)
        ax.set_ylim(-0.03, 1.03)
        ax.grid(True, linestyle="--", alpha=0.35)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    axes[0, 0].legend(loc="upper right", frameon=True, framealpha=0.9, fontsize=8.0)
    axes[1, 0].set_xlabel("Simulated Frame Index")
    axes[1, 1].set_xlabel("Simulated Frame Index")
    axes[0, 0].set_ylabel("Belief Mass")
    axes[1, 0].set_ylabel("Belief Mass")

    fig.tight_layout()
    out = FIG_DIR / "Fig11_controlled_simulation.png"
    fig.savefig(out)
    plt.close(fig)
    print("Saved:", out)


if __name__ == "__main__":
    copy_clean_originals()
    plot_fig8_benchmarks()
    plot_fig9_shift_and_calibration()
    plot_fig10_sensitivity()
    plot_fig11_controlled_sim()
    print("ALL FIGURES GENERATED SUCCESSFULLY!")
