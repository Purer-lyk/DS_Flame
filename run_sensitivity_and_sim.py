# -*- coding: utf-8 -*-
"""
Task 5:
1. Hyperparameter Sensitivity Analysis on strict_unseen_296 & all_372:
   - GIoU matching threshold tau_g in [-0.3, -0.2, -0.1, 0.0, 0.1, 0.2, 0.3]
   - Thermal discount ceiling alpha_max in [0.2, 0.4, 0.6, 0.75, 0.85, 0.95]
   - RGB reliability d_R in [0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.00]
   - UV scene evidence strength rho in [0.1, 0.3, 0.5, 0.7, 0.9]
2. Controlled Mechanism Simulation (replaces legacy unverified bpa_test Fig. 10):
   - Uses the EXACT functions from selective_ds_fusion.py with fixed random seed (42),
     shared input sequence across all methods, saving full input/output trajectories.

Strictly READ-ONLY on Applied Intelligence; all outputs written under
C:\\lyk\\paper\\optical engineering\\results\\.
"""

import csv
import json
from pathlib import Path

import numpy as np

from run_local_benchmarks import fast_ap_from_cache, precompute_frame_matches
from selective_ds_fusion import (
    ds_combine,
    make_bpa,
    make_simple_support_bpa,
    project_boxes_affine,
    selective_ds_visual_fusion,
    uv_scene_modulate,
)

SRC_DIR = Path(r"C:\lyk\paper\Applied Intelligence\experiments\20261121_rtdetr_ds_uv")
CAL_PATH = Path(r"C:\lyk\fire\qualityDetection\fusion\supplied_models_affine_iou\candidate_affine_calibration.json")
OUT_DIR = Path(r"C:\lyk\paper\optical engineering\results")


def run_sensitivity():
    manifest = json.loads((SRC_DIR / "manifest.json").read_text(encoding="utf-8"))
    rgb_p = json.loads((SRC_DIR / "rgb_predictions.json").read_text(encoding="utf-8"))
    thm_p = json.loads((SRC_DIR / "thermal_predictions.json").read_text(encoding="utf-8"))
    aff = np.asarray(json.loads(CAL_PATH.read_text(encoding="utf-8"))["affine_matrix_2x3"], dtype=np.float64)

    scored = [i for i, r in enumerate(manifest) if r.get("rgb_gt") is not None]
    unseen = [i for i in scored if not any(manifest[i].get("seen", {}).values())]
    gts = {i: manifest[i]["rgb_gt"] for i in scored}
    t_projs = {i: project_boxes_affine(thm_p[i], aff) for i in scored}

    rows = []

    def eval_cfg(param_name, param_val, tau_g=0.0, alpha_max=0.85, d_r=0.85, rho=None):
        preds = {}
        for i in scored:
            out, _ = selective_ds_visual_fusion(
                rgb_p[i], t_projs[i],
                tau_g=tau_g, alpha_max=alpha_max, rgb_reliability=d_r,
                use_simple_support=True, use_giou=True, inject_unmatched_thermal=False,
            )
            if rho is not None:
                out, _, _ = uv_scene_modulate(out, int(manifest[i]["uv"]), rho=rho)
            preds[i] = out
        cache = precompute_frame_matches(preds, gts, scored, 0.50)
        ap_all = round(fast_ap_from_cache(cache, scored) * 100.0, 2)
        ap_unseen = round(fast_ap_from_cache(cache, unseen) * 100.0, 2)
        rows.append({
            "parameter": param_name,
            "value": param_val,
            "AP50_all_372": ap_all,
            "AP50_strict_unseen_296": ap_unseen,
        })
        print(f"  {param_name:10s} = {param_val:5.2f} -> all_372={ap_all:6.2f}% | unseen_296={ap_unseen:6.2f}%")

    print("=== Parameter Sensitivity Analysis ===")
    for tg in (-0.3, -0.2, -0.1, 0.0, 0.1, 0.2, 0.3):
        eval_cfg("tau_g", tg, tau_g=tg)
    for am in (0.20, 0.40, 0.60, 0.75, 0.85, 0.95):
        eval_cfg("alpha_max", am, alpha_max=am)
    for dr in (0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.00):
        eval_cfg("d_R", dr, d_r=dr)
    for rh in (0.10, 0.30, 0.50, 0.70, 0.90):
        eval_cfg("rho_UV", rh, rho=rh)

    out_csv = OUT_DIR / "sensitivity.csv"
    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("Saved:", out_csv)


def run_controlled_simulation():
    """
    Controlled Mechanism Simulation (200 frames, fixed seed=42) comparing:
    (a) Unweighted D-S on disjoint detections (GIoU < 0, IoU = 0) -> false-alarm inflation
    (b) Unweighted D-S + PCR5 on disjoint detections -> false-alarm inflation persists
    (c) Proposed Selective SSF-DS on disjoint detections (w = 0) -> leaves RGB unchanged
    (d) Proposed Selective SSF-DS on spatially overlapping detections (GIoU = 0.40) -> clean corroboration
    """
    rng = np.random.default_rng(42)
    T = 200
    # Simulate an ambiguous RGB candidate (e.g., weak visual imitation or low-contrast flame, c_R ~ 0.35)
    # and a strong thermal hotspot (c_T ~ 0.85 with realistic sensor flicker)
    t_idx = np.arange(T)
    c_r_seq = np.clip(0.32 + 0.06 * np.sin(t_idx / 12.0) + rng.normal(0, 0.03, T), 0.10, 0.60)
    c_t_seq = np.clip(0.84 + 0.05 * np.cos(t_idx / 15.0) + rng.normal(0, 0.03, T), 0.60, 0.98)

    sim_rows = []
    for k in range(T):
        cr = float(c_r_seq[k])
        ct = float(c_t_seq[k])
        m_r = make_bpa(cr, 0.85)

        # (a) Unweighted D-S (ignores spatial correspondence, full thermal weight w=0.85)
        m_t_full = make_bpa(ct, 0.85)
        m_unw, _ = ds_combine(m_r, m_t_full)

        # (b) Unweighted D-S + PCR5 (ignores spatial correspondence)
        f1, n1, u1 = m_r
        f2, n2, u2 = m_t_full
        f_pcr = (f1 * f2 + f1 * u2 + u1 * f2) + (f1 * f1 * n2 / max(1e-12, f1 + n2)) + (f2 * f2 * n1 / max(1e-12, f2 + n1))
        n_pcr = (n1 * n2 + n1 * u2 + u1 * n2) + (n1 * n1 * f2 / max(1e-12, n1 + f2)) + (n2 * n2 * f1 / max(1e-12, n2 + f1))
        u_pcr = u1 * u2

        # (c) Proposed Selective SSF-DS, disjoint (GIoU < 0 -> w = 0)
        m_t_zero = make_simple_support_bpa(ct, 0.0)
        m_disj, _ = ds_combine(m_r, m_t_zero)

        # (d) Proposed Selective SSF-DS, spatially consistent (GIoU = 0.40 -> w = 0.85 * 0.70 = 0.595)
        w_ov = 0.85 * ((0.40 + 1.0) / 2.0)
        m_t_ov = make_simple_support_bpa(ct, w_ov)
        m_ov, _ = ds_combine(m_r, m_t_ov)

        sim_rows.append({
            "frame": k,
            "c_R": round(cr, 4),
            "c_T": round(ct, 4),
            "unw_F": round(m_unw[0], 4), "unw_N": round(m_unw[1], 4), "unw_U": round(m_unw[2], 4),
            "pcr_F": round(f_pcr, 4), "pcr_N": round(n_pcr, 4), "pcr_U": round(u_pcr, 4),
            "disj_F": round(m_disj[0], 4), "disj_N": round(m_disj[1], 4), "disj_U": round(m_disj[2], 4),
            "ov_F": round(m_ov[0], 4), "ov_N": round(m_ov[1], 4), "ov_U": round(m_ov[2], 4),
        })

    out_sim = OUT_DIR / "controlled_simulation.csv"
    with out_sim.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(sim_rows[0].keys()))
        w.writeheader()
        w.writerows(sim_rows)
    print(f"Saved controlled simulation ({T} frames): {out_sim}")
    print(f"  Mean Fire mass: Unweighted D-S={np.mean([r['unw_F'] for r in sim_rows]):.3f}, "
          f"PCR5={np.mean([r['pcr_F'] for r in sim_rows]):.3f}, "
          f"Proposed(disjoint)={np.mean([r['disj_F'] for r in sim_rows]):.3f}, "
          f"Proposed(GIoU=0.40)={np.mean([r['ov_F'] for r in sim_rows]):.3f}")


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    run_sensitivity()
    run_controlled_simulation()
