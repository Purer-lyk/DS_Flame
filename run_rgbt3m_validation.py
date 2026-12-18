# -*- coding: utf-8 -*-
"""
Task 4: External Public Dataset Validation on RGBT-3M (video-held-out split)
+ Systematic Optical Registration Shift Stress Test (0, 3, 6, 9, 12, 15 px).

Strictly READ-ONLY on Applied Intelligence; all extracted images, weights,
predictions, and results are written exclusively under
C:\\lyk\\paper\\optical engineering\\results\\rgbt3m_work\\.
"""

import csv
import json
import sys
import zipfile
from pathlib import Path
from typing import Dict, List

# Read-only import path for custom RT-DETR-L detail_head module when loading checkpoint
sys.path.insert(0, r"C:\lyk\paper\Applied Intelligence\experiments\20261119_rtdetr_detail_head")

import numpy as np
import torch
from ultralytics import YOLO

from run_local_benchmarks import (
    bootstrap_delta_ap50,
    evaluate_method,
    fuse_ds_pcr,
    fuse_giou,
    fuse_thermal_cond_thresh,
    fuse_weighted_avg,
)
from selective_ds_fusion import selective_ds_visual_fusion

# Read-only source paths
PUB_DIR = Path(r"C:\lyk\paper\Applied Intelligence\experiments\20261121_public_pair_fusion")
ZIP_PATH = PUB_DIR / "RGBT-3M.zip"
MANIFEST_PATH = PUB_DIR / "manifest.json"
RGB_INIT_WT = Path(r"C:\lyk\paper\Applied Intelligence\experiments\20261119_rtdetr_detail_head\rgb_detail_head\weights\best.pt")
THM_INIT_WT = Path(r"C:\lyk\paper\Applied Intelligence\experiments\20261119_rtdetr_detail_head\thermal_detail_head\weights\best.pt")

# Output paths (strictly under C:\lyk\paper\optical engineering)
OUT_DIR = Path(r"C:\lyk\paper\optical engineering\results")
WORK_DIR = OUT_DIR / "rgbt3m_work"
OUT_CSV = OUT_DIR / "rgbt3m_benchmarks.csv"
OUT_SHIFT_CSV = OUT_DIR / "rgbt3m_shift_stress.csv"
OUT_SIG = OUT_DIR / "rgbt3m_significance.json"

IMG_W, IMG_H = 640.0, 480.0


def select_stratified(records: List[Dict], n_target: int, seed: int = 42) -> List[Dict]:
    rng = np.random.default_rng(seed)
    pos = [r for r in records if r["boxes"]]
    neg = [r for r in records if not r["boxes"]]
    n_neg = min(len(neg), max(1, int(round(n_target * len(neg) / len(records)))))
    n_pos = min(len(pos), n_target - n_neg)
    sel_pos = [pos[i] for i in sorted(rng.choice(len(pos), size=n_pos, replace=False))]
    sel_neg = [neg[i] for i in sorted(rng.choice(len(neg), size=n_neg, replace=False))]
    out = sel_pos + sel_neg
    return out


def prepare_yolo_dataset(train_recs: List[Dict], val_recs: List[Dict]):
    """Extract stratified RGB & Thermal subsets from RGBT-3M.zip into WORK_DIR."""
    done_flag = WORK_DIR / "prepared.json"
    if done_flag.exists():
        print("RGBT-3M subset already extracted.")
        return

    for mod in ("rgb", "thermal"):
        for sp in ("train", "val"):
            (WORK_DIR / mod / "images" / sp).mkdir(parents=True, exist_ok=True)
            (WORK_DIR / mod / "labels" / sp).mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        for sp, recs in (("train", train_recs), ("val", val_recs)):
            for idx, r in enumerate(recs):
                stem = f"{sp}_{idx:05d}"
                # Convert normalized [x1, y1, x2, y2] -> YOLO [0, xc, yc, w, h]
                yolo_lines = []
                for b in r["boxes"]:
                    x1, y1, x2, y2 = b
                    xc = (x1 + x2) / 2.0
                    yc = (y1 + y2) / 2.0
                    bw = max(0.0, x2 - x1)
                    bh = max(0.0, y2 - y1)
                    if bw > 1e-5 and bh > 1e-5:
                        yolo_lines.append(f"0 {xc:.6f} {yc:.6f} {bw:.6f} {bh:.6f}")
                lbl_txt = "\n".join(yolo_lines)

                for mod, key in (("rgb", "rgb"), ("thermal", "thermal")):
                    img_bytes = zf.read(r[key])
                    (WORK_DIR / mod / "images" / sp / f"{stem}.jpg").write_bytes(img_bytes)
                    (WORK_DIR / mod / "labels" / sp / f"{stem}.txt").write_text(lbl_txt, encoding="utf-8")

    for mod in ("rgb", "thermal"):
        yaml_txt = (
            f"path: {(WORK_DIR / mod).as_posix()}\n"
            f"train: images/train\n"
            f"val: images/val\n"
            f"names:\n"
            f"  0: fire\n"
        )
        (WORK_DIR / f"{mod}.yaml").write_text(yaml_txt, encoding="utf-8")

    meta = {
        "n_train": len(train_recs),
        "n_val": len(val_recs),
        "val_pos": sum(bool(r["boxes"]) for r in val_recs),
        "val_neg": sum(not r["boxes"] for r in val_recs),
        "val_gts_px": [
            [[b[0] * IMG_W, b[1] * IMG_H, b[2] * IMG_W, b[3] * IMG_H] for b in r["boxes"]]
            for r in val_recs
        ],
    }
    done_flag.write_text(json.dumps(meta), encoding="utf-8")
    print(f"Extracted RGBT-3M subset: train={len(train_recs)}, val={len(val_recs)} (pos={meta['val_pos']}, neg={meta['val_neg']})")


def train_and_infer(mod: str, init_wt: str, n_val: int) -> List[List[Dict]]:
    pred_path = WORK_DIR / f"{mod}_val_preds.json"
    if pred_path.exists():
        print(f"Loaded cached {mod} predictions from {pred_path}")
        return json.loads(pred_path.read_text(encoding="utf-8"))

    run_name = f"yolo26n_{mod}"
    best_wt = WORK_DIR / "runs" / run_name / "weights" / "best.pt"
    if not best_wt.exists():
        print(f"\n--- Fine-tuning YOLO26n ({mod}) on RGBT-3M train videos (RTX 5070) ---")
        model = YOLO(init_wt)
        model.train(
            data=str(WORK_DIR / f"{mod}.yaml"),
            epochs=10,
            imgsz=448,
            batch=16,
            device=0 if torch.cuda.is_available() else "cpu",
            workers=0,
            lr0=1e-3,
            optimizer="AdamW",
            project=str(WORK_DIR / "runs"),
            name=run_name,
            exist_ok=True,
            verbose=False,
            plots=False,
            seed=42,
        )
    else:
        print(f"Using existing weights: {best_wt}")

    model = YOLO(str(best_wt))
    val_dir = WORK_DIR / mod / "images" / "val"
    img_paths = [str(val_dir / f"val_{i:05d}.jpg") for i in range(n_val)]
    preds = []
    for start in range(0, n_val, 32):
        batch_paths = img_paths[start : start + 32]
        results = model.predict(
            batch_paths,
            imgsz=448,
            conf=0.001,
            max_det=80,
            device=0 if torch.cuda.is_available() else "cpu",
            verbose=False,
        )
        for res in results:
            boxes = res.boxes.xyxy.cpu().numpy() if res.boxes is not None else np.zeros((0, 4))
            confs = res.boxes.conf.cpu().numpy() if res.boxes is not None else np.zeros((0,))
            items = [
                {"bbox": [float(b[0]), float(b[1]), float(b[2]), float(b[3])], "score": float(c)}
                for b, c in zip(boxes, confs)
            ]
            items.sort(key=lambda x: -x["score"])
            preds.append(items[:80])

    pred_path.write_text(json.dumps(preds), encoding="utf-8")
    print(f"Saved {mod} predictions for {len(preds)} val frames.")
    return preds


def shift_boxes(items: List[Dict], dx: float, dy: float) -> List[Dict]:
    if dx == 0.0 and dy == 0.0:
        return items
    out = []
    for d in items:
        x1, y1, x2, y2 = d["bbox"]
        nx1 = float(np.clip(x1 + dx, 0.0, IMG_W))
        ny1 = float(np.clip(y1 + dy, 0.0, IMG_H))
        nx2 = float(np.clip(x2 + dx, 0.0, IMG_W))
        ny2 = float(np.clip(y2 + dy, 0.0, IMG_H))
        if nx2 > nx1 and ny2 > ny1:
            out.append({"bbox": [nx1, ny1, nx2, ny2], "score": d["score"]})
    return out


def eval_all_methods(rgb_preds, thm_preds, gts, ids):
    methods = {
        "RGB-only": {},
        "Thermal-only": {},
        "Weighted Average": {},
        "Thermal-Conditioned RGB Threshold": {},
        "GIoU Decision Fusion": {},
        "Naive D-S (with unmatched thermal)": {},
        "D-S + PCR": {},
        "Selective D-S (two-sided, IoU)": {},
        "Proposed Selective SSF-DS (RGB+Thermal)": {},
    }
    for i in ids:
        r = rgb_preds[i]
        t = thm_preds[i]
        methods["RGB-only"][i] = r
        methods["Thermal-only"][i] = t
        methods["Weighted Average"][i] = fuse_weighted_avg(r, t)
        methods["Thermal-Conditioned RGB Threshold"][i] = fuse_thermal_cond_thresh(r, t)
        methods["GIoU Decision Fusion"][i] = fuse_giou(r, t)
        methods["Naive D-S (with unmatched thermal)"][i], _ = selective_ds_visual_fusion(
            r, t, use_simple_support=False, use_giou=False, rgb_reliability=1.0, inject_unmatched_thermal=True
        )
        methods["D-S + PCR"][i] = fuse_ds_pcr(r, t)
        methods["Selective D-S (two-sided, IoU)"][i], _ = selective_ds_visual_fusion(
            r, t, use_simple_support=False, use_giou=False, rgb_reliability=1.0, inject_unmatched_thermal=False
        )
        methods["Proposed Selective SSF-DS (RGB+Thermal)"][i], _ = selective_ds_visual_fusion(
            r, t, tau_g=0.0, alpha_max=0.85, rgb_reliability=0.85,
            use_simple_support=True, use_giou=True, inject_unmatched_thermal=False,
        )
    return methods


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    pub = [r for r in manifest if r.get("domain") == "public"]
    train_all = [r for r in pub if r["split"] == "train"]
    val_all = [r for r in pub if r["split"] == "val"]

    train_recs = select_stratified(train_all, 1500, seed=42)
    val_recs = select_stratified(val_all, 600, seed=42)
    prepare_yolo_dataset(train_recs, val_recs)

    meta = json.loads((WORK_DIR / "prepared.json").read_text(encoding="utf-8"))
    n_val = meta["n_val"]
    gts = {i: meta["val_gts_px"][i] for i in range(n_val)}
    ids = list(range(n_val))

    rgb_preds = train_and_infer("rgb", "yolo26n.pt", n_val)
    thm_preds = train_and_infer("thermal", "yolo26n.pt", n_val)

    # 1. Clean RGBT-3M benchmark (0 px shift)
    print("\n=== RGBT-3M Held-Out Video Benchmark (n=600, 0 px shift) ===")
    methods = eval_all_methods(rgb_preds, thm_preds, gts, ids)
    clean_rows = []
    for m_name, m_preds in methods.items():
        res = evaluate_method(m_preds, gts, ids)
        clean_rows.append({"dataset": "RGBT-3M_val600", "shift_px": 0, "method": m_name, **res})
        print(
            f"  {m_name:40s} | AP50={res['AP50']:6.2f} | AP50-95={res['AP50_95']:5.2f} | "
            f"Small-AP50={res['small_AP50']:6.2f} | F1={res['F1']:5.2f}"
        )

    with OUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(clean_rows[0].keys()))
        w.writeheader()
        w.writerows(clean_rows)

    # Bootstrap significance on RGBT-3M
    sig = {
        "Proposed_vs_RGB": bootstrap_delta_ap50(methods["Proposed Selective SSF-DS (RGB+Thermal)"], methods["RGB-only"], gts, ids, n_boot=1000),
        "Proposed_vs_GIoU": bootstrap_delta_ap50(methods["Proposed Selective SSF-DS (RGB+Thermal)"], methods["GIoU Decision Fusion"], gts, ids, n_boot=1000),
        "Proposed_vs_TwoSidedDS": bootstrap_delta_ap50(methods["Proposed Selective SSF-DS (RGB+Thermal)"], methods["Selective D-S (two-sided, IoU)"], gts, ids, n_boot=1000),
        "Proposed_vs_NaiveDS": bootstrap_delta_ap50(methods["Proposed Selective SSF-DS (RGB+Thermal)"], methods["Naive D-S (with unmatched thermal)"], gts, ids, n_boot=1000),
    }
    OUT_SIG.write_text(json.dumps(sig, indent=2), encoding="utf-8")
    print("\n=== RGBT-3M Significance (Bootstrap 95% CI) ===")
    for k, v in sig.items():
        print(f"  {k:28s}: Delta={v['delta_pp']:+6.2f} pp, 95% CI [{v['ci95_lo']:+6.2f}, {v['ci95_hi']:+6.2f}], p={min(1.0, v['p_value'])}")

    # 2. Systematic Registration Shift Stress Test (0, 3, 6, 9, 12, 15 px)
    print("\n=== RGBT-3M Registration Shift Stress Test (0 - 15 px) ===")
    shift_rows = []
    for shift_px in (0, 3, 6, 9, 12, 15):
        # Fixed diagonal shift (dx = dy = shift_px / sqrt(2)) simulating optical parallax drift
        d = shift_px / np.sqrt(2.0)
        thm_shifted = [shift_boxes(thm_preds[i], d, d) for i in ids]
        m_shift = eval_all_methods(rgb_preds, thm_shifted, gts, ids)
        for m_name in (
            "RGB-only",
            "Naive D-S (with unmatched thermal)",
            "Selective D-S (two-sided, IoU)",
            "GIoU Decision Fusion",
            "Proposed Selective SSF-DS (RGB+Thermal)",
        ):
            res = evaluate_method(m_shift[m_name], gts, ids)
            shift_rows.append({"shift_px": shift_px, "method": m_name, "AP50": res["AP50"], "AP50_95": res["AP50_95"], "small_AP50": res["small_AP50"]})
        print(
            f"  shift={shift_px:2d}px | RGB={shift_rows[-5]['AP50']:5.2f} | NaiveDS={shift_rows[-4]['AP50']:5.2f} | "
            f"TwoSidedDS={shift_rows[-3]['AP50']:5.2f} | GIoU={shift_rows[-2]['AP50']:5.2f} | Proposed={shift_rows[-1]['AP50']:5.2f}"
        )

    with OUT_SHIFT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(shift_rows[0].keys()))
        w.writeheader()
        w.writerows(shift_rows)
    print("\nTask 4 COMPLETED!")


if __name__ == "__main__":
    main()
