# -*- coding: utf-8 -*-
"""
Task 1: Calibration Geometry Audit (Affine vs Homography) & Local Dataset Audit.
Strictly READ-ONLY on Applied Intelligence and paper_data; writes ONLY to
C:\\lyk\\paper\\optical engineering\\results\\calibration_audit.json.
"""

import hashlib
import json
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

# Read-only input paths
CAL_PATH = Path(r"C:\lyk\fire\qualityDetection\fusion\supplied_models_affine_iou\candidate_affine_calibration.json")
MANIFEST_PATH = Path(r"C:\lyk\paper\Applied Intelligence\experiments\20261121_rtdetr_ds_uv\manifest.json")
UV_PATH = Path(r"C:\lyk\paper_data\paper_data_\paper_data\paper_sample.txt")

# Output path (strictly under C:\lyk\paper\optical engineering)
OUT_DIR = Path(r"C:\lyk\paper\optical engineering\results")
OUT_JSON = OUT_DIR / "calibration_audit.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fit_affine_lsq(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    """Exact least-squares 2x3 affine matrix mapping src (N,2) -> dst (N,2)."""
    n = len(src)
    X = np.hstack([src, np.ones((n, 1))])
    W, _, _, _ = np.linalg.lstsq(X, dst, rcond=None)
    return W.T  # (2, 3)


def apply_affine(pts: np.ndarray, A: np.ndarray) -> np.ndarray:
    return pts @ A[:, :2].T + A[:, 2]


def fit_homography_lsq(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    H, _ = cv2.findHomography(src.astype(np.float64), dst.astype(np.float64), method=0)
    return H


def apply_homography(pts: np.ndarray, H: np.ndarray) -> np.ndarray:
    pts_h = np.hstack([pts, np.ones((len(pts), 1))])
    proj = pts_h @ H.T
    return proj[:, :2] / proj[:, 2:3]


def evaluate_transform(src: np.ndarray, dst: np.ndarray, fit_fn, apply_fn):
    M = fit_fn(src, dst)
    pred = apply_fn(src, M)
    errs = np.linalg.norm(pred - dst, axis=1)
    rmse = float(np.sqrt(np.mean(errs ** 2)))
    mae = float(np.mean(errs))
    max_err = float(np.max(errs))

    # Leave-one-out cross-validation
    loo_errs = []
    for i in range(len(src)):
        mask = np.arange(len(src)) != i
        M_i = fit_fn(src[mask], dst[mask])
        p_i = apply_fn(src[i : i + 1], M_i)[0]
        loo_errs.append(float(np.linalg.norm(p_i - dst[i])))
    loo_errs_arr = np.asarray(loo_errs)
    return {
        "matrix": M.tolist(),
        "fit_errors_px": [round(float(e), 4) for e in errs],
        "fit_rmse_px": round(rmse, 4),
        "fit_mae_px": round(mae, 4),
        "fit_max_px": round(max_err, 4),
        "loo_errors_px": [round(float(e), 4) for e in loo_errs_arr],
        "loo_rmse_px": round(float(np.sqrt(np.mean(loo_errs_arr ** 2))), 4),
        "loo_median_px": round(float(np.median(loo_errs_arr)), 4),
    }


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    cal = json.loads(CAL_PATH.read_text(encoding="utf-8"))
    src = np.asarray(cal["thermal_points"], dtype=np.float64)
    dst = np.asarray(cal["rgb_points"], dtype=np.float64)
    A_ransac = np.asarray(cal["affine_matrix_2x3"], dtype=np.float64)

    # Evaluate existing RANSAC affine, LSQ affine, and LSQ homography
    ransac_pred = apply_affine(src, A_ransac)
    ransac_errs = np.linalg.norm(ransac_pred - dst, axis=1)
    inliers = np.asarray(cal["inlier_mask"], dtype=bool)

    ransac_stats = {
        "matrix": A_ransac.tolist(),
        "inlier_count": int(inliers.sum()),
        "fit_errors_px": [round(float(e), 4) for e in ransac_errs],
        "all_fit_rmse_px": round(float(np.sqrt(np.mean(ransac_errs ** 2))), 4),
        "inlier_fit_rmse_px": round(float(np.sqrt(np.mean(ransac_errs[inliers] ** 2))), 4),
        "all_fit_mae_px": round(float(np.mean(ransac_errs)), 4),
    }

    affine_lsq_stats = evaluate_transform(src, dst, fit_affine_lsq, apply_affine)
    homography_lsq_stats = evaluate_transform(src, dst, fit_homography_lsq, apply_homography)

    # Audit UV log file
    uv_sha = sha256_file(UV_PATH)
    uv_lines = [ln.strip() for ln in UV_PATH.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()]

    # Audit manifest.json (1,528 paired frames, 372 human-labeled RGB frames)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    labeled = [r for r in manifest if r.get("rgb_gt") is not None]
    unseen_both = [r for r in labeled if not any(r.get("seen", {}).values())]
    by_date = Counter(r["date"] for r in labeled)

    # Small box statistics in 320x320 native & 448x448 scaled coordinates
    short_sides_320 = []
    short_sides_448 = []
    for r in labeled:
        for b in r["rgb_gt"]:
            w = b[2] - b[0]
            h = b[3] - b[1]
            s320 = min(w, h)
            short_sides_320.append(s320)
            short_sides_448.append(s320 * 1.4)
    s320 = np.asarray(short_sides_320)
    s448 = np.asarray(short_sides_448)

    # Check UV agreement with manifest
    uv_pos_total = sum(1 for r in manifest if r["uv"] == 1)
    uv_neg_total = sum(1 for r in manifest if r["uv"] == 0)

    audit = {
        "uv_source": str(UV_PATH),
        "uv_sha256": uv_sha,
        "uv_nonempty_lines": len(uv_lines),
        "manifest_total_pairs": len(manifest),
        "manifest_uv_positive": uv_pos_total,
        "manifest_uv_negative": uv_neg_total,
        "labeled_total": len(labeled),
        "labeled_positive": sum(1 for r in labeled if len(r["rgb_gt"]) > 0),
        "labeled_negative": sum(1 for r in labeled if len(r["rgb_gt"]) == 0),
        "labeled_by_date": dict(by_date),
        "unseen_both_count": len(unseen_both),
        "seen_exact_rgb": sum(1 for r in labeled if r.get("seen", {}).get("rgb")),
        "seen_exact_thermal": sum(1 for r in labeled if r.get("seen", {}).get("thermal")),
        "gt_box_count": len(s320),
        "gt_short_side_320_px": {
            "median": round(float(np.median(s320)), 2),
            "mean": round(float(np.mean(s320)), 2),
            "p25": round(float(np.percentile(s320, 25)), 2),
            "p75": round(float(np.percentile(s320, 75)), 2),
            "min": round(float(np.min(s320)), 2),
            "max": round(float(np.max(s320)), 2),
        },
        "gt_short_side_448_px": {
            "median": round(float(np.median(s448)), 2),
            "count_lt_32px": int(np.sum(s448 < 32.0)),
            "ratio_lt_32px": round(float(np.mean(s448 < 32.0)), 4),
        },
        "calibration_7pt": {
            "n_points": len(src),
            "ransac_affine": ransac_stats,
            "lsq_affine": affine_lsq_stats,
            "lsq_homography": homography_lsq_stats,
        },
    }

    OUT_JSON.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Saved:", OUT_JSON)
    print(f"UV SHA-256: {uv_sha[:16]}... | Total pairs: {len(manifest)} (UV+: {uv_pos_total}, UV-: {uv_neg_total})")
    print(f"Labeled: {len(labeled)} | Dates: {dict(by_date)} | Strict unseen: {len(unseen_both)}")
    print(f"GT boxes: {len(s320)} | Median short side (320px): {np.median(s320):.2f} px | <32px @448: {int(np.sum(s448<32))}/{len(s448)}")
    print(f"RANSAC Affine RMSE (all/inlier): {ransac_stats['all_fit_rmse_px']} / {ransac_stats['inlier_fit_rmse_px']} px")
    print(f"LSQ Affine RMSE / LOO RMSE: {affine_lsq_stats['fit_rmse_px']} / {affine_lsq_stats['loo_rmse_px']} px")
    print(f"LSQ Homography RMSE / LOO RMSE: {homography_lsq_stats['fit_rmse_px']} / {homography_lsq_stats['loo_rmse_px']} px")


if __name__ == "__main__":
    main()
