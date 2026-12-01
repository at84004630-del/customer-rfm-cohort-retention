"""
End-to-End Customer RFM Segmentation & Cohort Retention Runner.
Executes SQL cohort & RFM queries on SQLite, builds a Cohort Retention Pivot,
generates 3 charts, exports a formatted Excel workbook, and builds an HTML dashboard.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import openpyxl
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
import pandas as pd
import seaborn as sns

from generate_cohort_data import generate_cohort_orders


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
SQL_PATH = ROOT / "sql" / "rfm_and_cohort_queries.sql"
OUT_DIR = ROOT / "outputs"
ASSETS_DIR = ROOT / "assets"
DASHBOARD_DIR = ROOT / "dashboard"


def split_queries(sql_text: str) -> list[tuple[str, str]]:
    queries, name, lines = [], None, []
    for line in sql_text.splitlines():
        if line.strip().startswith("-- Q"):
            if name and lines:
                queries.append((name, "\n".join(lines).strip()))
            name = line.strip().lstrip("- ").split(":")[0].strip()
            lines = []
        elif name is not None:
            lines.append(line)
    if name and lines:
        queries.append((name, "\n".join(lines).strip()))
    return queries


def run_pipeline() -> dict[str, pd.DataFrame]:
    if not (DATA_DIR / "orders.csv").exists():
        generate_cohort_orders(DATA_DIR)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(":memory:")
    pd.read_csv(DATA_DIR / "customers.csv").to_sql("customers", conn, index=False)
    pd.read_csv(DATA_DIR / "orders.csv").to_sql("orders", conn, index=False)

    results: dict[str, pd.DataFrame] = {}
    for qid, stmt in split_queries(SQL_PATH.read_text(encoding="utf-8")):
        df = pd.read_sql_query(stmt, conn)
        results[qid] = df
        df.to_csv(OUT_DIR / f"{qid.lower()}_results.csv", index=False)
    conn.close()

    # Pivot Cohort Retention Matrix
    q1 = results["Q1"]
    cohort_piv = q1.pivot(index="cohort_month", columns="month_index", values="retention_rate_pct")
    cohort_piv.columns = [f"M{int(c)}" for c in cohort_piv.columns]
    cohort_sizes = q1.groupby("cohort_month")["cohort_size"].first()
    cohort_matrix = pd.concat([cohort_sizes, cohort_piv], axis=1)
    cohort_matrix.to_csv(OUT_DIR / "cohort_retention_matrix.csv")

    # Charts
    sns.set_theme(style="whitegrid")

    # 1. Cohort Retention Heatmap
    fig, ax = plt.subplots(figsize=(11.5, 6.2))
    sns.heatmap(
        cohort_piv,
        annot=True,
        fmt=".1f",
        cmap="YlGnBu",
        linewidths=0.5,
        vmin=0,
        vmax=100,
        ax=ax,
        cbar_kws={"label": "Retention Rate (%)"},
    )
    ax.set_title("Monthly Customer Cohort Retention Matrix (% Active)", fontweight="bold", pad=12)
    ax.set_xlabel("Months Since First Purchase")
    ax.set_ylabel("Acquisition Cohort")
    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "01_cohort_retention_heatmap.png", dpi=180)
    plt.close()

    # 2. RFM Segment Customer Share vs Revenue Share
    q2 = results["Q2"].copy()
    x = np.arange(len(q2))
    w = 0.36
    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    b1 = ax.bar(x - w / 2, q2["customer_share_pct"], width=w, color="#64748b", label="Customer Share (%)")
    b2 = ax.bar(x + w / 2, q2["revenue_share_pct"], width=w, color="#0d9488", label="Revenue Share (%)")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.7, f"{h:.1f}%", ha="center", fontsize=8.5)
    ax.set_xticks(x)
    ax.set_xticklabels(q2["rfm_segment"], rotation=12)
    ax.set_ylabel("Share (%)")
    ax.set_ylim(0, max(q2["customer_share_pct"].max(), q2["revenue_share_pct"].max()) * 1.22)
    ax.set_title("RFM Segmentation: Customer Base Share vs. Revenue Contribution", fontweight="bold")
    ax.legend()
    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "02_rfm_pareto_distribution.png", dpi=180)
    plt.close()

    # 3. Acquisition Category Repeat Rate & CLV
    q4 = results["Q4"].sort_values("avg_clv_inr", ascending=True)
    fig, ax = plt.subplots(figsize=(9, 4.4))
    bars = ax.barh(q4["acquisition_category"], q4["avg_clv_inr"], color="#2563eb")
    for i, (clv, rep) in enumerate(zip(q4["avg_clv_inr"], q4["repeat_rate_pct"])):
        ax.text(clv + 40, i, f"Rs {clv:,.0f} ({rep:.1f}% repeat)", va="center", fontsize=9)
    ax.set_xlim(0, q4["avg_clv_inr"].max() * 1.32)
    ax.set_xlabel("Average Customer Lifetime Value (INR)")
    ax.set_title("Customer Lifetime Value (CLV) & Repeat Rate by Acquisition Category", fontweight="bold")
    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "03_category_clv_repeat.png", dpi=180)
    plt.close()

    # Export Excel Workbook with Color Scale on Cohort Matrix
    wb = openpyxl.Workbook()
    header_fill = PatternFill("solid", fgColor="0F172A")
    header_font = Font(color="FFFFFF", bold=True)

    ws1 = wb.active
    ws1.title = "Cohort Retention Matrix"
    cm_reset = cohort_matrix.reset_index()
    for c_idx, col in enumerate(cm_reset.columns, start=1):
        cell = ws1.cell(row=1, column=c_idx, value=col)
        cell.fill = header_fill
        cell.font = header_font
    for r_idx, row in enumerate(cm_reset.itertuples(index=False), start=2):
        for c_idx, val in enumerate(row, start=1):
            ws1.cell(row=r_idx, column=c_idx, value=None if pd.isna(val) else val)

    last_col = get_column_letter(cm_reset.shape[1])
    ws1.conditional_formatting.add(
        f"D2:{last_col}{len(cm_reset) + 1}",
        ColorScaleRule(start_type="num", start_value=0, start_color="FEF2F2",
                       mid_type="num", mid_value=25, mid_color="FEF9C3",
                       end_type="num", end_value=60, end_color="10B981"),
    )
    ws1.freeze_panes = "C2"

    for name, df in [("RFM Segments", q2), ("Repeat Order Latency", results["Q3"]), ("Category CLV", q4)]:
        ws = wb.create_sheet(title=name)
        for c_idx, col in enumerate(df.columns, start=1):
            c = ws.cell(row=1, column=c_idx, value=col)
            c.fill = header_fill
            c.font = header_font
        for r_idx, row in enumerate(df.itertuples(index=False), start=2):
            for c_idx, val in enumerate(row, start=1):
                ws.cell(row=r_idx, column=c_idx, value=val)
        ws.freeze_panes = "A2"

    for ws in wb.worksheets:
        for col in ws.columns:
            letter = get_column_letter(col[0].column)
            w = max((len(str(c.value or "")) for c in col), default=10)
            ws.column_dimensions[letter].width = min(max(w + 3, 12), 34)

    wb.save(OUT_DIR / "Customer_RFM_Cohort_Report.xlsx")

    # Interactive HTML summary
    payload = {
        "rfm": q2.to_dict(orient="records"),
        "cat_clv": q4.to_dict(orient="records"),
        "latency": results["Q3"].to_dict(orient="records"),
    }
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Customer RFM & Cohort Retention Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<style>
  body {{ font-family: 'Segoe UI', Roboto, sans-serif; margin: 0; background: #f8fafc; color: #0f172a; }}
  .header {{ background: #0f172a; color: #fff; padding: 18px 28px; }}
  .container {{ max-width: 1160px; margin: 24px auto; padding: 0 20px; display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
  .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 18px; }}
  h3 {{ margin: 0 0 12px 0; font-size: 1rem; }}
</style>
</head>
<body>
<div class="header">
  <h2 style="margin:0;">Customer RFM Segmentation & Cohort Retention Dashboard</h2>
  <small style="color:#94a3b8;">8,000 Customers | SQL NTILE(5) + LAG() + Python + Excel</small>
</div>
<div class="container">
  <div class="card"><h3>RFM Segment: Customer Share vs. Revenue Share (%)</h3><canvas id="rfmChart"></canvas></div>
  <div class="card"><h3>Avg CLV (INR) by Acquisition Category</h3><canvas id="clvChart"></canvas></div>
</div>
<script>
const D = {json.dumps(payload)};
new Chart(document.getElementById("rfmChart"), {{
  type: "bar",
  data: {{
    labels: D.rfm.map(r => r.rfm_segment),
    datasets: [
      {{ label: "Customer Share %", data: D.rfm.map(r => r.customer_share_pct), backgroundColor: "#64748b" }},
      {{ label: "Revenue Share %", data: D.rfm.map(r => r.revenue_share_pct), backgroundColor: "#0d9488" }}
    ]
  }}
}});
new Chart(document.getElementById("clvChart"), {{
  type: "bar",
  data: {{
    labels: D.cat_clv.map(r => r.acquisition_category),
    datasets: [{{ label: "Avg CLV (INR)", data: D.cat_clv.map(r => r.avg_clv_inr), backgroundColor: "#2563eb" }}]
  }},
  options: {{ indexAxis: "y" }}
}});
</script>
</body>
</html>"""
    (DASHBOARD_DIR / "index.html").write_text(html, encoding="utf-8")

    print("=== Q2 RFM SEGMENTS ===")
    print(q2.to_string(index=False))
    print("\n=== Q3 REPEAT ORDER LATENCY ===")
    print(results["Q3"].to_string(index=False))
    print("\n=== Q4 CATEGORY CLV & REPEAT RATE ===")
    print(q4.to_string(index=False))
    return results


if __name__ == "__main__":
    run_pipeline()
