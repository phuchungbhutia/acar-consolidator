"""End-to-end and unit tests for the ACAR Consolidator pipeline.

Run from the acar-2027/ project root:
    python -m unittest discover -s tests -v
All fixtures are synthetic DEMO data generated in temp directories.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from acar_consolidator import cli
from acar_consolidator.anomalies import detect_anomalies, detect_numbering
from acar_consolidator.charts import render_all
from acar_consolidator.citations import citation_flags, load_lock
from acar_consolidator.currency import format_indian_int, normalize_currency, scan_malformed_figures
from acar_consolidator.finance import aggregate_kpis, group_appendices, reconcile
from acar_consolidator.fivec import build_drafts, parse_observations, rewrite_category
from acar_consolidator.samples import make_samples, BOILERPLATE
from acar_consolidator.template_builder import build_template, build_template_files

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CATEGORIES = json.loads((PROJECT_ROOT / "config" / "categories.json").read_text(encoding="utf-8"))


class CurrencyTests(unittest.TestCase):
    def test_indian_grouping(self):
        self.assertEqual(format_indian_int(125000), "1,25,000")
        self.assertEqual(format_indian_int(21114271), "2,11,14,271")
        self.assertEqual(format_indian_int(999), "999")

    def test_normalize_strips_rs_and_slash(self):
        out, flags = normalize_currency("Paid Rs. 1,25,000/- on 12.03.2026")
        self.assertEqual(out, "Paid ₹1,25,000 on 12.03.2026")
        self.assertEqual(flags, [])

    def test_sentence_period_preserved(self):
        out, _ = normalize_currency("MB supports only Rs. 98,500.")
        self.assertEqual(out, "MB supports only ₹98,500.")

    def test_ambiguous_figures_kept_and_flagged(self):
        out, flags = normalize_currency("Cheque 68,8000/- issued; total Rs. 211,14,271/-")
        self.assertIn("68,8000/-", out)
        self.assertIn("211,14,271/-", out)
        self.assertTrue(flags)

    def test_sentence_punctuation_not_flagged_as_figure(self):
        flags = scan_malformed_figures("Rules notified in 2025. See the 2003, revised edition.")
        self.assertEqual(flags, [])


class CitationTests(unittest.TestCase):
    def setUp(self):
        self.lock = load_lock(PROJECT_ROOT / "config" / "citation_lock.json")

    def test_sfr_year_conflict_flagged(self):
        flags = citation_flags("As per Sikkim Financial Rules 1979, tenders are invited.", self.lock)
        self.assertTrue(any("1979" in f and "2025" in f for f in flags))

    def test_missing_year_flagged(self):
        flags = citation_flags("As per the Sikkim Municipalities Act, demand shall be raised.", self.lock)
        self.assertTrue(any("without a year" in f for f in flags))

    def test_zilla_rules_distinct_from_gram_rules(self):
        flags = citation_flags("Sikkim Zilla Panchayat (Financial) Rules, 2003 apply here.", self.lock)
        self.assertTrue(any("2003" in f and "2001" in f for f in flags))
        ok = citation_flags("Sikkim Gram Panchayat (Financial) Rules, 2003 apply here.", self.lock)
        self.assertEqual(ok, [])


class NumberingTests(unittest.TestCase):
    def test_parent_mismatch_signature(self):
        headings = [
            {"level": 1, "number": "12", "title": "REVENUE", "page": 1, "line": "12. REVENUE"},
            {"level": 2, "number": "13.2", "title": "RIWA", "page": 1, "line": "13.2 RIWA"},
            {"level": 1, "number": "13", "title": "MISC", "page": 2, "line": "13. MISC"},
        ]
        result = detect_numbering(headings, "")
        self.assertEqual(len(result["parent_mismatches"]), 1)

    def test_duplicate_within_section_only(self):
        headings = [
            {"level": 1, "number": "6", "title": "MUNI", "page": 1, "line": "6. MUNI"},
            {"level": 2, "number": "6.7", "title": "A", "page": 1, "line": "6.7 A"},
            {"level": 2, "number": "6.7", "title": "B", "page": 2, "line": "6.7 B"},
            {"level": 1, "number": "1", "title": "OTHER PART", "page": 3, "line": "1. OTHER"},
            {"level": 2, "number": "1.1", "title": "C", "page": 3, "line": "1.1 C"},
        ]
        result = detect_numbering(headings, "")
        self.assertEqual(len(result["duplicate_numbers"]), 1)
        self.assertEqual(result["duplicate_numbers"][0]["number"], "6.7")

    def test_duplicate_sentence_boilerplate_detected(self):
        pages = [
            {"page": 1, "text": "1. WORKS\n" + BOILERPLATE + "\nShort line."},
            {"page": 2, "text": "2. WORKS AGAIN\n" + BOILERPLATE + "\nAnother short line."},
        ]
        anomalies = detect_anomalies(pages, [], load_lock(None))
        self.assertTrue(anomalies["duplicate_boilerplate"])


class FiveCTests(unittest.TestCase):
    def test_parse_and_rewrite(self):
        text = (
            "# Team draft\n\n"
            "## Observation: Excess payment\n"
            "Entity: Demo GPU\n"
            "Criteria: Some Rules, 2020.\n"
            "Condition: Paid Rs. 1,25,000/- vide FTO 123.\n"
            "Cause: No check.\n"
            "Consequence: Excess of Rs. 10,000/-.\n"
            "Recommendation: Recover in 30 days.\n"
        )
        observations = parse_observations(text)
        self.assertEqual(len(observations), 1)
        lock = load_lock(PROJECT_ROOT / "config" / "citation_lock.json")
        draft, index = rewrite_category("PRIs_GPUs", observations, CATEGORIES, lock)
        self.assertIn("### 2.1 Demo GPU: Excess payment (₹1,25,000)", draft)
        self.assertIn("₹1,25,000", draft)
        self.assertEqual(draft.count("Standard Procedure"), 1)
        self.assertEqual(index[0]["number"], "2.1")

    def test_batch_numbering_sequential_and_missing_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            inputs = make_samples(Path(tmp) / "inputs")
            lock = load_lock(PROJECT_ROOT / "config" / "citation_lock.json")
            drafts, index, _warnings = build_drafts(inputs["team_reports_dir"], CATEGORIES, lock)
            numbers = [p["number"] for p in index]
            self.assertEqual(len(numbers), len(set(numbers)))  # zero duplicates
            gpu_draft = drafts["PRIs_GPUs"]
            self.assertEqual(gpu_draft.count("Standard Procedure"), 1)
            self.assertIn("standard procedure box above", gpu_draft)
            self.assertTrue(any("missing Cause" in f for p in index for f in p["flags"]))


class FinanceTests(unittest.TestCase):
    def _records(self):
        return [
            {
                "entity": "A", "body_type": "GPU", "district": "East", "block": "Ravang",
                "opening_balance": 1000000, "receipts": 9000000, "interest": 0,
                "total_available": 10500000,  # overstated by 5,00,000
                "expenditure": 5000000, "closing_balance": 5000000,
            },
            {
                "entity": "B", "body_type": "GPU", "district": "East", "block": "Ravang",
                "opening_balance": 500000, "receipts": 4500000, "interest": 0,
                "total_available": None, "expenditure": 2500000, "closing_balance": None,
            },
        ]

    def test_reconciliation_flags_mismatch_only(self):
        enriched, flags = reconcile(self._records())
        self.assertEqual(len(flags), 1)
        self.assertEqual(flags[0]["difference"], 500000.0)
        self.assertEqual(enriched[1]["utilization_pct"], 50.0)

    def test_grouping_and_kpis(self):
        enriched, _ = reconcile(self._records())
        appendices = group_appendices(enriched, CATEGORIES["body_type_to_appendix"])
        rows = appendices["II"]
        self.assertTrue(any(r["entity"].startswith("Subtotal") for r in rows))
        self.assertEqual(rows[-1]["entity"], "Grand Total")
        kpis = aggregate_kpis(enriched, para_amount_total_rupees=3335000)
        self.assertEqual(kpis["entities_covered"], 2)
        self.assertGreater(kpis["total_available_crore"], 1.5)


class ChartTests(unittest.TestCase):
    def test_render_and_standalone_script(self):
        rows = [
            {"label": "East / Ravang", "total_available_crore": 4.35, "expenditure_crore": 2.60, "utilization_pct": 59.77},
            {"label": "West / Gyalshing", "total_available_crore": 3.21, "expenditure_crore": 2.29, "utilization_pct": 71.34},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            result = render_all(rows, Path(tmp) / "charts")
            png = Path(result["png"])
            self.assertTrue(png.exists())
            self.assertTrue((Path(tmp) / "charts" / "generate_charts.py").exists())
            from PIL import Image

            dpi = Image.open(png).info.get("dpi")
            self.assertIsNotNone(dpi)
            self.assertAlmostEqual(dpi[0], 300, delta=1)
            proc = subprocess.run(
                [sys.executable, "generate_charts.py"],
                cwd=Path(tmp) / "charts", capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)


class TemplateTests(unittest.TestCase):
    def test_template_sections_and_header(self):
        from docx import Document

        with tempfile.TemporaryDirectory() as tmp:
            docx_path = build_template(Path(tmp) / "T.docx")
            doc = Document(str(docx_path))
            self.assertEqual(len(doc.sections), 4)
            orientations = [str(s.orientation) for s in doc.sections]
            self.assertIn("LANDSCAPE", orientations[2])
            self.assertTrue(doc.sections[1].different_first_page_header_footer)
            self.assertFalse(doc.sections[2].different_first_page_header_footer)
            header_text = " ".join(p.text for p in doc.sections[1].header.paragraphs)
            self.assertIn("ANNUAL CONSOLIDATED AUDIT REPORT", header_text)
            normal = doc.styles["Normal"]
            self.assertEqual(normal.font.name, "Inter")
            self.assertAlmostEqual(doc.sections[1].left_margin.mm, 25, delta=0.1)

    def test_dotx_content_type(self):
        import zipfile

        with tempfile.TemporaryDirectory() as tmp:
            paths = build_template_files(Path(tmp))
            with zipfile.ZipFile(paths["dotx"]) as archive:
                content_types = archive.read("[Content_Types].xml").decode("utf-8")
            self.assertIn("wordprocessingml.template.main+xml", content_types)


class EndToEndTests(unittest.TestCase):
    def test_all_phases_on_demo_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inputs = make_samples(root / "inputs")
            template_paths = build_template_files(root / "templates")
            work = root / "work"
            rc = cli.main([
                "all",
                inputs["old_pdf_sample"],
                inputs["team_reports_dir"],
                inputs["financial_xlsx"],
                "--auditonline", inputs["auditonline_csv"],
                "--work-dir", str(work),
                "--template-docx", template_paths["docx"],
                "--yes",
            ])
            self.assertEqual(rc, 0)
            master = (work / "output" / "ACAR_2027_MASTER.md").read_text(encoding="utf-8")
            self.assertLess(master.index("Executive Dashboard"), master.index("Appendix II"))
            self.assertLess(master.index("## Appendix II"), master.index("## Appendix VI"))
            self.assertIn("₹62.20 Cr", master)
            self.assertTrue((work / "charts" / "dashboard_utilization_bw.png").exists())
            self.assertTrue((work / "charts" / "generate_charts.py").exists())
            flags = json.loads((work / "phase3" / "reconciliation_flags.json").read_text(encoding="utf-8"))
            self.assertEqual(len(flags), 1)
            from docx import Document

            compiled = Document(str(work / "output" / "ACAR_2027.docx"))
            self.assertGreater(len(compiled.paragraphs), 20)
            self.assertGreaterEqual(len(compiled.sections), 3)


if __name__ == "__main__":
    unittest.main()
