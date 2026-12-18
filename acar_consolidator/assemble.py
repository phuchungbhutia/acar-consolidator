"""Phase 4 - Overview, Conclusion, Appendices I/VII/VIII, master merge.

Every number below is computed from Phase 2/3 outputs. Where the
inputs needed for a statement were not supplied (previous-year
comparatives, ATIR staffing, reply/settlement status, tabling
dates), the master text says so explicitly with [VERIFY …] markers
instead of inventing figures - the Checkpoint 4 approver fills or
deletes those markers before issue.
"""

from __future__ import annotations

import csv
from pathlib import Path

from .currency import format_crore, format_indian_int, format_lakh_or_crore
from .finance import appendix_table_md

GLOSSARY_ROWS = [
    ("ATIR", "Audit Team Inspection Report / audit staffing return (Appendix VII)"),
    ("FTO", "Fund Transfer Order"),
    ("GMC", "Gangtok Municipal Corporation"),
    ("GPU", "Gram Panchayat Unit"),
    ("MB", "Measurement Book"),
    ("MC", "Municipal Council"),
    ("NP", "Nagar Panchayat"),
    ("PFMS", "Public Financial Management System"),
    ("RDD", "Rural Development Department"),
    ("SLFA Act", "Sikkim Local Fund Audit Act, 2012"),
    ("UDD", "Urban Development Department"),
    ("ZP", "Zilla Panchayat"),
]

APPENDIX_TITLES = {
    "II": "Appendix II - Gram Panchayats Financial Summary",
    "III": "Appendix III - Zilla Panchayats Financial Summary",
    "IV": "Appendix IV - Municipalities (NP & MC) Financial Summary",
    "V": "Appendix V - Gangtok Municipal Corporation Financial Summary",
}


def glossary_md() -> str:
    lines = ["## Glossary", "", "| Term | Meaning |", "|---|---|"]
    for term, meaning in GLOSSARY_ROWS:
        lines.append(f"| {term} | {meaning} |")
    lines.append("")
    return "\n".join(lines)


def top_risks(para_index: list[dict], limit: int = 3) -> list[dict]:
    with_amount = [p for p in para_index if p.get("amount_rupees")]
    return sorted(with_amount, key=lambda p: -p["amount_rupees"])[:limit]


def preface_md(kpis: dict, lock: dict, risks: list[dict]) -> str:
    lines = [
        "## Preface & Overview",
        "",
        (
            f"During FY 2025-26 the local bodies covered by this report "
            f"({kpis['entities_covered']} entities) had total funds available of "
            f"{format_crore(kpis['total_available_rupees'])} (opening balance "
            f"{format_crore(kpis['opening_balance_rupees'])} plus receipts incl. "
            f"interest {format_crore(kpis['receipts_incl_interest_rupees'])}), of "
            f"which {format_crore(kpis['expenditure_rupees'])} was utilised "
            f"({kpis['utilization_pct']:.2f}%) and "
            f"{format_crore(kpis['closing_balance_rupees'])} remained as closing "
            f"balance. Audit paragraphs raised in this report carry a quantified "
            f"value of {format_crore(kpis['para_value_rupees'])}."
        ),
        "",
        "### Statutory Scope",
        "",
    ]
    for rule in lock.get("rules", []):
        verify = " [VERIFY RULE YEAR at Checkpoint 1]" if rule.get("verify") else ""
        lines.append(
            f"- {rule['label']}, {rule.get('canonical_year', 'n/a')}{verify}"
        )
    lines += ["", "### Top 3 Quantified Compliance Risks", ""]
    if risks:
        lines += [
            "| # | Para | Entity | Issue | Amount |",
            "|---|---|---|---|---|",
        ]
        for idx, risk in enumerate(risks, start=1):
            lines.append(
                f"| {idx} | {risk['number']} | {risk['entity']} | {risk['title']} | "
                f"{format_lakh_or_crore(risk['amount_rupees'])} |"
            )
        lines.append("")
        lines.append(
            "Derived from quantified paragraph amounts in the Phase 2 drafts; "
            "verify the risk characterisation before issue."
        )
    else:
        lines.append("[CHECK: no quantified audit paragraphs - Top 3 risks cannot be derived]")
    lines.append("")
    return "\n".join(lines)


def dashboard_md(kpis: dict, chart_relpath: str = "../charts/dashboard_utilization_bw.png") -> str:
    return "\n".join(
        [
            "<!-- pagebreak -->",
            "## Executive Dashboard",
            "",
            "| Total Funds Available | Total Expenditure | Closing Balance |",
            "|---|---|---|",
            f"| **{format_crore(kpis['total_available_rupees'])}** | "
            f"**{format_crore(kpis['expenditure_rupees'])}** | "
            f"**{format_crore(kpis['closing_balance_rupees'])}** |",
            "",
            "| Utilization % | Entities Covered | Audit Para Value |",
            "|---|---|---|",
            f"| **{kpis['utilization_pct']:.2f}%** | **{kpis['entities_covered']}** | "
            f"**{format_crore(kpis['para_value_rupees'])}** |",
            "",
            f"![Funds Available vs Expenditure by block, sorted by Utilization %]({chart_relpath})",
            "",
            "*Figure 1: Monochrome horizontal bar chart (300 DPI). "
            "Black = Total Available; hatched = Expenditure; labels at bar ends.*",
            "",
        ]
    )


def overview_md(kpis: dict, risks: list[dict], recon_flag_count: int) -> str:
    lines = [
        "## Executive Overview",
        "",
        (
            f"Funds of {format_crore(kpis['total_available_rupees'])} were "
            f"available with the {kpis['entities_covered']} local bodies covered "
            f"in FY 2025-26; expenditure of "
            f"{format_crore(kpis['expenditure_rupees'])} represents utilisation of "
            f"{kpis['utilization_pct']:.2f}%, leaving a closing balance of "
            f"{format_crore(kpis['closing_balance_rupees'])}. "
            f"{recon_flag_count} reconciliation mismatch(es) between stated and "
            f"computed totals require correction in the financial statements "
            f"(Phase 3 flags). Quantified audit paragraphs total "
            f"{format_crore(kpis['para_value_rupees'])}."
        ),
        "",
        "| Metric | ₹ Crore / Value |",
        "|---|---|",
        f"| Total Available | {format_crore(kpis['total_available_rupees'])} |",
        f"| Expenditure | {format_crore(kpis['expenditure_rupees'])} |",
        f"| Closing Balance | {format_crore(kpis['closing_balance_rupees'])} |",
        f"| Utilization % | {kpis['utilization_pct']:.2f}% |",
        f"| Entities Covered | {kpis['entities_covered']} |",
        f"| Audit Para Value | {format_crore(kpis['para_value_rupees'])} |",
        "",
        "[VERIFY: comparative utilisation and para-value figures for the "
        "previous year (CARR 2026) to complete the year-on-year verdict.]",
        "",
    ]
    return "\n".join(lines)


def read_auditonline(path: str | Path | None) -> list[dict] | None:
    if not path:
        return None
    path = Path(path)
    if not path.exists():
        return None
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        rows = []
        for raw in reader:
            normalised = {
                (key or "").strip().lower().replace(" ", "").replace("_", ""): value
                for key, value in raw.items()
            }
            def num(*names, default=0):
                for name in names:
                    if normalised.get(name) not in (None, ""):
                        try:
                            return float(str(normalised[name]).replace(",", ""))
                        except ValueError:
                            return default
                return default

            rows.append(
                {
                    "entity": str(normalised.get("entity", "Not Delineated")).strip()
                    or "Not Delineated",
                    "observations": num("observations", "totalobservations", "paras"),
                    "others": num("others", "otherstagged", "otherscount"),
                    "pending": num(
                        "pendingsettlementreports", "pending", "pendingreports"
                    ),
                }
            )
    return rows


def critical_analysis_md(rows: list[dict] | None) -> str:
    lines = [
        "## Appendix VI - AuditOnline Analytics + Critical Analysis",
        "",
        "### 1. Analytics",
        "",
    ]
    if not rows:
        lines += [
            "[CHECK: AuditOnline export not supplied - analytics and the "
            "critical analysis below must be completed from the export "
            "before this appendix is issued. This heading must not be "
            "left empty.]",
            "",
            "### 2. Critical Analysis",
            "",
            "- Observation concentration: [VERIFY from AuditOnline export]",
            "- \"Others\" tagging: [VERIFY from AuditOnline export]",
            "- Pending settlement reports: [VERIFY from AuditOnline export]",
            "",
        ]
        return "\n".join(lines)

    total_obs = sum(r["observations"] for r in rows)
    total_others = sum(r["others"] for r in rows)
    total_pending = sum(r["pending"] for r in rows)
    top = sorted(rows, key=lambda r: -r["observations"])[:3]
    top_share = (sum(r["observations"] for r in top) / total_obs * 100) if total_obs else 0.0
    others_share = (total_others / total_obs * 100) if total_obs else 0.0
    lines += [
        "| Entity | Observations | Tagged \"Others\" | Pending Settlement Reports |",
        "|---|---|---|---|",
    ]
    for row in sorted(rows, key=lambda r: -r["observations"]):
        lines.append(
            f"| {row['entity']} | {int(row['observations'])} | {int(row['others'])} | "
            f"{int(row['pending'])} |"
        )
    lines += [
        "",
        "### 2. Critical Analysis",
        "",
        f"- Observation concentration: the top {len(top)} entities "
        f"({', '.join(r['entity'] for r in top)}) account for "
        f"{top_share:.2f}% of all {int(total_obs)} observations, indicating "
        "that follow-up should be entity-targeted rather than uniform.",
        f"- \"Others\" tagging: {int(total_others)} observations "
        f"({others_share:.2f}%) are tagged \"Others\", which weakens "
        "category-wise analysis; tagging discipline should be enforced "
        "at entry (DLFA).",
        f"- Pending settlement reports: {int(total_pending)} settlement "
        "reports remain pending; ageing and responsibility for pendency "
        "should be reviewed entity-wise (RDD/UDD/DLFA).",
        "",
    ]
    return "\n".join(lines)


def conclusion_md(para_index: list[dict], kpis: dict, categories_cfg: dict) -> str:
    threshold = float(categories_cfg.get("high_severity_threshold_rupees", 5_000_000))
    high = [p for p in para_index if (p.get("amount_rupees") or 0) >= threshold]
    procedural = [p for p in para_index if p not in high]
    lines = [
        "<!-- pagebreak -->",
        "## Conclusion & Action Matrix",
        "",
        "### Systemic Verdict",
        "",
        (
            f"Utilisation for FY 2025-26 stands at {kpis['utilization_pct']:.2f}% "
            f"of total available funds of {format_crore(kpis['total_available_rupees'])}. "
            f"The quantified value of audit paragraphs is "
            f"{format_crore(kpis['para_value_rupees'])}."
            + (" [VERIFY: insert the CARR 2026 comparative verdict.]")
        ),
        "",
        "### Risk-Tiered Summary",
        "",
        f"- **High-severity financial risks** (para value "
        f"≥ ₹{format_indian_int(int(threshold))}): {len(high)} paragraph(s) - "
        + (
            ", ".join(f"{p['number']} ({p['entity']})" for p in high)
            if high
            else "NIL"
        ),
        f"- **Procedural risks**: {len(procedural)} paragraph(s) below the "
        "high-severity threshold; these require rectification and "
        "systemic controls rather than recovery.",
        "",
        "### Time-Bound Action Matrix",
        "",
        "| Owner | Action | Timeline | Compliance Status |",
        "|---|---|---|---|",
        "| RDD | Rectify high-severity PRI paragraphs; recover excess reported payments where quantified | 30 days | Not Delineated - reply data not supplied |",
        "| UDD | Rectify high-severity municipal paragraphs; recover excess reported payments where quantified | 30 days | Not Delineated - reply data not supplied |",
        "| DLFA | Verify rectification, close paras or carry forward with reasons; enforce AuditOnline tagging discipline | 60-90 days | Not Delineated |",
        "",
    ]
    return "\n".join(lines)


def appendix_i_md(para_index: list[dict]) -> str:
    by_entity: dict[str, dict] = {}
    for para in para_index:
        entry = by_entity.setdefault(
            para["entity"], {"paras": 0, "flagged": 0, "value": 0.0}
        )
        entry["paras"] += 1
        entry["flagged"] += 1 if para.get("flags") else 0
        entry["value"] += para.get("amount_rupees") or 0.0
    lines = [
        "## Appendix I - Audit Plan & Compliance Status",
        "",
        "| Entity | Audit Paras (this report) | Paras with [CHECK] Flags | Para Value (₹) | Compliance Status |",
        "|---|---|---|---|---|",
    ]
    if by_entity:
        for entity in sorted(by_entity):
            entry = by_entity[entity]
            lines.append(
                f"| {entity} | {entry['paras']} | {entry['flagged']} | "
                f"{format_indian_int(int(entry['value']))} | Not Delineated |"
            )
    else:
        lines.append("| NIL | NIL | NIL | NIL | Not Delineated |")
    lines += [
        "",
        "Compliance/reply status is marked *Not Delineated*: auditee-reply "
        "data was not part of the Phase 2 inputs.",
        "",
    ]
    return "\n".join(lines)


def appendix_ii_to_v_md(appendices: dict) -> str:
    lines: list[str] = []
    for appendix in ("II", "III", "IV", "V"):
        lines.append(f"## {APPENDIX_TITLES[appendix]}")
        lines.append("")
        rows = appendices.get(appendix)
        if rows:
            lines.append(appendix_table_md(rows))
        else:
            lines.append("NIL - no entities of this body type in the financial input.")
        lines.append("")
    return "\n".join(lines)


def appendix_vii_md(records: list[dict], para_index: list[dict]) -> str:
    entities = sorted(
        {r["entity"] for r in records} | {p["entity"] for p in para_index}
    )
    lines = [
        "## Appendix VII - ATIR Staff & Responsiveness",
        "",
        "| Entity | ATIR Staff | Responsiveness |",
        "|---|---|---|",
    ]
    if entities:
        for entity in entities:
            lines.append(f"| {entity} | Not Delineated | Not Delineated |")
    else:
        lines.append("| NIL | Not Delineated | Not Delineated |")
    lines += [
        "",
        "Staffing and responsiveness data were not part of the inputs; "
        "no cell is left blank.",
        "",
    ]
    return "\n".join(lines)


def appendix_viii_md() -> str:
    return "\n".join(
        [
            "## Appendix VIII - Historical Tabling Timeline",
            "",
            "| Financial Year | Report | Date Tabled in the Assembly |",
            "|---|---|---|",
            "| 2023-24 | CARR 2024 | [VERIFY from Assembly records] |",
            "| 2024-25 | CARR 2025 | [VERIFY from Assembly records] |",
            "| 2025-26 | CARR 2026 | [VERIFY - this cycle's predecessor report] |",
            "",
        ]
    )


def cover_md(lock: dict) -> str:
    return "\n".join(
        [
            "# Annual Consolidated Audit Report",
            "Financial Year 2025-26",
            "Government of Sikkim",
            "Under Section 19, Sikkim Local Fund Audit Act, 2012",
            "Districts: East | West | North | South | Pakyong | Soreng",
            "Directorate of Local Fund Audit, Government of Sikkim",
            "",
            "## Authentication",
            "",
            "Minister-in-Charge approval and signature block: "
            "[as per current PDF - names, designation, signature and date "
            "to be completed on the authentication page.]",
            "",
        ]
    )


def build_master_md(
    *,
    kpis: dict,
    lock: dict,
    para_index: list[dict],
    drafts_by_category: dict[str, str],
    categories_cfg: dict,
    appendices: dict,
    records: list[dict],
    auditonline_rows: list[dict] | None,
    recon_flag_count: int,
    chart_relpath: str = "../charts/dashboard_utilization_bw.png",
) -> str:
    risks = top_risks(para_index)
    parts = [
        cover_md(lock),
        "<!-- pagebreak -->",
        "## Contents",
        "",
        "[Auto-generated table of contents - update the field in Word "
        "(References > Update Table). Never type contents dots manually.]",
        "",
        glossary_md(),
        preface_md(kpis, lock, risks),
        overview_md(kpis, risks, recon_flag_count),
        dashboard_md(kpis, chart_relpath),
    ]
    # Part I drafts (GPUs, ZPs), Part II drafts (NPs, MC, GMC)
    part_i = [k for k in ("PRIs_GPUs", "PRIs_ZPs") if k in drafts_by_category]
    part_ii = [k for k in ("ULBs_NPs", "ULBs_MC", "ULBs_GMC") if k in drafts_by_category]
    other = [k for k in drafts_by_category if k not in part_i + part_ii]
    if part_i:
        parts += ["<!-- pagebreak -->", "## Part I - Panchayati Raj Institutions (PRIs)", ""]
        parts += [drafts_by_category[k] for k in part_i]
    if part_ii:
        parts += ["<!-- pagebreak -->", "## Part II - Municipalities", ""]
        parts += [drafts_by_category[k] for k in part_ii]
    parts += [drafts_by_category[k] for k in other]
    parts += [
        conclusion_md(para_index, kpis, categories_cfg),
        appendix_i_md(para_index),
        appendix_ii_to_v_md(appendices),
        critical_analysis_md(auditonline_rows),
        appendix_vii_md(records, para_index),
        appendix_viii_md(),
    ]
    return "\n".join(parts)


def write_text(path: str | Path, text: str) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path
