"""Synthetic demo inputs (clearly labelled DEMO data).

Generates, into an inputs/ folder:
  * CARR_2026_SAMPLE.pdf - a 3-page old-report excerpt seeding every
    CARR 2026 defect class (duplicate boilerplate at paras 2.6-2.8,
    Rs./68,8000-style figures, 13.2 inside Section 12, duplicated
    6.7, empty Appendix VI §2, blank Appendix VII cells, SFR 1979 vs
    2025 and Panchayat Financial Rules 2001/2004 conflicts)
  * team_reports/ - one draft per category (GPU/ZP/NP/MC/GMC; GMC as
    JSON) with mixed currency formats and deliberate flags
  * financial.xlsx - Appendix II-V source rows with ONE seeded
    reconciliation mismatch (North ZP Total Available overstated by
    ₹5,00,000)
  * auditonline_demo.csv

When the real CARR_2026.pdf is present in inputs/, run_demo.py uses
it for Phase 1 and these samples only for Phases 2-4.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

BOILERPLATE = (
    "The civil work was executed after administrative approval and technical "
    "sanction were obtained, measurements were recorded in the measurement "
    "book, the bill was checked and certified by the competent authority, "
    "and payment was authorised through PFMS against the Fund Transfer "
    "Order issued for the scheme during the financial year."
)

TEAM_GPU = f"""# GPU team draft (DEMO data)

## Observation: Excess payment for road repair work
Entity: Demo GPU - East 1
Amount: Rs. 1,25,000/-
Criteria: Sikkim Panchayat (Financial) Rules, 2003 and the works procedure in force.
Condition: Payment of Rs. 1,25,000/- was made on 12.03.2026 vide FTO PFMS/2026/4187 to the contractor for road repair. The measured quantity in the MB supports only Rs. 98,500.
Cause: Measurement was not checked against the MB before payment authorisation.
Consequence: Excess payment of Rs. 26,500/- leading to recovery risk.
Recommendation: Recover the excess within 30 days and fix responsibility; reply awaited.

{BOILERPLATE}

## Observation: Parking of scheme funds in savings account
Entity: Demo GPU - West 1
Condition: Scheme funds of Rs. 4,50,000/- remained parked in a savings account from January to March 2026 instead of being utilised or surrendered.

{BOILERPLATE}
"""

TEAM_ZP = """# ZP team draft (DEMO data)

## Observation: Purchase without rate contract
Entity: Demo ZP - North 1
Amount: 375000
Criteria: Sikkim Financial Rules 1979 were followed for the purchase.
Condition: Material worth Rs. 3,75,000/- was purchased on 05.11.2025 vide cheque 68,8000/- issued to the supplier, without a rate contract.
Cause: Purchase procedure in the standard procedure box above was not followed.
Consequence: Possible excess expenditure of Rs. 12,000 against market rate.
Recommendation: Produce market-rate justification within 30 days.
"""

TEAM_NP = f"""# NP team draft (DEMO data)

## Observation: Property tax demand not raised
Entity: Demo NP - East 1
Amount: Rs. 8,40,000
Criteria: Sikkim Municipalities Act - demand register must be maintained.
Condition: Demand of Rs. 8,40,000 was not raised on 214 newly assessed properties during 2025-26.
Cause: Assessment register was not updated after field survey.
Consequence: Revenue leakage of Rs. 8,40,000.
Recommendation: Raise demand and recover arrears within 60 days.

{BOILERPLATE}

## Observation: Advance outstanding with supplier
Entity: Demo NP - South 1
Amount: Rs. 211,14,271/-
Criteria: Sikkim Municipalities Act, 2007.
Condition: An advance of Rs. 211,14,271/- was outstanding with a supplier since 2023 without adjustment.
Cause: No follow-up mechanism for advance adjustment.
Consequence: Blocked funds and recovery risk of the full advance.
Recommendation: Adjust or recover within 30 days; fix responsibility.
"""

TEAM_MC = """# MC team draft (DEMO data)

## Observation: Trade licence fee short collection
Entity: Demo MC - East 1
Amount: 620000
Criteria: Sikkim Municipalities Act, 2007.
Condition: Trade licence fee of Rs. 6,20,000/- was short-collected during 2025-26 against the assessed demand.
Cause: Demand register not reconciled with collection challans.
Consequence: Revenue leakage of Rs. 6,20,000.
Recommendation: Reconcile and collect the balance within 45 days; auditee reply received and under examination.
"""

TEAM_GMC_JSON = [
    {
        "title": "Garbage collection charges not levied",
        "entity": "Demo GMC - Ward 5",
        "amount": 925000,
        "criteria": "Sikkim Municipalities Act, 2007 and the GMC bye-laws in force.",
        "condition": "Garbage collection charges of Rs. 9,25,000/- were not levied on 1,120 commercial establishments during 2025-26.",
        "cause": "No survey of commercial establishments was carried out.",
        "consequence": "Revenue leakage of Rs. 9,25,000.",
        "recommendation": "Complete the survey, levy charges and recover within 60 days.",
    }
]

# Entity, Body_Type, District, Block, Opening, Receipts, Interest,
# Total Available (None = computed), Expenditure, Closing (None = computed)
FINANCIAL_ROWS = [
    ("Demo GPU - East 1", "GPU", "East", "Ravang", 1250000, 42000000, 180000, None, 26000000, None),
    ("Demo GPU - East 2", "GPU", "East", "Ravang", 640000, 18500000, 90000, None, 12400000, None),
    ("Demo GPU - West 1", "GPU", "West", "Gyalshing", 980000, 31000000, 150000, None, 22900000, None),
    ("Demo GPU - South 1", "GPU", "South", "Namchi", 450000, 14200000, 60000, None, 8700000, None),
    ("Demo ZP - North 1", "ZP", "North", "Mangan", 2100000, 58000000, 240000, 60840000, 41200000, None),  # stated total is 5,00,000 high - seeded mismatch
    ("Demo ZP - East 1", "ZP", "East", "Gangtok", 1750000, 39500000, 160000, None, 24800000, None),
    ("Demo NP - East 1", "NP", "East", "Gangtok", 3200000, 67250000, 310000, None, 50100000, None),
    ("Demo NP - South 1", "NP", "South", "Namchi", 890000, 12400000, 70000, None, 9300000, None),
    ("Demo MC - East 1", "MC", "East", "Gangtok", 5400000, 91800000, 420000, None, 77300000, None),
    ("Demo GMC - Ward 5", "GMC", "East", "Gangtok", 12800000, 214800000, 960000, None, 168400000, None),
]

AUDITONLINE_ROWS = [
    ("Demo GPU - East 1", 14, 3, 2),
    ("Demo ZP - North 1", 11, 5, 4),
    ("Demo NP - East 1", 9, 1, 1),
    ("Demo MC - East 1", 7, 2, 3),
    ("Demo GMC - Ward 5", 6, 4, 2),
    ("Demo GPU - West 1", 4, 0, 0),
]


def _old_pdf_lines() -> list[list[str]]:
    boiler = BOILERPLATE
    return [
        [
            "ANNUAL CONSOLIDATED AUDIT REPORT (DEMO EXTRACT)",
            "Preface",
            "This is a synthetic demonstration extract seeding the CARR 2026 defect classes.",
            "2. Civil Works",
            "2.6 Demo GPU - East 1: road repair excess payment",
            boiler,
            "Payment of Rs. 1,25,000/- was made vide FTO PFMS/2026/4187 under Sikkim Financial Rules 2025.",
            "2.7 Demo GPU - West 1: parked funds",
            boiler,
            "Scheme funds of Rs. 4,50,000/- remained parked. Authority: Sikkim Panchayat (Financial) Rules, 2001.",
            "2.8 Demo GPU - South 1: measurement not recorded",
            boiler,
            "Amount: Rs. 68,8000/- and Rs. 0,000/- figures appear in the source para.",
        ],
        [
            "12. Riwa Machong GPU (Demo)",
            "13.2 Demo GPU - East 1: advance outstanding",
            "Advance of Rs. 211,14,271/- outstanding since 2023. See also para 7.1E bulk figure 3.72.000.",
            "6. Municipalities",
            "6.7 Demo NP - East 1: property tax demand not raised",
            "Demand of Rs. 8,40,000 not raised.",
            "6.7 Demo NP - East 1: duplicate heading number",
            "Second para carrying the same 6.7 number. Rules cited: Sikkim Financial Rules 1979 and Sikkim Panchayat (Financial) Rules, 2004 in different paras.",
        ],
        [
            "APPENDIX VI: AuditOnline Analytics",
            "1. Analytics",
            "Total observations: 51.",
            "2. Critical Analysis",
            "APPENDIX VII: ATIR Staff and Responsiveness",
            "Entity | ATIR Staff | Responsiveness |",
            "Demo GPU - East 1 | | |",
            "Demo ZP - North 1 | 2 | |",
            "APPENDIX VIII: Historical Tabling Timeline",
            "FY 2024-25 tabled during the session.",
        ],
    ]


def make_sample_old_pdf(path: Path) -> Path:
    from reportlab.pdfgen import canvas

    path.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(path))
    pages = _old_pdf_lines()
    for page_lines in pages:
        y = 800
        for line in page_lines:
            # wrap long lines at ~95 chars for the sample PDF
            chunks = [line[i:i + 95] for i in range(0, max(len(line), 1), 95)] or [""]
            for chunk in chunks:
                pdf.setFont("Helvetica-Bold" if chunk.isupper() and len(chunk) > 3 else "Helvetica", 10)
                pdf.drawString(50, y, chunk[:120])
                y -= 16
            y -= 4
        pdf.showPage()
    pdf.save()
    return path


def make_sample_financial_xlsx(path: Path) -> Path:
    from openpyxl import Workbook

    path.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Financial Summary"
    sheet.append(
        ["Entity", "Body_Type", "District", "Block", "Opening Balance",
         "Receipts", "Interest", "Total Available", "Expenditure", "Closing Balance"]
    )
    for entity, body, district, block, opening, receipts, interest, total, expenditure, closing in FINANCIAL_ROWS:
        expected_total = opening + receipts + interest
        stated_total = total if total is not None else expected_total
        stated_close = closing if closing is not None else expected_total - expenditure
        sheet.append([entity, body, district, block, opening, receipts, interest,
                      stated_total, expenditure, stated_close])
    workbook.save(str(path))
    return path


def make_samples(inputs_dir: str | Path) -> dict:
    inputs_dir = Path(inputs_dir)
    team_dir = inputs_dir / "team_reports"
    team_dir.mkdir(parents=True, exist_ok=True)

    old_pdf = make_sample_old_pdf(inputs_dir / "CARR_2026_SAMPLE.pdf")
    (team_dir / "gpu_team_report.md").write_text(TEAM_GPU, encoding="utf-8")
    (team_dir / "zp_team_report.md").write_text(TEAM_ZP, encoding="utf-8")
    (team_dir / "np_team_report.md").write_text(TEAM_NP, encoding="utf-8")
    (team_dir / "mc_team_report.md").write_text(TEAM_MC, encoding="utf-8")
    (team_dir / "gmc_team_report.json").write_text(
        json.dumps(TEAM_GMC_JSON, indent=2), encoding="utf-8"
    )
    financial = make_sample_financial_xlsx(inputs_dir / "financial_demo.xlsx")
    auditonline = inputs_dir / "auditonline_demo.csv"
    with auditonline.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Entity", "Observations", "Others Tagged", "Pending Settlement Reports"])
        writer.writerows(AUDITONLINE_ROWS)
    return {
        "old_pdf_sample": str(old_pdf),
        "team_reports_dir": str(team_dir),
        "financial_xlsx": str(financial),
        "auditonline_csv": str(auditonline),
    }
