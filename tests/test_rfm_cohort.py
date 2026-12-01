"""Unit tests for Customer RFM & Cohort Retention SQL + Python pipeline."""

from pathlib import Path
import sys
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from generate_cohort_data import generate_cohort_orders
from run_rfm_cohort import run_pipeline


def test_rfm_and_cohort_invariants():
    results = run_pipeline()
    q1 = results["Q1"]
    m0 = q1[q1["month_index"] == 0]
    assert (m0["retention_rate_pct"] == 100.0).all()

    q2 = results["Q2"]
    assert abs(q2["customer_share_pct"].sum() - 100.0) < 0.5
    assert abs(q2["revenue_share_pct"].sum() - 100.0) < 0.5
