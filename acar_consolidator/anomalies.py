"""Phase 1 anomaly detection on the old ACAR (algorithm DETECT_ANOMALIES).

Detects exactly the defect classes listed for the CARR 2026 fixes:
duplicate procedure boilerplate, mixed currency formats, ambiguous
OCR figures, broken/duplicate paragraph numbering, empty headings,
conflicting citation years, and blank table placeholder cells.
Detection only - nothing in the old report is rewritten here.
"""

from __future__ import annotations

import hashlib
import re

from .citations import scan_citations
from .currency import scan_malformed_figures
from .extract import classify_line

MIN_DUPLICATE_CHARS = 160
RS_RE = re.compile(r"\bRs\.?\b", re.I)
RUPEE_RE = re.compile(r"₹")
SLASH_RE = re.compile(r"/-")


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def detect_duplicate_boilerplate(pages: list[dict]) -> list[dict]:
    """Long paragraphs repeated verbatim (procedure copy-paste).

    PDF text wraps prose across many short lines, so paragraphs are
    reconstructed by joining consecutive non-heading lines until a
    blank line or heading flushes the block.
    """
    occurrences: dict[str, list[dict]] = {}

    def record(block_text: str, page_no: int, heading: str, kind: str = "paragraph",
               key_text: str | None = None) -> None:
        joined = " ".join(block_text.split())
        threshold = 120 if kind == "sentence" else MIN_DUPLICATE_CHARS
        if len(joined) < threshold:
            return
        digest_source = _normalise(key_text) if key_text is not None else _normalise(joined)
        digest = hashlib.sha256(digest_source.encode()).hexdigest()[:12]
        if kind == "sentence":
            digest = "fz" + digest
        occurrences.setdefault(digest, []).append(
            {"page": page_no, "heading": heading, "text": joined, "kind": kind}
        )

    def record_sentences(block_text: str, page_no: int, heading: str) -> None:
        # Procedure boilerplate is often paraphrased per para while its
        # individual sentences repeat. PDF spacing artifacts ('ofthe'
        # vs 'of the') defeat exact hashing, so sentences are keyed on
        # a whitespace/punctuation-insensitive form.
        joined = " ".join(block_text.split())
        for sentence in re.split(r"(?<=[.!?])\s*(?=[A-Z])", joined):
            sentence = sentence.strip()
            if len(sentence) >= 120:
                fuzzy_key = re.sub(r"[^a-z0-9]", "", sentence.lower())
                record(sentence, page_no, heading, kind="sentence", key_text=fuzzy_key)

    for page in pages:
        current_heading = ""
        block_lines: list[str] = []
        block_page = page["page"]
        for line in page["text"].splitlines():
            stripped = line.strip()
            classified = classify_line(line)
            if classified:
                if block_lines:
                    record(" ".join(block_lines), block_page, current_heading)
                    record_sentences(" ".join(block_lines), block_page, current_heading)
                    block_lines = []
                current_heading = line.strip()
                continue
            if not stripped:
                if block_lines:
                    record(" ".join(block_lines), block_page, current_heading)
                    record_sentences(" ".join(block_lines), block_page, current_heading)
                    block_lines = []
                continue
            if not block_lines:
                block_page = page["page"]
            block_lines.append(stripped)
        if block_lines:
            record(" ".join(block_lines), block_page, current_heading)
            record_sentences(" ".join(block_lines), block_page, current_heading)

    duplicates = []
    for digest, hits in occurrences.items():
        if len(hits) > 1:
            duplicates.append(
                {
                    "hash": digest,
                    "kind": hits[0].get("kind", "paragraph"),
                    "count": len(hits),
                    "locations": [
                        {"page": h["page"], "heading": h["heading"]} for h in hits
                    ],
                    "preview": hits[0]["text"][:160] + "…",
                }
            )
    return duplicates


def detect_numbering(headings: list[dict], full_text: str) -> dict:
    """Context-aware numbering checks.

    CARR numbering restarts per Part (Part I GPUs 1-13, then ZPs 1-8,
    Part II municipalities restart again), so duplicates only count
    within the same Part+section context. A parent mismatch is only
    flagged when a paragraph's parent section heading has NOT yet
    appeared in this Part but DOES appear later - the signature of
    '13.2' printed inside Section 12, before the Section 13 heading.
    """
    para_re = re.compile(r"\d+(\.\d+)+[A-Z]?")

    # First pass: which section numbers appear in each Part context?
    part_of_section: dict[tuple[str, str], int] = {}
    context = ""
    for head_idx, heading in enumerate(headings):
        number = heading["number"]
        if number.startswith("PART") or number.startswith("APPENDIX"):
            context = number
        elif heading["level"] == 1 and re.fullmatch(r"\d{1,2}", number):
            part_of_section.setdefault((context, number), head_idx)

    counts: dict[tuple[str, str, str], int] = {}
    mismatches: list[dict] = []
    context = ""
    current_section: str | None = None
    seen_sections: set[str] = set()
    for head_idx, heading in enumerate(headings):
        number = heading["number"]
        if number.startswith("PART") or number.startswith("APPENDIX"):
            context = number
            current_section = None
            seen_sections = set()
            continue
        if heading["level"] == 1 and re.fullmatch(r"\d{1,2}", number):
            current_section = number
            seen_sections.add(number)
            continue
        if heading["level"] != 2 or not para_re.fullmatch(number):
            continue
        key = (context, current_section or "", number)
        counts[key] = counts.get(key, 0) + 1
        parent = number.split(".")[0]
        if current_section and parent not in seen_sections:
            later = part_of_section.get((context, parent))
            if later is not None and later > head_idx:
                mismatches.append(
                    {
                        "number": number,
                        "title": heading["title"],
                        "page": heading["page"],
                        "current_section": current_section,
                        "reason": (
                            f"paragraph {number} appears under section "
                            f"{current_section} before the section {parent} "
                            f"heading (parent mismatch)"
                        ),
                    }
                )
    duplicates = [
        {
            "number": num,
            "count": count,
            "context": f"{ctx} / section {sect}".strip(" /section") or "body",
        }
        for (ctx, sect, num), count in sorted(counts.items())
        if count > 1
    ]
    return {"duplicate_numbers": duplicates, "parent_mismatches": mismatches}


def detect_empty_headings(headings: list[dict], pages_text: list[str]) -> list[dict]:
    """Headings immediately followed by another heading / end of document."""
    flat_lines: list[str] = []
    for text in pages_text:
        flat_lines.extend(line.strip() for line in text.splitlines())
    empty: list[dict] = []
    for idx, line in enumerate(flat_lines):
        classified = classify_line(line)
        if not classified:
            continue
        level = classified[0]
        following = [ln for ln in flat_lines[idx + 1:] if ln]
        if not following:
            empty.append({"heading": line, "reason": "no body text before end of document"})
        else:
            next_classified = classify_line(following[0])
            # A section heading followed by its first paragraph heading
            # is a normal hierarchy, not an empty heading.
            if next_classified and next_classified[0] <= level:
                empty.append(
                    {"heading": line, "reason": "no body text before next same/higher heading"}
                )
    # De-duplicate repeated running headings
    seen: set[str] = set()
    unique = []
    for item in empty:
        if item["heading"] not in seen:
            seen.add(item["heading"])
            unique.append(item)
    return unique


def detect_blank_cells(pages: list[dict]) -> list[dict]:
    """Table rows with empty cells (consecutive or trailing separators)."""
    hits: list[dict] = []
    for page in pages:
        for line in page["text"].splitlines():
            if "|" in line and re.search(r"\|\s*\||\|\s*$", line):
                hits.append({"page": page["page"], "line": line.strip()[:160]})
    return hits[:50]


def detect_anomalies(pages: list[dict], headings: list[dict], lock: dict) -> dict:
    full_text = "\n".join(page["text"] for page in pages)
    citation_findings = scan_citations(full_text, lock)
    return {
        "duplicate_boilerplate": detect_duplicate_boilerplate(pages),
        "numbering": detect_numbering(headings, full_text),
        "empty_headings": detect_empty_headings(headings, [p["text"] for p in pages]),
        "currency": {
            "rupee_symbol_count": len(RUPEE_RE.findall(full_text)),
            "rs_count": len(RS_RE.findall(full_text)),
            "slash_dash_count": len(SLASH_RE.findall(full_text)),
            "malformed_figures": scan_malformed_figures(full_text),
        },
        "blank_table_cells": detect_blank_cells(pages),
        "citation_findings": [
            f for f in citation_findings if f["must_flag"]
        ],
        "citation_finding_total": len(citation_findings),
    }


def summarise_anomalies(anomalies: dict) -> list[str]:
    lines = []
    dup = anomalies["duplicate_boilerplate"]
    if dup:
        locs = "; ".join(
            f"{item['count']}x at paras/pages "
            + ", ".join(f"p.{loc['page']}" for loc in item["locations"])
            for item in dup
        )
        lines.append(f"Duplicate boilerplate paragraphs: {len(dup)} distinct block(s) - {locs}")
    numbering = anomalies["numbering"]
    for item in numbering["duplicate_numbers"]:
        lines.append(
            f"Duplicate paragraph number {item['number']} appears {item['count']} times "
            f"in {item.get('context', 'body')}"
        )
    for item in numbering["parent_mismatches"]:
        lines.append(f"Numbering mismatch: {item['reason']} - '{item['number']} {item['title']}'")
    for item in anomalies["empty_headings"]:
        lines.append(f"Empty heading (no body): {item['heading']}")
    currency = anomalies["currency"]
    lines.append(
        "Currency formats found: "
        f"₹ x{currency['rupee_symbol_count']}, Rs. x{currency['rs_count']}, /- x{currency['slash_dash_count']}"
    )
    for fig in currency["malformed_figures"]:
        lines.append(f"Ambiguous figure '{fig['found']}': {fig['reason']} [CHECK]")
    for cell in anomalies["blank_table_cells"][:10]:
        lines.append(f"Blank table cell (p.{cell['page']}): {cell['line']}")
    for finding in anomalies["citation_findings"]:
        if finding["status"] == "missing_year":
            lines.append(
                f"Citation without year: {finding['label']} "
                f"(locked {finding['canonical_year']}) [VERIFY RULE YEAR]"
            )
        elif finding["status"] == "year_mismatch":
            lines.append(
                f"Citation year conflict: {finding['label']} cited "
                f"{finding['found_year']} vs locked {finding['canonical_year']} "
                "[VERIFY RULE YEAR]"
            )
    return lines
