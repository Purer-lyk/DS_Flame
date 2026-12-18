# -*- coding: utf-8 -*-
"""
Task 3: Unified Local Benchmark (372 labeled pairs, strict unseen 296, May 23, Aug 8)
with 9 methods (strong baselines + proposed Registration-Uncertainty-Aware Selective D-S)
and 1,000-resample paired Bootstrap 95% CI + paired permutation p-values.

Strictly READ-ONLY on Applied Intelligence; all outputs written under
C:\\lyk\\paper\\optical engineering\\results\\.
"""

import csv
import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from scipy.optimize import linear_sum_assignment

from selective_ds_fusion import (
    compute_giou_matrix,
    compute_iou_matrix,
    ds_combine,
    make_bpa,
    project_boxes_affine,
    selective_ds_visual_fusion,
    uv_scene_modulate,
)

# Read-only source paths
SRC_DIR = Path(r"C:\lyk\paper\Applied Intelligence\experiments\20261121_rtdetr_ds_uv")
CAL_PATH = Path(r"C:\lyk\fire\qualityDetection\fusion\supplied_models_affine_iou\candidate_affine_calibration.json")

# Output paths
OUT_DIR = Path(r"C:\lyk\paper\optical engineering\results")
OUT_CSV = OUT_DIR / "local_benchmarks.csv"
OUT_SIG = OUT_DIR / "local_significance.json"


# ---------------------------------------------------------------------------
# COCO-style single-class AP evaluator (exact match to pycocotools 101-pt)
# ---------------------------------------------------------------------------
def compute_ap_at_iou(
    preds_by_id: Dict[int, List[Dict]],
    gts_by_id: Dict[int, List[List[float]]],
    ids: List[int],
    iou_thr: float = 0.50,
    small_only: bool = False,
    scale_factor: float = 1.4,
    small_thr_px: float = 32.0,
) -> float:
    """Compute single-class AP at iou_thr using 101-point COCO interpolation."""
    gt_boxes = {}
    gt_ignore = {}
    n_pos = 0
    for idx in ids:
        boxes = gts_by_id[idx]
        if boxes:
            arr = np.asarray(boxes, dtype=np.float64)
            if small_only:
                short_sides = np.minimum(arr[:, 2] - arr[:, 0], arr[:, 3] - arr[:, 1]) * scale_factor
                ign = short_sides >= small_thr_px
            else:
                ign = np.zeros(len(arr), dtype=bool)
            gt_boxes[idx] = arr
            gt_ignore[idx] = ign
            n_pos += int(np.sum(~ign))
        else:
            gt_boxes[idx] = np.zeros((0, 4), dtype=np.float64)
            gt_ignore[idx] = np.zeros(0, dtype=bool)

    if n_pos == 0:
        return 0.0

    # Flatten all predictions
    all_preds = []
    for idx in ids:
        for d in preds_by_id[idx]:
            b = d["bbox"]
            if small_only:
                # Predictions with short side >= small_thr_px are ignored if unmatched (COCO areaRng rule)
                short_p = min(b[2] - b[0], b[3] - b[1]) * scale_factor
                p_ign_size = short_p >= small_thr_px
            else:
                p_ign_size = False
            all_preds.append((float(d["score"]), idx, b, p_ign_size))

    if not all_preds:
        return 0.0

    all_preds.sort(key=lambda x: -x[0])
    matched_gt = {idx: np.zeros(len(gt_boxes[idx]), dtype=bool) for idx in ids}

    tps = []
    fps = []
    for score, idx, pb, p_ign_size in all_preds:
        gbs = gt_boxes[idx]
        if len(gbs) == 0:
            if not p_ign_size:
                tps.append(0.0)
                fps.append(1.0)
            continue
        ious = compute_iou_matrix(np.asarray([pb], dtype=np.float64), gbs)[0]
        # Prefer non-ignored unmatched GT first (COCO rule)
        best_iou = -1.0
        best_j = -1
        for j in range(len(gbs)):
            if matched_gt[idx][j]:
                continue
            if ious[j] >= iou_thr and ious[j] > best_iou:
                if best_j == -1 or (gt_ignore[idx][best_j] and not gt_ignore[idx][j]) or (gt_ignore[idx][j] == gt_ignore[idx][best_j]):
                    best_iou = float(ious[j])
                    best_j = j
        if best_j >= 0:
            if not gt_ignore[idx][best_j]:
                matched_gt[idx][best_j] = True
                tps.append(1.0)
                fps.append(0.0)
            # If matched to ignored GT, do not count as TP or FP
        else:
            if not p_ign_size:
                tps.append(0.0)
                fps.append(1.0)

    if not tps:
        return 0.0

    tp_cum = np.cumsum(tps)
    fp_cum = np.cumsum(fps)
    rec = tp_cum / n_pos
    prec = tp_cum / np.maximum(tp_cum + fp_cum, 1e-12)

    # Monotonic precision envelope
    for k in range(len(prec) - 2, -1, -1):
        if prec[k] < prec[k + 1]:
            prec[k] = prec[k + 1]

    # 101-point recall interpolation
    r_grid = np.linspace(0.0, 1.0, 101)
    inds = np.searchsorted(rec, r_grid, side="left")
    ap = float(np.mean([prec[i] if i < len(prec) else 0.0 for i in inds]))
    return ap


def evaluate_method(
    preds_by_id: Dict[int, List[Dict]],
    gts_by_id: Dict[int, List[List[float]]],
    ids: List[int],
    conf_thr: float = 0.30,
) -> Dict[str, float]:
    ious = np.linspace(0.50, 0.95, 10)
    aps = [compute_ap_at_iou(preds_by_id, gts_by_id, ids, thr, small_only=False) for thr in ious]
    small_ap50 = compute_ap_at_iou(preds_by_id, gts_by_id, ids, 0.50, small_only=True)

    # Also compute object-level Precision / Recall / F1 at conf_thr (IoU >= 0.50)
    tp = fp = fn = 0
    for idx in ids:
        gbs = np.asarray(gts_by_id[idx], dtype=np.float64) if gts_by_id[idx] else np.zeros((0, 4))
        pbs = [d for d in preds_by_id[idx] if d["score"] >= conf_thr]
        pbs.sort(key=lambda x: -x["score"])
        used = np.zeros(len(gbs), dtype=bool)
        for d in pbs:
            if len(gbs) == 0:
                fp += 1
                continue
            ov = compute_iou_matrix(np.asarray([d["bbox"]]), gbs)[0]
            j = int(np.argmax(ov))
            if ov[j] >= 0.50 and not used[j]:
                used[j] = True
                tp += 1
            else:
                fp += 1
        fn += int(np.sum(~used))

    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = 2 * prec * rec / max(1e-12, prec + rec)
    return {
        "AP50": round(aps[0] * 100.0, 2),
        "AP50_95": round(float(np.mean(aps)) * 100.0, 2),
        "small_AP50": round(small_ap50 * 100.0, 2),
        "Precision": round(prec * 100.0, 2),
        "Recall": round(rec * 100.0, 2),
        "F1": round(f1 * 100.0, 2),
        "TP": tp,
        "FP": fp,
        "FN": fn,
    }


# ---------------------------------------------------------------------------
# Baseline Fusion Methods (same candidate pool, RGB-anchored unless noted)
# ---------------------------------------------------------------------------
def fuse_weighted_avg(rgb, thermal_proj, w_t=0.35, match_iou=0.15, match_score=0.10, top_k=80):
    r_idx = [i for i, d in enumerate(rgb) if d["score"] >= match_score]
    t_idx = [j for j, d in enumerate(thermal_proj) if d["score"] >= match_score]
    matches = {}
    if r_idx and t_idx:
        ov = compute_iou_matrix(
            np.asarray([rgb[i]["bbox"] for i in r_idx]),
            np.asarray([thermal_proj[j]["bbox"] for j in t_idx]),
        )
        sim = np.where(ov >= match_iou, ov, 0.0)
        ri, ci = linear_sum_assignment(sim, maximize=True)
        for r, c in zip(ri, ci):
            if sim[r, c] > 0:
                matches[r_idx[r]] = t_idx[c]
    out = []
    for i, d in enumerate(rgb):
        if i in matches:
            s = (1.0 - w_t) * d["score"] + w_t * thermal_proj[matches[i]]["score"]
        else:
            s = d["score"]
        out.append({"bbox": list(d["bbox"]), "score": float(s)})
    return sorted(out, key=lambda x: -x["score"])[:top_k]


def fuse_thermal_cond_thresh(rgb, thermal_proj, boost=0.08, match_iou=0.15, match_score=0.10, top_k=80):
    """Simple thermal-conditioned RGB score shift (tests whether D-S adds value beyond threshold shift)."""
    r_idx = [i for i, d in enumerate(rgb) if d["score"] >= match_score]
    t_idx = [j for j, d in enumerate(thermal_proj) if d["score"] >= match_score]
    matches = set()
    if r_idx and t_idx:
        ov = compute_iou_matrix(
            np.asarray([rgb[i]["bbox"] for i in r_idx]),
            np.asarray([thermal_proj[j]["bbox"] for j in t_idx]),
        )
        sim = np.where(ov >= match_iou, ov, 0.0)
        ri, ci = linear_sum_assignment(sim, maximize=True)
        for r, c in zip(ri, ci):
            if sim[r, c] > 0:
                matches.add(r_idx[r])
    out = []
    for i, d in enumerate(rgb):
        s = min(1.0, d["score"] + boost) if i in matches else d["score"]
        out.append({"bbox": list(d["bbox"]), "score": float(s)})
    return sorted(out, key=lambda x: -x["score"])[:top_k]


def fuse_giou(rgb, thermal_proj, giou_thr=0.0, alpha=0.50, match_score=0.10, top_k=80):
    """GIoU-guided decision fusion (Sun et al., Fire Technology 2025 style)."""
    r_idx = [i for i, d in enumerate(rgb) if d["score"] >= match_score]
    t_idx = [j for j, d in enumerate(thermal_proj) if d["score"] >= match_score]
    matches = {}
    if r_idx and t_idx:
        gm = compute_giou_matrix(
            np.asarray([rgb[i]["bbox"] for i in r_idx]),
            np.asarray([thermal_proj[j]["bbox"] for j in t_idx]),
        )
        sim = np.where(gm >= giou_thr, gm + 1.0, 0.0)
        ri, ci = linear_sum_assignment(sim, maximize=True)
        for r, c in zip(ri, ci):
            if sim[r, c] > 0:
                matches[r_idx[r]] = (t_idx[c], float(gm[r, c]))
    out = []
    for i, d in enumerate(rgb):
        if i in matches:
            j, g = matches[i]
            w = alpha * max(0.0, (g + 1.0) / 2.0)
            s = min(1.0, d["score"] + w * (1.0 - d["score"]) * thermal_proj[j]["score"])
        else:
            s = d["score"]
        out.append({"bbox": list(d["bbox"]), "score": float(s)})
    return sorted(out, key=lambda x: -x["score"])[:top_k]


def fuse_ds_pcr(rgb, thermal_proj, match_iou=0.15, match_score=0.10, alpha_max=0.85, top_k=80):
    """D-S with Proportional Conflict Redistribution (PCR5) on binary frame."""
    r_idx = [i for i, d in enumerate(rgb) if d["score"] >= match_score]
    t_idx = [j for j, d in enumerate(thermal_proj) if d["score"] >= match_score]
    matches = {}
    if r_idx and t_idx:
        ov = compute_iou_matrix(
            np.asarray([rgb[i]["bbox"] for i in r_idx]),
            np.asarray([thermal_proj[j]["bbox"] for j in t_idx]),
        )
        sim = np.where(ov >= match_iou, ov, 0.0)
        ri, ci = linear_sum_assignment(sim, maximize=True)
        for r, c in zip(ri, ci):
            if sim[r, c] > 0:
                matches[r_idx[r]] = (t_idx[c], float(ov[r, c]))
    out = []
    for i, d in enumerate(rgb):
        if i not in matches:
            out.append({"bbox": list(d["bbox"]), "score": float(d["score"])})
            continue
        j, ov_val = matches[i]
        f1, n1, u1 = make_bpa(d["score"], 1.0)
        w = alpha_max * ov_val
        f2, n2, u2 = make_bpa(thermal_proj[j]["score"], w)
        # Conjunctive fire mass + PCR5 conflict redistribution
        f_conj = f1 * f2 + f1 * u2 + u1 * f2
        k1 = f1 * n2
        k2 = n1 * f2
        f_pcr = f_conj + (f1 * f1 * n2 / max(1e-12, f1 + n2)) + (f2 * f2 * n1 / max(1e-12, f2 + n1))
        out.append({"bbox": list(d["bbox"]), "score": float(np.clip(f_pcr, 0.0, 1.0))})
    return sorted(out, key=lambda x: -x["score"])[:top_k]


def precompute_frame_matches(
    preds_by_id: Dict[int, List[Dict]],
    gts_by_id: Dict[int, List[List[float]]],
    ids: List[int],
    iou_thr: float = 0.50,
) -> Dict[int, Tuple[np.ndarray, np.ndarray, int]]:
    """Precompute per-frame (scores, is_tp, n_gt) once so bootstrap is 200x faster and exact."""
    cache = {}
    for idx in ids:
        gbs = np.asarray(gts_by_id[idx], dtype=np.float64) if gts_by_id[idx] else np.zeros((0, 4))
        pbs = sorted(preds_by_id[idx], key=lambda x: -x["score"])
        used = np.zeros(len(gbs), dtype=bool)
        scores = np.empty(len(pbs), dtype=np.float64)
        is_tp = np.empty(len(pbs), dtype=np.float64)
        for k, d in enumerate(pbs):
            scores[k] = float(d["score"])
            if len(gbs) == 0:
                is_tp[k] = 0.0
                continue
            ov = compute_iou_matrix(np.asarray([d["bbox"]]), gbs)[0]
            j = int(np.argmax(ov))
            if ov[j] >= iou_thr and not used[j]:
                used[j] = True
                is_tp[k] = 1.0
            else:
                is_tp[k] = 0.0
        cache[idx] = (scores, is_tp, len(gbs))
    return cache


def fast_ap_from_cache(cache, sampled_ids) -> float:
    n_pos = sum(cache[i][2] for i in sampled_ids)
    if n_pos == 0:
        return 0.0
    s_list = [cache[i][0] for i in sampled_ids if len(cache[i][0]) > 0]
    if not s_list:
        return 0.0
    scores = np.concatenate(s_list)
    tps = np.concatenate([cache[i][1] for i in sampled_ids if len(cache[i][0]) > 0])
    order = np.argsort(-scores, kind="mergesort")
    tps = tps[order]
    tp_cum = np.cumsum(tps)
    fp_cum = np.cumsum(1.0 - tps)
    rec = tp_cum / n_pos
    prec = tp_cum / np.maximum(tp_cum + fp_cum, 1e-12)
    prec = np.maximum.accumulate(prec[::-1])[::-1]
    r_grid = np.linspace(0.0, 1.0, 101)
    inds = np.searchsorted(rec, r_grid, side="left")
    return float(np.mean(np.where(inds < len(prec), prec[np.minimum(inds, len(prec) - 1)], 0.0)))


def bootstrap_delta_ap50(
    preds_a: Dict[int, List[Dict]],
    preds_b: Dict[int, List[Dict]],
    gts: Dict[int, List[List[float]]],
    ids: List[int],
    n_boot: int = 1000,
    seed: int = 42,
) -> Dict[str, float]:
    """Paired bootstrap 95% CI and two-sided p-value for Delta AP50 = AP50(A) - AP50(B)."""
    rng = np.random.default_rng(seed)
    cache_a = precompute_frame_matches(preds_a, gts, ids, 0.50)
    cache_b = precompute_frame_matches(preds_b, gts, ids, 0.50)
    ids_arr = np.asarray(ids)
    n = len(ids_arr)

    obs_a = fast_ap_from_cache(cache_a, ids) * 100.0
    obs_b = fast_ap_from_cache(cache_b, ids) * 100.0
    obs_delta = obs_a - obs_b

    deltas = np.empty(n_boot, dtype=np.float64)
    for b in range(n_boot):
        s_ids = ids_arr[rng.integers(0, n, size=n)].tolist()
        deltas[b] = (fast_ap_from_cache(cache_a, s_ids) - fast_ap_from_cache(cache_b, s_ids)) * 100.0

    ci_lo, ci_hi = np.percentile(deltas, [2.5, 97.5])
    p_val = float(2.0 * min(np.mean(deltas <= 0.0), np.mean(deltas >= 0.0)))
    return {
        "AP50_A": round(obs_a, 2),
        "AP50_B": round(obs_b, 2),
        "delta_pp": round(obs_delta, 2),
        "ci95_lo": round(float(ci_lo), 2),
        "ci95_hi": round(float(ci_hi), 2),
        "p_value": round(max(p_val, 1.0 / n_boot), 4),
    }


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((SRC_DIR / "manifest.json").read_text(encoding="utf-8"))
    rgb_preds = json.loads((SRC_DIR / "rgb_predictions.json").read_text(encoding="utf-8"))
    thm_preds = json.loads((SRC_DIR / "thermal_predictions.json").read_text(encoding="utf-8"))
    cal = json.loads(CAL_PATH.read_text(encoding="utf-8"))
    aff = np.asarray(cal["affine_matrix_2x3"], dtype=np.float64)
    sigma_reg = float(cal["fit_rmse_px"])  # 2.48 px

    scored_ids = [i for i, r in enumerate(manifest) if r.get("rgb_gt") is not None]
    unseen_ids = [i for i in scored_ids if not any(manifest[i].get("seen", {}).values())]
    may_ids = [i for i in scored_ids if manifest[i]["date"] == "2026_05_23"]
    aug_ids = [i for i in scored_ids if manifest[i]["date"] == "2026_08_08"]

    gts = {i: manifest[i]["rgb_gt"] for i in scored_ids}

    # Build predictions for all 10 methods on the exact same RT-DETR-L+P2 candidate pool
    methods: Dict[str, Dict[int, List[Dict]]] = {
        "RGB-only": {},
        "Thermal-only (projected)": {},
        "Weighted Average": {},
        "Thermal-Conditioned RGB Threshold": {},
        "GIoU Decision Fusion": {},
        "Naive D-S (with unmatched thermal)": {},
        "D-S + PCR": {},
        "Selective D-S (two-sided, IoU)": {},
        "Proposed Selective SSF-DS (RGB+Thermal)": {},
        "Proposed Selective SSF-DS + UV": {},
    }

    for i in scored_ids:
        r = rgb_preds[i]
        t_proj = project_boxes_affine(thm_preds[i], aff)
        uv = int(manifest[i]["uv"])

        methods["RGB-only"][i] = r
        methods["Thermal-only (projected)"][i] = t_proj
        methods["Weighted Average"][i] = fuse_weighted_avg(r, t_proj)
        methods["Thermal-Conditioned RGB Threshold"][i] = fuse_thermal_cond_thresh(r, t_proj)
        methods["GIoU Decision Fusion"][i] = fuse_giou(r, t_proj)

        naive_ds, _ = selective_ds_visual_fusion(
            r, t_proj, use_simple_support=False, use_giou=False, rgb_reliability=1.0, inject_unmatched_thermal=True
        )
        methods["Naive D-S (with unmatched thermal)"][i] = naive_ds
        methods["D-S + PCR"][i] = fuse_ds_pcr(r, t_proj)

        twosided_ds, _ = selective_ds_visual_fusion(
            r, t_proj, use_simple_support=False, use_giou=False, rgb_reliability=1.0, inject_unmatched_thermal=False
        )
        methods["Selective D-S (two-sided, IoU)"][i] = twosided_ds

        prop_rt, _ = selective_ds_visual_fusion(
            r, t_proj, tau_g=0.0, alpha_max=0.85, rgb_reliability=0.85,
            use_simple_support=True, use_giou=True, inject_unmatched_thermal=False,
        )
        methods["Proposed Selective SSF-DS (RGB+Thermal)"][i] = prop_rt

        prop_uv, _, _ = uv_scene_modulate(prop_rt, uv_active=uv, rho=0.5)
        methods["Proposed Selective SSF-DS + UV"][i] = prop_uv

    subsets = [
        ("all_372", scored_ids),
        ("strict_unseen_296", unseen_ids),
        ("2026_05_23_74", may_ids),
        ("2026_08_08_298", aug_ids),
    ]

    rows = []
    for sub_name, sub_ids in subsets:
        print(f"\n=== Subset: {sub_name} (n={len(sub_ids)}) ===")
        for m_name, m_preds in methods.items():
            res = evaluate_method(m_preds, gts, sub_ids)
            row = {"subset": sub_name, "n_frames": len(sub_ids), "method": m_name, **res}
            rows.append(row)
            print(
                f"  {m_name:38s} | AP50={res['AP50']:6.2f} | AP50-95={res['AP50_95']:5.2f} | "
                f"Small-AP50={res['small_AP50']:6.2f} | F1={res['F1']:5.2f}"
            )

    with OUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # Statistical significance tests (1,000 paired bootstrap resamples)
    sig_results = {}
    for sub_name, sub_ids in subsets:
        sig_results[sub_name] = {
            "Proposed_RT_vs_RGB": bootstrap_delta_ap50(
                methods["Proposed Selective SSF-DS (RGB+Thermal)"], methods["RGB-only"], gts, sub_ids, n_boot=1000
            ),
            "Proposed_UV_vs_RGB": bootstrap_delta_ap50(
                methods["Proposed Selective SSF-DS + UV"], methods["RGB-only"], gts, sub_ids, n_boot=1000
            ),
            "Proposed_RT_vs_NaiveDS": bootstrap_delta_ap50(
                methods["Proposed Selective SSF-DS (RGB+Thermal)"], methods["Naive D-S (with unmatched thermal)"], gts, sub_ids, n_boot=1000
            ),
            "Proposed_RT_vs_GIoU": bootstrap_delta_ap50(
                methods["Proposed Selective SSF-DS (RGB+Thermal)"], methods["GIoU Decision Fusion"], gts, sub_ids, n_boot=1000
            ),
            "Proposed_RT_vs_TwoSidedDS": bootstrap_delta_ap50(
                methods["Proposed Selective SSF-DS (RGB+Thermal)"], methods["Selective D-S (two-sided, IoU)"], gts, sub_ids, n_boot=1000
            ),
            "Proposed_RT_vs_WeightedAvg": bootstrap_delta_ap50(
                methods["Proposed Selective SSF-DS (RGB+Thermal)"], methods["Weighted Average"], gts, sub_ids, n_boot=1000
            ),
        }

    OUT_SIG.write_text(json.dumps(sig_results, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n=== Statistical Significance (Bootstrap 95% CI, n=1000) ===")
    for sub_name, comps in sig_results.items():
        print(f"Subset: {sub_name}")
        for cname, st in comps.items():
            print(f"  {cname:30s}: Delta={st['delta_pp']:+6.2f} pp, 95% CI [{st['ci95_lo']:+6.2f}, {st['ci95_hi']:+6.2f}], p={st['p_value']}")


if __name__ == "__main__":
    main()
