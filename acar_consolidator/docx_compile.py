"""Phase 4 compile: ACAR_2027_MASTER.md -> ACAR_2027.docx.

The document is built from scratch with the exact template settings
(A4, margins, fonts, header/footer, landscape Appendices II-V) rather
than by clearing the .dotx - python-docx cannot reliably strip a
multi-section template body. The shipped .dotx/.docx template remains
the file to use for manual Word assembly; this compiler produces the
faithful content build (cover section with double rule, suppressed
header/footer on cover + authentication pages, landscape II-V).

Tracked changes: python-docx has no revisions API, so this compiler
deliberately produces a clean copy and the CLI warns that Word's
Compare feature should be used against the previous draft/template
to generate a tracked-changes copy. No fake revision markup is emitted.
"""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Mm, Pt, RGBColor

from .template_builder import (
    MID_GRAY,
    SLATE_TINT,
    _cell_text,
    _section_double_page_border,
    add_header_footer,
    centered,
    set_repeat_header_row,
    set_row_no_split,
    set_table_borders,
    setup_section,
    shade_cell,
    style_document,
    style_header_row,
)

PAGEBREAK = "<!-- pagebreak -->"
IMAGE_RE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$")
HEADING_RE = re.compile(r"^(#{1,3})\s+(.*)$")
SEPARATOR_RE = re.compile(r"^\|?[\s:|-]+\|?$")
RICH_TOKEN_RE = re.compile(r"\*\*.+?\*\*|\*[^*]+?\*", re.S)
NUMERIC_CELL_RE = re.compile(r"^[\*\s₹\-0-9,.%()]+$")


def _add_rich(paragraph, text: str, size: float | None = None) -> None:
    pos = 0
    for match in RICH_TOKEN_RE.finditer(text):
        if match.start() > pos:
            paragraph.add_run(text[pos: match.start()])
        token = match.group(0)
        if token.startswith("**"):
            run = paragraph.add_run(token[2:-2])
            run.bold = True
        else:
            run = paragraph.add_run(token[1:-1])
            run.italic = True
        if size:
            run.font.size = Pt(size)
        pos = match.end()
    if pos < len(text):
        run = paragraph.add_run(text[pos:])
        if size:
            run.font.size = Pt(size)


def _strip_bold(cell_text: str) -> tuple[str, bool]:
    text = cell_text.strip()
    if text.startswith("**") and text.endswith("**") and len(text) > 4:
        return text[2:-2].strip(), True
    return text, False


class _Compiler:
    def __init__(self, master_path: Path):
        self.master_path = master_path
        self.doc = Document()
        style_document(self.doc)
        self.landscape = False
        self.in_dashboard = False
        cover = self.doc.sections[0]
        setup_section(cover)
        _section_double_page_border(cover)

    # -- section management --------------------------------------------------
    def ensure_section_for(self, heading_text: str) -> None:
        if heading_text.startswith("Appendix II") and not self.landscape:
            section = self.doc.add_section(WD_SECTION.NEW_PAGE)
            setup_section(section, landscape=True, top=18, bottom=18, left=18, right=18)
            section.different_first_page_header_footer = False
            self.landscape = True
        elif heading_text.startswith("Appendix VI") and self.landscape:
            section = self.doc.add_section(WD_SECTION.NEW_PAGE)
            setup_section(section)
            section.different_first_page_header_footer = False
            self.landscape = False

    def start_main_section(self) -> None:
        section = self.doc.add_section(WD_SECTION.NEW_PAGE)
        setup_section(section)
        section.different_first_page_header_footer = True
        add_header_footer(section)

    # -- blocks ---------------------------------------------------------------
    def add_table_block(self, rows: list[list[str]]) -> None:
        if not rows:
            return
        cols = max(len(r) for r in rows)
        table = self.doc.add_table(rows=1, cols=cols)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = True
        set_table_borders(table)
        numeric_cols = []
        for col in range(cols):
            data_cells = [r[col] if col < len(r) else "" for r in rows[1:]]
            textual = [c for c in data_cells if c and c not in ("NIL", "N/A")]
            numeric_cols.append(
                bool(textual)
                and sum(1 for c in textual if NUMERIC_CELL_RE.match(c)) >= 0.6 * len(textual)
            )
        for row_idx, row_data in enumerate(rows):
            row = table.rows[0] if row_idx == 0 else table.add_row()
            set_row_no_split(row)
            for col_idx in range(cols):
                raw = row_data[col_idx] if col_idx < len(row_data) else ""
                text, bold = _strip_bold(raw)
                align = (
                    WD_ALIGN_PARAGRAPH.RIGHT
                    if numeric_cols[col_idx] and col_idx > 0
                    else WD_ALIGN_PARAGRAPH.LEFT
                )
                _cell_text(row.cells[col_idx], text, size=8.5, bold=bold, align=align)
                if self.in_dashboard:
                    shade_cell(row.cells[col_idx], SLATE_TINT)
            if row_idx == 0:
                style_header_row(row, size=8.5)
                set_repeat_header_row(row)
        self.doc.add_paragraph()

    def add_blockquote_block(self, lines: list[str]) -> None:
        table = self.doc.add_table(rows=1, cols=1)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        set_table_borders(table, color=MID_GRAY, size=6)
        cell = table.cell(0, 0)
        shade_cell(cell, SLATE_TINT)
        cell.text = ""
        para = cell.paragraphs[0]
        _add_rich(para, " ".join(lines), size=9.5)
        self.doc.add_paragraph()

    def add_image(self, alt: str, rel_path: str) -> None:
        image_path = (self.master_path.parent / rel_path)
        if not image_path.exists():
            para = self.doc.add_paragraph()
            run = para.add_run(f"[CHART IMAGE MISSING: {rel_path}]")
            run.italic = True
            return
        width = Mm(235) if self.landscape else Mm(158)
        para = self.doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.add_run().add_picture(str(image_path), width=width)
        if alt:
            caption = self.doc.add_paragraph()
            caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = caption.add_run(alt)
            run.font.size = Pt(9)
            run.font.italic = True
            run.font.color.rgb = RGBColor.from_string(MID_GRAY)


def compile_master_md(master_md: str | Path, out_docx: str | Path) -> Path:
    master_path = Path(master_md)
    lines = master_path.read_text(encoding="utf-8").splitlines()
    compiler = _Compiler(master_path)
    doc = compiler.doc

    idx = 0
    # Cover: from the first '# ...' heading until the next heading.
    cover_lines: list[str] = []
    while idx < len(lines):
        line = lines[idx].strip()
        idx += 1
        if not line:
            continue
        if line.startswith("# ") and not cover_lines:
            cover_lines.append(line[2:].strip())
            continue
        if line.startswith("#"):
            idx -= 1
            break
        cover_lines.append(line)
    if cover_lines:
        centered(doc, "[STATE EMBLEM / CREST]", 11, bold=False, space_before=36)
        title = doc.add_paragraph(style="Title")
        title.add_run(cover_lines[0])
        for extra in cover_lines[1:]:
            centered(doc, extra, 12 if "Under Section" not in extra else 11,
                     bold=("District" not in extra and "Financial" not in extra),
                     font="Inter", space_before=10)
        compiler.start_main_section()
    else:  # no cover detected - still give the body a proper section
        compiler.start_main_section()

    paragraph_buffer: list[str] = []
    list_buffer: list[tuple[str, str]] = []  # (kind, text)
    quote_buffer: list[str] = []
    table_buffer: list[list[str]] = []

    def flush_paragraph():
        if paragraph_buffer:
            para = doc.add_paragraph()
            _add_rich(para, " ".join(paragraph_buffer))
            paragraph_buffer.clear()

    def flush_list():
        if list_buffer:
            for kind, text in list_buffer:
                style = "List Bullet" if kind == "bullet" else "List Number"
                try:
                    para = doc.add_paragraph(style=style)
                except KeyError:
                    para = doc.add_paragraph()
                _add_rich(para, text)
            list_buffer.clear()

    def flush_quote():
        if quote_buffer:
            compiler.add_blockquote_block(quote_buffer)
            quote_buffer.clear()

    def flush_table():
        if table_buffer:
            compiler.add_table_block(table_buffer)
            table_buffer.clear()

    def flush_all():
        flush_paragraph(); flush_list(); flush_quote(); flush_table()

    while idx < len(lines):
        raw = lines[idx]
        idx += 1
        line = raw.strip()

        if line == PAGEBREAK:
            flush_all()
            doc.add_page_break()
            continue
        if line.startswith("<!--"):
            continue

        heading = HEADING_RE.match(line)
        if heading:
            flush_all()
            level = len(heading.group(1))
            text = heading.group(2).strip()
            compiler.ensure_section_for(text)
            compiler.in_dashboard = text == "Executive Dashboard"
            doc.add_heading(text, level=level)
            continue

        image = IMAGE_RE.match(line)
        if image:
            flush_all()
            compiler.add_image(image.group(1), image.group(2))
            continue

        if line.startswith("|"):
            flush_paragraph(); flush_list(); flush_quote()
            if SEPARATOR_RE.match(line) and set(line) <= set("|-: "):
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            table_buffer.append(cells)
            continue
        flush_table()

        if line.startswith(">"):
            flush_paragraph(); flush_list()
            quote_buffer.append(line.lstrip(">").strip())
            continue
        flush_quote()

        bullet = re.match(r"^[-*]\s+(.*)$", line)
        numbered = re.match(r"^\d+[.)]\s+(.*)$", line)
        if bullet or numbered:
            flush_paragraph()
            list_buffer.append(("bullet" if bullet else "number", (bullet or numbered).group(1)))
            continue
        flush_list()

        if not line:
            flush_paragraph()
            continue
        if line == "---":
            flush_paragraph()
            continue
        paragraph_buffer.append(line)

    flush_all()
    out_path = Path(out_docx)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    return out_path
