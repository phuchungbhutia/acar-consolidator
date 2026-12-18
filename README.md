# ACAR Consolidator — Sikkim ACAR/CARR 2027

**Local-first consolidation pipeline that turns last year's ACAR PDF, uneven field-team drafts, and financial statements into a print-ready Annual Consolidated Audit Report for the Government of Sikkim.**

It exists for one job: producing the FY 2025-26 Annual Consolidated Audit Report (ACAR/CARR) of Panchayati Raj Institutions and Municipalities for the Directorate of Local Fund Audit (DLFA), Government of Sikkim — to legislative standard, in black-and-white, without sending unpublished government files to any cloud API. Field teams submit paragraphs in any shape; the pipeline standardizes them into uniform 5C audit paras, reconciles the money, builds the appendices and dashboard, and compiles a master Markdown + Word document. Every ambiguous figure and every uncertain rule year is flagged for human approval — never silently "fixed". Phase 1 was verified against the real CARR 2026 PDF (116 pages) from the departmental Drive folder, where it reproduced the known defects: repeated procedure boilerplate, mixed `₹`/`Rs.`/`/-` formats, the `13.2`-under-Section-12 numbering slip, ambiguous figures (`68,8000`, `3.72.000`), and SFR 1979-vs-2025 citation conflicts.

[![CI](https://github.com/phuchungbhutia/acar-consolidator/actions/workflows/ci.yml/badge.svg)](https://github.com/phuchungbhutia/acar-consolidator/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-green)](pyproject.toml)
[![Stars](https://img.shields.io/github/stars/phuchungbhutia/acar-consolidator?style=social)](https://github.com/phuchungbhutia/acar-consolidator/stargazers)

> No hosted demo or GitHub Pages site — this is an offline local pipeline. Run it locally (Quick Start below), or trigger the on-demand **Demo run** workflow (Deployment Workflow) to get sample artifacts.
> Repository: <https://github.com/phuchungbhutia/acar-consolidator>

## Table of Contents
- [Overview](#overview)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project File Structure](#project-file-structure)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Deployment Workflow](#deployment-workflow)
- [Render on demand — GitHub Actions](#render-on-demand--github-actions)
- [Scripts Reference](#scripts-reference)
- [Git Commit Commands](#git-commit-commands)
- [Tutorials & Use Cases](#tutorials--use-cases)
- [Resources](#resources)
- [GitHub Stats](#github-stats)
- [Agent Skills](#agent-skills)
- [Contributing](#contributing)
- [License](#license)
- [Contact & Support](#contact--support)
- [Acknowledgments](#acknowledgments)

## Overview

Each year, DLFA field teams audit hundreds of Gram Panchayats, Zilla Panchayats, Nagar Panchayats, Municipal Councils and the Gangtok Municipal Corporation, then consolidate everything into one report laid before the Sikkim Legislative Assembly under Section 19 of the Sikkim Local Fund Audit Act, 2012. The manual version of that job repeats procedure text dozens of times, mixes currency formats, renumbers paragraphs by hand, and re-checks every financial total by eye. This pipeline automates the mechanical 90% under four human `OK` checkpoints, and leaves judgement — statutory citation years, ambiguous figures, verdicts — to the approver.

| Phase | What it does | Key output |
|---|---|---|
| 0 | Environment check, mode selection (local MCP-equivalent vs Markdown fallback) | mode report |
| 1 | Extract old ACAR PDF → Markdown; detect boilerplate, numbering, currency, citation defects; lock statutory years | `output/blueprint/` (section map, issues, citation table) |
| 2 | Standardize team drafts per category into 5C paras; procedure box once; ₹ Indian format; renumber | `drafts/*.md` |
| 3 | Reconcile financials; Appendix II–V tables; ₹ Crore KPIs; 300 DPI B&W charts | `output/phase3/`, `charts/` |
| 4 | Overview, dashboard, conclusion/action matrix, Appendices I–VIII; compile DOCX | `output/ACAR_2027_MASTER.md`, `ACAR_2027.docx` |

## Features

- **Baseline blueprint & anomaly detection** (`extract.py`, `anomalies.py`) — paragraph reconstruction from wrapped PDF lines, fuzzy sentence-level boilerplate matching, context-aware numbering checks (numbering restarts per Part), malformed-figure scanning that never silently corrects a digit.
- **Statutory citation lock** (`citations.py`, `config/citation_lock.json`) — SFR 2025 (Gazette No. 66, 01 Aug 2025), Gram Panchayat (Financial) Rules 2003 and the distinct Zilla Panchayat (Financial) Rules 2001 as separate locks; conflicts flagged `[VERIFY RULE YEAR]`.
- **5C batch engine** (`fivec.py`) — Criteria/Condition/Cause/Consequence/Recommendation rewriting for Markdown, JSON or DOCX team drafts; missing fields become `[MISSING]` flags, facts are never invented; procedure stated once per section with back-references.
- **Financial reconciliation** (`finance.py`) — `Opening + Receipts + Interest = Total Available`, `Total − Expenditure = Closing` per entity with exact-difference flags; District→Block subtotals (Appendix II) and District subtotals (III–V); utilisation % to 2 decimals.
- **Monochrome charts** (`charts.py`) — horizontal bars sorted by utilisation, solid black vs hatched grey, direct labels (`₹16.84 Cr | 73.68%`), 300 DPI PNG plus a standalone `generate_charts.py` and CSV, so Backup mode regenerates identical figures anywhere.
- **Assembly & DOCX compile** (`assemble.py`, `docx_compile.py`) — cover, authentication, auto contents, glossary, preface, 6-KPI dashboard, Parts I–II, conclusion with RDD/UDD/DLFA action matrix, Appendices I–VIII; compiled with the print template (landscape II–V).
- **Print template** (`template_builder.py`) — A4, 22/25/18 mm margins, Source Serif 4 + Inter, four-shade palette (`#000`/`#333`/`#F2F2F2`/`#666`), repeating table headers, rows that never split, header/footer suppressed on cover/authentication. Ships as `.docx` and a true `.dotx`.
- **Drive helpers** (`drive.py`) — analyse the departmental Drive inventory (717 files; CARR 2016–2026 index; duplicate *candidates* — hashes required for proof) and stream-download single files by ID.

## Tech Stack

| Layer | Technology |
|---|---|
| Language / runtime | Python ≥ 3.10 (developed on 3.12) |
| PDF extraction | PyMuPDF ≥ 1.24 |
| Spreadsheets | openpyxl ≥ 3.1 (CSV fallback in Backup mode) |
| Word build | python-docx ≥ 1.1 |
| Charts | matplotlib ≥ 3.8 (300 DPI PNG) |
| Sample PDF generation | reportlab ≥ 4.0 |
| Drive download | requests ≥ 2.31 |
| Tests | stdlib `unittest` (19 tests, synthetic fixtures) |
| CI | GitHub Actions (`ci.yml`, `demo.yml`) |

## Project File Structure

```text
acar-2027/
├── SKILL.md                  # governing editorial contract (also vendored in skills/)
├── README.md  CHANGELOG.md  troubleshoot.md  LICENSE  pyproject.toml
├── requirements.txt
├── run_demo.py               # one-command demo (real Phase 1 if PDF present, else sample)
├── acar_consolidator/        # pipeline package
│   ├── cli.py                # phases 0-4 + make-template/make-samples/drive commands
│   ├── environment.py        # Phase 0 mode selection
│   ├── extract.py            # Phase 1: PDF→Markdown, zero-width cleanup, headings
│   ├── anomalies.py          # Phase 1: boilerplate/numbering/currency/citation defects
│   ├── citations.py          # statutory lock scanner
│   ├── currency.py           # ₹ Indian-format normalisation, ambiguity flags
│   ├── fivec.py              # Phase 2: 5C batch engine
│   ├── finance.py            # Phase 3: reconciliation, appendices, KPIs
│   ├── charts.py             # Phase 3: B&W charts + standalone generator script
│   ├── assemble.py           # Phase 4: overview/conclusion/appendices/master merge
│   ├── docx_compile.py       # Phase 4: MASTER.md → ACAR_2027.docx
│   ├── template_builder.py   # print-ready .docx/.dotx template
│   ├── drive.py              # Drive inventory analysis + downloader
│   └── samples.py            # synthetic DEMO inputs (defect-seeded)
├── config/                   # citation_lock.json, categories.json
├── skills/acar-consolidator/ # vendored skill copy (+ skills/README.md)
├── tests/test_pipeline.py    # 19 tests
├── .github/workflows/        # ci.yml (lint+test), demo.yml (on-demand demo artifacts)
├── inputs/                   # YOUR files: old PDF, team reports, XLSX, AuditOnline CSV (git-ignored)
├── drafts/  charts/  output/ # GENERATED by phases 2-4 (git-ignored)
└── templates/                # GENERATED .docx/.dotx (git-ignored; regenerate via make-template)
```

## Prerequisites

- Python ≥ 3.10 and pip. Install: `pip install -r requirements.txt` (or `pip install .`).
- Fonts for the exact print look: **Source Serif 4** (headings) and **Inter** (body). Without them Word substitutes Georgia/Calibri — acceptable, less exact.
- Optional: LibreOffice/pandoc for PDF proofing, Tesseract for scanned PDFs, Docling/pdf-MCP in your agent harness for cleaner Phase 1 extraction. None are required.
- Windows/PowerShell notes: quote paths containing spaces; `₹` output is handled (CLI forces UTF-8 stdio — see `troubleshoot.md` §1.1). Check `troubleshoot.md` before debugging anything.

## Quick Start

```console
pip install -r requirements.txt
python -m acar_consolidator check                    # Phase 0: environment & mode
python -m acar_consolidator make-template --out-dir templates
python run_demo.py                                   # full demo (synthetic DEMO inputs)
python -m unittest discover -s tests -v              # verify: 19 tests, all passing
```

Cheapest smoke test without the demo: `python -m acar_consolidator check` (prints the selected mode), then `python -m unittest discover -s tests`.

## Deployment Workflow

Local production run, in order (each phase pauses for `OK` unless `--yes`):

1. Put inputs in `inputs/`: previous-year PDF (`CARR_2026.pdf`), team reports in `inputs/team_reports/` (filenames containing `gpu`/`zp`/`np`/`mc`/`gmc`), financial workbook (`.xlsx`, columns in `troubleshoot.md`/README history — see Scripts Reference), optional AuditOnline CSV.
2. `python -m acar_consolidator phase1 inputs/CARR_2026.pdf --out-dir output/blueprint` — review `old_issues.md` and `citation_table.md`; confirm flagged rule years. Type `OK`.
3. `python -m acar_consolidator phase2 inputs/team_reports --out-dir drafts` — review `[CHECK]` flags in drafts. Type `OK`.
4. `python -m acar_consolidator phase3 inputs/financial_demo.xlsx --charts-dir charts --data-dir output/phase3 --para-index drafts/para_index.json` — review `recon_flags.md`. Type `OK`.
5. `python -m acar_consolidator phase4 --phase1-dir output/blueprint --drafts-dir drafts --phase3-dir output/phase3 --charts-dir charts --auditonline inputs/auditonline_demo.csv --out-dir output --template-docx templates/ACAR_2027_Template.docx`
6. Open `output/ACAR_2027.docx` in Word; update the Contents field (right-click → Update Field). For tracked changes, use Word **Compare** against the previous draft (python-docx cannot emit revisions — see `troubleshoot.md`).
7. Print duplex A4; Appendices II–V are landscape automatically.

All-in-one alternative: `python -m acar_consolidator all <old.pdf> <team_dir> <financial.xlsx> --work-dir work --yes`.

### Render on demand — GitHub Actions

Actions → **Demo run (on demand)** → Run workflow. It generates synthetic inputs, runs Phases 0–4, verifies outputs, and uploads `ACAR_2027_MASTER.md` + `.docx`, the chart PNG, `generate_charts.py`, drafts and Phase 3 data as a 14-day artifact (`acar-2027-demo-<run>`). Use it to proof the pipeline without a local setup. Pushes/PRs run CI (compile + changelog check + 19 tests).

## Scripts Reference

| Script / command | Purpose |
|---|---|
| `python -m acar_consolidator check` | Phase 0 mode report (JSON) |
| `python -m acar_consolidator phase1 <old.pdf> --out-dir output/blueprint` | Extraction + anomalies + citation lock |
| `python -m acar_consolidator phase2 <team_dir> --out-dir drafts` | 5C drafts per category + `para_index.json` |
| `python -m acar_consolidator phase3 <financial.xlsx\|csv> --charts-dir charts --data-dir output/phase3 [--para-index drafts/para_index.json]` | Reconciliation, KPIs, Appendix II–V data, B&W chart |
| `python -m acar_consolidator phase4 --phase1-dir … --drafts-dir … --phase3-dir … --charts-dir … [--auditonline …] --out-dir output [--template-docx …]` | Master MD + compiled DOCX |
| `python -m acar_consolidator all <old> <team_dir> <financial> --work-dir work` | Phases 0–4 in one go |
| `python -m acar_consolidator make-template --out-dir templates` | Build `.docx`/`.dotx` print template |
| `python -m acar_consolidator make-samples --out-dir inputs` | Generate synthetic DEMO inputs |
| `python -m acar_consolidator drive-analyze <inventory.json> --out-dir output/drive` | Drive duplicates/CARR/rule-file analysis |
| `python -m acar_consolidator drive-download <FILE_ID> --out <path>` | Download one public Drive file |
| `python run_demo.py` | Full demo in the project layout |
| `python -m unittest discover -s tests` | 19-test suite |

Financial spreadsheet schema: `Entity | Body_Type (GPU/ZP/NP/MC/GMC) | District | Block | Opening Balance | Receipts | Interest | Total Available | Expenditure | Closing Balance` (Total/Closing may be blank). Team-draft format and AuditOnline CSV columns are documented in `SKILL.md` and `run_demo.py`.

## Git Commit Commands

```console
git status
git add -A
git commit -m "feat: <imperative summary>"
git push
git log --oneline -10
```

Convention: Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`), imperative subject ≤ 72 chars, one logical change per commit. Update `CHANGELOG.md` `[Unreleased]` in the same commit as any user-facing change; add a `troubleshoot.md` entry whenever a problem costs > 15 minutes to diagnose.

## Tutorials & Use Cases

1. **Reproduce the CARR 2026 baseline (Checkpoint 1):** download `CARR_2026.pdf` from the Drive `Consolidated Audit Reports` folder (`drive-download 11eYGJx0u0thlLP7jzLCNded4IZxMD2N- --out inputs/CARR_2026.pdf`), run `phase1`, and read `output/blueprint/old_issues.md` — boilerplate sentences with para locations, currency counts, numbering slips, `[VERIFY RULE YEAR]` conflicts.
2. **Standardize one field team's paras:** drop their `.docx`/`.md` into `inputs/team_reports/` named e.g. `xyz_gpu_report.docx`, run `phase2`, and hand back `drafts/PRIs_GPUs.md` with flags instead of rewriting by hand.
3. **Reconcile a district's financial statements:** convert the sheet to the schema above, run `phase3`; mismatches land in `recon_flags.md` with exact differences (stated values are never overwritten).
4. **Regenerate the dashboard chart after corrections:** fix `charts/charts_data.csv` (or re-run Phase 3) and run `python charts/generate_charts.py` — same 300 DPI monochrome figure, no pipeline needed.

## Resources

- [Sikkim Local Fund Audit Act, 2012](https://drive.google.com/drive/folders/1WFikN4k7GVZCjR5VYlYk1IJ6d5v1oJqd) — departmental Drive folder (Acts, Rules & Manuals; CARR 2016–2026; SFR 2025 Gazette No. 66)
- [Keep a Changelog](https://keepachangelog.com/) · [Conventional Commits](https://www.conventionalcommits.org/)
- Project docs: [`SKILL.md`](SKILL.md) (editorial contract), [`troubleshoot.md`](troubleshoot.md) (every hard-won trap), [`CHANGELOG.md`](CHANGELOG.md)

## GitHub Stats

[![Stars](https://img.shields.io/github/stars/phuchungbhutia/acar-consolidator?style=social)](https://github.com/phuchungbhutia/acar-consolidator/stargazers)
[![Forks](https://img.shields.io/github/forks/phuchungbhutia/acar-consolidator?style=social)](https://github.com/phuchungbhutia/acar-consolidator/network/members)
[![Issues](https://img.shields.io/github/issues/phuchungbhutia/acar-consolidator)](https://github.com/phuchungbhutia/acar-consolidator/issues)

Live charts: [commit activity](https://github.com/phuchungbhutia/acar-consolidator/graphs/commit-activity) · [contributors](https://github.com/phuchungbhutia/acar-consolidator/graphs/contributors) · [pulse](https://github.com/phuchungbhutia/acar-consolidator/pulse)

## Agent Skills

One skill is vendored under [`skills/`](skills/README.md): **`acar-consolidator`** — the editorial contract this pipeline implements (execution modes, currency/citation/numbering rules, 5C structure, Appendix schema, B&W chart rules). Install instructions are in `skills/README.md`. The root `SKILL.md` is the same file; keep them in sync.

## Contributing

1. Fork, branch (`feat/<name>` or `fix/<name>`), implement, push, open a PR.
2. Style: descriptive names, follow existing module patterns, stdlib-first (new dependencies need a `requirements.txt` + `pyproject.toml` entry and a troubleshoot note).
3. **Quality gate (must pass):** `python -m compileall -q acar_consolidator tests && python -m unittest discover -s tests` — CI runs exactly this.
4. Generated-file rules: never hand-edit generated outputs (`drafts/`, `charts/`, `output/`, templates); regenerate via `run_demo.py` / `make-template` / `make-samples`. Synthetic DEMO data stays clearly labelled `Demo …`.
5. Issues: include the command run, the exact error, and the input shape (no unpublished government data in public issues — describe anonymized samples). Check `troubleshoot.md` first.
6. PRs: small and focused; update `CHANGELOG.md` `[Unreleased]` in the same commit; CI green before merge.

## License

MIT — see [`LICENSE`](LICENSE). Third-party exceptions: none vendored (fonts are referenced by name only; install Source Serif 4 / Inter under their own licenses).

## Contact & Support

- Maintainer: [@phuchungbhutia](https://github.com/phuchungbhutia)
- Bugs: [Issues](https://github.com/phuchungbhutia/acar-consolidator/issues) (anonymized samples only)
- Questions: [Discussions](https://github.com/phuchungbhutia/acar-consolidator/discussions)

## Acknowledgments

- Directorate of Local Fund Audit, Government of Sikkim — report structure, statutory framework, and the Drive source archive (CARR 2016–2026, SFR 2025 Gazette, Panchayat/Municipality rules).
- PyMuPDF, python-docx, openpyxl, matplotlib, reportlab — the offline local stack.
- The `githubfixer` agent skill — repository audit, templated docs, fresh-clone verification and publication workflow.

---
<details>
<summary>README self-assessment (template QA)</summary>

- [x] All required sections present, in template order (title/tagline, badges, repo URL, TOC, overview, features, tech stack, tree, prerequisites, quick start, deployment + on-demand render, scripts reference, commit commands, tutorials, resources, stats, agent skills, contributing, license, contact, acknowledgments).
- [x] Badges resolve: CI badge ⇔ `.github/workflows/ci.yml` committed; license/Python/star/fork/issue shields point at this repo.
- [x] Commands copied from real code (`cli.py` subcommands, `run_demo.py`, `unittest discover`) and exercised locally: 19 tests green, demo run green on the real CARR 2026 for Phase 1.
- [x] File tree matches the committed tree; generated/ignored dirs (`inputs/`, `drafts/`, `charts/`, `output/`, templates) marked honestly.
- [x] Assumptions stated: MIT license, public repo `phuchungbhutia/acar-consolidator`, no GitHub Pages demo, primary dev OS Windows (PowerShell notes included; Linux/macOS paths are standard but less exercised — CI runs Ubuntu).
- [x] Caveats stated, not hidden: DEMO sample figures are synthetic; ambiguous figures/rule years are flagged, never auto-corrected; tracked changes require Word Compare; Drive duplicates are candidates until SHA-256-verified.

</details>
