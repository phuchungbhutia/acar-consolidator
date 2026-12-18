"""One-command demo run for the acar-2027/ project layout.

    python run_demo.py

Uses the real inputs/CARR_2026.pdf for Phase 1 when present (download
it from the Drive 'Consolidated Audit Reports' folder - see README),
otherwise the synthetic sample PDF. Phases 2-4 always run on the
synthetic DEMO team reports / financial workbook in inputs/, which
make-samples regenerates deterministically. Checkpoint approvals are
auto-granted (--yes); remove that flag in cli calls for interactive OKs.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(*args: str) -> None:
    print("\n$ python -m acar_consolidator", " ".join(args), flush=True)
    proc = subprocess.run(
        [sys.executable, "-m", "acar_consolidator", *args], cwd=ROOT
    )
    if proc.returncode != 0:
        raise SystemExit(f"Command failed ({proc.returncode}): {' '.join(args)}")


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    run("check", "--yes")
    run("make-template", "--out-dir", "templates")
    run("make-samples", "--out-dir", "inputs")

    inventory = ROOT.parent / "sikkim-rules-pipeline" / "raw_downloads" / "drive_inventory.json"
    if inventory.exists():
        run("drive-analyze", str(inventory), "--out-dir", "output/drive")

    real_old = ROOT / "inputs" / "CARR_2026.pdf"
    old_pdf = real_old if real_old.exists() else ROOT / "inputs" / "CARR_2026_SAMPLE.pdf"
    print(f"\nPhase 1 source: {old_pdf.name} {'(real CARR 2026)' if old_pdf == real_old else '(DEMO sample)'}")

    run("phase1", str(old_pdf), "--out-dir", "output/blueprint", "--yes")
    run("phase2", "inputs/team_reports", "--out-dir", "drafts", "--yes")
    run(
        "phase3", "inputs/financial_demo.xlsx",
        "--charts-dir", "charts", "--data-dir", "output/phase3",
        "--para-index", "drafts/para_index.json", "--yes",
    )
    run(
        "phase4",
        "--phase1-dir", "output/blueprint",
        "--drafts-dir", "drafts",
        "--phase3-dir", "output/phase3",
        "--charts-dir", "charts",
        "--auditonline", "inputs/auditonline_demo.csv",
        "--out-dir", "output",
        "--template-docx", "templates/ACAR_2027_Template.docx",
        "--yes",
    )
    print("\nDemo complete. Outputs: output/ACAR_2027_MASTER.md, output/ACAR_2027.docx,")
    print("charts/dashboard_utilization_bw.png, drafts/*.md, output/blueprint/old_issues.md")


if __name__ == "__main__":
    main()
