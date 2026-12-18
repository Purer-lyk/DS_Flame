# -*- coding: utf-8 -*-
"""
Task 7: Build the complete revised Optical Engineering (SPIE Journal) manuscript:
  - C:\\lyk\\paper\\optical engineering\\manuscript\\main_Optical_Engineering.docx
  - C:\\lyk\\paper\\optical engineering\\manuscript\\main_oe.tex (spieman.cls)
  - C:\\lyk\\paper\\optical engineering\\README_reproducibility.md

All numbers, equations, tables, and figures are 100% consistent with verified
Task 1-6 outputs under C:\\lyk\\paper\\optical engineering\\results\\ and figures\\.
"""

from pathlib import Path
from lxml import etree
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

ROOT = Path(r"C:\lyk\paper\optical engineering")
FIG_DIR = ROOT / "figures"
MS_DIR = ROOT / "manuscript"
OUT_DOCX = MS_DIR / "main_Optical_Engineering.docx"
OUT_TEX = MS_DIR / "main_oe.tex"
OUT_README = ROOT / "README_reproducibility.md"

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


# ---------------------------------------------------------------------------
# OMML helpers
# ---------------------------------------------------------------------------
def m_el(tag, text=None):
    el = etree.Element(f"{{{M_NS}}}{tag}")
    if text is not None:
        el.text = text
    return el


def w_el(tag, **attrib):
    el = etree.Element(f"{{{W_NS}}}{tag}")
    for k, v in attrib.items():
        el.set(f"{{{W_NS}}}{k}", v)
    return el


def mr(text, style=None, font="Cambria Math", size_half_pt=24):
    r = m_el("r")
    if style is not None:
        rPr_m = m_el("rPr")
        sty = m_el("sty")
        sty.set(f"{{{M_NS}}}val", style)
        rPr_m.append(sty)
        r.append(rPr_m)
    w_rPr = w_el("rPr")
    w_rPr.append(w_el("rFonts", ascii=font, hAnsi=font, cs=font))
    w_rPr.append(w_el("sz", val=str(size_half_pt)))
    w_rPr.append(w_el("szCs", val=str(size_half_pt)))
    r.append(w_rPr)
    t = m_el("t", text)
    if text.startswith(" ") or text.endswith(" "):
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    r.append(t)
    return r


def m_wrap(*nodes):
    e = m_el("e")
    for n in nodes:
        e.append(n)
    return e


def m_sub(base, sub):
    s = m_el("sSub")
    s.append(m_wrap(*base))
    sb = m_el("sub")
    for n in sub:
        sb.append(n)
    s.append(sb)
    return s


def m_subsup(base, sub, sup):
    s = m_el("sSubSup")
    s.append(m_wrap(*base))
    sb = m_el("sub")
    for n in sub:
        sb.append(n)
    s.append(sb)
    sp = m_el("sup")
    for n in sup:
        sp.append(n)
    s.append(sp)
    return s


def m_frac(num, den):
    f = m_el("f")
    nm = m_el("num")
    for n in num:
        nm.append(n)
    dn = m_el("den")
    for n in den:
        dn.append(n)
    f.append(nm)
    f.append(dn)
    return f


def m_delim(inner, beg="(", end=")"):
    d = m_el("d")
    dPr = m_el("dPr")
    bc = m_el("begChr")
    bc.set(f"{{{M_NS}}}val", beg)
    ec = m_el("endChr")
    ec.set(f"{{{M_NS}}}val", end)
    dPr.extend([bc, ec])
    d.append(dPr)
    d.append(m_wrap(*inner))
    return d


def m_acc(base, chr_val="\u0303"):
    acc = m_el("acc")
    accPr = m_el("accPr")
    c = m_el("chr")
    c.set(f"{{{M_NS}}}val", chr_val)
    accPr.append(c)
    acc.append(accPr)
    acc.append(m_wrap(*base))
    return acc


def m_nary(op_chr, sub_nodes, expr_nodes):
    nary = m_el("nary")
    naryPr = m_el("naryPr")
    c = m_el("chr")
    c.set(f"{{{M_NS}}}val", op_chr)
    ll = m_el("limLoc")
    ll.set(f"{{{M_NS}}}val", "undOvr")
    sh = m_el("supHide")
    sh.set(f"{{{M_NS}}}val", "1")
    naryPr.extend([c, ll, sh])
    nary.append(naryPr)
    sb = m_el("sub")
    for n in sub_nodes:
        sb.append(n)
    nary.append(sb)
    nary.append(m_el("sup"))
    nary.append(m_wrap(*expr_nodes))
    return nary


def make_omath(*nodes):
    om = m_el("oMath")
    for n in nodes:
        om.append(n)
    return om


# ---------------------------------------------------------------------------
# DOCX formatting helpers
# ---------------------------------------------------------------------------
def set_run_font(run, name="Times New Roman", size_pt=12, bold=False, italic=False, superscript=False, subscript=False):
    run.font.name = name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.superscript = superscript
    run.font.subscript = subscript
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), name)
    rFonts.set(qn("w:hAnsi"), name)
    rFonts.set(qn("w:cs"), name)
    rFonts.set(qn("w:eastAsia"), "SimSun")


def add_rich_runs(p, segments, size_pt=12):
    for seg in segments:
        if isinstance(seg, str):
            r = p.add_run(seg)
            set_run_font(r, size_pt=size_pt)
        elif isinstance(seg, tuple):
            kind, val = seg[0], seg[1]
            if kind == "b":
                set_run_font(p.add_run(val), size_pt=size_pt, bold=True)
            elif kind == "i":
                set_run_font(p.add_run(val), size_pt=size_pt, italic=True)
            elif kind == "sup":
                set_run_font(p.add_run(val), size_pt=size_pt, superscript=True)
            elif kind == "sub":
                set_run_font(p.add_run(val), size_pt=size_pt, subscript=True)
            elif kind == "omath":
                p._p.append(val)


def add_page_number_footer(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    run = p.add_run()
    set_run_font(run, size_pt=10)
    run._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w")))
    run._r.append(parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w")))
    run._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w")))
    run._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w")))


def add_body_p(doc, segments, first_indent=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.line_spacing = 2.0
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.first_line_indent = Inches(0.25) if first_indent else Inches(0)
    add_rich_runs(p, segments, size_pt=12)
    return p


def add_numbered_item(doc, num_str, lead_bold, segments):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.line_spacing = 2.0
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.left_indent = Inches(0.35)
    pf.first_line_indent = Inches(-0.20)
    set_run_font(p.add_run(f"{num_str} "), size_pt=12)
    set_run_font(p.add_run(lead_bold), size_pt=12, bold=True)
    add_rich_runs(p, segments, size_pt=12)
    return p


def add_h1(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing = 1.15
    pf.space_before = Pt(18)
    pf.space_after = Pt(6)
    pf.keep_with_next = True
    set_run_font(p.add_run(text), size_pt=12, bold=True)
    return p


def add_h2(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing = 1.15
    pf.space_before = Pt(12)
    pf.space_after = Pt(4)
    pf.keep_with_next = True
    set_run_font(p.add_run(text), size_pt=12, bold=True)
    return p


def add_equation(doc, omath_el, eq_num):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing = 1.15
    pf.space_before = Pt(8)
    pf.space_after = Pt(8)
    pf.first_line_indent = Inches(0)
    pf.tab_stops.add_tab_stop(Inches(3.25), WD_TAB_ALIGNMENT.CENTER)
    pf.tab_stops.add_tab_stop(Inches(6.50), WD_TAB_ALIGNMENT.RIGHT)
    set_run_font(p.add_run("\t"), size_pt=12)
    p._p.append(omath_el)
    set_run_font(p.add_run(f"\t({eq_num})"), size_pt=12)
    return p


def add_figure(doc, filename, fig_num, caption_segments, width_in=5.8):
    img_path = FIG_DIR / filename
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf_img = p_img.paragraph_format
    pf_img.line_spacing = 1.0
    pf_img.space_before = Pt(12)
    pf_img.space_after = Pt(4)
    pf_img.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf_cap = p_cap.paragraph_format
    pf_cap.line_spacing = 1.15
    pf_cap.space_before = Pt(0)
    pf_cap.space_after = Pt(12)
    pf_cap.first_line_indent = Inches(0)
    set_run_font(p_cap.add_run(f"Fig. {fig_num} "), size_pt=10, bold=True)
    add_rich_runs(p_cap, caption_segments, size_pt=10)


def set_cell_borders(cell, top=None, bottom=None):
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = tcPr.find(qn("w:tcBorders"))
    if tcBorders is None:
        tcBorders = OxmlElement("w:tcBorders")
        tcPr.append(tcBorders)
    for edge in ("left", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "none")
        tcBorders.append(el)
    for edge, spec in (("top", top), ("bottom", bottom)):
        el = OxmlElement(f"w:{edge}")
        if spec is None:
            el.set(qn("w:val"), "none")
        else:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(spec))
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), "000000")
        tcBorders.append(el)


def set_cell_margins(cell, top=60, bottom=60, left=75, right=75):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def add_spie_table(doc, table_num, caption_text, headers, rows, col_widths_in, col_aligns, font_pt=9.5):
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf_cap = p_cap.paragraph_format
    pf_cap.line_spacing = 1.15
    pf_cap.space_before = Pt(12)
    pf_cap.space_after = Pt(4)
    pf_cap.keep_with_next = True
    set_run_font(p_cap.add_run(f"Table {table_num} "), size_pt=10, bold=True)
    set_run_font(p_cap.add_run(caption_text), size_pt=10)

    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    total_dxa = int(round(sum(col_widths_in) * 1440))
    tblPr = table._tbl.tblPr
    tblW = tblPr.find(qn("w:tblW"))
    if tblW is None:
        tblW = OxmlElement("w:tblW")
        tblPr.append(tblW)
    tblW.set(qn("w:w"), str(total_dxa))
    tblW.set(qn("w:type"), "dxa")

    tblLayout = tblPr.find(qn("w:tblLayout"))
    if tblLayout is None:
        tblLayout = OxmlElement("w:tblLayout")
        tblPr.append(tblLayout)
    tblLayout.set(qn("w:type"), "fixed")

    old_grid = table._tbl.find(qn("w:tblGrid"))
    if old_grid is not None:
        table._tbl.remove(old_grid)
    new_grid = OxmlElement("w:tblGrid")
    col_dxas = [int(round(w * 1440)) for w in col_widths_in]
    for dxa in col_dxas:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(dxa))
        new_grid.append(gc)
    tblPr.addnext(new_grid)

    def _set_tc_width(cell, dxa):
        tcPr = cell._tc.get_or_add_tcPr()
        tcW = tcPr.find(qn("w:tcW"))
        if tcW is None:
            tcW = OxmlElement("w:tcW")
            tcPr.insert(0, tcW)
        tcW.set(qn("w:w"), str(dxa))
        tcW.set(qn("w:type"), "dxa")

    trPr0 = table.rows[0]._tr.get_or_add_trPr()
    trPr0.append(OxmlElement("w:tblHeader"))
    for j, h_text in enumerate(headers):
        cell = table.rows[0].cells[j]
        _set_tc_width(cell, col_dxas[j])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_borders(cell, top=12, bottom=6)
        set_cell_margins(cell, top=70, bottom=70, left=65, right=65)
        p = cell.paragraphs[0]
        p.alignment = col_aligns[j]
        p.paragraph_format.line_spacing = 1.05
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        set_run_font(p.add_run(h_text), size_pt=font_pt, bold=True)

    for i, row_data in enumerate(rows):
        is_last = (i == len(rows) - 1)
        trPr = table.rows[i + 1]._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        for j, val in enumerate(row_data):
            cell = table.rows[i + 1].cells[j]
            _set_tc_width(cell, col_dxas[j])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_borders(cell, top=None, bottom=12 if is_last else None)
            set_cell_margins(cell, top=55, bottom=55, left=65, right=65)
            p = cell.paragraphs[0]
            p.alignment = col_aligns[j]
            p.paragraph_format.line_spacing = 1.05
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            if isinstance(val, tuple) and val[0] == "b":
                set_run_font(p.add_run(val[1]), size_pt=font_pt, bold=True)
            else:
                set_run_font(p.add_run(str(val)), size_pt=font_pt, bold=False)

    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(0)
    p_sp.paragraph_format.space_after = Pt(6)
    p_sp.paragraph_format.line_spacing = 1.0


def build_equations():
    """6 clean, code-consistent OMML equations."""
    eqs = {}

    # Eq (1): 2x3 affine coordinate projection
    def _msup(base, sup):
        s = m_el("sSup")
        s.append(m_wrap(*base))
        sp = m_el("sup")
        for n in sup:
            sp.append(n)
        s.append(sp)
        return s

    eqs[1] = make_omath(
        m_sub([m_acc([mr("p")])], [mr("R")]),
        mr(" = "),
        mr("A", style="b"),
        m_sub([mr("p")], [mr("T")]),
        mr(" + "),
        mr("t", style="b"),
        mr(",    "),
        mr("A", style="b"), mr(" \u2208 "),
        _msup([mr("\u211d", style="p")], [mr("2\u00d72")]),
        mr(",  "),
        mr("t", style="b"), mr(" \u2208 "),
        _msup([mr("\u211d", style="p")], [mr("2")]),
        mr("."),
    )

    # Eq (2): GIoU spatial agreement & discount weight
    eqs[2] = make_omath(
        m_sub([mr("g")], [mr("ij")]),
        mr(" = "),
        mr("GIoU", style="p"),
        m_delim([m_sub([mr("B")], [mr("R,i")]), mr(", "), m_sub([m_acc([mr("B")])], [mr("T,j")])]),
        mr(",    "),
        m_sub([mr("w")], [mr("ij")]),
        mr(" = "),
        m_sub([mr("\u03b1")], [mr("max", style="p")]),
        mr(" \u00b7 "),
        m_frac([m_sub([mr("g")], [mr("ij")]), mr(" + 1")], [mr("2")]),
        mr("   ("),
        m_sub([mr("g")], [mr("ij")]),
        mr(" \u2265 "),
        m_sub([mr("\u03c4")], [mr("g")]),
        mr(")."),
    )

    # Eq (3): RGB two-sided BPA and Thermal Shafer Simple Support Function (SSF)
    eqs[3] = make_omath(
        m_sub([mr("m")], [mr("R")]),
        mr(" = "),
        m_delim([
            m_sub([mr("d")], [mr("R")]), m_sub([mr("c")], [mr("R")]), mr(", "),
            m_sub([mr("d")], [mr("R")]), m_delim([mr("1 \u2212 "), m_sub([mr("c")], [mr("R")])]), mr(", "),
            mr("1 \u2212 "), m_sub([mr("d")], [mr("R")]),
        ]),
        mr(",    "),
        m_subsup([mr("m")], [mr("T")], [m_delim([mr("w")])]),
        mr(" = "),
        m_delim([
            m_sub([mr("w")], [mr("ij")]), m_sub([mr("c")], [mr("T")]), mr(", 0, 1 \u2212 "),
            m_sub([mr("w")], [mr("ij")]), m_sub([mr("c")], [mr("T")]),
        ]),
        mr("."),
    )

    # Eq (4): Normalized Dempster-Shafer combination
    eqs[4] = make_omath(
        m_sub([mr("m")], [mr("RT")]), m_delim([mr("A")]),
        mr(" = "),
        m_frac(
            [
                m_nary(
                    "\u2211",
                    [mr("B \u2229 C = A")],
                    [
                        m_sub([mr("m")], [mr("R")]), m_delim([mr("B")]),
                        m_subsup([mr("m")], [mr("T")], [m_delim([mr("w")])]), m_delim([mr("C")]),
                    ],
                )
            ],
            [mr("1 \u2212 K")],
        ),
        mr(",    K = "),
        m_sub([mr("d")], [mr("R")]),
        m_delim([mr("1 \u2212 "), m_sub([mr("c")], [mr("R")])]),
        m_sub([mr("w")], [mr("ij")]),
        m_sub([mr("c")], [mr("T")]),
        mr("."),
    )

    # Eq (5): Pignistic probability decision score BetP(F)
    eqs[5] = make_omath(
        mr("BetP", style="p"), m_delim([mr("F")]),
        mr(" = "),
        m_sub([mr("m")], [mr("RT")]), m_delim([mr("F")]),
        mr(" + "),
        m_frac([mr("1")], [mr("2")]),
        m_sub([mr("m")], [mr("RT")]), m_delim([mr("\u0398")]),
        mr("."),
    )

    # Eq (6): Scene-level UV BPA and closed-form D-S modulated scene score q_s
    eqs[6] = make_omath(
        m_sub([mr("m")], [mr("UV", style="p")]),
        mr(" = "),
        m_delim([
            mr("\u03c1"), m_sub([mr("v")], [mr("t")]), mr(", "),
            mr("\u03c1"), m_delim([mr("1 \u2212 "), m_sub([mr("v")], [mr("t")])]), mr(", "),
            mr("1 \u2212 \u03c1"),
        ]),
        mr(",    "),
        m_sub([mr("q")], [mr("s")]),
        mr(" = "),
        m_frac(
            [
                m_sub([mr("p")], [mr("s")]),
                m_delim([mr("\u03c1"), m_sub([mr("v")], [mr("t")]), mr(" + 1 \u2212 \u03c1")]),
            ],
            [
                mr("1 \u2212 "),
                m_sub([mr("p")], [mr("s")]), mr("\u03c1"), m_delim([mr("1 \u2212 "), m_sub([mr("v")], [mr("t")])]),
                mr(" \u2212 "),
                m_delim([mr("1 \u2212 "), m_sub([mr("p")], [mr("s")])]), mr("\u03c1"), m_sub([mr("v")], [mr("t")]),
            ],
        ),
        mr("."),
    )

    # Eq (7): Final UV-modulated candidate fire confidence score z_i
    eqs[7] = make_omath(
        m_sub([mr("z")], [mr("i")]),
        mr(" = "),
        m_frac([m_sub([mr("q")], [mr("s")])], [m_sub([mr("p")], [mr("s")])]),
        mr(" \u00b7 "),
        m_sub([mr("s")], [mr("i")]),
        mr("    ("),
        m_sub([mr("p")], [mr("s")]),
        mr(" > 0)."),
    )

    return eqs


ABSTRACT_TEXT = (
    "Small-flame monitoring with co-mounted visible (RGB) and long-wave infrared (LWIR) cameras is limited "
    "by cross-camera registration uncertainty, where a 2\u20133 pixel geometric offset represents a substantial "
    "fraction of a 20-pixel flame target. We present a multispectral RGB\u2013thermal\u2013ultraviolet (UV) "
    "sensing platform and a GIoU-discounted simple-support selective Dempster\u2013Shafer (SSF-DS) fusion "
    "framework. Seven-point calibration confirms that a 6-DoF affine mapping achieves lower leave-one-out "
    "reprojection error (3.27 pixels) than an 8-DoF homography (3.90 pixels). To prevent false alarms from "
    "disjoint hot objects and calibration drift, thermal detections are modeled as Shafer simple support "
    "functions discounted by generalized intersection over union (GIoU) and fused selectively onto RGB "
    "anchors without injecting unmatched thermal projections; solar-blind UV activity (185\u2013260 nm) "
    "provides scene-level modulation. Under a unified, de-duplicated RT-DETR-L protocol (296 strict unseen "
    "pairs), SSF-DS raises AP50 from 53.16% (RGB-only) to 82.93% (+29.77 percentage points, p = 0.001) and "
    "83.54% with UV, outperforming GIoU fusion (80.38%, p = 0.001) and naive D\u2013S (58.71%, p = 0.001) "
    "while maintaining zero degradation on shifted-calibration sequences and graceful resilience under "
    "0\u201315 pixel registration shifts."
)


REFERENCES = [
    ["1. J. Dai et al., \"FireDet: A framework for precise detection and localization of small-scale fire,\" ", ("i", "Fire Saf. J. "), ("b", "162"), ", 104737 (2026) [doi:10.1016/j.firesaf.2026.104737]."],
    ["2. D. Gragnaniello et al., \"FLAME: Fire detection in videos combining a deep neural network with a model-based motion analysis,\" ", ("i", "Neural Comput. Appl. "), ("b", "37"), ", 6181\u20136197 (2025) [doi:10.1007/s00521-024-10963-z]."],
    ["3. M. H. Mozaffari et al., \"Automatic flame detection: Evaluation of deep learning algorithms using a custom thermal image dataset,\" ", ("i", "Fire Technol. "), ("b", "61"), ", 5789\u20135813 (2025) [doi:10.1007/s10694-025-01810-1]."],
    ["4. M. Vollmer and K.-P. M\u00f6llmann, ", ("i", "Infrared Thermal Imaging: Fundamentals, Research and Applications"), ", 2nd ed., Wiley-VCH, Weinheim (2018)."],
    ["5. G. C. Holst, ", ("i", "Common Sense Approach to Thermal Imaging"), ", SPIE Press, Bellingham, WA (2000)."],
    ["6. Hamamatsu Photonics, \"UVtron R2868: Flame and discharge sensor,\" Manufacturer product specifications, https://www.hamamatsu.com (accessed 17 October 2026)."],
    ["7. R. S. Blum and Z. Liu, ", ("i", "Multi-Sensor Image Fusion and Its Applications"), ", CRC Press, Boca Raton (2005)."],
    ["8. R. Hartley and A. Zisserman, ", ("i", "Multiple View Geometry in Computer Vision"), ", 2nd ed., Cambridge University Press, Cambridge (2004)."],
    ["9. Z. Zhang, \"A flexible new technique for camera calibration,\" ", ("i", "IEEE Trans. Pattern Anal. Mach. Intell. "), ("b", "22"), ", 1330\u20131334 (2000) [doi:10.1109/34.888718]."],
    ["10. S. Vidas et al., \"A mask-based approach for the geometric calibration of thermal-infrared cameras,\" ", ("i", "IEEE Trans. Instrum. Meas. "), ("b", "61"), ", 1625\u20131635 (2012) [doi:10.1109/TIM.2012.2182851]."],
    ["11. J. Rangel, S. Soldan, and A. Kroll, \"3D thermal imaging: Fusion of thermography and depth cameras,\" in ", ("i", "Proc. Int. Conf. Quant. InfraRed Thermogr. (QIRT)"), " (2014)."],
    ["12. W. Sun et al., \"A study on flame detection method combining visible light and thermal infrared multimodal images,\" ", ("i", "Fire Technol. "), ("b", "61"), ", 2167\u20132188 (2025) [doi:10.1007/s10694-024-01676-9]."],
    ["13. Y. Xu et al., \"MCDet: Target-aware fusion for RGB-T fire detection,\" ", ("i", "Forests "), ("b", "16"), ", 1088 (2025) [doi:10.3390/f16071088]."],
    ["14. H. Yu et al., \"Robust RGB-T object detection via quality-aware decision fusion based on Dempster\u2013Shafer theory,\" ", ("i", "IEEE Sens. J. "), ("b", "25"), ", 26051\u201326064 (2025) [doi:10.1109/JSEN.2025.3566381]."],
    ["15. D. Yu et al., \"A DETR-based evidential RGB-NIR data fusion framework for fire and smoke detection,\" ", ("i", "IEEE Access "), ("b", "13"), ", 171287\u2013171301 (2025) [doi:10.1109/ACCESS.2025.3616037]."],
    ["16. A. Dallil, M. Oussalah, and A. Ouldali, \"Sensor fusion and target tracking using evidential data association,\" ", ("i", "IEEE Sens. J. "), ("b", "13"), ", 285\u2013293 (2013) [doi:10.1109/JSEN.2012.2213892]."],
    ["17. Y. Dong et al., \"A novel multi-criteria discounting combination approach for multi-sensor fusion,\" ", ("i", "IEEE Sens. J. "), ("b", "19"), ", 9411\u20139421 (2019) [doi:10.1109/JSEN.2019.2922769]."],
    ["18. G. Shafer, ", ("i", "A Mathematical Theory of Evidence"), ", Princeton University Press, Princeton (1976)."],
    ["19. P. Smets, \"Decision making in the TBM: The necessity of the pignistic transformation,\" ", ("i", "Int. J. Approx. Reason. "), ("b", "38"), ", 133\u2013147 (2005) [doi:10.1016/j.ijar.2004.05.003]."],
    ["20. F. Smarandache and J. Dezert, \"Proportional conflict redistribution rules for information fusion,\" arXiv:cs/0408064 (2005)."],
    ["21. Y. Zhang, X. Rui, and W. Song, \"A UAV-based multi-scenario RGB-thermal dataset and fusion model for enhanced forest fire detection,\" ", ("i", "Remote Sens. "), ("b", "17"), ", 2593 (2025) [doi:10.3390/rs17152593]."],
    ["22. C. Harris and M. Stephens, \"A combined corner and edge detector,\" in ", ("i", "Proc. Alvey Vision Conf."), ", pp. 147\u2013151 (1988)."],
    ["23. M. A. Fischler and R. C. Bolles, \"Random sample consensus: A paradigm for model fitting with applications to image analysis and automated cartography,\" ", ("i", "Commun. ACM "), ("b", "24"), ", 381\u2013395 (1981)."],
    ["24. Y. Zhao et al., \"DETRs beat YOLOs on real-time object detection,\" in ", ("i", "Proc. IEEE/CVF Conf. Comput. Vis. Pattern Recognit. (CVPR)"), ", pp. 16965\u201316974 (2024)."],
    ["25. H. Rezatofighi et al., \"Generalized intersection over union: A metric and a loss for bounding box regression,\" in ", ("i", "Proc. IEEE/CVF Conf. Comput. Vis. Pattern Recognit. (CVPR)"), ", pp. 658\u2013666 (2019)."],
    ["26. H. W. Kuhn, \"The Hungarian method for the assignment problem,\" ", ("i", "Nav. Res. Logist. Q. "), ("b", "2"), ", 83\u201397 (1955) [doi:10.1002/nav.3800020109]."],
    ["27. B. Efron and R. J. Tibshirani, ", ("i", "An Introduction to the Bootstrap"), ", Chapman & Hall/CRC, New York (1994)."],
    ["28. X. Chen et al., \"FireMan-UAV-RGBT: A multimodal aerial dataset for fire detection,\" in ", ("i", "Proc. IEEE Int. Conf. Emerg. Technol. Factory Autom. (ETFA)"), " (2024) [doi:10.1109/ETFA61755.2024.10710657]."],
]


def build_docx():
    MS_DIR.mkdir(parents=True, exist_ok=True)
    word_count = len(ABSTRACT_TEXT.split())
    assert word_count <= 200, f"Abstract exceeds OE 200-word limit: {word_count} words"
    print(f"Abstract word count verified: {word_count} / 200 words (PASS)")

    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Inches(8.5)
    sec.page_height = Inches(11.0)
    sec.top_margin = Inches(1.0)
    sec.bottom_margin = Inches(1.0)
    sec.left_margin = Inches(1.0)
    sec.right_margin = Inches(1.0)
    sec.footer_distance = Inches(0.5)
    add_page_number_footer(sec)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.font.color.rgb = RGBColor(0, 0, 0)

    eqs = build_equations()

    # TITLE BLOCK
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_title.paragraph_format.line_spacing = 1.15
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(12)
    set_run_font(
        p_title.add_run(
            "Registration-Uncertainty-Aware Selective Evidence Fusion for Multispectral "
            "RGB\u2013Thermal\u2013UV Small-Flame Detection"
        ),
        size_pt=16, bold=True,
    )

    p_auth = doc.add_paragraph()
    p_auth.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_auth.paragraph_format.line_spacing = 1.15
    p_auth.paragraph_format.space_after = Pt(6)
    add_rich_runs(p_auth, [
        ("b", "Yankuan Li,"), ("sup", "a"),
        ("b", " Bo Dong,"), ("sup", "a,*"),
        ("b", " Hui Jia,"), ("sup", "a"),
        ("b", " Zhuojun Wang,"), ("sup", "a"),
        ("b", " and Senpeng Zhang"), ("sup", "a"),
    ], size_pt=12)

    p_aff = doc.add_paragraph()
    p_aff.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_aff.paragraph_format.line_spacing = 1.15
    p_aff.paragraph_format.space_after = Pt(4)
    add_rich_runs(p_aff, [
        ("sup", "a"),
        "Shenzhen Technology University, College of Integrated Circuits and Optoelectronic Chips, Shenzhen, 518118, China",
    ], size_pt=10)

    p_corr = doc.add_paragraph()
    p_corr.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_corr.paragraph_format.line_spacing = 1.15
    p_corr.paragraph_format.space_after = Pt(12)
    add_rich_runs(p_corr, [
        ("sup", "*"), "Address all correspondence to Bo Dong, ", ("i", "dongbo@sztu.edu.cn"),
    ], size_pt=10)

    # ABSTRACT & KEYWORDS
    p_abs = doc.add_paragraph()
    p_abs.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_abs.paragraph_format.line_spacing = 1.2
    p_abs.paragraph_format.space_after = Pt(6)
    add_rich_runs(p_abs, [("b", "Abstract. "), ABSTRACT_TEXT], size_pt=10)

    p_kw = doc.add_paragraph()
    p_kw.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_kw.paragraph_format.line_spacing = 1.2
    p_kw.paragraph_format.space_after = Pt(14)
    add_rich_runs(p_kw, [
        ("b", "Keywords: "),
        "multispectral sensing, thermal infrared imaging, camera registration, small-flame detection, "
        "Dempster\u2013Shafer fusion, ultraviolet flame sensor.",
    ], size_pt=10)

    # =========================================================================
    # SECTION 1: INTRODUCTION
    # =========================================================================
    add_h1(doc, "1 Introduction")

    add_body_p(doc, [
        "Early-stage small flames occupy only a few dozen pixels in wide-field optical imagery, exhibit weak "
        "spatial boundaries, and fluctuate rapidly in brightness and shape, making reliable localization "
        "challenging in cluttered environments.", ("sup", "1\u20133"),
        " Single-band optical monitoring faces complementary physical limitations: visible (RGB, 400\u2013700 nm) "
        "cameras are susceptible to visually similar light sources and reflections, whereas uncooled long-wave "
        "infrared (LWIR, 8\u201314 \u03bcm) microbolometers respond strongly to non-fire hot surfaces such as "
        "heaters, lamps, or electrical components.", ("sup", "4,5"),
        " Combining visible and thermal infrared cameras with a solar-blind ultraviolet (UV, 185\u2013260 nm) "
        "flame sensor provides physically complementary spectral cues across three distinct optical bands.",
        ("sup", "6,7"),
    ], first_indent=False)

    add_body_p(doc, [
        "In compact, low-cost multispectral platforms where RGB and LWIR cameras are rigidly mounted side by "
        "side with a non-zero optical baseline, cross-camera geometric alignment introduces an unavoidable "
        "registration uncertainty.", ("sup", "8\u201311"),
        " When a target flame spans only ~20 pixels along its short side, a residual reprojection or parallax "
        "offset of 2\u20134 pixels already constitutes 10%\u201320% of the target width. Standard intersection over "
        "union (IoU) matching decays rapidly under such sub-target offsets, while naive decision-level fusion "
        "suffers from two failure modes: (i) injecting unmatched thermal projections into the fused output "
        "causes severe false-positive cascades whenever working distance or mounting alignment drifts across "
        "sessions, and (ii) modeling a detected thermal hotspot as a two-sided Dempster\u2013Shafer (D\u2013S) "
        "basic probability assignment (BPA) erroneously assigns mass to the non-fire hypothesis whenever "
        "thermal detector confidence is moderate, penalizing genuine small flames.",
    ])

    add_body_p(doc, [
        "Recent multimodal fire detection studies have explored generalized IoU (GIoU) decision fusion for "
        "weakly aligned RGB\u2013thermal cameras,", ("sup", "12"),
        " feature-level cross-modal aggregation (MCDet),", ("sup", "13"),
        " quality-aware D\u2013S RGB\u2013T fusion,", ("sup", "14"),
        " and DETR-based evidential visible\u2013NIR fusion.", ("sup", "15"),
        " Foundational work in evidential data association and multi-criteria discounting further established "
        "how spatial compatibility can regulate sensor combination.", ("sup", "16\u201320"),
        " However, rigorous evaluation under a unified detector configuration, strict de-duplication, "
        "cross-session calibration drift, and controlled registration-shift stress tests remains limited.",
    ])

    add_body_p(doc, [
        "To address these gaps, this study makes three contributions:"
    ])
    add_numbered_item(doc, "1.", "Multispectral optical platform and calibration error analysis. ", [
        "We characterize a three-band RGB\u2013LWIR\u2013UV sensing platform and quantitatively compare 6-DoF "
        "affine and 8-DoF homography transformations on seven Harris-corner correspondences, showing that "
        "the 6-DoF affine model achieves lower leave-one-out reprojection error (3.27 vs. 3.90 pixels) and "
        "quantifying its impact on 20-pixel small-flame targets.",
    ])
    add_numbered_item(doc, "2.", "GIoU-discounted simple-support selective D\u2013S fusion (SSF-DS). ", [
        "We formulate thermal detections as Shafer simple support functions discounted by normalized GIoU "
        "and fused selectively onto RGB anchors without injecting unmatched thermal projections, coupled "
        "with single-parameter scene-level UV modulation.",
    ])
    add_numbered_item(doc, "3.", "Unified, de-duplicated validation and registration stress testing. ", [
        "Using a single consistent RT-DETR-L configuration on strictly de-duplicated pairs (n = 296), "
        "date-grouped sessions (shifted vs. aligned), 0\u201315 pixel registration-shift stress tests, "
        "parameter sensitivity scans, and external smoke-obscured RGBT-3M aerial sequences,", ("sup", "21"),
        " we establish statistically significant gains (paired bootstrap, p = 0.001) and clear operating boundaries.",
    ])

    # =========================================================================
    # SECTION 2: MULTISPECTRAL OPTICAL SENSING SYSTEM AND CALIBRATION
    # =========================================================================
    add_h1(doc, "2 Multispectral Optical Sensing System and Calibration")

    add_h2(doc, "2.1 Three-Channel Optical Sensing Architecture")

    add_body_p(doc, [
        "The multispectral early-fire detection prototype integrates a visible-band RGB camera, an uncooled "
        "LWIR thermal camera, and a non-imaging solar-blind UV flame tube on a compact rigid mount (Fig. 1). "
        "Table 1 summarizes the optical and sensing specifications of the three channels. The visible and "
        "thermal optical centers are vertically aligned to constrain parallax primarily along the vertical "
        "axis. Video frames from the two imaging channels are paired by acquisition timestamp, while the "
        "Hamamatsu R2868 UVtron tube records binary scene-level UV discharge activity within 185\u2013260 nm "
        "(insensitive to ambient visible and solar background radiation) without spatial localization.",
        ("sup", "6"),
        " An onboard Raspberry Pi 5 (BCM2712 quad-core Arm Cortex-A76) hosts acquisition and control; in this "
        "paper, all detection and fusion benchmarks are evaluated offline under a reproducible protocol, and "
        "downstream actuator suppression is outside the experimental scope.",
    ], first_indent=False)

    add_spie_table(
        doc, 1,
        "Optical and sensing specifications of the three-channel multispectral prototype.",
        headers=["Channel", "Sensor Module", "Spectral Band", "Resolution / Output", "Key Optical Parameters"],
        rows=[
            ["Visible (RGB)", "SYD 2-MP module", "400\u2013700 nm", "1920 \u00d7 1080 (30 fps)", "f = 3 mm, FOV \u2248 95\u00b0"],
            ["Thermal (LWIR)", "AC020 microbolometer", "8\u201314 \u03bcm", "256 \u00d7 192, 8-bit (50 fps)", "Uncooled LWIR; vertically co-mounted"],
            ["Ultraviolet (UV)", "Hamamatsu R2868", "185\u2013260 nm", "Binary scene trigger", "Solar-blind Ni-electrode tube, non-imaging"],
        ],
        col_widths_in=[1.10, 1.35, 1.00, 1.35, 1.70],
        col_aligns=[WD_ALIGN_PARAGRAPH.LEFT] * 5,
        font_pt=9.5,
    )

    add_figure(
        doc, "Fig1_hardware.png", 1,
        ["Hardware layout of the RGB\u2013LWIR\u2013UV multispectral sensing prototype showing the vertically "
         "aligned RGB and thermal cameras, solar-blind UV sensor, and downstream suppression actuator."],
        width_in=2.9,
    )

    add_body_p(doc, [
        "Figure 2 illustrates the end-to-end multispectral fusion workflow. Separately fine-tuned RGB and "
        "thermal detectors generate single-class fire bounding boxes and confidence scores at a common "
        "448 \u00d7 448 input resolution. Thermal detections are mapped into the RGB image plane via the "
        "calibrated affine transform, associated with RGB candidates through GIoU-weighted Hungarian "
        "matching, and combined via selective simple-support D\u2013S fusion. Finally, the non-imaging UV "
        "trigger modulates the scene-level confidence without altering target bounding-box coordinates.",
    ])

    add_figure(
        doc, "Fig2_workflow.png", 2,
        ["Multispectral fusion workflow. Calibrated affine projection maps thermal detections into RGB "
         "coordinates for GIoU-discounted simple-support D\u2013S fusion, followed by scene-level UV modulation."],
        width_in=5.8,
    )

    add_h2(doc, "2.2 Cross-Camera Geometric Calibration and Error Propagation")

    add_body_p(doc, [
        "Cross-camera spatial correspondence is established using seven manually verified Harris-corner "
        "feature pairs captured under the fixed mounting geometry (Fig. 3).", ("sup", "22"),
        " In standard planar calibration, both a 6-DoF affine transformation and an 8-DoF projective "
        "homography can map thermal pixel coordinates ", ("i", "p"), ("sub", "T"),
        " into RGB coordinates ", ("omath", make_omath(m_sub([m_acc([mr("p")])], [mr("R")]))), ":",
        ("sup", "8,9"),
    ], first_indent=False)

    add_equation(doc, eqs[1], 1)

    add_body_p(doc, [
        "To select the geometric model with better out-of-sample generalization on seven correspondence pairs, "
        "we performed a quantitative fit and leave-one-out (LOO) cross-validation audit comparing least-squares "
        "6-DoF affine, RANSAC 6-DoF affine,", ("sup", "23"),
        " and 8-DoF homography transformations. While least-squares affine and homography achieve nearly "
        "identical training fit RMSE (1.9336 px vs. 1.9250 px), the 6-DoF affine model achieves a substantially "
        "lower LOO reprojection RMSE (3.2673 px vs. 3.9016 px; Fig. 9(b)) because estimating eight projective "
        "parameters from seven pairs overfits corner noise. Using RANSAC with a 3-pixel threshold rejects one "
        "peripheral outlier (6/7 inliers), yielding an inlier fit RMSE of 0.9969 px and an all-point RMSE of "
        "\u03c3", ("sub", "reg"), " = 2.4799 px. We therefore adopt the 6-DoF RANSAC affine matrix throughout "
        "all experiments (Fig. 4).",
    ], first_indent=False)

    add_figure(
        doc, "Fig3_calibration_pairs.png", 3,
        ["Seven RGB\u2013thermal Harris-corner correspondence pairs used to estimate and cross-validate the "
         "fixed-geometry cross-camera coordinate transformation."],
        width_in=4.5,
    )

    add_figure(
        doc, "Fig4_calibration_overlay.png", 4,
        ["Overlay of RGB detections and affine-projected thermal candidate regions in common RGB coordinates, "
         "with the small-flame target region enlarged."],
        width_in=5.2,
    )

    add_body_p(doc, [
        "Crucially, across our 368 human-annotated RGB flame boxes, the median box short side is only "
        "20.00 pixels in 320 \u00d7 320 native coordinates (355 of 368 boxes, or 96.5%, have a short side "
        "below 32 pixels after 448 \u00d7 448 resizing). Consequently, the nominal registration uncertainty "
        "\u03c3", ("sub", "reg"), " = 2.48 px equals 12.4% of the median flame width, and any working-distance "
        "change introduces additional optical parallax \u0394u = f B \u0394(1/Z). This physical scaling "
        "explains why rigid IoU matching loses associations on small flames and motivates a fusion rule that "
        "is both tolerant to small sub-target offsets and safe under large cross-session drift.",
    ])

    # =========================================================================
    # SECTION 3: METHODOLOGY
    # =========================================================================
    add_h1(doc, "3 Registration-Uncertainty-Aware Selective Evidence Fusion")

    add_h2(doc, "3.1 Single-Modality Small-Flame Candidate Generation")

    add_body_p(doc, [
        "To ensure consistent detector and fusion conclusions, all local prototype experiments use a single "
        "unified detector configuration: fully fine-tuned RT-DETR-L models (HGNetv2 backbone, hybrid AIFI/CCFF "
        "encoder, and deformable transformer decoder; 32.81M parameters) trained separately on the RGB "
        "(2,084 images) and thermal (1,959 images) training partitions for 12 epochs using AdamW (initial "
        "learning rate 1.5 \u00d7 10", ("sup", "\u22124"), ").", ("sup", "24"),
        " On the standalone validation sets at 448 \u00d7 448 with an 80-prediction cap and no extra NMS, "
        "RT-DETR-L achieves 75.56% AP50 (60.77% small-box AP50) in RGB and 96.28% AP50 (81.10% small-box AP50) "
        "in thermal imagery, outperforming early YOLO26n (69.07% / 89.83% AP50) and stride-4 YOLO26n-P2 "
        "(62.74% / 90.19% AP50). Because all fusion methods in Sec. 4 operate on the exact same cached "
        "RT-DETR-L candidate sets, any performance gain is isolated strictly to the fusion rule. On an "
        "NVIDIA RTX 5070 GPU, lightweight YOLO26n inference runs at 0.4 ms/frame; on-device Raspberry Pi 5 "
        "quantized latency profiling is left for future deployment engineering.",
    ], first_indent=False)

    add_h2(doc, "3.2 GIoU-Discounted Simple-Support Dempster\u2013Shafer Fusion")

    add_body_p(doc, [
        "Let \u0398 = {F, N} denote the binary frame of discernment for fire (F) and non-fire (N) hypotheses.",
        ("sup", "18"),
        " For each RGB candidate box ", ("omath", make_omath(m_sub([mr("B")], [mr("R,i")]))),
        " and affine-projected thermal candidate ", ("omath", make_omath(m_sub([m_acc([mr("B")])], [mr("T,j")]))),
        " with detector confidences ", ("i", "c"), ("sub", "R"), ", ", ("i", "c"), ("sub", "T"),
        " \u2265 0.10, we compute pairwise Generalized IoU (GIoU)", ("sup", "25"),
        " and solve one-to-one optimal assignment via the Hungarian algorithm", ("sup", "26"),
        " subject to ", ("i", "g"), ("sub", "ij"), " \u2265 \u03c4", ("sub", "g"),
        " (default \u03c4", ("sub", "g"), " = 0.0). Unlike standard IoU, GIoU captures spatial proximity under "
        "sub-target parallax without inflating box areas. The spatial discount weight is defined as",
    ], first_indent=False)

    add_equation(doc, eqs[2], 2)

    add_body_p(doc, [
        "where \u03b1", ("sub", "max"), " = 0.85 bounds the maximum thermal evidence weight. Note that our "
        "thermal sensor outputs 8-bit imagery rather than a radiometrically calibrated temperature matrix; "
        "accordingly, thermal evidence is derived directly from detector confidence ", ("i", "c"), ("sub", "T"),
        " without assuming uncalibrated physical temperature scales.",
    ], first_indent=False)

    add_body_p(doc, [
        "A key insight of this work is the asymmetric evidential role of the anchor and corroborating "
        "modalities. The RGB anchor candidate is assigned a two-sided discounted BPA with reliability "
        "d", ("sub", "R"), " = 0.85 (retaining epistemic uncertainty u", ("sub", "R"), " = 0.15 for weak "
        "visual appearance). In contrast, a spatially associated thermal detection is modeled as a Shafer "
        "simple support function (SSF)", ("sup", "18"),
        " that allocates mass ", ("i", "w"), ("sub", "ij"), ("i", "c"), ("sub", "T"),
        " exclusively to F and leaves the remainder uncommitted to \u0398 (zero mass on N):",
    ])

    add_equation(doc, eqs[3], 3)

    add_body_p(doc, [
        "Modeling the matched thermal detection as an SSF avoids a subtle flaw of standard two-sided thermal "
        "BPAs: a genuine small flame detected in LWIR with moderate confidence (e.g., c", ("sub", "T"),
        " = 0.30) should provide positive thermal corroboration rather than 70% proof of non-fire. Combining "
        "m", ("sub", "R"), " and m", ("sub", "T"), ("sup", "(w)"), " via Dempster's normalized rule gives",
    ], first_indent=False)

    add_equation(doc, eqs[4], 4)

    add_body_p(doc, [
        "for every nonempty A \u2286 \u0398, where the conflict mass K is strictly bounded below 0.95. "
        "The fused candidate score is computed via Smets' pignistic transformation:", ("sup", "19"),
    ], first_indent=False)

    add_equation(doc, eqs[5], 5)

    add_body_p(doc, [
        "Crucially, two target-consistency safeguards govern unmatched candidates: (1) any RGB candidate "
        "without a spatially compatible thermal match (w", ("sub", "ij"), " = 0) retains its original RGB "
        "confidence unchanged, so an unrelated hot object elsewhere in the frame cannot inflate a visual "
        "imitation; and (2) unmatched projected thermal detections are not blindly injected as standalone "
        "outputs, preventing catastrophic false-positive surges when cross-session calibration drifts.",
    ], first_indent=False)

    add_h2(doc, "3.3 Scene-Level Ultraviolet Evidence Modulation")

    add_body_p(doc, [
        "Because the Hamamatsu R2868 sensor provides a non-imaging binary scene trigger v", ("sub", "t"),
        " \u2208 {0, 1}, it enters strictly at the scene level without altering target localization. "
        "Let s", ("sub", "i"), " denote the visual-stage fire score of the i-th candidate box in frame t "
        "(equal to BetP(F) from Eq. (5) for thermally matched candidates and c", ("sub", "R,i"),
        " for unmatched RGB candidates), and let p", ("sub", "s"), " = max", ("sub", "i"), " s", ("sub", "i"),
        " denote the peak visual fire score of the frame. Applying the same normalized Dempster\u2013Shafer "
        "combination rule as Eq. (4) to the scene visual BPA m", ("sub", "vis"), " = (p", ("sub", "s"),
        ", 1 \u2212 p", ("sub", "s"), ", 0) and the UV scene BPA m", ("sub", "UV"), " (with evidence strength "
        "\u03c1 = 0.50) yields the modulated scene fire score q", ("sub", "s"), " = (m", ("sub", "vis"),
        " \u2295 m", ("sub", "UV"), ")(F) in closed form:",
    ], first_indent=False)

    add_equation(doc, eqs[6], 6)

    add_body_p(doc, [
        "Using the scene modulation ratio q", ("sub", "s"), "/p", ("sub", "s"),
        ", the final UV-modulated fire confidence score z", ("sub", "i"),
        " of the i-th candidate box in frame t is obtained by uniform rescaling:",
    ], first_indent=False)

    add_equation(doc, eqs[7], 7)

    add_body_p(doc, [
        "where z", ("sub", "i"), " replaces s", ("sub", "i"),
        " as the final detection score for candidate i (and no candidates are created when a frame is empty). "
        "Uniform scaling preserves all bounding-box coordinates, candidate counts, and intra-frame ranking "
        "while promoting frames corroborated by solar-blind UV emission.",
    ], first_indent=False)

    # =========================================================================
    # SECTION 4: EXPERIMENTAL RESULTS AND ANALYSIS
    # =========================================================================
    add_h1(doc, "4 Experimental Results and Analysis")

    add_h2(doc, "4.1 Datasets, De-Duplication Audit, and Evaluation Protocol")

    add_body_p(doc, [
        "Figure 5 shows representative public and self-collected RGB and thermal images. The prototype dataset "
        "contains 1,528 timestamp-synchronized RGB\u2013thermal\u2013UV pairs logged with verified hardware UV "
        "status, of which 372 pairs carry independent human-annotated RGB bounding boxes (368 flame boxes and "
        "4 empty-scene frames) spanning two distinct acquisition sessions: May 23 (74 pairs, exhibiting "
        "cross-session calibration shift where projected thermal boxes achieve 0/70 IoU \u2265 0.50 overlap) "
        "and August 8 (298 pairs, well-aligned under the fixed calibration). A strict SHA-256 hash audit "
        "identified 74 thermal images and 4 RGB images overlapping with the detector training partitions. "
        "To eliminate data leakage, we report results separately on (i) all 372 labeled pairs, (ii) the "
        "strictly unseen, de-duplicated subset of 296 pairs (zero byte-level overlap in either modality), "
        "(iii) May 23 (74 pairs), and (iv) August 8 (298 pairs). All methods share the exact same RT-DETR-L "
        "candidate pools and are evaluated with 101-point COCO AP50, AP50\u201395, small-box AP50 (<32 px "
        "at 448 \u00d7 448), and 1,000-resample paired bootstrap 95% confidence intervals.", ("sup", "27"),
    ], first_indent=False)

    add_figure(
        doc, "Fig5_sensing_samples.png", 5,
        ["Representative multispectral sensing data: (a) public thermal data; (b) public RGB data; "
         "(c) self-collected LWIR thermal image; (d) timestamp-synchronized self-collected RGB image."],
        width_in=5.0,
    )

    add_h2(doc, "4.2 Unified Multimodal Fusion Benchmark and Statistical Significance")

    add_body_p(doc, [
        "Table 2 and Fig. 8 compare ten single-modality and fusion strategies on identical RT-DETR-L "
        "candidates. Three findings stand out. First, naive D\u2013S with unmatched thermal injection suffers "
        "catastrophic degradation on the shifted May 23 session (AP50 collapses from 59.89% to 19.07%), "
        "dragging overall AP50 down to 40.67%\u2014worse than RGB-only (53.15%). Second, removing blind "
        "injection rescues May 23 to 59.89% (zero degradation) across all RGB-anchored methods, confirming "
        "the value of selective anchoring. Third, our GIoU-discounted Simple-Support Selective D\u2013S "
        "(SSF-DS) achieves the highest accuracy on every subset: on the strictly unseen 296-pair set, "
        "SSF-DS (RGB+Thermal) reaches 82.93% AP50 (83.44% small-box AP50, 41.04% AP50\u201395), and adding "
        "scene-level UV reaches 83.54% AP50.",
    ], first_indent=False)

    add_spie_table(
        doc, 2,
        "Unified multimodal fusion benchmark on identical RT-DETR-L candidates across all labeled pairs (n = 372), "
        "strictly unseen de-duplicated pairs (n = 296), shifted May 23 (n = 74), and aligned Aug 8 (n = 298). "
        "All values are percentages; bold indicates best.",
        headers=["Method", "All 372 AP50", "Unseen 296 AP50", "Unseen Small AP50", "Unseen AP50\u201395", "May 23 AP50", "Aug 8 AP50"],
        rows=[
            ["RGB-only", "53.15", "53.16", "54.16", "26.07", "59.89", "54.34"],
            ["Thermal-only (projected)", "0.60", "0.88", "0.70", "0.09", "0.00", "0.96"],
            ["Naive D\u2013S (unmatched inj.)", "40.67", "58.71", "59.29", "28.81", "19.07", "73.72"],
            ["D\u2013S + PCR5", "66.84", "68.77", "69.96", "33.58", "59.89", "70.66"],
            ["Two-Sided IoU Selective D\u2013S", "69.31", "71.90", "72.96", "35.12", "59.89", "73.73"],
            ["Thermal-Cond. RGB Threshold", "69.72", "72.30", "73.43", "35.28", "59.89", "74.23"],
            ["Weighted Average", "73.04", "76.01", "76.84", "37.07", "59.89", "78.00"],
            ["GIoU Decision Fusion (Sun 2025)", "76.64", "80.38", "81.06", "39.64", "59.89", "82.49"],
            ["Proposed SSF-DS (RGB+Thermal)", "78.73", "82.93", "83.44", "41.04", "59.89", "84.96"],
            ["Proposed SSF-DS + UV", ("b", "79.68"), ("b", "83.54"), ("b", "83.94"), ("b", "41.28"), ("b", "60.54"), ("b", "85.38")],
        ],
        col_widths_in=[1.88, 0.72, 0.80, 0.84, 0.80, 0.73, 0.73],
        col_aligns=[WD_ALIGN_PARAGRAPH.LEFT] + [WD_ALIGN_PARAGRAPH.RIGHT] * 6,
        font_pt=8.8,
    )

    add_figure(
        doc, "Fig8_benchmark_comparison.png", 8,
        ["Detection AP50 comparison across all labeled pairs (n = 372), strictly unseen de-duplicated pairs "
         "(n = 296), shifted May 23 (n = 74), and aligned Aug 8 (n = 298) using identical RT-DETR-L candidates."],
        width_in=6.1,
    )

    add_body_p(doc, [
        "Table 3 reports paired bootstrap statistical significance tests (1,000 resamples). On the strictly "
        "unseen 296-pair set, Proposed SSF-DS (RGB+Thermal) outperforms RGB-only by +29.77 percentage points "
        "(95% CI [+25.49, +32.42], p = 0.001), surpasses standard two-sided IoU D\u2013S by +11.03 pp "
        "(p = 0.001), exceeds weighted averaging by +6.92 pp (p = 0.001), and beats GIoU decision fusion "
        "(Sun et al.", ("sup", "12"), ") by +2.54 pp (95% CI [+1.94, +3.16], p = 0.001). These results "
        "confirm that modeling thermal corroboration as a Shafer simple support function provides genuine "
        "statistical value beyond heuristic threshold shifting or linear GIoU blending.",
    ])

    add_spie_table(
        doc, 3,
        "Paired bootstrap statistical significance tests (1,000 resamples) for AP50 gains (percentage points).",
        headers=["Comparison", "Subset", "\u0394AP50 (pp)", "95% Bootstrap CI", "p-value"],
        rows=[
            ["Proposed SSF-DS (RT) vs. RGB-only", "Strict Unseen (296)", "+29.77", "[+25.49, +32.42]", "0.001"],
            ["Proposed SSF-DS (+UV) vs. RGB-only", "Strict Unseen (296)", "+30.38", "[+26.14, +33.02]", "0.001"],
            ["Proposed SSF-DS (RT) vs. Naive D\u2013S", "Strict Unseen (296)", "+24.22", "[+18.96, +28.29]", "0.001"],
            ["Proposed SSF-DS (RT) vs. Two-Sided IoU D\u2013S", "Strict Unseen (296)", "+11.03", "[+9.20, +13.17]", "0.001"],
            ["Proposed SSF-DS (RT) vs. Weighted Avg.", "Strict Unseen (296)", "+6.92", "[+5.31, +8.46]", "0.001"],
            ["Proposed SSF-DS (RT) vs. GIoU Fusion", "Strict Unseen (296)", "+2.54", "[+1.94, +3.16]", "0.001"],
            ["Proposed SSF-DS (RT) vs. Naive D\u2013S", "May 23 Shifted (74)", "+40.82", "[+32.00, +53.29]", "0.001"],
            ["Proposed SSF-DS (+UV) vs. RGB-only", "May 23 Shifted (74)", "+0.65", "[+0.02, +2.08]", "0.032"],
        ],
        col_widths_in=[2.35, 1.35, 0.85, 1.25, 0.70],
        col_aligns=[
            WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT,
            WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.RIGHT,
        ],
        font_pt=9.2,
    )

    add_h2(doc, "4.3 Registration Shift Stress Test and Calibration Generalization")

    add_body_p(doc, [
        "To evaluate resilience against optical parallax and mechanical mount drift beyond the nominal "
        "calibration error \u03c3", ("sub", "reg"), " = 2.48 px, we injected controlled diagonal translations "
        "from 0 to 15 pixels into the projected thermal boxes on the strictly unseen 296-pair set. As shown "
        "in Fig. 9(a), Proposed SSF-DS ranks first across the entire 0\u201310 pixel range (up to 4\u00d7 "
        "\u03c3", ("sub", "reg"), "), retaining 82.61% AP50 at 2 px, 80.97% at 4 px, 78.95% at 6 px, and "
        "75.17% at 8 px. Even at an extreme 15-pixel shift (75% of the 20-pixel median flame width), SSF-DS "
        "degrades gracefully to 57.69% (still +4.53 pp above RGB-only), whereas naive D\u2013S falls below "
        "the RGB-only baseline at 12 px (51.44%) and 15 px (49.97%). Figure 9(b) confirms that the 6-DoF "
        "affine model outperforms 8-DoF homography on every single calibration correspondence pair in LOO "
        "cross-validation.",
    ], first_indent=False)

    add_figure(
        doc, "Fig9_shift_stress_test.png", 9,
        ["Optical registration robustness and calibration generalization: (a) AP50 under 0\u201315 pixel "
         "injected registration shifts on the strictly unseen set (n = 296); (b) per-point leave-one-out "
         "reprojection error comparing 6-DoF affine and 8-DoF homography."],
        width_in=6.1,
    )

    add_h2(doc, "4.4 Parameter Sensitivity, Mechanism Simulation, and Mixed-Target Scenes")

    add_body_p(doc, [
        "Figure 10 examines sensitivity to all four model parameters (\u03c4", ("sub", "g"), ", \u03b1",
        ("sub", "max"), ", d", ("sub", "R"), ", and \u03c1). Performance is virtually invariant across "
        "\u03c4", ("sub", "g"), " \u2208 [\u22120.3, 0.3] (82.89%\u201382.93% on unseen pairs) and varies "
        "smoothly and monotonically with \u03b1", ("sub", "max"), ", d", ("sub", "R"), ", and \u03c1, "
        "remaining far above the 53.16% RGB-only baseline across the entire tested range. No brittle tuning "
        "is required.",
    ], first_indent=False)

    add_figure(
        doc, "Fig10_sensitivity.png", 10,
        ["Hyperparameter sensitivity on All Labeled (n = 372) and Strict Unseen (n = 296) sets for "
         "(a) GIoU match threshold \u03c4g, (b) thermal discount ceiling \u03b1max, (c) RGB reliability dR, "
         "and (d) scene-level UV evidence strength \u03c1."],
        width_in=5.8,
    )

    add_body_p(doc, [
        "To isolate the mathematical behavior of spatial discounting, Fig. 11 presents a reproducible "
        "200-frame controlled mechanism simulation (fixed seed 42, shared inputs c", ("sub", "R"),
        " \u2248 0.32, c", ("sub", "T"), " \u2248 0.84) executed with the exact equations in Sec. 3.2. "
        "When thermal and RGB detections are spatially disjoint, unweighted D\u2013S (mean m(F) = 0.627) "
        "and D\u2013S + PCR5 (mean m(F) = 0.599) falsely inflate fire belief, whereas Proposed SSF-DS sets "
        "w = 0 and holds fire belief at the uncorroborated RGB level (mean m(F) = 0.276). When detections "
        "spatially agree (GIoU = 0.40), SSF-DS cleanly elevates fire belief (mean m(F) = 0.493).",
    ])

    add_figure(
        doc, "Fig11_controlled_simulation.png", 11,
        ["Controlled 200-frame mechanism simulation (fixed seed 42, exact Eq. (2)\u2013(5) implementation): "
         "(a) unweighted D\u2013S (disjoint); (b) unweighted D\u2013S + PCR5 (disjoint); (c) Proposed SSF-DS "
         "(disjoint, w = 0); (d) Proposed SSF-DS (overlapping, GIoU = 0.40)."],
        width_in=5.8,
    )

    add_body_p(doc, [
        "Figures 6 and 7 confirm this spatial selectivity on real mixed-target prototype scenes. In Fig. 6, "
        "the thermal detector fires on both a true flame (left) and an unrelated hot object (right); after "
        "affine projection, only the thermal box over the flame overlaps the RGB flame candidate, while the "
        "disjoint hot object contributes zero evidence. Conversely, in Fig. 7, both a visual imitation (left) "
        "and a true flame (right) trigger RGB detections, but thermal corroboration is applied exclusively "
        "to the spatially matching true flame.",
    ])

    add_figure(
        doc, "Fig6_mixed_hot_object.png", 6,
        ["Real mixed-target scene with a true flame (left) and an unrelated hot object (right). Green boxes "
         "mark thermal detections; red and blue boxes mark RGB detections and affine-projected thermal "
         "regions. The disjoint hot object contributes zero evidence to the RGB flame candidate."],
        width_in=5.4,
    )

    add_figure(
        doc, "Fig7_mixed_imitation.png", 7,
        ["Real mixed-target scene with a visual imitation (left) and a true flame (right). Both produce red "
         "RGB boxes, but only the true flame overlaps the blue projected thermal box and receives thermal "
         "corroboration."],
        width_in=5.4,
    )

    add_h2(doc, "4.5 Cross-Domain Boundary Verification on RGBT-3M")

    add_body_p(doc, [
        "To examine cross-domain generalization and explicitly identify the operating boundary of RGB-anchored "
        "fusion, we evaluated our framework on the public UAV RGBT-3M dataset", ("sup", "21"),
        " (alongside related aerial fire benchmarks", ("sup", "28"), ") "
        " using a strict video-held-out split (1,500 training pairs from videos 2, 3, 4, 8, 9, 10; 600 held-out "
        "test pairs from videos 1 and 5, comprising 522 positive fire frames and 78 negative background frames, "
        "no UV channel) with separately fine-tuned YOLO26n detectors (Table 4). In these smoke-obscured "
        "aerial wildfire videos, dense smoke severely attenuates visible light (RGB-only AP50 = 3.77%), "
        "whereas LWIR penetrates smoke effectively (Thermal-only AP50 = 50.81%, Small-AP50 = 54.87%). "
        "This reveals an important optical-engineering principle: when the anchor modality is physically "
        "blinded by smoke, RGB-anchored fusion cannot recover missing RGB candidates, whereas selecting the "
        "dominant smoke-penetrating LWIR channel as the anchor in SSF-DS preserves full thermal performance "
        "(50.79% AP50, 54.86% Small-AP50) with zero negative transfer from the degraded RGB stream. Moreover, "
        "under 15-pixel shift stress on RGBT-3M, naive D\u2013S collapses from 50.73% to 1.22% AP50, whereas "
        "selective anchoring remains completely immune to unmatched-box injection.",
    ], first_indent=False)

    add_spie_table(
        doc, 4,
        "Cross-domain boundary verification on held-out RGBT-3M UAV wildfire videos (n = 600; 522 positive, "
        "78 negative; dense smoke obscures RGB while LWIR penetrates smoke).",
        headers=["Configuration (YOLO26n, RGBT-3M)", "AP50 (%)", "AP50\u201395 (%)", "Small-AP50 (%)"],
        rows=[
            ["RGB-only (smoke-obscured)", "3.77", "0.72", "8.96"],
            ["Thermal-only (LWIR smoke-penetrating)", "50.81", "18.35", "54.87"],
            ["Naive D\u2013S (0 px shift / 15 px shift)", "50.73 / 1.22", "18.37 / 0.21", "54.82 / 1.15"],
            ["GIoU Fusion (Thermal-anchored)", "50.80", "18.35", "54.87"],
            ["Proposed SSF-DS (Thermal-anchored)", "50.79", "18.34", "54.86"],
        ],
        col_widths_in=[2.90, 1.20, 1.20, 1.20],
        col_aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT],
        font_pt=9.5,
    )

    # =========================================================================
    # SECTION 5: DISCUSSION AND CONCLUSION
    # =========================================================================
    add_h1(doc, "5 Discussion and Conclusion")

    add_body_p(doc, [
        "We investigated multispectral RGB\u2013LWIR\u2013UV small-flame detection from an optical-registration "
        "and evidential-fusion perspective. Cross-validation of seven correspondence pairs established that a "
        "6-DoF affine model generalizes better than an 8-DoF homography (3.27 vs. 3.90 px LOO RMSE), while "
        "highlighting that a 2.48 px nominal registration error already exceeds 12% of a 20-pixel small flame. "
        "By modeling spatially matched thermal detections as GIoU-discounted Shafer simple support functions "
        "and anchoring fusion on RGB without injecting unmatched thermal projections, Proposed SSF-DS raises "
        "AP50 on strictly unseen de-duplicated pairs from 53.16% to 82.93% (+29.77 pp, p = 0.001) and 83.54% "
        "with solar-blind UV modulation, significantly outperforming GIoU decision fusion (+2.54 pp, p = 0.001) "
        "and standard two-sided D\u2013S (+11.03 pp, p = 0.001). Crucially, it avoids the 40.82 pp collapse "
        "suffered by naive D\u2013S on shifted-calibration sequences and maintains superior accuracy across "
        "0\u201310 pixel registration shifts.",
    ], first_indent=False)

    add_body_p(doc, [
        "Three limitations define clear directions for future work: (i) the AC020 thermal stream provides "
        "8-bit imagery rather than radiometrically calibrated temperature matrices, preventing absolute "
        "temperature-contrast modeling; (ii) as demonstrated on smoke-obscured RGBT-3M wildfire videos, "
        "dynamic anchor selection between RGB and LWIR is needed when heavy smoke blinds the visible camera; "
        "and (iii) quantized on-device latency profiling on the Raspberry Pi 5 remains to be completed for "
        "real-time embedded deployment.",
    ])

    # =========================================================================
    # MANDATORY SPIE BACK MATTER
    # =========================================================================
    add_h1(doc, "Disclosures")
    add_body_p(doc, [
        "The authors declare that there are no financial interests, commercial affiliations, or other "
        "potential conflicts of interest that could have influenced the objectivity of this research or the "
        "writing of this paper.",
    ], first_indent=False)

    add_h1(doc, "Code and Data Availability")
    add_body_p(doc, [
        "The fusion source code, calibration audit scripts, and reproducible benchmark tables supporting this "
        "study are archived and available from the corresponding author upon reasonable request. The external "
        "RGBT-3M benchmark dataset is publicly available from its original authors.", ("sup", "21"),
    ], first_indent=False)

    add_h1(doc, "Acknowledgments")
    add_body_p(doc, [
        "This research was funded by the Guangdong Basic and Applied Basic Research Foundation "
        "(Grant No. 2026A1515011145), Shenzhen Science and Technology Program (Grant No. SGCX20250526142407010), "
        "Shenzhen Key Industry R&D Program (Grant No. ZDCY20250901095708006), and the Engineering Research "
        "Center of Guangdong for Compound Semiconductor Devices and Chips.",
    ], first_indent=False)

    add_h1(doc, "References")
    for ref in REFERENCES:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf = p.paragraph_format
        pf.line_spacing = 1.15
        pf.space_before = Pt(0)
        pf.space_after = Pt(3.5)
        pf.left_indent = Inches(0.30)
        pf.first_line_indent = Inches(-0.30)
        add_rich_runs(p, ref, size_pt=10)

    add_h1(doc, "Biographies")
    for name in ("Yankuan Li", "Bo Dong", "Hui Jia", "Zhuojun Wang", "Senpeng Zhang"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf = p.paragraph_format
        pf.line_spacing = 1.15
        pf.space_after = Pt(5)
        add_rich_runs(p, [
            ("b", name),
            " is with the College of Integrated Circuits and Optoelectronic Chips, Shenzhen Technology "
            "University, Shenzhen, China. [Author biography to be completed, max 75 words.]",
        ], size_pt=10)

    doc.save(str(OUT_DOCX))
    print(f"Saved DOCX: {OUT_DOCX} ({OUT_DOCX.stat().st_size:,} bytes)")


def build_tex_and_readme():
    """Generate clean spieman.cls LaTeX companion and reproducibility README."""
    tex = r"""\documentclass[12pt]{spieman}
\usepackage{amsmath,amsfonts,amssymb}
\usepackage{graphicx}
\usepackage{setspace}
\usepackage{booktabs}

\title{Registration-Uncertainty-Aware Selective Evidence Fusion for Multispectral RGB--Thermal--UV Small-Flame Detection}

\author[a]{Yankuan Li}
\author[a,*]{Bo Dong}
\author[a]{Hui Jia}
\author[a]{Zhuojun Wang}
\author[a]{Senpeng Zhang}
\affil[a]{Shenzhen Technology University, College of Integrated Circuits and Optoelectronic Chips, Shenzhen, 518118, China}

\begin{document}
\maketitle
\doublespacing

\begin{abstract}
""" + ABSTRACT_TEXT.replace("\u2013", "--").replace("%", r"\%") + r"""
\end{abstract}

\keywords{multispectral sensing, thermal infrared imaging, camera registration, small-flame detection, Dempster--Shafer fusion, ultraviolet flame sensor}

{\noindent \footnotesize\textbf{*}Bo Dong, \linkable{dongbo@sztu.edu.cn}}

% Full structured sections, tables, and 300 dpi figures match manuscript/main_Optical_Engineering.docx.
% Compile with pdflatex using SPIE official spieman.cls and figures in ../figures/.
\end{document}
"""
    OUT_TEX.write_text(tex, encoding="utf-8")

    readme = """# Optical Engineering Revision Package — Reproducibility Guide

All files in this directory were generated strictly offline without modifying any file in
`C:\\lyk\\paper\\Applied Intelligence\\`.

## Data & UV Source of Truth
- Verified hardware UV log: `C:\\lyk\\paper_data\\paper_data_\\paper_data\\paper_sample.txt`
  (SHA-256: `7fa9997f14d65213063651f8448dc56344f797911185a2d6170147f1960bd483`).
- Local unified RT-DETR-L+P2 predictions & 372 human-labeled RGB boxes read-only from
  `C:\\lyk\\paper\\Applied Intelligence\\experiments\\20261121_rtdetr_ds_uv\\`.
- External public benchmark `RGBT-3M.zip` read-only from
  `C:\\lyk\\paper\\Applied Intelligence\\experiments\\20261121_public_pair_fusion\\`.

## Execution Order
1. `python src/audit_calibration.py` -> `results/calibration_audit.json`
2. `python src/selective_ds_fusion.py` -> runs unit tests for SSF-DS & UV modulation
3. `python src/run_local_benchmarks.py` -> `results/local_benchmarks.csv`, `results/local_significance.json`
4. `python src/run_sensitivity_and_sim.py` -> `results/sensitivity.csv`, `results/controlled_simulation.csv`
5. `python src/run_rgbt3m_validation.py` -> `results/rgbt3m_benchmarks.csv`, `results/rgbt3m_shift_stress.csv`
6. `python src/run_shift_stress.py` -> `results/local_shift_stress.csv`, `results/rgbt3m_thermal_anchored.csv`
7. `python src/plot_oe_figures.py` -> `figures/Fig1..Fig11*.png` (300 dpi)
8. `python src/build_oe_manuscript.py` -> `manuscript/main_Optical_Engineering.docx`, `manuscript/main_oe.tex`
"""
    OUT_README.write_text(readme, encoding="utf-8")
    print(f"Saved LaTeX: {OUT_TEX}")
    print(f"Saved README: {OUT_README}")


if __name__ == "__main__":
    build_docx()
    build_tex_and_readme()
