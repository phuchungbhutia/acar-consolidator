"""Statutory citation lock (SKILL.md rule 3, Checkpoint 1).

The lock table (config/citation_lock.json) is the single source of
truth for rule years. The scanner flags every citation whose year
differs from the locked year, and every citation with no year, as
``[VERIFY RULE YEAR: …]``. Years are NEVER rewritten automatically -
changing a cited Act/Rule year is a legal determination for the
Checkpoint 1 approver, not a text substitution.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

# label fragments -> lock key, checked in order (longest first)
CITATION_PATTERNS: list[tuple[str, str]] = [
    (r"Sikkim\s+Zilla\s+Panchayat\s*\(\s*Financial\s*\)\s*Rules?", "zilla_financial_rules"),
    (r"Zilla\s+Panchayat\s*\(\s*Financial\s*\)\s*Rules?", "zilla_financial_rules"),
    (r"(?:Sikkim\s+)?Gram\s+Panchayat\s*\(\s*Financial\s*\)\s*Rules?", "panchayat_financial_rules"),
    (r"Sikkim\s+Panchayat\s*\(\s*Financial\s*\)\s*Rules?", "panchayat_financial_rules"),
    (r"Sikkim\s+Panchayat\s+Act", "panchayat_act"),
    (r"Sikkim\s+Municipalities\s+Act", "municipalities_act"),
    (r"Sikkim\s+Local\s+Fund\s+Audit\s+Act", "slfa_act"),
    (r"Sikkim\s+Financial\s+Rules?", "sfr"),
    (r"\bSFR\b", "sfr"),
    (r"\bCGST(?:\s+Act)?\b", "cgst_act"),
    (r"\bGFR(?:\s*,?\s*2017)?\b", "gfr_2017"),
]

YEAR_NEARBY_RE = re.compile(r"\b(19|20)\d{2}\b")


def load_lock(path: str | Path | None = None) -> dict:
    if path is None:
        path = Path(__file__).resolve().parent.parent / "config" / "citation_lock.json"
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data


def scan_citations(text: str, lock: dict) -> list[dict]:
    """Find all citations in text and compare against the lock."""
    by_key = {rule["key"]: rule for rule in lock.get("rules", [])}
    findings: list[dict] = []
    for pattern, key in CITATION_PATTERNS:
        rule = by_key.get(key)
        for match in re.finditer(pattern, text, re.IGNORECASE):
            snippet = text[match.start(): match.end() + 30]
            year_match = YEAR_NEARBY_RE.search(snippet)
            found_year = int(year_match.group(0)) if year_match else None
            if rule is None:
                status = "not_in_lock_table"
                canonical = None
            elif found_year is None:
                status = "missing_year"
                canonical = rule.get("canonical_year")
            elif canonical_year := rule.get("canonical_year"):
                status = "ok" if found_year == canonical_year else "year_mismatch"
                canonical = canonical_year
            else:
                status, canonical = "ok", None
            findings.append(
                {
                    "key": key,
                    "label": rule["label"] if rule else key,
                    "found_text": match.group(0),
                    "found_year": found_year,
                    "canonical_year": canonical,
                    "status": status,
                    "verify": bool(rule and rule.get("verify")),
                    "must_flag": status != "ok",
                }
            )
    return findings


def citation_flags(text: str, lock: dict) -> list[str]:
    """Distinct human-readable [VERIFY RULE YEAR] flags for a text."""
    flags: list[str] = []
    seen: set[str] = set()
    for finding in scan_citations(text, lock):
        if not finding["must_flag"]:
            continue
        if finding["status"] == "missing_year":
            msg = (
                f"[VERIFY RULE YEAR: {finding['label']} cited without a year; "
                f"locked canonical year is {finding['canonical_year']}]"
            )
        elif finding["status"] == "year_mismatch":
            msg = (
                f"[VERIFY RULE YEAR: {finding['label']} cited as "
                f"{finding['found_year']}, locked canonical year is "
                f"{finding['canonical_year']}]"
            )
        else:
            msg = f"[VERIFY RULE YEAR: {finding['found_text']} not in citation lock table]"
        if msg not in seen:
            seen.add(msg)
            flags.append(msg)
    return flags


def apply_auto_replacements(text: str, lock: dict) -> str:
    """Apply only the explicitly approved auto_replacements from the lock."""
    for old, new in (lock.get("auto_replacements") or {}).items():
        text = text.replace(old, new)
    return text


def render_citation_table_md(lock: dict) -> str:
    lines = [
        "## Statutory Citation Lock (Checkpoint 1)",
        "",
        "| # | Rule / Act | Locked Canonical Year | Confirm? | Note |",
        "|---|---|---|---|---|",
    ]
    for idx, rule in enumerate(lock.get("rules", []), start=1):
        confirm = "**YES - verify**" if rule.get("verify") else "No"
        note = (rule.get("note") or "").replace("|", "/")
        lines.append(
            f"| {idx} | {rule['label']} | {rule.get('canonical_year', 'n/a')} | {confirm} | {note} |"
        )
    lines += [
        "",
        "Variant or missing years found in drafts are flagged inline as "
        "`[VERIFY RULE YEAR: ...]` and are never rewritten automatically.",
        "",
    ]
    return "\n".join(lines)
