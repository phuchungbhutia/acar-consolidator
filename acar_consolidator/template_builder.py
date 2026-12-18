"""Print-ready Word template builder (monochrome legislative theme).

Implements the supplied theme exactly:
  * A4 portrait (210x297 mm); landscape section only for Appendices II-V
  * Margins 22 mm top/bottom, 25 mm left (binding gutter), 18 mm right
  * Two-font system: Source Serif 4 (headings/covers) + Inter (body/tables)
  * Hierarchy 22/18/13/10.5/10/8.5-9 pt, body line spacing 1.15
  * Four-shade ink palette #000000 / #333333 / #F2F2F2 / #666666-#CCCCCC
  * Running header/footer suppressed on cover + authentication pages
    (cover is its own section; authentication is the different-first
    page of the main section)
  * Executive Dashboard 3x2 KPI grid, shaded Standard Procedure box,
    bordered 5C single-para box, Appendix tables with repeating
    header rows and rows that never split across pages
Produces ACAR_2027_Template.docx and the same file as .dotx (Word
template content type) for direct use in Word.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENTATION, WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

SERIF_FONT = "Source Serif 4"   # falls back to Georgia/Liberation Serif if absent
SANS_FONT = "Inter"             # falls back to Calibri/Liberation Sans if absent
BLACK = "000000"
CHARCOAL = "333333"
SLATE_TINT = "F2F2F2"
MID_GRAY = "666666"
CELL_BORDER_GRAY = "CCCCCC"

HEADER_TEXT = "ANNUAL CONSOLIDATED AUDIT REPORT | FY 2025-26"
FOOTER_LEFT = "Directorate of Local Fund Audit, Government of Sikkim"


# --- low-level helpers -------------------------------------------------------

def _set_font(style, name: str, size_pt: float, bold: bool = False,
              color: str = BLACK, italic: bool = False) -> None:
    style.font.name = name
    style.font.size = Pt(size_pt)
    style.font.bold = bold
    style.font.italic = italic
    style.font.color.rgb = RGBColor.from_string(color)
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), name)


def style_document(doc) -> None:
    normal = doc.styles["Normal"]
    _set_font(normal, SANS_FONT, 10)
    pf = normal.paragraph_format
    pf.line_spacing = 1.15
    pf.space_after = Pt(4)
    pf.space_before = Pt(0)

    _set_font(doc.styles["Title"], SERIF_FONT, 22, bold=True)
    doc.styles["Title"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _set_font(doc.styles["Heading 1"], SERIF_FONT, 13, bold=True)
    doc.styles["Heading 1"].paragraph_format.space_before = Pt(14)
    doc.styles["Heading 1"].paragraph_format.space_after = Pt(6)
    doc.styles["Heading 1"].paragraph_format.keep_with_next = True
    _set_font(doc.styles["Heading 2"], SERIF_FONT, 11, bold=True, color=CHARCOAL)
    doc.styles["Heading 2"].paragraph_format.space_before = Pt(10)
    doc.styles["Heading 2"].paragraph_format.keep_with_next = True
    _set_font(doc.styles["Heading 3"], SANS_FONT, 10.5, bold=True)
    doc.styles["Heading 3"].paragraph_format.space_before = Pt(10)
    doc.styles["Heading 3"].paragraph_format.space_after = Pt(4)
    doc.styles["Heading 3"].paragraph_format.keep_with_next = True
    for name in ("List Bullet", "List Number"):
        if name in doc.styles:
            _set_font(doc.styles[name], SANS_FONT, 10)


def setup_section(section, landscape: bool = False,
                  top=22, bottom=22, left=25, right=18) -> None:
    section.page_width = Mm(297 if landscape else 210)
    section.page_height = Mm(210 if landscape else 297)
    section.orientation = (
        WD_ORIENTATION.LANDSCAPE if landscape else WD_ORIENTATION.PORTRAIT
    )
    section.top_margin = Mm(top)
    section.bottom_margin = Mm(bottom)
    section.left_margin = Mm(left)
    section.right_margin = Mm(right)
    section.header_distance = Mm(10)
    section.footer_distance = Mm(10)


def _add_field(paragraph, instruction: str) -> None:
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    run._r.append(fld_begin)
    run2 = paragraph.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    run2._r.append(instr)
    run3 = paragraph.add_run()
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run3._r.append(fld_end)


def _paragraph_bottom_border(paragraph, size_eighths_pt: int = 4, color: str = MID_GRAY) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size_eighths_pt))
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), color)
    pbdr.append(bottom)
    ppr.append(pbdr)


def _section_double_page_border(section) -> None:
    sect_pr = section._sectPr
    borders = OxmlElement("w:pgBorders")
    borders.set(qn("w:offsetFrom"), "page")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "double")
        el.set(qn("w:sz"), "12")
        el.set(qn("w:space"), "24")
        el.set(qn("w:color"), BLACK)
        borders.append(el)
    sect_pr.append(borders)


def add_header_footer(section) -> None:
    header = section.header
    header.is_linked_to_previous = False
    para = header.paragraphs[0] if header.paragraphs else header.add_paragraph()
    para.text = ""
    run = para.add_run(HEADER_TEXT)
    run.font.name = SANS_FONT
    run.font.size = Pt(8)
    run.font.small_caps = True
    run.font.color.rgb = RGBColor.from_string(CHARCOAL)
    _paragraph_bottom_border(para, size_eighths_pt=4)

    footer = section.footer
    footer.is_linked_to_previous = False
    para = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    para.text = ""
    left = para.add_run(FOOTER_LEFT)
    left.font.name = SANS_FONT
    left.font.size = Pt(8)
    left.font.color.rgb = RGBColor.from_string(MID_GRAY)
    tab = para.add_run("\tPage ")
    tab.font.name = SANS_FONT
    tab.font.size = Pt(8)
    tab.font.color.rgb = RGBColor.from_string(MID_GRAY)
    _add_field(para, " PAGE ")
    mid = para.add_run(" of ")
    mid.font.size = Pt(8)
    mid.font.color.rgb = RGBColor.from_string(MID_GRAY)
    _add_field(para, " NUMPAGES ")
    for run in para.runs:
        run.font.name = SANS_FONT
        if not run.font.size:
            run.font.size = Pt(8)
    para.paragraph_format.tab_stops.add_tab_stop(
        Mm(210 - 25 - 18), 2  # WD_TAB_ALIGNMENT.RIGHT == 2
    )


def shade_cell(cell, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def set_table_borders(table, color: str = CELL_BORDER_GRAY, size: int = 4) -> None:
    tbl = table._tbl
    tbl_pr = tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(size))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    tbl_pr.append(borders)


def set_repeat_header_row(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def set_row_no_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    cant = OxmlElement("w:cantSplit")
    tr_pr.append(cant)


def _cell_text(cell, text: str, size: float = 9, bold: bool = False,
               align=None, color: str = BLACK, font: str = SANS_FONT) -> None:
    cell.text = ""
    para = cell.paragraphs[0]
    para.paragraph_format.line_spacing = 1.05
    para.paragraph_format.space_after = Pt(2)
    para.paragraph_format.space_before = Pt(2)
    if align is not None:
        para.alignment = align
    run = para.add_run(text)
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)


def style_header_row(row, size: float = 9) -> None:
    set_repeat_header_row(row)
    set_row_no_split(row)
    for cell in row.cells:
        shade_cell(cell, SLATE_TINT)
        for para in cell.paragraphs:
            for run in para.runs:
                run.font.bold = True
                run.font.color.rgb = RGBColor.from_string(CHARCOAL)
                run.font.size = Pt(size)


def centered(doc, text: str, size: float, bold: bool = True,
             font: str = SERIF_FONT, space_before: float = 0, caps: bool = False):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_before = Pt(space_before)
    run = para.add_run(text)
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.all_caps = caps
    return para


def add_note_box(doc, fill: str, text: str, bold_prefix: str = ""):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table, color=MID_GRAY, size=6)
    cell = table.cell(0, 0)
    shade_cell(cell, fill)
    cell.text = ""
    para = cell.paragraphs[0]
    if bold_prefix:
        run = para.add_run(bold_prefix)
        run.font.name = SANS_FONT
        run.font.size = Pt(9.5)
        run.font.bold = True
    run = para.add_run(text)
    run.font.name = SANS_FONT
    run.font.size = Pt(9.5)
    doc.add_paragraph()  # spacer
    return table


APPENDIX_HEADERS = [
    "Entity", "Opening Balance (₹)", "Receipts incl. Interest (₹)",
    "Total Available (₹)", "Expenditure (₹)", "Closing Balance (₹)",
    "Utilization %",
]


def add_financial_table(doc, sample_rows: list[list[str]] | None = None,
                        size: float = 8.5):
    table = doc.add_table(rows=1, cols=7)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    set_table_borders(table)
    header = table.rows[0]
    for idx, label in enumerate(APPENDIX_HEADERS):
        _cell_text(header.cells[idx], label, size=size, bold=True,
                   align=WD_ALIGN_PARAGRAPH.RIGHT if idx else WD_ALIGN_PARAGRAPH.LEFT)
    style_header_row(header, size=size)
    for row_data in (sample_rows or []):
        row = table.add_row()
        set_row_no_split(row)
        for idx, value in enumerate(row_data):
            _cell_text(
                row.cells[idx], value, size=size,
                align=WD_ALIGN_PARAGRAPH.LEFT if idx == 0 else WD_ALIGN_PARAGRAPH.RIGHT,
            )
    doc.add_paragraph()
    return table


def add_5c_template_box(doc) -> None:
    table = doc.add_table(rows=1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table, color=MID_GRAY, size=6)
    title_cell = table.cell(0, 0)
    title_cell.merge(table.cell(0, 1))
    _cell_text(title_cell, "2.1 [ENTITY NAME]: [Concise Issue] (₹[Exact Amount])",
               size=10.5, bold=True, font=SANS_FONT)
    fields = [
        ("Criteria:", "[Exact Act / Rule / Circular & Year]"),
        ("Condition:", "[Date, Cheque/FTO/PFMS No., Payee, Scheme, Amount] "
                       "[insert compact 4-column table if 3+ transactions]"),
        ("Cause:", "[One sentence identifying the control gap]"),
        ("Consequence:", "[Quantified loss, parking, excess payment, or risk]"),
        ("Recommendation:", "[Action required + timeline + auditee reply status]"),
    ]
    for label, hint in fields:
        row = table.add_row()
        set_row_no_split(row)
        _cell_text(row.cells[0], label, size=10, bold=True)
        _cell_text(row.cells[1], hint, size=10)
    doc.add_paragraph()


def build_template(out_docx: str | Path) -> Path:
    out_docx = Path(out_docx)
    out_docx.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    style_document(doc)

    # --- Section 1: front cover only (double border, no header/footer) ---
    cover = doc.sections[0]
    setup_section(cover)
    _section_double_page_border(cover)

    centered(doc, "[STATE EMBLEM / CREST]", 11, bold=False, space_before=36)
    centered(doc, "GOVERNMENT OF SIKKIM", 14, space_before=24)
    title = doc.add_paragraph(style="Title")
    title.add_run("Annual Consolidated Audit Report")
    centered(doc, "Financial Year 2025-26", 14, space_before=6)
    centered(doc, "Under Section 19, Sikkim Local Fund Audit Act, 2012", 11,
             bold=False, font=SANS_FONT, space_before=18)
    centered(doc, "Districts: East | West | North | South | Pakyong | Soreng", 10,
             bold=False, font=SANS_FONT, space_before=30)
    centered(doc, "Directorate of Local Fund Audit", 12, space_before=18)
    centered(doc, "Government of Sikkim", 11, bold=False, space_before=2)

    # --- Section 2: main portrait body ---
    main = doc.add_section(WD_SECTION.NEW_PAGE)
    setup_section(main)
    main.different_first_page_header_footer = True  # suppress on authentication page
    add_header_footer(main)

    doc.add_heading("Authentication", level=1)
    auth = doc.add_table(rows=4, cols=2)
    set_table_borders(auth, color=CELL_BORDER_GRAY)
    for row_idx, label in enumerate(
        ["Minister-in-Charge (name)", "Designation", "Signature", "Date"]
    ):
        _cell_text(auth.rows[row_idx].cells[0], label, size=10, bold=True)
        _cell_text(auth.rows[row_idx].cells[1], "[as per current PDF]", size=10)
    doc.add_paragraph(
        "Running header/footer are suppressed on this page by the "
        "different-first-page setting of this section."
    )

    doc.add_heading("Contents", level=1)
    toc_para = doc.add_paragraph()
    _add_field(toc_para, ' TOC \\o "1-3" \\h \\z \\u ')
    note = doc.add_paragraph()
    run = note.add_run(
        "Auto-generated table of contents - right-click here and choose "
        "Update Field after editing. Never type contents dots manually."
    )
    run.font.size = Pt(9)
    run.font.italic = True
    run.font.color.rgb = RGBColor.from_string(MID_GRAY)

    doc.add_heading("Glossary", level=1)
    glossary = doc.add_table(rows=1, cols=2)
    set_table_borders(glossary)
    for term, definition in [
        ("Term", "Meaning"), ("FTO", "Fund Transfer Order"),
        ("GPU", "Gram Panchayat Unit"), ("GMC", "Gangtok Municipal Corporation"),
        ("MB", "Measurement Book"), ("NP", "Nagar Panchayat"),
        ("PFMS", "Public Financial Management System"), ("ZP", "Zilla Panchayat"),
    ]:
        row = glossary.rows[0] if term == "Term" else glossary.add_row()
        _cell_text(row.cells[0], term, size=9, bold=(term == "Term"))
        _cell_text(row.cells[1], definition, size=9, bold=(term == "Term"))
        set_row_no_split(row)
    style_header_row(glossary.rows[0])
    doc.add_paragraph()

    # --- Executive Dashboard ---
    doc.add_heading("Executive Dashboard", level=1)
    kpi = doc.add_table(rows=2, cols=3)
    kpi.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(kpi, color=MID_GRAY, size=6)
    kpi_labels = [
        "Total Funds Available (₹ Cr)", "Total Expenditure (₹ Cr)", "Closing Balance (₹ Cr)",
        "Utilization %", "Entities Covered", "Audit Para Value (₹ Cr)",
    ]
    for idx, label in enumerate(kpi_labels):
        cell = kpi.rows[idx // 3].cells[idx % 3]
        shade_cell(cell, SLATE_TINT)
        cell.text = ""
        p1 = cell.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p1.add_run(label)
        run.font.name = SANS_FONT
        run.font.size = Pt(9)
        p2 = cell.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p2.add_run("₹--.-- Cr")
        run.font.name = SERIF_FONT
        run.font.size = Pt(14)
        run.font.bold = True
    add_note_box(
        doc, "FFFFFF",
        "Insert the Phase 3 monochrome horizontal bar chart here "
        "(300 DPI, sorted by Utilization %, direct labels at bar ends). "
        "Values in ₹ Crore to 2 decimals.",
        bold_prefix="Chart: ",
    )

    # --- Preface ----
    doc.add_heading("Preface & Overview", level=1)
    doc.add_paragraph(
        "[Keep to two pages total. Paragraph 1: macro fund-flow summary "
        "filled from Phase 3 KPIs. Then the statutory scope checklist "
        "and the Top 3 Quantified Compliance Risks table below.]"
    )
    doc.add_heading("Statutory Scope", level=2)
    for item in [
        "Sikkim Local Fund Audit Act, 2012 (Section 19)",
        "Sikkim Financial Rules [locked year - Checkpoint 1]",
        "Sikkim Panchayat Act, 1993; Sikkim Panchayat (Financial) Rules [locked year]",
        "Sikkim Municipalities Act, 2007",
    ]:
        doc.add_paragraph(item, style="List Bullet")
    doc.add_heading("Top 3 Quantified Compliance Risks", level=2)
    risks = doc.add_table(rows=1, cols=4)
    set_table_borders(risks)
    for idx, label in enumerate(["#", "Entity / Para", "Risk", "Amount"]):
        _cell_text(risks.rows[0].cells[idx], label, size=9, bold=True)
    style_header_row(risks.rows[0])
    for _ in range(3):
        row = risks.add_row()
        set_row_no_split(row)
        for idx in range(4):
            _cell_text(row.cells[idx], "[Phase 4]", size=9)
    doc.add_paragraph()

    # --- Part I divider + 5C template ---
    doc.add_page_break()
    centered(doc, "Part I - Panchayati Raj Institutions", 18, space_before=120, caps=True)
    doc.add_page_break()
    doc.add_heading("A. Gram Panchayats", level=1)
    add_note_box(
        doc, SLATE_TINT,
        "State the standard civil-works/purchase procedure ONCE in this "
        "shaded box (under Heading 2, and at the top of Categories 2 and "
        "3). Every para then cites: \"as outlined in the standard "
        "procedure box above.\" Never copy-paste the procedure into "
        "individual paragraphs.",
        bold_prefix="CODIFIED PROCEDURE - ",
    )
    doc.add_heading("Single-Para Template (5C)", level=2)
    add_5c_template_box(doc)

    doc.add_heading("B. Zilla Panchayats", level=1)
    doc.add_paragraph("[Zilla Panchayat paras in the same 5C format.]")

    # --- Part II divider ---
    doc.add_page_break()
    centered(doc, "Part II - Municipalities", 18, space_before=120, caps=True)
    doc.add_page_break()
    doc.add_heading("A. Nagar Panchayats & Municipal Councils", level=1)
    doc.add_paragraph("[Municipality paras in the same 5C format.]")
    doc.add_heading("B. Gangtok Municipal Corporation", level=1)
    doc.add_paragraph("[GMC paras in the same 5C format.]")

    # --- Conclusion ----
    doc.add_heading("Conclusion & Action Matrix", level=1)
    doc.add_heading("Systemic Verdict", level=2)
    doc.add_paragraph("[Phase 4 verdict vs previous year.]")
    doc.add_heading("Risk-Tiered Summary", level=2)
    doc.add_paragraph("[High-severity financial risks vs procedural risks.]")
    doc.add_heading("Time-Bound Action Matrix", level=2)
    matrix = doc.add_table(rows=1, cols=4)
    set_table_borders(matrix)
    for idx, label in enumerate(["Owner", "Action", "Timeline", "Compliance status"]):
        _cell_text(matrix.rows[0].cells[idx], label, size=9, bold=True)
    style_header_row(matrix.rows[0])
    for owner in ("RDD", "UDD", "DLFA"):
        row = matrix.add_row()
        set_row_no_split(row)
        _cell_text(row.cells[0], owner, size=9, bold=True)
        for idx in (1, 2, 3):
            _cell_text(row.cells[idx], "[Phase 4]", size=9)
    doc.add_paragraph()

    doc.add_heading("Appendix I - Audit Plan & Compliance Status", level=1)
    doc.add_paragraph("[Entity-wise audit plan, paras issued/replied/settled.]")

    # --- Section 3: landscape Appendices II-V ---
    land = doc.add_section(WD_SECTION.NEW_PAGE)
    setup_section(land, landscape=True, top=18, bottom=18, left=18, right=18)
    land.different_first_page_header_footer = False
    doc.add_heading("Appendix II - Gram Panchayats Financial Summary", level=1)
    add_financial_table(doc, sample_rows=[
        ["[SAMPLE ROW - delete]", "₹0", "₹0", "₹0", "₹0", "₹0", "0.00"],
    ])
    doc.add_heading("Appendix III - Zilla Panchayats Financial Summary", level=1)
    add_financial_table(doc)
    doc.add_heading("Appendix IV - Municipalities Financial Summary", level=1)
    add_financial_table(doc)
    doc.add_heading("Appendix V - Gangtok Municipal Corporation Financial Summary", level=1)
    add_financial_table(doc)

    # --- Section 4: portrait Appendices VI-VIII ---
    back = doc.add_section(WD_SECTION.NEW_PAGE)
    setup_section(back)
    back.different_first_page_header_footer = False
    doc.add_heading("Appendix VI - AuditOnline Analytics + Critical Analysis", level=1)
    doc.add_heading("1. Analytics", level=2)
    doc.add_paragraph("[AuditOnline export summary.]")
    doc.add_heading("2. Critical Analysis", level=2)
    doc.add_paragraph(
        "[Never leave this heading empty. Cover: observation concentration, "
        "\"Others\" tagging, pending settlement reports.]"
    )
    doc.add_heading("Appendix VII - ATIR Staff & Responsiveness", level=1)
    doc.add_paragraph(
        "No cell may be left blank: use NIL, N/A or Not Delineated."
    )
    doc.add_heading("Appendix VIII - Historical Tabling Timeline", level=1)
    doc.add_paragraph("[Year-wise tabling dates before the Assembly.]")

    doc.save(str(out_docx))
    return out_docx


def convert_to_dotx(docx_path: str | Path, dotx_path: str | Path) -> Path:
    """Repackage a .docx as a true Word .dotx template (content type)."""
    docx_path, dotx_path = Path(docx_path), Path(dotx_path)
    dotx_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(docx_path) as source, zipfile.ZipFile(
        dotx_path, "w", zipfile.ZIP_DEFLATED
    ) as target:
        for item in source.infolist():
            data = source.read(item.filename)
            if item.filename == "[Content_Types].xml":
                text = data.decode("utf-8")
                text = text.replace(
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.template.main+xml",
                )
                data = text.encode("utf-8")
            target.writestr(item, data)
    return dotx_path


def build_template_files(out_dir: str | Path) -> dict:
    out_dir = Path(out_dir)
    docx_path = build_template(out_dir / "ACAR_2027_Template.docx")
    dotx_path = convert_to_dotx(docx_path, out_dir / "ACAR_2027_Template.dotx")
    return {"docx": str(docx_path), "dotx": str(dotx_path)}
