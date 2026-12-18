"""Google Drive source handling for the "Act, Rules & Manuals" folder.

Works from an inventory JSON produced by
sikkim-rules-pipeline/scripts/00_drive_inventory.py (tree + flat file
list with Drive IDs; no sizes/hashes). Duplicate detection therefore
reports *candidates*: exact-filename collisions and normalised-title
collisions. Byte-identical confirmation requires downloading both
files and comparing SHA-256 (see README) - filename equality alone
is never treated as proof of duplication.

Downloads are streamed locally from the public share link; no cloud
processing service is involved.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

RULE_SEARCHES = {
    "Sikkim Financial Rules (SFR)": r"sfr|sikkim financial rules",
    "Sikkim Panchayat (Financial) Rules": r"panchayat.*financial|zilla financial",
    "Sikkim Local Fund Audit Act / LFA": r"local fund audit|lfa",
    "Sikkim Panchayat Act": r"panchayat act|sikkim panchayat",
    "Sikkim Municipalities Act": r"municipalities act|municipal act",
    "GFR 2017": r"gfr|general financial rules",
}


def _normalised_title(title: str) -> str:
    stem = Path(title).stem.lower()
    stem = re.sub(r"[^a-z0-9]+", "", stem)
    stem = re.sub(r"\d+$", "", stem)  # trailing copy counters: .. , (1), _1
    return stem


def analyse_inventory(data: dict) -> dict:
    files = data.get("files", [])
    by_top_folder: Counter = Counter()
    extensions: Counter = Counter()
    for entry in files:
        top = (entry.get("folder_path") or "").split("/")[0] or "(root)"
        by_top_folder[top] += 1
        extensions[Path(entry.get("title", "")).suffix.lower() or "(none/google)"] += 1

    def duplicate_groups(key_fn) -> list[dict]:
        groups: dict[str, list[dict]] = defaultdict(list)
        for entry in files:
            groups[key_fn(entry.get("title", ""))].append(entry)
        result = []
        for key, members in sorted(groups.items()):
            if len(members) > 1:
                result.append(
                    {
                        "key": key,
                        "count": len(members),
                        "files": [
                            {
                                "title": m["title"],
                                "folder_path": m.get("folder_path", ""),
                                "id": m["id"],
                            }
                            for m in members
                        ],
                    }
                )
        result.sort(key=lambda g: -g["count"])
        return result

    exact_dupes = duplicate_groups(lambda t: t.strip().lower())
    normalised_dupes = duplicate_groups(_normalised_title)

    carr_files = [
        {
            "title": f["title"],
            "folder_path": f.get("folder_path", ""),
            "id": f["id"],
        }
        for f in files
        if "carr" in f.get("title", "").lower()
        or "consolidated audit" in f.get("folder_path", "").lower()
    ]
    carr_files.sort(key=lambda f: f["title"].lower())

    rule_hits: dict[str, list[dict]] = {}
    for label, pattern in RULE_SEARCHES.items():
        regex = re.compile(pattern, re.I)
        hits = [
            {"title": f["title"], "folder_path": f.get("folder_path", ""), "id": f["id"]}
            for f in files
            if regex.search(f.get("title", ""))
        ]
        if hits:
            rule_hits[label] = hits

    return {
        "root_id": data.get("root_id"),
        "root_url": data.get("root_url"),
        "file_count": len(files),
        "folder_count": len(data.get("folders", [])),
        "error_count": len(data.get("errors", [])),
        "by_top_folder": dict(by_top_folder.most_common()),
        "by_extension": dict(extensions.most_common(15)),
        "exact_duplicate_filename_groups": exact_dupes,
        "normalised_duplicate_groups": normalised_dupes,
        "carr_files": carr_files,
        "rule_file_hits": rule_hits,
        "duplicate_note": (
            "Inventory carries no file sizes or hashes, so these are "
            "duplicate CANDIDATES. Confirm byte-identity by downloading "
            "each group and comparing SHA-256 before deleting anything."
        ),
    }


def load_inventory(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def render_drive_report_md(analysis: dict) -> str:
    lines = [
        "# Drive Source Analysis - Act, Rules & Manuals",
        "",
        f"- Root folder: `{analysis['root_url']}`",
        f"- Files inventoried: **{analysis['file_count']}** in "
        f"{analysis['folder_count']} subfolders ({analysis['error_count']} crawl errors)",
        "",
        "## Files by top-level folder",
        "",
    ]
    for name, count in analysis["by_top_folder"].items():
        lines.append(f"- {name}: {count}")
    lines += ["", "## Consolidated Audit Reports (CARR)", ""]
    for carr in analysis["carr_files"]:
        lines.append(f"- `{carr['title']}` ({carr['folder_path']}) id `{carr['id']}`")
    lines += ["", "## Duplicate candidates (exact filename)", ""]
    if analysis["exact_duplicate_filename_groups"]:
        for group in analysis["exact_duplicate_filename_groups"]:
            lines.append(f"- **{group['key']}** x{group['count']}")
            for member in group["files"]:
                lines.append(f"  - {member['folder_path']}/{member['title']} [{member['id']}]")
    else:
        lines.append("- None found.")
    lines += ["", "## Duplicate candidates (normalised title)", ""]
    if analysis["normalised_duplicate_groups"]:
        for group in analysis["normalised_duplicate_groups"][:30]:
            lines.append(f"- {group['key']} x{group['count']}")
    else:
        lines.append("- None found.")
    lines += ["", analysis["duplicate_note"], "", "## Rule-file hits for the citation lock", ""]
    for label, hits in analysis["rule_file_hits"].items():
        lines.append(f"### {label} ({len(hits)})")
        for hit in hits[:12]:
            lines.append(f"- {hit['folder_path']}/{hit['title']}")
        if len(hits) > 12:
            lines.append(f"- …and {len(hits) - 12} more (see drive_analysis.json)")
        lines.append("")
    return "\n".join(lines)


def download_drive_file(file_id: str, out_path: str | Path, resourcekey: str = "") -> Path:
    """Stream-download a public Drive file by ID (local, no cloud API)."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        import requests

        url = f"https://drive.google.com/uc?export=download&id={file_id}&confirm=t"
        if resourcekey:
            url += f"&resourcekey={resourcekey}"
        with requests.get(url, stream=True, timeout=300) as response:
            response.raise_for_status()
            with out_path.open("wb") as handle:
                for chunk in response.iter_content(chunk_size=1024 * 256):
                    if chunk:
                        handle.write(chunk)
    except ImportError:  # pragma: no cover - requests is a pipeline dependency
        import urllib.request

        url = f"https://drive.google.com/uc?export=download&id={file_id}&confirm=t"
        urllib.request.urlretrieve(url, out_path)
    return out_path
