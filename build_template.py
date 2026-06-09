from docx import Document
from docx.shared import Inches, Pt, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from PIL import Image, ImageEnhance
import pandas as pd
import os, sys, copy
import local_path
Yale_logo_path = local_path.get_local_path() + 'design/Yale Logo.png'
Epic_logo_path = local_path.get_local_path() + 'design/EPIC logo.png'
#Yale_logo_path = '/home/lfhcal24/MotorControl/Master_Repo/MotorControlGUI_NATHAN/Yale Logo.png'
#Epic_logo_path = '/home/lfhcal24/MotorControl/Master_Repo/MotorControlGUI_NATHAN/EPIC logo.png'
# ─────────────────────────────────────────────
# INTERNAL HELPERS
# ─────────────────────────────────────────────
def _enhance_logo(image_path: str, saturation_factor: float = 1.5) -> str:
    img = Image.open(image_path).convert("RGB")
    enhancer = ImageEnhance.Color(img)
    enhanced = enhancer.enhance(saturation_factor)
    out = os.path.join("/tmp", os.path.basename(image_path).replace(".png", "_enhanced.png"))
    enhanced.save(out)
    return out


def _scale_logo(image_path: str, max_w: float, max_h: float):
    """Returns (width_in, height_in) preserving aspect ratio within max_w x max_h."""
    img = Image.open(image_path)
    w, h = img.size
    aspect = w / h
    if (max_w / aspect) <= max_h:
        return max_w, max_w / aspect
    else:
        return max_h * aspect, max_h


def _insert_image_into_part(header, image_path: str, width_in: float, height_in: float):
    """
    Registers image with the header OPC part and returns a <w:r> drawing element.
    Uses a temporary paragraph so python-docx handles all relationship wiring natively.
    """
    from docx.text.paragraph import Paragraph as DocxParagraph

    hdr_body = header._element
    tmp_p    = OxmlElement("w:p")
    hdr_body.append(tmp_p)

    tmp_para = DocxParagraph(tmp_p, header)
    tmp_run  = tmp_para.add_run()
    tmp_run.add_picture(image_path, width=Inches(width_in), height=Inches(height_in))

    drawing = copy.deepcopy(tmp_run._r.find(qn("w:drawing")))
    hdr_body.remove(tmp_p)

    run = OxmlElement("w:r")
    run.append(drawing)
    return run


def create_document_with_header(
    left_logo_path = Yale_logo_path ,
    right_logo_path = Epic_logo_path,
    margin_inches: float = 1.0,
    saturation_factor: float = 1.5,
) -> Document:
   
    left_path  = _enhance_logo(left_logo_path,  saturation_factor)
    right_path = _enhance_logo(right_logo_path, saturation_factor)

    max_h            = margin_inches * 0.82
    left_w,  left_h  = _scale_logo(left_path,  2.5, max_h)
    right_w, right_h = _scale_logo(right_path, 2.5, max_h)

    doc = Document()

    section = doc.sections[0]
    section.top_margin      = Inches(margin_inches)
    section.left_margin     = Inches(margin_inches)
    section.right_margin    = Inches(margin_inches)
    section.header_distance = Inches(0.08)

    header = section.header
    header.is_linked_to_previous = False

    left_run  = _insert_image_into_part(header, left_path,  left_w,  left_h)
    right_run = _insert_image_into_part(header, right_path, right_w, right_h)

    # Wipe auto-generated paragraphs
    hdr_el = header._element
    for p in hdr_el.findall(qn("w:p")):
        hdr_el.remove(p)

    # ── Borderless 3-cell table: [LEFT LOGO] [spacer] [RIGHT LOGO] ──
    page_w_in     = section.page_width   / 914400
    left_margin   = section.left_margin  / 914400
    full_twips    = int(page_w_in * 1440)
    left_col_dxa  = int(left_w  * 1440) + 100
    right_col_dxa = int(right_w * 1440) + 100
    mid_col_dxa   = full_twips - left_col_dxa - right_col_dxa

    tbl   = OxmlElement("w:tbl")
    tblPr = OxmlElement("w:tblPr")

    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"),    str(full_twips))
    tblW.set(qn("w:type"), "dxa")
    tblPr.append(tblW)

    tblInd = OxmlElement("w:tblInd")
    tblInd.set(qn("w:w"),    str(-int(left_margin * 1440)))
    tblInd.set(qn("w:type"), "dxa")
    tblPr.append(tblInd)

    tblBorders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b = OxmlElement(f"w:{side}")
        b.set(qn("w:val"),   "none")
        b.set(qn("w:sz"),    "0")
        b.set(qn("w:space"), "0")
        b.set(qn("w:color"), "auto")
        tblBorders.append(b)
    tblPr.append(tblBorders)

    tblCellSpacing = OxmlElement("w:tblCellSpacing")
    tblCellSpacing.set(qn("w:w"),    "0")
    tblCellSpacing.set(qn("w:type"), "dxa")
    tblPr.append(tblCellSpacing)
    tbl.append(tblPr)

    tblGrid = OxmlElement("w:tblGrid")
    for w in (left_col_dxa, mid_col_dxa, right_col_dxa):
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(w))
        tblGrid.append(gc)
    tbl.append(tblGrid)

    def _make_cell(content_run, col_dxa, align="left"):
        tc   = OxmlElement("w:tc")
        tcPr = OxmlElement("w:tcPr")

        tcW = OxmlElement("w:tcW")
        tcW.set(qn("w:w"),    str(col_dxa))
        tcW.set(qn("w:type"), "dxa")
        tcPr.append(tcW)

        tcBorders = OxmlElement("w:tcBorders")
        for side in ("top", "left", "bottom", "right"):
            b = OxmlElement(f"w:{side}")
            b.set(qn("w:val"), "none")
            tcBorders.append(b)
        tcPr.append(tcBorders)

        tcMar = OxmlElement("w:tcMar")
        for side in ("top", "left", "bottom", "right"):
            m = OxmlElement(f"w:{side}")
            m.set(qn("w:w"),    "0")
            m.set(qn("w:type"), "dxa")
            tcMar.append(m)
        tcPr.append(tcMar)
        tc.append(tcPr)

        p   = OxmlElement("w:p")
        pPr = OxmlElement("w:pPr")
        spacing = OxmlElement("w:spacing")
        spacing.set(qn("w:before"), "0")
        spacing.set(qn("w:after"),  "0")
        pPr.append(spacing)
        if align == "right":
            jc = OxmlElement("w:jc")
            jc.set(qn("w:val"), "right")
            pPr.append(jc)
        p.append(pPr)
        if content_run is not None:
            p.append(content_run)
        tc.append(p)
        return tc

    tr   = OxmlElement("w:tr")
    trPr = OxmlElement("w:trPr")
    trH  = OxmlElement("w:trHeight")
    trH.set(qn("w:val"),   str(int(max_h * 1440)))
    trH.set(qn("w:hRule"), "exact")
    trPr.append(trH)
    tr.append(trPr)

    tr.append(_make_cell(left_run,  left_col_dxa,  align="left"))
    tr.append(_make_cell(None,      mid_col_dxa,   align="left"))
    tr.append(_make_cell(right_run, right_col_dxa, align="right"))
    tbl.append(tr)
    hdr_el.append(tbl)

    # Word requires a closing paragraph after a table in a header
    closing_p   = OxmlElement("w:p")
    closing_pPr = OxmlElement("w:pPr")
    closing_sp  = OxmlElement("w:spacing")
    closing_sp.set(qn("w:before"), "0")
    closing_sp.set(qn("w:after"),  "0")
    closing_pPr.append(closing_sp)
    closing_p.append(closing_pPr)
    hdr_el.append(closing_p)

    return doc