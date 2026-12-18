"""Phase 1 extraction: old ACAR PDF (or text fallback) -> Markdown,
with a section hierarchy map. Local/offline only (PyMuPDF).

Heading heuristics cover the CARR 2026 layout: PART / APPENDIX
dividers, numbered sections (``2. …``), audit-para numbers
(``2.6 …``, ``7.1E …``), and named front-matter headings.
"""

from __future__ import annotations

import re
from pathlib import Path

APPENDIX_RE = re.compile(r"^APPENDIX\s+(VIII|VII|III|II|IV|VI|V|IX|X|I)\b[:.\-]?\s*(.*)$", re.I)
PART_RE = re.compile(r"^PART\s+(VIII|VII|III|II|IV|VI|V|IX|X|I)\b[:.\-]?\s*(.*)$", re.I)
SECTION_RE = re.compile(r"^(\d{1,2})\.\s+([A-Z][A-Za-z‘’'’\- ]{2,80})$")
PARA_RE = re.compile(r"^(\d{1,2}(?:\.\d+){1,2}[A-Z]?)\s+(\S.*)$")
NAMED_RE = re.compile(
    r"^(Preface|Overview|Executive Dashboard|Contents|Glossary|Conclusion|"
    r"Authentication|Introduction)\b[:.\-]?\s*(.*)$", re.I,
)

MAX_HEADING_LEN = 95
ZERO_WIDTH_RE = re.compile(r"[​-‍﻿]")


def clean_text(text: str) -> str:
    """Strip zero-width artifacts common in born-digital govt PDFs.

    CARR 2026 embeds U+200B/U+200C/U+FEFF between words; removing them
    restores normal spacing because real spaces are present alongside.
    """
    return ZERO_WIDTH_RE.sub("", text)


def classify_line(line: str) -> tuple[int, str, str] | None:
    """Return (level, number_or_title, title) if the line is a heading."""
    text = clean_text(line).strip()
    if not text or len(text) > MAX_HEADING_LEN:
        return None
    if re.search(r"\.{4,}", text):
        return None  # table-of-contents dotted-leader line, not a heading
    match = APPENDIX_RE.match(text)
    if match:
        return 1, f"APPENDIX {match.group(1).upper()}", match.group(2).strip()
    match = PART_RE.match(text)
    if match:
        return 1, f"PART {match.group(1).upper()}", match.group(2).strip()
    match = SECTION_RE.match(text)
    if match and len(match.group(2).split()) >= 1:
        return 1, match.group(1), match.group(2).strip()
    match = NAMED_RE.match(text)
    if match:
        return 1, match.group(1), match.group(2).strip()
    if re.match(r"\d{2}\.\d{2}\.\d{4}\b", text):
        return None  # a date, not a paragraph number
    match = PARA_RE.match(text)
    if match and len(match.group(2)) >= 3:
        return 2, match.group(1), match.group(2).strip()
    return None


def extract_pages_from_pdf(path: str | Path) -> list[dict]:
    import pymupdf  # local import so Backup mode works without it

    doc = pymupdf.open(str(path))
    pages = []
    for index, page in enumerate(doc, start=1):
        pages.append({"page": index, "text": page.get_text("text")})
    doc.close()
    return pages


def extract_pages_from_text(path: str | Path) -> list[dict]:
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    return [{"page": 1, "text": text}]


def extract_old_acar(path: str | Path) -> dict:
    """Extract any old-ACAR source to {pages, markdown, headings}."""
    suffix = Path(path).suffix.lower()
    if suffix == ".pdf":
        pages = extract_pages_from_pdf(path)
    elif suffix in {".md", ".txt"}:
        pages = extract_pages_from_text(path)
    else:
        raise ValueError(
            f"Unsupported old-ACAR input '{suffix}'. Provide a PDF, or (Backup "
            "mode) a .md/.txt extraction of it."
        )

    for page in pages:
        page["text"] = clean_text(page["text"])

    headings: list[dict] = []
    md_lines: list[str] = []
    for page in pages:
        md_lines.append(f"<!-- page {page['page']} -->")
        for raw_line in page["text"].splitlines():
            classified = classify_line(raw_line)
            if classified:
                level, number, title = classified
                headings.append(
                    {
                        "level": level,
                        "number": number,
                        "title": title,
                        "page": page["page"],
                        "line": raw_line.strip(),
                    }
                )
                md_lines.append("#" * level + f" {raw_line.strip()}")
            else:
                md_lines.append(raw_line.rstrip())
    return {
        "pages": pages,
        "markdown": "\n".join(md_lines) + "\n",
        "headings": headings,
    }
