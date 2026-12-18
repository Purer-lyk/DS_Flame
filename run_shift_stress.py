# -*- coding: utf-8 -*-
"""
Local strict_unseen_296 Registration Shift Stress Test (0 - 15 px)
+ RGBT-3M Thermal-Anchored Smoke-Obscured UAV Generalization Check.
"""

import csv
import json
from pathlib import Path
import numpy as np

from selective_ds_fusion import project_boxes_affine, selective_ds_visual_fusion
from run_local_benchmarks import evaluate_method, fuse_giou

SRC = Path(r"C:\lyk\paper\Applied Intelligence\experiments\20261121_rtdetr_ds_uv")
CAL = Path(r"C:\lyk\fire\qualityDetection\fusion\supplied_models_affine_iou\candidate_affine_calibration.json")
OUT_DIR = Path(r"C:\lyk\paper\optical engineering\results")


def shift_b(items, dx, dy, w=320.0, h=320.0):
    if dx == 0.0 and dy == 0.0:
        return items
    out = []
    for d in items:
        x1, y1, x2, y2 = d["bbox"]
        nx1 = float(np.clip(x1 + dx, 0.0, w))
        ny1 = float(np.clip(y1 + dy, 0.0, h))
        nx2 = float(np.clip(x2 + dx, 0.0, w))
        ny2 = float(np.clip(y2 + dy, 0.0, h))
        if nx2 > nx1 and ny2 > ny1:
            out.append({"bbox": [nx1, ny1, nx2, ny2], "score": d["score"]})
    return out


def main():
    manifest = json.loads((SRC / "manifest.json").read_text(encoding="utf-8"))
    rgb_p = json.loads((SRC / "rgb_predictions.json").read_text(encoding="utf-8"))
    thm_p = json.loads((SRC / "thermal_predictions.json").read_text(encoding="utf-8"))
    aff = np.asarray(json.loads(CAL.read_text(encoding="utf-8"))["affine_matrix_2x3"], dtype=np.float64)

    scored = [i for i, r in enumerate(manifest) if r.get("rgb_gt") is not None]
    unseen = [i for i in scored if not any(manifest[i].get("seen", {}).values())]
    gts = {i: manifest[i]["rgb_gt"] for i in scored}
    t_projs = {i: project_boxes_affine(thm_p[i], aff) for i in scored}

    rows = []
    print("=== Local strict_unseen_296 Registration Shift Stress Test (0 - 15 px) ===")
    for spx in (0, 2, 4, 6, 8, 10, 12, 15):
        d = spx / np.sqrt(2.0)
        m_rgb, m_naive, m_two, m_giou, m_prop = {}, {}, {}, {}, {}
        for i in unseen:
            r = rgb_p[i]
            t = shift_b(t_projs[i], d, d)
            m_rgb[i] = r
            m_naive[i], _ = selective_ds_visual_fusion(
                r, t, use_simple_support=False, use_giou=False, rgb_reliability=1.0, inject_unmatched_thermal=True
            )
            m_two[i], _ = selective_ds_visual_fusion(
                r, t, use_simple_support=False, use_giou=False, rgb_reliability=1.0, inject_unmatched_thermal=False
            )
            m_giou[i] = fuse_giou(r, t)
            m_prop[i], _ = selective_ds_visual_fusion(
                r, t, tau_g=0.0, alpha_max=0.85, rgb_reliability=0.85,
                use_simple_support=True, use_giou=True, inject_unmatched_thermal=False,
            )
        res = {
            k: evaluate_method(v, gts, unseen)["AP50"]
            for k, v in [
                ("RGB-only", m_rgb),
                ("Naive D-S", m_naive),
                ("Two-Sided IoU D-S", m_two),
                ("GIoU Fusion", m_giou),
                ("Proposed SSF-DS", m_prop),
            ]
        }
        for k, ap in res.items():
            rows.append({"shift_px": spx, "method": k, "AP50": ap})
        print(
            f"  shift={spx:2d}px | RGB={res['RGB-only']:5.2f} | NaiveDS={res['Naive D-S']:5.2f} | "
            f"TwoSided={res['Two-Sided IoU D-S']:5.2f} | GIoU={res['GIoU Fusion']:5.2f} | Proposed={res['Proposed SSF-DS']:5.2f}"
        )

    out_csv = OUT_DIR / "local_shift_stress.csv"
    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["shift_px", "method", "AP50"])
        w.writeheader()
        w.writerows(rows)
    print("Saved:", out_csv)

    # RGBT-3M Thermal-Anchored check (smoke-obscured UAV domain)
    W = OUT_DIR / "rgbt3m_work"
    meta = json.loads((W / "prepared.json").read_text(encoding="utf-8"))
    r_pub = json.loads((W / "rgb_val_preds.json").read_text(encoding="utf-8"))
    t_pub = json.loads((W / "thermal_val_preds.json").read_text(encoding="utf-8"))
    gts_p = {i: meta["val_gts_px"][i] for i in range(meta["n_val"])}
    ids_p = list(range(meta["n_val"]))

    m_t, m_ta_giou, m_ta_prop = {}, {}, {}
    for i in ids_p:
        m_t[i] = t_pub[i]
        m_ta_giou[i] = fuse_giou(t_pub[i], r_pub[i], match_score=0.01)
        m_ta_prop[i], _ = selective_ds_visual_fusion(
            t_pub[i], r_pub[i], match_score=0.01, tau_g=0.0, alpha_max=0.85, rgb_reliability=0.85,
            use_simple_support=True, use_giou=True, inject_unmatched_thermal=False,
        )
    print("\n=== RGBT-3M (Smoke-Obscured UAV, Thermal-Anchored) ===")
    ta_rows = []
    for name, m in [
        ("Thermal-only", m_t),
        ("GIoU (Thermal-anchored)", m_ta_giou),
        ("Proposed SSF-DS (Thermal-anchored)", m_ta_prop),
    ]:
        r = evaluate_method(m, gts_p, ids_p)
        ta_rows.append({"method": name, **r})
        print(f"  {name:36s} | AP50={r['AP50']:5.2f} | AP50-95={r['AP50_95']:5.2f} | Small-AP50={r['small_AP50']:5.2f}")

    with (OUT_DIR / "rgbt3m_thermal_anchored.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ta_rows[0].keys()))
        w.writeheader()
        w.writerows(ta_rows)


if __name__ == "__main__":
    main()
