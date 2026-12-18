"""Phase 2 - batch standardization into the uniform 5C structure.

Input formats (per category file, auto-mapped by filename pattern):
  * Markdown/text with ``## Observation: …`` blocks and labelled
    ``Criteria: / Condition: / Cause: / Consequence: / Recommendation:``
    lines (any subset; missing fields become [MISSING] flags, never
    invented facts), plus optional ``Entity:`` / ``Amount:`` lines.
  * JSON: a list of observation objects with the same keys.
  * DOCX (local mode): paragraphs joined as text, same label parsing.

Guarantees from SKILL.md: procedure box inserted ONCE per category
draft; currency normalised to ₹ Indian grouping; sequential
renumbering with zero duplicates/skips; ambiguous figures and
citation-year conflicts flagged inline, never silently altered.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .citations import apply_auto_replacements, citation_flags
from .currency import (
    canonical_amount,
    first_amount_in,
    format_indian_int,
    normalize_currency,
    parse_rupee_value,
)

FIELDS = ["Criteria", "Condition", "Cause", "Consequence", "Recommendation"]
FIELD_LABEL_RE = re.compile(
    r"^\s*(Criteria|Condition|Cause|Consequence|Recommendation(?:\s*/\s*Compliance)?)\s*:\s*",
    re.I | re.M,
)
OBSERVATION_HEADING_RE = re.compile(r"^#{1,3}\s*(?:Observation\s*[:\-]?\s*)?(.*)$", re.I)
ENTITY_RE = re.compile(r"^\s*Entity\s*:\s*(.+)$", re.I | re.M)
AMOUNT_RE = re.compile(r"^\s*Amount\s*:\s*(.+)$", re.I | re.M)
MIN_DUP_CHARS = 160
PROCEDURE_REFERENCE = "Procedure as outlined in the standard procedure box above."

PROCEDURE_BOX_TEXT = (
    "Standard procedure for civil works / purchases (state once here; "
    "individual paragraphs refer back to this box): [insert the prescribed "
    "procedure reference - administrative approval, technical sanction, "
    "measurement/book recording, certification and payment authorisation "
    "order, per the rule in force]. Delete this bracketed instruction and "
    "insert the verified procedure text before issue."
)


def procedure_box_md() -> str:
    return (
        "> **Standard Procedure (applies to all paragraphs in this section - "
        "stated once, referred back)**\n"
        f"> {PROCEDURE_BOX_TEXT}\n"
    )


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _paragraph_hashes(text: str) -> set[str]:
    hashes = set()
    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        if len(para) >= MIN_DUP_CHARS:
            hashes.add(hashlib.sha256(_normalise(para).encode()).hexdigest())
    return hashes


def read_team_file(path: str | Path) -> str:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        blocks = []
        for item in data:
            lines = [f"## Observation: {item.get('title', 'Untitled observation')}"]
            if item.get("entity"):
                lines.append(f"Entity: {item['entity']}")
            if item.get("amount") is not None:
                lines.append(f"Amount: {item['amount']}")
            for field in FIELDS:
                if item.get(field.lower()):
                    lines.append(f"{field}: {item[field.lower()]}")
            extra = item.get("condition_extra") or item.get("text") or ""
            if extra and "condition" not in item:
                lines.append(f"Condition: {extra}")
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks)
    if suffix == ".docx":
        from docx import Document

        doc = Document(str(path))
        lines = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                lines.append(" | ".join(cell.text for cell in row.cells))
        return "\n".join(lines)
    return path.read_text(encoding="utf-8", errors="replace")


def parse_observations(text: str) -> list[dict]:
    """Split a team draft into observation records with 5C fields."""
    blocks: list[tuple[str, str]] = []
    current_title = "Untitled observation"
    current: list[str] = []
    seen_any = False
    for line in text.splitlines():
        heading = OBSERVATION_HEADING_RE.match(line) if line.startswith("#") else None
        if heading:
            heading_text = heading.group(1).strip()
            is_observation = bool(
                re.search(r"observation", line, re.I)
                or re.match(r"\d+(\.\d+)+[A-Z]?\b", heading_text)
            )
            body_has_text = any(
                ln.strip() and not ln.lstrip().startswith("#") for ln in current
            )
            if is_observation or body_has_text:
                if seen_any or body_has_text:
                    blocks.append((current_title, "\n".join(current)))
                current_title = heading_text or "Untitled observation"
                current = []
                seen_any = True
            # else: document-title heading before any observation - skip it
            continue
        current.append(line)
        if line.strip():
            seen_any = True
    if current and "\n".join(current).strip():
        blocks.append((current_title, "\n".join(current)))

    observations = []
    for title, body in blocks:
        entity_match = ENTITY_RE.search(body)
        entity = entity_match.group(1).strip() if entity_match else ""
        if not entity and ":" in title:
            entity = title.split(":", 1)[0].strip()
        fields: dict[str, str] = {field: "" for field in FIELDS}
        labels = list(FIELD_LABEL_RE.finditer(body))
        leftover_parts: list[str] = []
        if labels:
            if body[: labels[0].start()].strip():
                leftover_parts.append(body[: labels[0].start()])
            for idx, label_match in enumerate(labels):
                name = re.sub(r"\s*/\s*Compliance", "", label_match.group(1), flags=re.I)
                name = name.capitalize()
                end = labels[idx + 1].start() if idx + 1 < len(labels) else len(body)
                value = body[label_match.end(): end].strip()
                if not fields.get(name):
                    fields[name] = value
                else:
                    fields[name] = (fields[name] + " " + value).strip()
        else:
            leftover_parts.append(body)
        leftover = "\n".join(leftover_parts).strip()
        leftover = ENTITY_RE.sub("", leftover)
        leftover = AMOUNT_RE.sub("", leftover).strip()
        if leftover and not fields["Condition"]:
            fields["Condition"] = leftover
        elif leftover:
            fields["Condition"] = (fields["Condition"] + " " + leftover).strip()

        amount = None
        amount_match = AMOUNT_RE.search(body)
        if amount_match:
            # An ambiguously grouped amount (e.g. 211,14,271) is never
            # silently re-grouped: leave amount unset so the heading
            # omits it and the verbatim token is flagged in Condition.
            candidate = parse_rupee_value(amount_match.group(1))
            token = amount_match.group(1).replace("₹", "").strip()
            token = re.sub(r"(?i)^(rs\.?|inr)\s*", "", token).removesuffix("/-").strip()
            if candidate is not None and canonical_amount(token) is not None:
                amount = candidate
        if amount is None:
            amount = first_amount_in(fields["Condition"] + " " + fields["Consequence"])
        observations.append(
            {
                "title": title.strip(),
                "entity": entity or "Entity not stated",
                "amount": amount,
                "fields": fields,
                "entity_flagged": not entity_match and ":" not in title,
            }
        )
    return [obs for obs in observations if obs["fields"]["Condition"] or obs["title"] != "Untitled observation"]


def category_for_file(path: str | Path, categories: dict) -> str | None:
    """Longest matching filename pattern wins (``gmc`` must beat ``mc``)."""
    name = Path(path).name.lower()
    best_key: str | None = None
    best_len = -1
    for key, cfg in categories.items():
        for pattern in cfg.get("file_patterns", []):
            needle = pattern.lower()
            if needle in name and len(needle) > best_len:
                best_key, best_len = key, len(needle)
    return best_key


def load_team_reports(team_dir: str | Path, categories_cfg: dict) -> tuple[dict, list[str]]:
    """Returns ({category_key: [observations]}, unmapped_file_warnings)."""
    categories = categories_cfg.get("categories", {})
    grouped: dict[str, list[dict]] = {key: [] for key in categories}
    warnings: list[str] = []
    for path in sorted(Path(team_dir).rglob("*")):
        if path.is_dir() or path.suffix.lower() not in {".md", ".txt", ".json", ".docx"}:
            continue
        key = category_for_file(path, categories)
        if key is None:
            warnings.append(
                f"{path.name}: no category match in config/categories.json "
                "- skipped (rename file to include gpu/zp/np/mc/gmc, or extend file_patterns)"
            )
            continue
        try:
            text = read_team_file(path)
            observations = parse_observations(text)
        except Exception as exc:  # keep batch going, surface the failure
            warnings.append(f"{path.name}: could not be read ({exc}) - skipped")
            continue
        for obs in observations:
            obs["source_file"] = path.name
        grouped[key].extend(observations)
    return grouped, warnings


def _clean_field(
    value: str, lock: dict, dup_hashes: set[str]
) -> tuple[str, list[str], bool]:
    """Returns (cleaned, flags, duplicate_boilerplate_found)."""
    flags: list[str] = []
    text = apply_auto_replacements(value, lock)
    # Drop repeated long boilerplate paragraphs; the caller adds one
    # back-reference sentence at the end of Condition.
    kept_paras = []
    dup_found = False
    for para in re.split(r"\n\s*\n", text.strip()):
        digest = hashlib.sha256(_normalise(para).encode()).hexdigest()
        if len(para) >= MIN_DUP_CHARS and digest in dup_hashes:
            dup_found = True
        else:
            kept_paras.append(para)
    text = "\n\n".join(p for p in kept_paras if p.strip())
    text, currency_flags = normalize_currency(text)
    seen_digit_keys: set[str] = set()
    for flag in currency_flags:
        digit_key = re.sub(r"\D", "", flag["found"])
        if digit_key and digit_key in seen_digit_keys:
            continue  # same figure flagged in marker/no-marker forms
        if digit_key:
            seen_digit_keys.add(digit_key)
        flags.append(f"[CHECK: ambiguous figure '{flag['found']}' - {flag['reason']}]")
    flags.extend(citation_flags(text, lock))
    return text.strip(), flags, dup_found


def rewrite_category(
    category_key: str,
    observations: list[dict],
    categories_cfg: dict,
    lock: dict,
) -> tuple[str, list[dict]]:
    """Return (draft_markdown, para_index_records)."""
    cfg = categories_cfg["categories"][category_key]
    prefix = cfg["para_prefix"]

    # Paragraphs repeated verbatim anywhere in this batch = boilerplate
    hash_counts: dict[str, int] = {}
    for obs in observations:
        for field_value in obs["fields"].values():
            for digest in _paragraph_hashes(field_value):
                hash_counts[digest] = hash_counts.get(digest, 0) + 1
    dup_hashes = {d for d, count in hash_counts.items() if count > 1}

    lines = [
        f"## {cfg['label']}",
        "",
        procedure_box_md(),
        "",
    ]
    index: list[dict] = []
    for para_no, obs in enumerate(observations, start=1):
        number = f"{prefix}.{para_no}"
        entity = obs["entity"]
        title = obs["title"]
        if ":" in title and title.split(":", 1)[0].strip().lower() == entity.lower():
            title = title.split(":", 1)[1].strip()
        amount = obs.get("amount")
        amount_text = (
            f" (₹{format_indian_int(int(amount))})"
            if amount is not None and amount == amount.to_integral_value()
            else (f" (₹{amount:,.2f})" if amount is not None else "")
        )
        heading = f"### {number} {entity}: {title}{amount_text}"
        lines.append(heading)
        lines.append("")

        para_flags: list[str] = []
        if obs.get("entity_flagged"):
            para_flags.append("[CHECK: entity not stated in team draft]")
        if amount is None:
            para_flags.append("[CHECK: no amount found - add exact amount to the heading]")
        cleaned_fields: dict[str, str | None] = {}
        dup_found = False
        for field in FIELDS:
            raw_value = obs["fields"].get(field, "").strip()
            if not raw_value:
                cleaned_fields[field] = None
                para_flags.append(f"[CHECK: missing {field} in team draft]")
                continue
            cleaned, field_flags, field_dup = _clean_field(raw_value, lock, dup_hashes)
            cleaned_fields[field] = cleaned
            para_flags.extend(field_flags)
            dup_found = dup_found or field_dup
        for field in FIELDS:
            cleaned = cleaned_fields[field]
            if cleaned is None:
                lines.append(f"**{field}:** [MISSING - team to supply]")
                continue
            lines.append(f"**{field}:** {cleaned}")
            if field == "Condition" and dup_found:
                lines.append("")
                lines.append(PROCEDURE_REFERENCE)
        if para_flags:
            lines.append("")
            lines.append("*Flags: " + " ".join(para_flags) + "*")
        lines.append("")

        index.append(
            {
                "number": number,
                "category": category_key,
                "entity": entity,
                "title": title,
                "amount_rupees": float(amount) if amount is not None else None,
                "flags": para_flags,
                "source_file": obs.get("source_file", ""),
            }
        )
    return "\n".join(lines), index


def build_drafts(
    team_dir: str | Path,
    categories_cfg: dict,
    lock: dict,
) -> tuple[dict[str, str], list[dict], list[str]]:
    """Returns ({category_key: draft_md}, para_index, warnings)."""
    grouped, warnings = load_team_reports(team_dir, categories_cfg)
    drafts: dict[str, str] = {}
    index: list[dict] = []
    for key in categories_cfg.get("categories", {}):
        draft_md, records = rewrite_category(key, grouped.get(key, []), categories_cfg, lock)
        drafts[key] = draft_md
        index.extend(records)
    return drafts, index, warnings
