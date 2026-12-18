# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versioning: [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- GitHub repository hygiene: MIT `LICENSE`, `.gitignore` for generated
  outputs/inputs, `pyproject.toml` package metadata, CI workflow
  (`.github/workflows/ci.yml`), on-demand demo workflow
  (`.github/workflows/demo.yml`), vendored skill under `skills/`,
  comprehensive `README.md` and `troubleshoot.md`.

## [1.0.0] - 2026-12-17

Initial end-to-end build of the ACAR Consolidator pipeline for the
Sikkim Annual Consolidated Audit Report FY 2025-26.

### Added
- Phase 0: environment check and DEFAULT_LOCAL_MCP / BACKUP mode selection.
- Phase 1: local PDF→Markdown extraction, section-map building, anomaly
  detection (duplicate boilerplate incl. fuzzy sentence matching, numbering
  slips, mixed currency, ambiguous OCR figures, citation-year conflicts,
  blank cells) and the statutory citation lock table.
- Phase 2: 5C batch standardization per category (GPUs, ZPs, NPs, MC, GMC)
  with procedure box stated once, ₹ Indian-format currency normalization,
  sequential renumbering, inline `[CHECK]` / `[VERIFY RULE YEAR]` flags.
- Phase 3: XLSX/CSV reconciliation (opening + receipts + interest =
  total available; total − expenditure = closing), Appendix II–V grouping
  by District/Block with subtotals and Grand Totals, ₹ Crore KPIs,
  300 DPI monochrome-safe horizontal bar charts with standalone
  `generate_charts.py`.
- Phase 4: Executive Overview/Dashboard, Top 3 risks, Conclusion &
  RDD/UDD/DLFA Action Matrix, Appendices I–VIII assembly into
  `ACAR_2027_MASTER.md` and a compiled `ACAR_2027.docx`.
- Print-ready Word template (`templates/ACAR_2027_Template.docx/.dotx`):
  A4 portrait + landscape II–V, 22/25/18 mm margins, Source Serif 4/Inter,
  four-shade monochrome palette, suppressed cover/authentication headers.
- Google Drive helpers: inventory analysis (717 files, CARR 2016–2026
  index, duplicate candidates) and stream download by file ID.
- Synthetic DEMO inputs (`make-samples`) seeding every CARR 2026 defect
  class; Phase 1 verified against the real CARR 2026 PDF from Drive.
- 19 unit/end-to-end tests (`tests/test_pipeline.py`).
