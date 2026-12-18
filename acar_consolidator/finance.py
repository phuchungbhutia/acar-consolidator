"""Phase 3 - financial reconciliation, Appendix II-V grouping, KPIs.

Input: XLSX (local mode) or CSV (Backup mode) with columns
Entity | Body_Type | District | Block | Opening Balance |
Receipts | Interest | Total Available | Expenditure | Closing Balance.
Header aliases are tolerant (case/space/punctuation-insensitive).
Total Available and Closing Balance may be omitted - they are then
computed. Every stated-vs-expected mismatch over ₹0.50 is reported
as a reconciliation flag with the exact difference; nothing is
silently overwritten (appendices use the stated value when given).
"""

from __future__ import annotations

import csv
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .currency import format_table_rupees, to_crore
from .fivec import first_amount_in  # noqa: F401  (re-export convenience)

HEADER_ALIASES = {
    "entity": "entity",
    "entityname": "entity",
    "name": "entity",
    "bodytype": "body_type",
    "type": "body_type",
    "category": "body_type",
    "district": "district",
    "block": "block",
    "openingbalance": "opening_balance",
    "opening": "opening_balance",
    "receipts": "receipts",
    "receiptsinclinterest": "receipts",
    "receiptsplusinterest": "receipts",
    "interest": "interest",
    "totalavailable": "total_available",
    "totalavailableinclopening": "total_available",
    "expenditure": "expenditure",
    "closingbalance": "closing_balance",
    "closing": "closing_balance",
}

MONEY_FIELDS = [
    "opening_balance",
    "receipts",
    "interest",
    "total_available",
    "expenditure",
    "closing_balance",
]


def _canonical_header(header: str) -> str | None:
    key = re.sub(r"[^a-z0-9]", "", str(header).lower())
    return HEADER_ALIASES.get(key)


def _to_decimal(value) -> Decimal | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    cleaned = str(value).replace(",", "").replace("₹", "").strip()
    cleaned = re.sub(r"(?i)^(rs\.?|inr)\s*", "", cleaned).removesuffix("/-").strip()
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def _records_from_rows(header: list, rows: list[list]) -> list[dict]:
    colmap: dict[int, str] = {}
    for idx, header_cell in enumerate(header):
        canonical = _canonical_header(header_cell or "")
        if canonical:
            colmap[idx] = canonical
    records = []
    for row in rows:
        record: dict = {
            "entity": "",
            "body_type": "",
            "district": "",
            "block": "",
            **{field: None for field in MONEY_FIELDS},
        }
        has_value = False
        for idx, canonical in colmap.items():
            cell = row[idx] if idx < len(row) else None
            if cell is not None and str(cell).strip():
                has_value = True
            if canonical in MONEY_FIELDS:
                record[canonical] = _to_decimal(cell)
            else:
                record[canonical] = str(cell).strip() if cell is not None else ""
        if has_value and record["entity"]:
            record["body_type"] = record["body_type"].upper()
            records.append(record)
    return records


def read_financial(path: str | Path) -> list[dict]:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.reader(handle))
        if not rows:
            return []
        return _records_from_rows(rows[0], rows[1:])
    if suffix in {".xlsx", ".xlsm"}:
        from openpyxl import load_workbook

        workbook = load_workbook(str(path), data_only=True)
        for sheet in workbook.worksheets:
            rows = list(sheet.iter_rows(values_only=True))
            if not rows:
                continue
            header = list(rows[0])
            if any(_canonical_header(cell or "") == "entity" for cell in header):
                return _records_from_rows(header, rows[1:])
        raise ValueError("No sheet with an Entity header row found in the workbook.")
    raise ValueError(
        f"Unsupported financial input '{suffix}'. Provide .xlsx (local mode) "
        "or .csv (Backup mode)."
    )


def reconcile(records: list[dict]) -> tuple[list[dict], list[dict]]:
    """Returns (enriched_records, reconciliation_flags)."""
    flags: list[dict] = []
    enriched = []
    for record in records:
        opening = record.get("opening_balance") or Decimal("0")
        receipts = record.get("receipts") or Decimal("0")
        interest = record.get("interest") or Decimal("0")
        # Receipts column may already include interest; only add interest
        # when it is not already folded in is unknowable - the canonical
        # schema keeps them separate. If a sheet supplies only a combined
        # Receipts (incl. Interest) column, interest is blank -> 0.
        expected_total = opening + receipts + interest
        expenditure = record.get("expenditure") or Decimal("0")
        expected_close = expected_total - expenditure

        stated_total = record.get("total_available")
        stated_close = record.get("closing_balance")
        if stated_total is not None and abs(stated_total - expected_total) > Decimal("0.50"):
            flags.append(
                {
                    "entity": record["entity"],
                    "field": "Total Available",
                    "stated": float(stated_total),
                    "expected": float(expected_total),
                    "difference": float(stated_total - expected_total),
                }
            )
        if stated_close is not None and abs(stated_close - expected_close) > Decimal("0.50"):
            flags.append(
                {
                    "entity": record["entity"],
                    "field": "Closing Balance",
                    "stated": float(stated_close),
                    "expected": float(expected_close),
                    "difference": float(stated_close - expected_close),
                }
            )
        total_used = stated_total if stated_total is not None else expected_total
        close_used = stated_close if stated_close is not None else expected_close
        utilization = (
            round(float(expenditure / total_used * 100), 2) if total_used else 0.0
        )
        enriched.append(
            {
                **record,
                "opening_balance": float(opening),
                "receipts": float(receipts),
                "interest": float(interest),
                "receipts_incl_interest": float(receipts + interest),
                "total_available": float(total_used),
                "total_available_expected": float(expected_total),
                "expenditure": float(expenditure),
                "closing_balance": float(close_used),
                "closing_balance_expected": float(expected_close),
                "utilization_pct": utilization,
            }
        )
    return enriched, flags


def _blank_row(label: str) -> dict:
    return {
        "entity": label,
        "district": "",
        "block": "",
        "opening_balance": 0.0,
        "receipts_incl_interest": 0.0,
        "total_available": 0.0,
        "expenditure": 0.0,
        "closing_balance": 0.0,
        "utilization_pct": 0.0,
        "is_subtotal": False,
    }


def _sum_rows(rows: list[dict], label: str, is_subtotal: bool) -> dict:
    total = _blank_row(label)
    for field in (
        "opening_balance",
        "receipts_incl_interest",
        "total_available",
        "expenditure",
        "closing_balance",
    ):
        total[field] = round(sum(float(r[field]) for r in rows), 2)
    total["utilization_pct"] = (
        round(total["expenditure"] / total["total_available"] * 100, 2)
        if total["total_available"]
        else 0.0
    )
    total["is_subtotal"] = is_subtotal
    return total


def group_appendices(records: list[dict], body_type_map: dict) -> dict:
    """Appendix II-V tables data: entity rows + bold subtotals + Grand Total.

    Appendix II (GPUs) groups by District -> Block; III/IV/V group by
    District. District/Block are taken from the sheet; blank values are
    shown as 'Not Delineated' downstream, never left blank.
    """
    appendices: dict[str, list[dict]] = {}
    by_appendix: dict[str, list[dict]] = {}
    for record in records:
        appendix = body_type_map.get(record.get("body_type", "").upper())
        if not appendix:
            continue
        by_appendix.setdefault(appendix, []).append(record)

    for appendix, rows in sorted(by_appendix.items()):
        if appendix == "II":
            group_keys = (
                lambda r: (r.get("district") or "Not Delineated", r.get("block") or "Not Delineated")
            )
        else:
            group_keys = lambda r: (r.get("district") or "Not Delineated",)
        ordered = sorted(
            rows,
            key=lambda r: (
                r.get("district") or "",
                r.get("block") or "",
                r.get("entity") or "",
            ),
        )
        table: list[dict] = []
        current_key = None
        group_rows: list[dict] = []

        def flush():
            if group_rows:
                label = (
                    f"Subtotal - {' / '.join(current_key)}"
                    if current_key
                    else "Subtotal"
                )
                table.append(_sum_rows(group_rows, label, is_subtotal=True))

        for record in ordered:
            key = group_keys(record)
            if key != current_key:
                flush()
                group_rows = []
                current_key = key
            table.append(record)
            group_rows.append(record)
        flush()
        table.append(_sum_rows(rows, "Grand Total", is_subtotal=True))
        appendices[appendix] = table
    return appendices


def aggregate_kpis(records: list[dict], para_amount_total_rupees: float = 0.0) -> dict:
    total_available = round(sum(r["total_available"] for r in records), 2)
    expenditure = round(sum(r["expenditure"] for r in records), 2)
    closing = round(sum(r["closing_balance"] for r in records), 2)
    opening = round(sum(r["opening_balance"] for r in records), 2)
    receipts = round(sum(r["receipts_incl_interest"] for r in records), 2)
    utilization = round(expenditure / total_available * 100, 2) if total_available else 0.0
    return {
        "entities_covered": len(records),
        "opening_balance_rupees": opening,
        "receipts_incl_interest_rupees": receipts,
        "total_available_rupees": total_available,
        "expenditure_rupees": expenditure,
        "closing_balance_rupees": closing,
        "utilization_pct": utilization,
        "para_value_rupees": round(float(para_amount_total_rupees), 2),
        "total_available_crore": to_crore(total_available),
        "expenditure_crore": to_crore(expenditure),
        "closing_balance_crore": to_crore(closing),
        "para_value_crore": to_crore(para_amount_total_rupees),
    }


def appendix_table_md(rows: list[dict]) -> str:
    """Standardized Appendix II-V Markdown table (SKILL.md section 3)."""
    lines = [
        "| Entity | Opening Balance (₹) | Receipts incl. Interest (₹) | "
        "Total Available (₹) | Expenditure (₹) | Closing Balance (₹) | Utilization % |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        label = row["entity"]
        if row.get("is_subtotal"):
            label = f"**{label}**"
        cells = [
            label,
            format_table_rupees(row["opening_balance"]),
            format_table_rupees(row["receipts_incl_interest"]),
            format_table_rupees(row["total_available"]),
            format_table_rupees(row["expenditure"]),
            format_table_rupees(row["closing_balance"]),
            f"{row['utilization_pct']:.2f}",
        ]
        if row.get("is_subtotal"):
            cells = [cells[0]] + [f"**{cell}**" for cell in cells[1:]]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)
