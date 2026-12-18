# -*- coding: utf-8 -*-
"""
Task 2: GIoU-Discounted Simple-Support Selective Dempster-Shafer Fusion
for RGB-Thermal-UV Small-Flame Detection.

Mathematical formulation (100% aligned with the revised Optical Engineering manuscript):
1. Calibrated 2x3 affine projection of thermal boxes into RGB coordinates (selected over
   8-DoF homography due to lower 7-point LOO reprojection error: 3.27 px vs 3.90 px).
2. Optimal 1-to-1 Hungarian association maximizing GIoU >= tau_g (tolerating small-flame
   parallax sigma_reg = 2.48 px without inflating box area).
3. RGB-anchored selective D-S combination using Shafer's Simple Support Function (SSF)
   for detected thermal boxes:
       m_R = (d_R * c_R, d_R * (1 - c_R), 1 - d_R)
       m_T^(w) = (w_ij * c_T, 0, 1 - w_ij * c_T),  w_ij = alpha_max * (GIoU_ij + 1) / 2
   combined via normalized Dempster-Shafer rule with pignistic decision score
   BetP(F) = m_RT(F) + 0.5 * m_RT(Theta).
   Unmatched thermal projections are NOT blindly injected, preventing catastrophic false
   positives under cross-date calibration drift.
4. Scene-level UV D-S modulation preserving box coordinates and intra-frame ranking.
"""

from typing import Dict, List, Tuple
import numpy as np
from scipy.optimize import linear_sum_assignment


def ds_combine(
    m1: Tuple[float, float, float],
    m2: Tuple[float, float, float],
) -> Tuple[Tuple[float, float, float], float]:
    """
    Normalized Dempster-Shafer combination over binary frame Theta = {F, N}.
    Each BPA is (m(F), m(N), m(Theta)) with non-negative masses summing to 1.
    Returns (combined_bpa, conflict_K).
    """
    f1, n1, u1 = m1
    f2, n2, u2 = m2
    K = f1 * n2 + n1 * f2
    if K >= 1.0 - 1e-12:
        raise ValueError(f"Total conflict K={K} in D-S combination")
    denom = 1.0 - K
    f = (f1 * f2 + f1 * u2 + u1 * f2) / denom
    n = (n1 * n2 + n1 * u2 + u1 * n2) / denom
    u = (u1 * u2) / denom
    return (float(f), float(n), float(u)), float(K)


def make_bpa(conf: float, reliability: float = 1.0) -> Tuple[float, float, float]:
    """Two-sided discounted BPA (r*c, r*(1-c), 1-r)."""
    c = float(np.clip(conf, 0.0, 1.0))
    r = float(np.clip(reliability, 0.0, 1.0))
    return (r * c, r * (1.0 - c), 1.0 - r)


def make_simple_support_bpa(conf: float, weight: float) -> Tuple[float, float, float]:
    """Shafer's Simple Support Function for a corroborating thermal detection: (s, 0, 1-s)."""
    s = float(np.clip(weight * conf, 0.0, 0.95))
    return (s, 0.0, 1.0 - s)


def project_boxes_affine(
    items: List[Dict],
    affine_2x3: np.ndarray,
    img_w: float = 320.0,
    img_h: float = 320.0,
) -> List[Dict]:
    """Project thermal detections [x1, y1, x2, y2] into RGB coordinates via 2x3 affine matrix."""
    if not items:
        return []
    boxes = np.asarray([d["bbox"] for d in items], dtype=np.float64)
    x1, y1, x2, y2 = boxes.T
    corners = np.stack(
        (
            np.stack([x1, y1], axis=-1),
            np.stack([x2, y1], axis=-1),
            np.stack([x2, y2], axis=-1),
            np.stack([x1, y2], axis=-1),
        ),
        axis=1,
    )
    proj = corners @ affine_2x3[:, :2].T + affine_2x3[:, 2]
    px1 = np.clip(proj[:, :, 0].min(axis=1), 0.0, img_w)
    py1 = np.clip(proj[:, :, 1].min(axis=1), 0.0, img_h)
    px2 = np.clip(proj[:, :, 0].max(axis=1), 0.0, img_w)
    py2 = np.clip(proj[:, :, 1].max(axis=1), 0.0, img_h)
    out = []
    for i, d in enumerate(items):
        if px2[i] > px1[i] and py2[i] > py1[i]:
            out.append({"bbox": [float(px1[i]), float(py1[i]), float(px2[i]), float(py2[i])], "score": float(d["score"])})
    return out


def compute_iou_matrix(boxes_a: np.ndarray, boxes_b: np.ndarray) -> np.ndarray:
    """Pairwise IoU between boxes_a (M,4) and boxes_b (N,4)."""
    la = np.maximum(boxes_a[:, None, :2], boxes_b[None, :, :2])
    rb = np.minimum(boxes_a[:, None, 2:], boxes_b[None, :, 2:])
    inter = np.maximum(rb - la, 0.0).prod(axis=-1)
    area_a = np.maximum(boxes_a[:, 2:] - boxes_a[:, :2], 0.0).prod(axis=-1)[:, None]
    area_b = np.maximum(boxes_b[:, 2:] - boxes_b[:, :2], 0.0).prod(axis=-1)[None, :]
    union = np.maximum(area_a + area_b - inter, 1e-12)
    return inter / union


def compute_giou_matrix(boxes_a: np.ndarray, boxes_b: np.ndarray) -> np.ndarray:
    """Pairwise Generalized IoU (GIoU) in [-1, 1]."""
    iou_m = compute_iou_matrix(boxes_a, boxes_b)
    la = np.maximum(boxes_a[:, None, :2], boxes_b[None, :, :2])
    rb = np.minimum(boxes_a[:, None, 2:], boxes_b[None, :, 2:])
    inter = np.maximum(rb - la, 0.0).prod(axis=-1)
    area_a = np.maximum(boxes_a[:, 2:] - boxes_a[:, :2], 0.0).prod(axis=-1)[:, None]
    area_b = np.maximum(boxes_b[:, 2:] - boxes_b[:, :2], 0.0).prod(axis=-1)[None, :]
    union = np.maximum(area_a + area_b - inter, 1e-12)

    enc_lt = np.minimum(boxes_a[:, None, :2], boxes_b[None, :, :2])
    enc_rb = np.maximum(boxes_a[:, None, 2:], boxes_b[None, :, 2:])
    enc_area = np.maximum(enc_rb - enc_lt, 0.0).prod(axis=-1)
    enc_area = np.maximum(enc_area, 1e-12)
    return iou_m - (enc_area - union) / enc_area


def selective_ds_visual_fusion(
    rgb: List[Dict],
    thermal_proj: List[Dict],
    tau_g: float = 0.0,
    match_score: float = 0.10,
    alpha_max: float = 0.85,
    rgb_reliability: float = 0.85,
    use_simple_support: bool = True,
    use_giou: bool = True,
    match_iou: float = 0.15,
    inject_unmatched_thermal: bool = False,
    top_k: int = 80,
) -> Tuple[List[Dict], Dict]:
    """
    GIoU-Discounted Simple-Support Selective D-S Fusion (RGB-anchored).

    Default parameters (use_simple_support=True, use_giou=True, inject_unmatched_thermal=False,
    tau_g=0.0, alpha_max=0.85, rgb_reliability=0.85) implement the proposed method.
    Setting use_simple_support=False / use_giou=False / inject_unmatched_thermal=True
    enables exact controlled ablations.
    """
    r_idx = [i for i, d in enumerate(rgb) if d["score"] >= match_score]
    t_idx = [j for j, d in enumerate(thermal_proj) if d["score"] >= match_score]
    matches: Dict[int, Tuple[int, float]] = {}

    if r_idx and t_idx:
        r_boxes = np.asarray([rgb[i]["bbox"] for i in r_idx], dtype=np.float64)
        t_boxes = np.asarray([thermal_proj[j]["bbox"] for j in t_idx], dtype=np.float64)
        if use_giou:
            gm = compute_giou_matrix(r_boxes, t_boxes)
            sim = np.where(gm >= tau_g, gm + 1.0, 0.0)
            row_ind, col_ind = linear_sum_assignment(sim, maximize=True)
            for ri, ci in zip(row_ind, col_ind):
                if sim[ri, ci] > 0.0:
                    # Normalized spatial agreement in [0, 1]
                    matches[r_idx[ri]] = (t_idx[ci], float((gm[ri, ci] + 1.0) / 2.0))
        else:
            ov = compute_iou_matrix(r_boxes, t_boxes)
            sim = np.where(ov >= match_iou, ov, 0.0)
            row_ind, col_ind = linear_sum_assignment(sim, maximize=True)
            for ri, ci in zip(row_ind, col_ind):
                if sim[ri, ci] > 0.0:
                    matches[r_idx[ri]] = (t_idx[ci], float(ov[ri, ci]))

    merged: List[Dict] = []
    conflicts: List[float] = []
    matched_weights: List[float] = []

    for i, d in enumerate(rgb):
        if i not in matches:
            merged.append({"bbox": list(d["bbox"]), "score": float(d["score"])})
            continue
        j, spatial_agree = matches[i]
        w_ij = float(np.clip(alpha_max * spatial_agree, 0.0, 0.95))
        m_r = make_bpa(d["score"], rgb_reliability)
        if use_simple_support:
            m_t = make_simple_support_bpa(thermal_proj[j]["score"], w_ij)
        else:
            m_t = make_bpa(thermal_proj[j]["score"], w_ij)
        m_rt, K = ds_combine(m_r, m_t)
        betp = m_rt[0] + 0.5 * m_rt[2] if rgb_reliability < 1.0 - 1e-9 else m_rt[0]
        merged.append({"bbox": list(d["bbox"]), "score": float(np.clip(betp, 0.0, 1.0))})
        conflicts.append(K)
        matched_weights.append(w_ij)

    if inject_unmatched_thermal:
        used_t = {j for j, _ in matches.values()}
        for j, d in enumerate(thermal_proj):
            if j not in used_t:
                merged.append({"bbox": list(d["bbox"]), "score": float(d["score"])})

    merged.sort(key=lambda x: -x["score"])
    merged = merged[:top_k]
    info = {
        "matches": len(matches),
        "conflicts": conflicts,
        "mean_weight": float(np.mean(matched_weights)) if matched_weights else 0.0,
    }
    return merged, info


def uv_scene_modulate(
    items: List[Dict],
    uv_active: int,
    rho: float = 0.5,
) -> Tuple[List[Dict], float, float]:
    """
    Scene-level UV D-S modulation.
    Combines top visual score p_s with m_UV = (rho*v, rho*(1-v), 1-rho).
    Scales all box scores uniformly by q_s / p_s, preserving coordinates and intra-frame order.
    """
    p_s = max((d["score"] for d in items), default=0.0)
    if p_s <= 0.0:
        return [], 0.0, 0.0
    m_vis = make_bpa(p_s, 1.0)
    v = 1.0 if int(uv_active) == 1 else 0.0
    m_uv = (rho * v, rho * (1.0 - v), 1.0 - rho)
    m_out, K = ds_combine(m_vis, m_uv)
    q_s = m_out[0]
    factor = q_s / p_s
    out = [{"bbox": list(d["bbox"]), "score": float(d["score"] * factor)} for d in items]
    return out, float(q_s), float(K)


def run_unit_tests():
    """Verify mathematical invariants of Simple-Support D-S combination and UV modulation."""
    # 1. Zero thermal weight leaves RGB BPA and BetP exactly unchanged
    for cr in (0.1, 0.5, 0.85):
        m_r = make_bpa(cr, 0.85)
        m_t0 = make_simple_support_bpa(0.95, 0.0)
        m_out, K = ds_combine(m_r, m_t0)
        betp = m_out[0] + 0.5 * m_out[2]
        assert abs(betp - (0.85 * cr + 0.5 * 0.15)) < 1e-12 and abs(K) < 1e-12

    # 2. Mass sum and non-negativity across grid
    for cr in (0.05, 0.3, 0.7, 0.95):
        for ct in (0.05, 0.4, 0.85, 0.99):
            for w in (0.0, 0.25, 0.5, 0.85):
                m, k = ds_combine(make_bpa(cr, 0.85), make_simple_support_bpa(ct, w))
                assert abs(sum(m) - 1.0) < 1e-10 and min(m) >= 0.0 and 0.0 <= k < 1.0

    # 3. Disjoint thermal object does NOT inflate RGB flame and is NOT injected as FP
    rgb = [{"bbox": [10, 10, 30, 30], "score": 0.6}]
    thermal_disjoint = [{"bbox": [200, 200, 220, 220], "score": 0.95}]
    fused, info = selective_ds_visual_fusion(rgb, thermal_disjoint)
    assert len(fused) == 1 and abs(fused[0]["score"] - 0.6) < 1e-12 and info["matches"] == 0

    # 4. Overlapping thermal box corroborates real flame without affecting neighboring imitation
    rgb_two = [
        {"bbox": [10, 10, 30, 30], "score": 0.6},
        {"bbox": [150, 150, 170, 170], "score": 0.6},
    ]
    thermal_real = [{"bbox": [12, 11, 32, 31], "score": 0.85}]
    fused2, info2 = selective_ds_visual_fusion(rgb_two, thermal_real)
    assert info2["matches"] == 1
    assert fused2[0]["bbox"] == [10, 10, 30, 30] and fused2[0]["score"] > 0.6
    assert fused2[1]["bbox"] == [150, 150, 170, 170] and abs(fused2[1]["score"] - 0.6) < 1e-12

    # 5. UV scene modulation preserves coordinates and ordering
    uv_pos, q_pos, _ = uv_scene_modulate(fused2, uv_active=1, rho=0.5)
    uv_neg, q_neg, _ = uv_scene_modulate(fused2, uv_active=0, rho=0.5)
    assert q_pos > fused2[0]["score"] > q_neg
    assert [d["bbox"] for d in uv_pos] == [d["bbox"] for d in fused2]
    assert [d["bbox"] for d in uv_neg] == [d["bbox"] for d in fused2]

    print("ALL UNIT TESTS PASSED!")


if __name__ == "__main__":
    run_unit_tests()
