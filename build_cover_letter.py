# -*- coding: utf-8 -*-
"""
Build a 1-page SPIE Optical Engineering Cover Letter DOCX adapted from the
author's previous cover letter structure and aligned with the revised manuscript.
Output: C:\\lyk\\paper\\optical engineering\\manuscript\\Cover_Letter_Optical_Engineering.docx
"""

from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

OUT_DOCX = Path(r"C:\lyk\paper\optical engineering\manuscript\Cover_Letter_Optical_Engineering.docx")


def set_font(run, size_pt=10.5, bold=False, italic=False):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), "Times New Roman")
    rFonts.set(qn("w:hAnsi"), "Times New Roman")
    rFonts.set(qn("w:cs"), "Times New Roman")


def add_p(doc, segments, space_after=6, line_spacing=1.15, justify=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if justify else WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing = line_spacing
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    for seg in segments:
        if isinstance(seg, str):
            set_font(p.add_run(seg))
        elif isinstance(seg, tuple):
            kind, val = seg
            set_font(p.add_run(val), bold=(kind == "b"), italic=(kind == "i"))
    return p


def build_cover_letter():
    OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Inches(8.5)
    sec.page_height = Inches(11.0)
    sec.top_margin = Inches(0.75)
    sec.bottom_margin = Inches(0.75)
    sec.left_margin = Inches(1.0)
    sec.right_margin = Inches(1.0)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    normal.font.color.rgb = RGBColor(0, 0, 0)

    add_p(doc, ["Dear Editor,"], space_after=8, justify=False)

    add_p(doc, [
        "Please consider our manuscript, \u201c",
        ("i", "Multispectral Small Flame Detection via Selective Evidence Fusion Under Registration Uncertainty"),
        ",\u201d for publication as a Research Paper in ",
        ("i", "Optical Engineering"),
        ". We address a practical optical-sensing bottleneck in compact multispectral fire monitoring: "
        "when visible (RGB, 400\u2013700 nm) and uncooled long-wave infrared (LWIR, 8\u201314 \u03bcm) cameras "
        "are co-mounted to detect small flames (~20 pixels wide), even a 2\u20133 pixel cross-camera registration "
        "or parallax offset severely degrades standard overlap-based fusion and enables false alarms from "
        "spatially disjoint hot objects or visual imitations.",
    ], space_after=7)

    add_p(doc, [
        "The optical-engineering relevance and technical contributions of this work are summarized in three points:"
    ], space_after=5, justify=False)

    add_p(doc, [("b", "1. Multispectral optical platform and cross-camera calibration analysis.")], space_after=2, justify=False)
    add_p(doc, [
        "We characterize a compact three-band RGB\u2013LWIR\u2013ultraviolet (UV, 185\u2013260 nm) sensing prototype "
        "and quantitatively compare 6-DoF affine and 8-DoF homography calibration models on seven Harris-corner "
        "correspondences. Leave-one-out cross-validation shows that the 6-DoF affine mapping generalizes better "
        "(3.27 vs. 3.90 px RMSE, with RANSAC inlier RMSE of 1.00 px and all-point \u03c3 = 2.48 px), quantifying "
        "how sub-target registration uncertainty impacts small-flame association.",
    ], space_after=6)

    add_p(doc, [("b", "2. GIoU-discounted simple-support selective Dempster\u2013Shafer fusion (SSF-DS).")], space_after=2, justify=False)
    add_p(doc, [
        "Rather than treating a detected thermal hotspot as a two-sided basic probability assignment or blindly "
        "injecting unmatched thermal projections, we model spatially associated thermal detections as Shafer "
        "simple support functions discounted by generalized intersection over union (GIoU) and fused selectively "
        "onto RGB anchors. This preserves corroboration for aligned true flames while preventing false-positive "
        "cascades under unrelated thermal clutter or cross-session calibration drift.",
    ], space_after=6)

    add_p(doc, [("b", "3. Scene-level solar-blind UV modulation and unified, statistically validated evaluation.")], space_after=2, justify=False)
    add_p(doc, [
        "A non-imaging Hamamatsu R2868 solar-blind UV sensor provides independent scene-level modulation that "
        "preserves target coordinates and intra-frame ranking. Under a strictly unified, SHA-256 de-duplicated "
        "RT-DETR-L benchmark (296 unseen pairs), SSF-DS increases AP50 from 53.16% (RGB-only) to 82.93% "
        "(+29.77 percentage points, paired bootstrap p = 0.001) and 83.54% with UV, significantly outperforming "
        "GIoU decision fusion (80.38%, p = 0.001) and naive D\u2013S (58.71%, p = 0.001). It further avoids the "
        "40.82 pp collapse of naive D\u2013S on shifted-calibration sequences, leads all baselines across 0\u201310 px "
        "registration-shift stress tests, and demonstrates safe operating boundaries on external smoke-obscured "
        "RGBT-3M aerial sequences.",
    ], space_after=7)

    add_p(doc, [
        "We confirm that this manuscript is original, has not been published previously, and is not under "
        "consideration for publication elsewhere. All authors have reviewed and approved the final manuscript "
        "and declare no conflicts of interest. We believe this combination of multispectral optical sensing, "
        "registration error analysis, and interpretable evidential fusion aligns closely with the scope and "
        "readership of ", ("i", "Optical Engineering"), ".",
    ], space_after=8)

    add_p(doc, ["Thank you for considering our manuscript for peer review."], space_after=8, justify=False)

    add_p(doc, [
        "Sincerely,\n",
        ("b", "Bo Dong"), "\n",
        "Corresponding author, on behalf of all authors\n",
        "College of Integrated Circuits and Optoelectronic Chips\n",
        "Shenzhen Technology University, Shenzhen 518118, China\n",
        "Email: dongbo@sztu.edu.cn",
    ], space_after=0, line_spacing=1.15, justify=False)

    doc.save(str(OUT_DOCX))
    print(f"Saved Cover Letter: {OUT_DOCX} ({OUT_DOCX.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build_cover_letter()
