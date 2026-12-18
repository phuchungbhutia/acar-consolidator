# Troubleshooting — ACAR Consolidator (Sikkim ACAR/CARR 2027)

Every problem hit while building/running this project, with cause and the fix that shipped.
Read this before debugging — most traps are environment-specific and repeat.

---

## 1. Setup & environment

### 1.1 `UnicodeEncodeError: 'charmap' codec can't encode character '\u20b9'`
- **Problem:** On Windows cp1252 consoles, printing any report line containing `₹` crashed Phase 1 (`...encode ... character '\u20b9' ...`).
- **Cause:** Python stdout inherits the console codepage; ₹ (and en-dashes) are not in cp1252.
- **Fix:** Reconfigure stdio to UTF-8 at CLI entry (`acar_consolidator/cli.py::main`):
  ```python
  sys.stdout.reconfigure(encoding="utf-8", errors="replace")
  sys.stderr.reconfigure(encoding="utf-8", errors="replace")
  ```
  Interim workaround: `$env:PYTHONIOENCODING='utf-8'` in PowerShell.

### 1.2 `--yes` rejected after the subcommand
- **Problem:** `python -m acar_consolidator phase1 old.pdf --yes` → `error: unrecognized arguments: --yes` (argparse only defined it on the top-level parser).
- **Cause:** Global flags must precede the subcommand in argparse by default.
- **Fix:** `main()` strips `--yes` from argv wherever it appears and sets `args.yes`. Convention: `--yes` now works in any position.

### 1.3 Paths with spaces break several tools
- **Problem:** The project lives under `...\OneDrive\Documents\Default Project\` (space in path); unquoted shell commands and some external tools split paths there.
- **Cause:** Windows shell quoting; several tools receive `Default` and `Project\...` as separate arguments.
- **Fix:** Always quote paths in PowerShell (`"acar-2027\inputs\CARR 2026.pdf"`), prefer relative paths from the repo root, and do fresh-clone verification in a spaceless temp dir (see §7.2).

## 2. Dependencies

### 2.1 Missing dependency manifest / undeclared imports
- **Problem:** Pipeline imports `pymupdf`, `openpyxl`, `docx`, `matplotlib`, `reportlab`, `PIL`, `requests` with initially no manifest.
- **Cause:** Scripts were written against the developer machine's installed packages.
- **Fix:** `requirements.txt` with floors (`python-docx>=1.1.0`, `PyMuPDF>=1.24`, ...) mirrored in `pyproject.toml` `[project] dependencies`. Fresh-clone step installs from these.

### 2.2 Import-time optional dependency breaks Backup mode
- **Problem:** Backup (Markdown-only) mode should work without PyMuPDF installed.
- **Cause:** Top-level `import pymupdf` fails before mode selection.
- **Fix:** Lazy imports inside functions (`extract_pages_from_pdf`, DOCX reader, chart rendering) so text/CSV paths run with stdlib only.

## 3. Build & typecheck

### 3.1 Walrus-variable typo crashes citation scan
- **Problem:** `UnboundLocalError: cannot access local variable 'canonical'` in `citations.scan_citations` on the first real-document run.
- **Cause:** Status line compared `found_year == canonical` before `canonical = canonical_year` was assigned in that branch.
- **Fix:** Compare against `canonical_year` (the walrus-bound local), then assign. Covered by `CitationTests`.

## 4. Runtime — extraction & detection

### 4.1 Zero-width spaces in CARR 2026 PDF break all heading detection
- **Problem:** Phase 1 on the real 116-page CARR 2026 found **0 headings**; text was full of U+200B/U+200C/U+FEFF between words (`The​ ​audit​ ​of`).
- **Cause:** The source PDF was generated with zero-width characters as word separators; regexes expecting `2. EXCESS PAYMENT` never matched.
- **Fix:** `extract.clean_text()` strips `[U+200B-U+200D,U+FEFF]` from every page before classification (real spaces exist alongside, so words stay separated). Note: justified text still occasionally merges words (`ofthe`) — prefer Docling/pdf-MCP extraction when available.

### 4.2 Repeated procedure boilerplate not detected (paraphrase + spacing artifacts)
- **Problem:** Exact-paragraph hashing found **0** duplicates although paras 2.6/2.7/2.10… repeat the civil-works procedure; per-para text differs by GPU name and by PDF spacing (`executionofthe` vs `execution of the`).
- **Cause:** Hashing whole paragraphs is brittle to both paraphrase and spacing loss.
- **Fix:** Two-level detection in `anomalies.detect_duplicate_boilerplate`: reconstruct wrapped paragraphs from PDF lines, then also hash individual sentences (≥120 chars) on a whitespace/punctuation-insensitive key. Result on real CARR 2026: procedure sentence ×9, framework sentence ×12, with para locations.

### 4.3 Heading-level false positives for "empty headings"
- **Problem:** Every section heading was flagged empty because the next line is its first paragraph heading.
- **Cause:** Emptiness was checked without heading levels.
- **Fix:** Only flag when the next heading is same-or-higher level (or EOF). A section followed by its first para is a normal hierarchy, not an empty heading.

### 4.4 Numbering checks false-positive on per-Part numbering restarts
- **Problem:** Global duplicate/parent checks flagged dozens of legitimate repeats (CARR numbering restarts per Part: GPUs 1–13, ZPs 1–8, municipalities restart).
- **Cause:** Checks assumed one document-wide numbering sequence.
- **Fix:** Context-aware checks in `anomalies.detect_numbering`: duplicates counted within Part+section; a parent mismatch only when the parent section heading appears *later* in the same Part (the `13.2`-under-Section-12 signature). Dates (`21.09.2024`) are excluded from para-number classification.

### 4.5 Malformed-figure scanner flags sentence punctuation and years
- **Problem:** `2025.`, `2003,`, section numbers `1.`–`13.` etc. were reported as ambiguous figures, drowning real defects (`68,8000`, `3.72.000`).
- **Cause:** Token regex swallowed trailing sentence punctuation; no minimum-size gate.
- **Fix:** Trim trailing `.,` from tokens, require ≥5 digits for comma-grouping flags (leading-zero tokens excepted), exclude date patterns. Real defects still flagged; punctuation noise gone.

## 5. Runtime — 5C batch engine

### 5.1 GMC team file classified as Municipal Council
- **Problem:** `gmc_team_report.json` landed in the `ULBs_MC` draft (para 7.1) instead of `ULBs_GMC`.
- **Cause:** Category patterns matched in config order; `mc` is a substring of `gmc` and MC was checked first.
- **Fix:** Longest-pattern-wins in `fivec.category_for_file` (`gmc` ⊃ `mc`). Covered by the end-to-end test asserting para prefixes 6.x/7.x/8.x.

### 5.2 Phantom "Untitled observation" from document-title headings
- **Problem:** Each team file produced a spurious first observation ("Untitled observation", entity not stated) — 11 paras instead of 7.
- **Cause:** The `# GPU team draft` title heading flushed an empty block; `## Observation: …` detected via heading *text* missed the first block because the regex strips the word "Observation" into the prefix group.
- **Fix:** Observation detection tests the raw line for `observation` (or a numeric para heading); pure title headings before any body are skipped. Also deduped triple currency flags for one figure (marker/no-marker forms) by digit-sequence.

### 5.3 Amount token eats the sentence-ending period
- **Problem:** `…supports only Rs. 98,500.` normalized to `…₹98,500` (period lost).
- **Cause:** Number-token regex greedily consumed the trailing sentence period.
- **Fix:** In `currency.normalize_currency._repl`, preserve a trailing period when the token does not end in a decimal fraction. Ambiguous tokens (e.g. `211,14,271`) are still kept verbatim and flagged — never re-grouped silently.

## 6. QA & finishing — documents/data

### 6.1 `differentFirstPage` leaks into later Word sections
- **Problem:** Landscape Appendix II and the final portrait section also suppressed header/footer on their first pages.
- **Cause:** python-docx clones section properties (including `titlePg`) into newly added sections.
- **Fix:** Explicitly set `section.different_first_page_header_footer = False` after every `add_section` except the main body section (template builder + DOCX compiler). Verified by `TemplateTests`.

### 6.2 Drive "duplicates" cannot be proven from the inventory
- **Problem:** 13 exact-filename duplicate groups look like copies, but the Drive inventory carries no sizes/hashes.
- **Cause:** Filename equality ≠ byte identity (e.g. `Zilla Financial Rules.pdf` vs `Zilla Financial Rules.pdf` case variants; several SFR 2025 Gazette copies).
- **Fix:** Report them as *candidates* only (`output/drive/drive_analysis.md`); confirm with SHA-256 after downloading each group before deleting anything.

### 6.3 Apparent empty Appendix VI heading is actually a table
- **Problem:** Spec said populate empty `2. Critical Analysis`; the real PDF has a statistics table under it (Others 54/92 = 58.70%). Deleting/rewriting it would lose data.
- **Cause:** The missing piece is *narrative* analysis, not the table.
- **Fix:** Phase 4 keeps the analytics table and adds computed critical-analysis bullets (concentration, "Others" tagging, pending settlements) from the AuditOnline export.

## 7. Publishing & repo

### 7.1 Multi-account `gh` — wrong account risk
- **Problem:** This machine has two logged-in GitHub accounts (`phuchungbhutia` active, `sikkimlfa` inactive). `gh repo create` without checking would publish under whichever is active.
- **Cause:** `gh auth status` shows multiple accounts; only one is active.
- **Fix:** Always run `gh auth status` first and confirm the **Active account** line before creating/pushing. This repo is published under `phuchungbhutia`.

### 7.2 Fresh-clone verification must use a spaceless path
- **Problem:** Cloning into the OneDrive `Default Project` path (spaces) makes several tool invocations fail spuriously, masking real blockers.
- **Cause:** Unquoted path splitting (see §1.3).
- **Fix:** Clone to `%TEMP%\acar-fresh` (spaceless), `pip install -r requirements.txt`, run `-m unittest discover -s tests` plus the `all` smoke command there before claiming the repo builds.

---

*Last updated 2026-12-18 alongside the v1.0.0 GitHub publication. Add an entry whenever a problem costs more than 15 minutes to diagnose.*
