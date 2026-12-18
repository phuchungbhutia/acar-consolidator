"""Phase 0 - environment check & mode selection (algorithm Phase 0).

Selects DEFAULT_LOCAL_MCP when the offline local stack needed for
every phase is importable, otherwise BACKUP_MARKDOWN_FALLBACK.

Honesty note: this CLI cannot probe MCP servers registered inside an
agent harness (docling-mcp / pdf-mcp / xlsx-mcp / docx-mcp). What it
checks is the equivalent offline Python stack (PyMuPDF, openpyxl,
python-docx, matplotlib). If you run the workflow inside an MCP
harness, let the agent use those servers for Phases 1/4 and use this
package for Phases 2-3 determinism; outputs (Markdown drafts, CSV,
charts) are identical either way. Nothing is ever sent to a cloud API.
"""

from __future__ import annotations

import importlib
import importlib.util
import platform
import shutil
import sys

LIBRARY_ROLES = {
    "pymupdf": "Phase 1 PDF extraction (pdf/docling equivalent)",
    "openpyxl": "Phase 3 spreadsheet reconciliation (xlsx equivalent)",
    "docx": "Phase 4 Word build (docx equivalent)",
    "matplotlib": "Phase 3 B&W charts (300 DPI PNG)",
    "reportlab": "sample-input PDF generation (optional)",
    "PIL": "chart image inspection (optional)",
}


def _library_status(name: str) -> dict:
    spec = importlib.util.find_spec(name)
    if spec is None:
        return {"module": name, "available": False, "version": None, "role": LIBRARY_ROLES[name]}
    version = None
    try:
        module = importlib.import_module(name)
        version = getattr(module, "__version__", None) or getattr(module, "Version", None)
    except Exception:  # pragma: no cover - import probe only
        version = "imported (version probe failed)"
    return {"module": name, "available": True, "version": version, "role": LIBRARY_ROLES[name]}


def check_environment() -> dict:
    libraries = {name: _library_status(name) for name in LIBRARY_ROLES}
    binaries = {
        name: shutil.which(name)
        for name in ("pandoc", "libreoffice", "soffice", "tesseract")
    }
    core_ok = all(
        libraries[m]["available"] for m in ("pymupdf", "openpyxl", "docx", "matplotlib")
    )
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "libraries": libraries,
        "optional_binaries": binaries,
        "mcp_servers": "not probed by CLI - see environment.py docstring",
        "mode": "DEFAULT_LOCAL_MCP" if core_ok else "BACKUP_MARKDOWN_FALLBACK",
        "mode_rationale": (
            "Offline local stack (PyMuPDF + openpyxl + python-docx + matplotlib) "
            "is available for every phase."
            if core_ok
            else "One or more core local libraries are missing; use the Backup "
            "Markdown mode (paste text/tables, CSV instead of XLSX, standalone "
            "generate_charts.py) until they are installed. See README."
        ),
        "cloud_apis_used": False,
    }
