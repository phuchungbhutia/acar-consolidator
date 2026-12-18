"""ACAR Consolidator CLI - Phases 0-4 with OK checkpoints.

Run from the acar-2027/ project root:
    python -m acar_consolidator check
    python -m acar_consolidator make-template --out-dir templates
    python -m acar_consolidator make-samples --out-dir inputs
    python -m acar_consolidator phase1 inputs/CARR_2026.pdf --out-dir output/blueprint
    python -m acar_consolidator phase2 inputs/team_reports --out-dir drafts
    python -m acar_consolidator phase3 inputs/financial.xlsx --charts-dir charts --data-dir output/phase3 --para-index drafts/para_index.json
    python -m acar_consolidator phase4 --phase1-dir output/blueprint --drafts-dir drafts --phase3-dir output/phase3 --charts-dir charts --auditonline inputs/auditonline_demo.csv --out-dir output --template-docx templates/ACAR_2027_Template.docx
    python -m acar_consolidator all <old.pdf> <team_dir> <financial.xlsx> --work-dir work

Without --yes each phase pauses: type OK to approve and continue,
anything else aborts (outputs already written remain on disk).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .assemble import build_master_md, read_auditonline, write_text
from .anomalies import detect_anomalies, summarise_anomalies
from .charts import chart_rows_from_appendices, render_all
from .citations import load_lock, render_citation_table_md
from .currency import format_table_rupees
from .docx_compile import compile_master_md
from .drive import analyse_inventory, download_drive_file, load_inventory, render_drive_report_md
from .environment import check_environment
from .extract import extract_old_acar
from .finance import aggregate_kpis, group_appendices, read_financial, reconcile
from .fivec import build_drafts
from .samples import make_samples
from .template_builder import build_template_files

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LOCK = PROJECT_ROOT / "config" / "citation_lock.json"
DEFAULT_CATEGORIES = PROJECT_ROOT / "config" / "categories.json"


def _load_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _write_json(path: Path, payload) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def checkpoint(label: str, auto_yes: bool) -> None:
    if auto_yes:
        print(f"[Checkpoint auto-approved (--yes)]: {label}")
        return
    answer = input(f"Checkpoint - {label}\nType OK to approve and continue (anything else aborts): ")
    if answer.strip() != "OK":
        raise SystemExit(f"Aborted at checkpoint: {label}")


# --- Phase 0 -----------------------------------------------------------------
def cmd_check(args) -> int:
    report = check_environment()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\nSelected mode: {report['mode']} - {report['mode_rationale']}")
    return 0


# --- Phase 1 -----------------------------------------------------------------
def run_phase1(old_path: Path, out_dir: Path, lock: dict) -> dict:
    extracted = extract_old_acar(old_path)
    anomalies = detect_anomalies(extracted["pages"], extracted["headings"], lock)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_text(out_dir / "old_acar.md", extracted["markdown"])
    _write_json(out_dir / "section_map.json", extracted["headings"])
    _write_json(out_dir / "old_issues.json", anomalies)
    write_text(
        out_dir / "old_issues.md",
        "# CARR 2026 Baseline Issues (Phase 1)\n\n"
        + "\n".join(f"- {line}" for line in summarise_anomalies(anomalies))
        + "\n",
    )
    _write_json(out_dir / "citation_table.json", lock)
    write_text(out_dir / "citation_table.md", render_citation_table_md(lock))
    summary = {
        "source": str(old_path),
        "pages": len(extracted["pages"]),
        "headings_found": len(extracted["headings"]),
        "issue_lines": summarise_anomalies(anomalies),
    }
    _write_json(out_dir / "phase1_summary.json", summary)
    return summary


def cmd_phase1(args) -> int:
    lock = load_lock(args.citation_lock)
    summary = run_phase1(Path(args.old_acar), Path(args.out_dir), lock)
    print(f"Phase 1 complete: {summary['pages']} pages, {summary['headings_found']} headings.")
    for line in summary["issue_lines"]:
        print(f"  - {line}")
    checkpoint("1 (Baseline Blueprint & Citation Lock)", args.yes)
    return 0


# --- Phase 2 -----------------------------------------------------------------
def run_phase2(team_dir: Path, out_dir: Path, categories_cfg: dict, lock: dict) -> dict:
    drafts, para_index, warnings = build_drafts(team_dir, categories_cfg, lock)
    out_dir.mkdir(parents=True, exist_ok=True)
    for category, draft_md in drafts.items():
        write_text(out_dir / f"{category}.md", draft_md)
    _write_json(out_dir / "para_index.json", para_index)
    write_text(
        out_dir / "phase2_warnings.md",
        "# Phase 2 Warnings\n\n"
        + ("\n".join(f"- {w}" for w in warnings) if warnings else "- None\n"),
    )
    return {"paragraphs": len(para_index), "warnings": warnings, "para_index": para_index}


def cmd_phase2(args) -> int:
    lock = load_lock(args.citation_lock)
    categories_cfg = _load_json(Path(args.categories))
    result = run_phase2(Path(args.team_dir), Path(args.out_dir), categories_cfg, lock)
    print(f"Phase 2 complete: {result['paragraphs']} paragraphs standardized into drafts/.")
    for warning in result["warnings"]:
        print(f"  WARNING: {warning}")
    checkpoint("2 (5C Batch Standardization)", args.yes)
    return 0


# --- Phase 3 -----------------------------------------------------------------
def run_phase3(financial_path: Path, charts_dir: Path, data_dir: Path,
               categories_cfg: dict, para_index: list[dict]) -> dict:
    records_raw = read_financial(financial_path)
    records, recon_flags = reconcile(records_raw)
    appendices = group_appendices(records, categories_cfg.get("body_type_to_appendix", {}))
    para_total = sum(p.get("amount_rupees") or 0.0 for p in para_index)
    kpis = aggregate_kpis(records, para_total)
    chart_rows = chart_rows_from_appendices(appendices)
    chart_result = render_all(chart_rows, charts_dir)

    data_dir.mkdir(parents=True, exist_ok=True)
    _write_json(data_dir / "financial_records.json", records)
    _write_json(data_dir / "reconciliation_flags.json", recon_flags)
    _write_json(data_dir / "appendices.json", appendices)
    _write_json(data_dir / "kpis.json", kpis)

    recon_lines = ["# Reconciliation Flags", ""]
    if recon_flags:
        recon_lines += [
            "| Entity | Field | Stated (₹) | Expected (₹) | Difference (₹) |",
            "|---|---|---|---|---|",
        ]
        for flag in recon_flags:
            recon_lines.append(
                f"| {flag['entity']} | {flag['field']} | {format_table_rupees(flag['stated'])} | "
                f"{format_table_rupees(flag['expected'])} | {format_table_rupees(flag['difference'])} |"
            )
    else:
        recon_lines.append("No mismatches - every stated total agrees with opening + receipts + interest, and every closing balance agrees.")
    recon_lines.append("")
    write_text(data_dir / "recon_flags.md", "\n".join(recon_lines))

    appendix_lines = ["# Appendix II-V Tables (Phase 3)", ""]
    from .finance import appendix_table_md

    for appendix in ("II", "III", "IV", "V"):
        appendix_lines.append(f"## Appendix {appendix}")
        appendix_lines.append("")
        rows = appendices.get(appendix)
        appendix_lines.append(appendix_table_md(rows) if rows else "NIL")
        appendix_lines.append("")
    write_text(data_dir / "appendix_tables.md", "\n".join(appendix_lines))
    write_text(charts_dir / "ascii_dashboard.txt", chart_result["ascii_preview"] + "\n")

    return {
        "records": len(records),
        "recon_flags": recon_flags,
        "kpis": kpis,
        "chart_rows": chart_rows,
        "charts": chart_result,
    }


def cmd_phase3(args) -> int:
    categories_cfg = _load_json(Path(args.categories))
    para_index = _load_json(Path(args.para_index)) if args.para_index else []
    result = run_phase3(
        Path(args.financial), Path(args.charts_dir), Path(args.data_dir),
        categories_cfg, para_index,
    )
    print(
        f"Phase 3 complete: {result['records']} entities, "
        f"{len(result['recon_flags'])} reconciliation flag(s), "
        f"KPI total available ₹{result['kpis']['total_available_crore']:.2f} Cr."
    )
    checkpoint("3 (Reconciliation, Annexures & B&W Charts)", args.yes)
    return 0


# --- Phase 4 -----------------------------------------------------------------
def run_phase4(phase1_dir: Path, drafts_dir: Path, phase3_dir: Path, charts_dir: Path,
               auditonline_path: Path | None, out_dir: Path,
               categories_cfg: dict, template_docx: Path | None,
               tracked_changes: bool = False) -> dict:
    lock = _load_json(phase1_dir / "citation_table.json") if (phase1_dir / "citation_table.json").exists() else load_lock(None)
    kpis = _load_json(phase3_dir / "kpis.json")
    appendices = _load_json(phase3_dir / "appendices.json")
    records = _load_json(phase3_dir / "financial_records.json")
    recon_flags = _load_json(phase3_dir / "reconciliation_flags.json")
    para_index = _load_json(drafts_dir / "para_index.json") if (drafts_dir / "para_index.json").exists() else []

    drafts_by_category: dict[str, str] = {}
    for category in categories_cfg.get("categories", {}):
        draft_path = drafts_dir / f"{category}.md"
        if draft_path.exists():
            drafts_by_category[category] = draft_path.read_text(encoding="utf-8")

    out_dir.mkdir(parents=True, exist_ok=True)
    chart_rel = "../charts/dashboard_utilization_bw.png"
    if charts_dir.parent != out_dir.parent:
        try:
            chart_rel = str((charts_dir / "dashboard_utilization_bw.png").relative_to(out_dir))
        except ValueError:
            chart_rel = str(charts_dir / "dashboard_utilization_bw.png")

    master_md = build_master_md(
        kpis=kpis,
        lock=lock,
        para_index=para_index,
        drafts_by_category=drafts_by_category,
        categories_cfg=categories_cfg,
        appendices=appendices,
        records=records,
        auditonline_rows=read_auditonline(auditonline_path),
        recon_flag_count=len(recon_flags),
        chart_relpath=chart_rel,
    )
    master_path = write_text(out_dir / "ACAR_2027_MASTER.md", master_md)

    docx_path = None
    if template_docx is not None:
        docx_path = compile_master_md(master_path, out_dir / "ACAR_2027.docx")
    if tracked_changes:
        print(
            "WARNING: --tracked-changes requested, but python-docx cannot emit "
            "Word revisions. Use Word Compare (Home > Compare) against the "
            "previous draft/template to create the tracked-changes copy."
        )
    return {"master_md": str(master_path), "docx": str(docx_path) if docx_path else None}


def cmd_phase4(args) -> int:
    categories_cfg = _load_json(Path(args.categories))
    template_docx = Path(args.template_docx) if args.template_docx else None
    result = run_phase4(
        Path(args.phase1_dir), Path(args.drafts_dir), Path(args.phase3_dir),
        Path(args.charts_dir),
        Path(args.auditonline) if args.auditonline else None,
        Path(args.out_dir), categories_cfg, template_docx,
        tracked_changes=args.tracked_changes,
    )
    print(f"Phase 4 complete: {result['master_md']}")
    if result["docx"]:
        print(f"Compiled Word document: {result['docx']}")
    else:
        print("Backup mode: master Markdown only (no --template-docx given).")
    checkpoint("4 (Overview, Conclusion & Final Assembly)", args.yes)
    return 0


# --- All-in-one ----------------------------------------------------------------
def cmd_all(args) -> int:
    work = Path(args.work_dir)
    lock = load_lock(args.citation_lock)
    categories_cfg = _load_json(Path(args.categories))
    report = check_environment()
    print(f"Phase 0 mode: {report['mode']}")

    summary = run_phase1(Path(args.old_acar), work / "phase1", lock)
    print(f"Phase 1: {summary['pages']} pages, {summary['headings_found']} headings.")
    checkpoint("1 (Baseline Blueprint & Citation Lock)", args.yes)

    result2 = run_phase2(Path(args.team_dir), work / "drafts", categories_cfg, lock)
    print(f"Phase 2: {result2['paragraphs']} paragraphs.")
    checkpoint("2 (5C Batch Standardization)", args.yes)

    result3 = run_phase3(
        Path(args.financial), work / "charts", work / "phase3",
        categories_cfg, result2["para_index"],
    )
    print(f"Phase 3: {len(result3['recon_flags'])} reconciliation flag(s).")
    checkpoint("3 (Reconciliation, Annexures & B&W Charts)", args.yes)

    template_docx = Path(args.template_docx) if args.template_docx else None
    result4 = run_phase4(
        work / "phase1", work / "drafts", work / "phase3", work / "charts",
        Path(args.auditonline) if args.auditonline else None,
        work / "output", categories_cfg, template_docx,
        tracked_changes=args.tracked_changes,
    )
    print(f"Phase 4: {result4['master_md']}")
    checkpoint("4 (Overview, Conclusion & Final Assembly)", args.yes)
    return 0


# --- Template / samples / Drive --------------------------------------------------
def cmd_make_template(args) -> int:
    paths = build_template_files(Path(args.out_dir))
    print(f"Template built: {paths['docx']}")
    print(f"Template built: {paths['dotx']}")
    return 0


def cmd_make_samples(args) -> int:
    paths = make_samples(Path(args.out_dir))
    for label, path in paths.items():
        print(f"{label}: {path}")
    return 0


def cmd_drive_analyze(args) -> int:
    analysis = analyse_inventory(load_inventory(args.inventory))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "drive_analysis.json", analysis)
    write_text(out_dir / "drive_analysis.md", render_drive_report_md(analysis))
    print(
        f"Drive: {analysis['file_count']} files, "
        f"{len(analysis['exact_duplicate_filename_groups'])} exact-duplicate "
        f"candidate groups, {len(analysis['carr_files'])} CARR files -> {out_dir}"
    )
    return 0


def cmd_drive_download(args) -> int:
    out = download_drive_file(args.file_id, args.out, args.resourcekey)
    print(f"Downloaded -> {out} ({out.stat().st_size} bytes)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="acar-consolidator",
        description="ACAR/CARR 2027 consolidation pipeline (Phases 0-4, local-first).",
    )
    parser.add_argument("--yes", action="store_true",
                        help="auto-approve every checkpoint (non-interactive)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("check", help="Phase 0: environment & mode selection").set_defaults(func=cmd_check)

    p1 = sub.add_parser("phase1", help="Phase 1: extract old ACAR + citation lock")
    p1.add_argument("old_acar")
    p1.add_argument("--out-dir", default="output/blueprint")
    p1.add_argument("--citation-lock", default=str(DEFAULT_LOCK))
    p1.set_defaults(func=cmd_phase1)

    p2 = sub.add_parser("phase2", help="Phase 2: 5C batch standardization")
    p2.add_argument("team_dir")
    p2.add_argument("--out-dir", default="drafts")
    p2.add_argument("--citation-lock", default=str(DEFAULT_LOCK))
    p2.add_argument("--categories", default=str(DEFAULT_CATEGORIES))
    p2.set_defaults(func=cmd_phase2)

    p3 = sub.add_parser("phase3", help="Phase 3: reconciliation, appendices, charts")
    p3.add_argument("financial")
    p3.add_argument("--charts-dir", default="charts")
    p3.add_argument("--data-dir", default="output/phase3")
    p3.add_argument("--para-index")
    p3.add_argument("--categories", default=str(DEFAULT_CATEGORIES))
    p3.set_defaults(func=cmd_phase3)

    p4 = sub.add_parser("phase4", help="Phase 4: overview, conclusion, assembly")
    p4.add_argument("--phase1-dir", default="output/blueprint")
    p4.add_argument("--drafts-dir", default="drafts")
    p4.add_argument("--phase3-dir", default="output/phase3")
    p4.add_argument("--charts-dir", default="charts")
    p4.add_argument("--auditonline")
    p4.add_argument("--out-dir", default="output")
    p4.add_argument("--template-docx")
    p4.add_argument("--categories", default=str(DEFAULT_CATEGORIES))
    p4.add_argument("--tracked-changes", action="store_true",
                    help="request tracked changes (warns: use Word Compare)")
    p4.set_defaults(func=cmd_phase4)

    pall = sub.add_parser("all", help="Run Phases 0-4 into a work directory")
    pall.add_argument("old_acar")
    pall.add_argument("team_dir")
    pall.add_argument("financial")
    pall.add_argument("--work-dir", default="work")
    pall.add_argument("--auditonline")
    pall.add_argument("--template-docx")
    pall.add_argument("--citation-lock", default=str(DEFAULT_LOCK))
    pall.add_argument("--categories", default=str(DEFAULT_CATEGORIES))
    pall.add_argument("--tracked-changes", action="store_true")
    pall.set_defaults(func=cmd_all)

    pt = sub.add_parser("make-template", help="Build the .docx/.dotx print template")
    pt.add_argument("--out-dir", default="templates")
    pt.set_defaults(func=cmd_make_template)

    ps = sub.add_parser("make-samples", help="Generate synthetic demo inputs")
    ps.add_argument("--out-dir", default="inputs")
    ps.set_defaults(func=cmd_make_samples)

    pd = sub.add_parser("drive-analyze", help="Analyse a Drive inventory JSON (duplicates, CARR index)")
    pd.add_argument("inventory")
    pd.add_argument("--out-dir", default="output/drive")
    pd.set_defaults(func=cmd_drive_analyze)

    pdl = sub.add_parser("drive-download", help="Download one public Drive file by ID")
    pdl.add_argument("file_id")
    pdl.add_argument("--out", required=True)
    pdl.add_argument("--resourcekey", default="")
    pdl.set_defaults(func=cmd_drive_download)

    return parser


def main(argv: list[str] | None = None) -> int:
    try:  # ₹ and other report glyphs must survive cp1252 consoles
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    parser = build_parser()
    raw = list(sys.argv[1:] if argv is None else argv)
    # Accept --yes anywhere (before or after the subcommand)
    auto_yes = "--yes" in raw
    raw = [arg for arg in raw if arg != "--yes"]
    args = parser.parse_args(raw)
    if auto_yes:
        args.yes = True
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
