"""Phase 3 - monochrome-safe B&W charts (SKILL.md section 4).

Only the 4 permitted fills are used: solid black #000000, medium gray
#666666, light gray with diagonal hatch '///', white with black edge.
Horizontal grouped bars (Total Available vs Expenditure), sorted by
ascending Utilization %, direct data labels at the bar ends, 300 DPI.
Also writes charts_data.csv and a standalone generate_charts.py so the
Backup (prompt-only) mode can regenerate identical PNGs anywhere.
"""

from __future__ import annotations

import csv
import textwrap
from pathlib import Path

BLACK = "#000000"
MEDIUM_GRAY = "#666666"
LIGHT_GRAY = "#CCCCCC"
WHITE = "#FFFFFF"
HATCH = "///"
DPI = 300

_GENERATE_SCRIPT = '''"""Standalone B&W dashboard chart generator (Backup mode).

Reads charts_data.csv in this folder and re-renders
dashboard_utilization_bw.png at 300 DPI. Requires matplotlib only.
"""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROWS = list(csv.DictReader((HERE / "charts_data.csv").open(newline="", encoding="utf-8")))
ROWS.sort(key=lambda r: float(r["utilization_pct"]))


def main():
    labels = [r["label"] for r in ROWS]
    total = [float(r["total_available_crore"]) for r in ROWS]
    exp = [float(r["expenditure_crore"]) for r in ROWS]
    util = [float(r["utilization_pct"]) for r in ROWS]
    fig, ax = plt.subplots(figsize=(10, max(4.0, 0.62 * len(labels) + 1.2)))
    y = range(len(labels))
    h = 0.38
    ax.barh([v + h / 2 + 0.02 for v in y], total, height=h,
            color="#000000", edgecolor="#000000", label="Total Available")
    ax.barh([v - h / 2 - 0.02 for v in y], exp, height=h,
            color="#CCCCCC", edgecolor="#000000", hatch="///", label="Expenditure")
    ax.set_yticks(list(y))
    ax.set_yticklabels(labels, fontsize=9)
    ax.set_xlabel("₹ Crore", fontsize=10)
    ax.set_title("Funds Available vs Expenditure by Block (sorted by Utilization %)", fontsize=12, weight="bold")
    xmax = max(total + exp) * 1.35 if total else 1.0
    ax.set_xlim(0, xmax)
    ax.invert_yaxis()
    ax.grid(axis="x", color="#666666", linewidth=0.4, linestyle="--", alpha=0.6)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_color("#000000")
    for i, (t, e, u) in enumerate(zip(total, exp, util)):
        ax.text(t + xmax * 0.01, i + h / 2 + 0.02, f"₹{t:.2f} Cr", va="center", fontsize=8.5)
        ax.text(e + xmax * 0.01, i - h / 2 - 0.02, f"₹{e:.2f} Cr | {u:.2f}%", va="center", fontsize=8.5)
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    fig.tight_layout()
    out = HERE / "dashboard_utilization_bw.png"
    fig.savefig(out, dpi=300)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
'''


def chart_rows_from_appendices(appendices: dict) -> list[dict]:
    """Subtotal rows across Appendices II-V become the chart series."""
    rows = []
    for appendix in sorted(appendices):
        for row in appendices[appendix]:
            if row.get("is_subtotal") and not row["entity"].startswith("Grand Total"):
                label = row["entity"].removeprefix("Subtotal - ").strip()
                rows.append(
                    {
                        "label": f"App. {appendix}: {label}",
                        "total_available_crore": round(row["total_available"] / 1e7, 2),
                        "expenditure_crore": round(row["expenditure"] / 1e7, 2),
                        "utilization_pct": row["utilization_pct"],
                    }
                )
    rows.sort(key=lambda r: r["utilization_pct"])
    return rows


def write_charts_data(rows: list[dict], path: str | Path) -> None:
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["label", "total_available_crore", "expenditure_crore", "utilization_pct"],
        )
        writer.writeheader()
        writer.writerows(rows)


def render_dashboard_chart(rows: list[dict], out_png: str | Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ordered = sorted(rows, key=lambda r: r["utilization_pct"])
    labels = [r["label"] for r in ordered]
    total = [r["total_available_crore"] for r in ordered]
    exp = [r["expenditure_crore"] for r in ordered]
    util = [r["utilization_pct"] for r in ordered]

    fig, ax = plt.subplots(figsize=(10, max(4.0, 0.62 * len(labels) + 1.2)))
    y = list(range(len(labels)))
    height = 0.38
    ax.barh(
        [v + height / 2 + 0.02 for v in y], total, height=height,
        color=BLACK, edgecolor=BLACK, label="Total Available",
    )
    ax.barh(
        [v - height / 2 - 0.02 for v in y], exp, height=height,
        color=LIGHT_GRAY, edgecolor=BLACK, hatch=HATCH, label="Expenditure",
    )
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=9)
    ax.set_xlabel("₹ Crore", fontsize=10)
    ax.set_title(
        "Funds Available vs Expenditure by Block (sorted by Utilization %)",
        fontsize=12, weight="bold",
    )
    xmax = (max(total + exp) * 1.35) if (total or exp) else 1.0
    ax.set_xlim(0, xmax)
    ax.invert_yaxis()  # lowest utilization at top after ascending sort
    ax.grid(axis="x", color=MEDIUM_GRAY, linewidth=0.4, linestyle="--", alpha=0.6)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_color(BLACK)
    for idx, (tot, expend, pct) in enumerate(zip(total, exp, util)):
        ax.text(tot + xmax * 0.01, idx + height / 2 + 0.02, f"₹{tot:.2f} Cr", va="center", fontsize=8.5)
        ax.text(
            expend + xmax * 0.01, idx - height / 2 - 0.02,
            f"₹{expend:.2f} Cr | {pct:.2f}%", va="center", fontsize=8.5,
        )
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    fig.tight_layout()
    out = Path(out_png)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    return out


def ascii_dashboard(rows: list[dict], width: int = 42) -> str:
    """Backup-mode ASCII preview (also useful in chat sync)."""
    ordered = sorted(rows, key=lambda r: r["utilization_pct"])
    if not ordered:
        return "(no chart data)"
    max_total = max(r["total_available_crore"] for r in ordered) or 1.0
    lines = []
    for row in ordered:
        total_bar = "█" * max(1, round(row["total_available_crore"] / max_total * width))
        exp_bar = "▓" * max(1, round(row["expenditure_crore"] / max_total * width))
        lines.append(
            f"{row['label'][:34]:34} {total_bar} ₹{row['total_available_crore']:.2f} Cr\n"
            f"{'':34} {exp_bar} ₹{row['expenditure_crore']:.2f} Cr | {row['utilization_pct']:.2f}%"
        )
    return "\n".join(lines)


def write_generate_charts_script(path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(_GENERATE_SCRIPT), encoding="utf-8")
    return path


def render_all(rows: list[dict], charts_dir: str | Path) -> dict:
    charts_dir = Path(charts_dir)
    charts_dir.mkdir(parents=True, exist_ok=True)
    write_charts_data(rows, charts_dir / "charts_data.csv")
    write_generate_charts_script(charts_dir / "generate_charts.py")
    png = render_dashboard_chart(rows, charts_dir / "dashboard_utilization_bw.png")
    return {
        "png": str(png),
        "csv": str(charts_dir / "charts_data.csv"),
        "script": str(charts_dir / "generate_charts.py"),
        "ascii_preview": ascii_dashboard(rows),
        "rows": rows,
    }
