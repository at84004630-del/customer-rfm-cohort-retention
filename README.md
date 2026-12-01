# Customer Segmentation (RFM) & Cohort Retention Analytics

**Tech Stack:** SQL (`NTILE(5)`, `LAG()`, Monthly Cohort Indexing) • Python (Pandas, NumPy, Matplotlib, Seaborn) • Excel (Color-Scale Cohort Matrix) • Interactive Chart.js Dashboard

A customer retention study of **8,000 fashion shoppers over 12 months** designed to answer three key growth questions:
1. **How many new shoppers come back to buy again in Month 1, Month 2, and beyond?**
2. **Who are our best customers (Champions), and which high-value shoppers are about to leave (At-Risk)?**
3. **Which product category brings in shoppers with the highest lifetime value?**

---

## Key Analytical Findings

### 1. Monthly Cohort Retention Curve
![Cohort Retention Heatmap](assets/01_cohort_retention_heatmap.png)
- Across all 2025 cohorts, **Month-1 retention averages ~24%–31%**, highlighting the critical post-first-order drop-off window where win-back nudges have the highest ROI.
- Customers who survive past **Month 3** stabilize around **17%–22% active retention** through Month 6.

### 2. RFM Segmentation & Pareto Revenue Concentration
![RFM Pareto Distribution](assets/02_rfm_pareto_distribution.png)

| RFM Segment | Customers | Customer Share | Avg Orders | Avg Recency | Avg CLV (INR) | Revenue Share |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Champions** | 1,487 | **18.59%** | 4.98 | 29.7 days | **₹10,472** | **37.24%** |
| **Loyal Customers** | 1,928 | 24.10% | 3.14 | 67.1 days | ₹5,976 | 27.56% |
| **At-Risk High Value** | 1,385 | **17.31%** | 3.41 | 205.1 days | **₹6,706** | **22.21%** |
| **Hibernating / One-Time** | 2,381 | 29.76% | 1.00 | 213.2 days | ₹1,693 | 9.64% |
| **Recent / Potential Loyalists** | 819 | 10.24% | 1.00 | 35.0 days | ₹1,706 | 3.34% |

- **Pareto Insight:** Just **18.59% of customers (`Champions`) generate 37.24% of total revenue** (`₹1.56 Cr`).
- **Win-Back Opportunity:** **1,385 `At-Risk High Value` customers** (avg `3.41` past orders, `₹92.88 Lakhs` historical spend) have been inactive for **205 days**—making them the #1 target for personalized loyalty re-engagement.

### 3. Repeat Order Latency & Acquisition Category CLV
![Category CLV](assets/03_category_clv_repeat.png)
- Using SQL `LAG()` window functions, average inter-purchase time tightens from **49.4 days** (Order 1 -> 2) to **35.2 days** (Order 3 -> 4) and **29.1 days** (Order 5 -> 6).
- **Footwear** (`₹6,562` avg CLV, `55.48%` repeat rate) and **Ethnic Wear** (`₹6,188` avg CLV) yield the highest long-term customer value.

---

## Repository Structure

```text
├── assets/                                  # Cohort heatmap, RFM Pareto & CLV charts
├── dashboard/index.html                     # Interactive Chart.js RFM & CLV dashboard
├── data/                                    # 8,000 customers & full 2025 order history
├── outputs/
│   ├── Customer_RFM_Cohort_Report.xlsx      # Conditional-formatted Excel cohort workbook
│   ├── cohort_retention_matrix.csv          # M0–M11 retention pivot table
│   └── q1..q4_results.csv                   # SQL outputs
├── sql/rfm_and_cohort_queries.sql           # NTILE(5) RFM, LAG() latency & cohort SQL
├── src/
│   ├── generate_cohort_data.py              # 8,000-customer lifecycle generator (seed=2025)
│   └── run_rfm_cohort.py                    # SQLite + Excel + Chart + Dashboard pipeline
└── tests/test_rfm_cohort.py                 # Cohort M0=100% & RFM share invariants
```

## How to Run Locally

```bash
pip install -r requirements.txt
python src/run_rfm_cohort.py
pytest -v
```
