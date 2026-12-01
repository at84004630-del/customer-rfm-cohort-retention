"""
Deterministic Customer Order History Generator for RFM & Cohort Retention Analytics.
Generates 8,000 customers and their repeat order journeys across Jan-Dec 2025.
"""

from __future__ import annotations

import csv
from datetime import date, timedelta
from pathlib import Path
import numpy as np


CATEGORIES = ["Women Western", "Men Casual", "Ethnic Wear", "Footwear", "Beauty & Accessories"]
CAT_AOV = {
    "Women Western": 1850.0,
    "Men Casual": 1590.0,
    "Ethnic Wear": 2350.0,
    "Footwear": 2490.0,
    "Beauty & Accessories": 890.0,
}


def generate_cohort_orders(
    output_dir: Path,
    n_customers: int = 8000,
    seed: int = 2025,
) -> dict[str, Path]:
    rng = np.random.default_rng(seed)
    output_dir.mkdir(parents=True, exist_ok=True)

    end_dt = date(2025, 12, 31)
    # Cohort months Jan 2025 to Dec 2025
    cohort_months = [date(2025, m, 1) for m in range(1, 13)]
    cohort_weights = np.array([0.11, 0.08, 0.08, 0.08, 0.08, 0.10, 0.09, 0.07, 0.07, 0.10, 0.08, 0.06])
    cohort_weights /= cohort_weights.sum()

    customers = []
    orders = []
    oid = 1

    # Archetypes control repeat propensity
    archetypes = ["power_buyer", "steady_repeat", "occasional", "one_and_done"]
    arch_probs = [0.12, 0.24, 0.28, 0.36]

    for cid in range(1, n_customers + 1):
        cust_id = f"CUST_{cid:05d}"
        c_month = cohort_months[int(rng.choice(len(cohort_months), p=cohort_weights))]
        days_in_m = 28 if c_month.month == 2 else (30 if c_month.month in (4, 6, 9, 11) else 31)
        first_order_dt = c_month + timedelta(days=int(rng.integers(0, days_in_m)))
        acq_cat = str(rng.choice(CATEGORIES, p=[0.26, 0.24, 0.20, 0.17, 0.13]))
        arch = str(rng.choice(archetypes, p=arch_probs))
        city_tier = str(rng.choice(["Tier 1", "Tier 2", "Tier 3"], p=[0.48, 0.33, 0.19]))

        customers.append(
            {
                "customer_id": cust_id,
                "first_order_date": first_order_dt.isoformat(),
                "cohort_month": first_order_dt.strftime("%Y-%m"),
                "acquisition_category": acq_cat,
                "city_tier": city_tier,
            }
        )

        # Number of subsequent repeat orders based on archetype & remaining window
        if arch == "power_buyer":
            mean_gap, max_orders = 32, 9
        elif arch == "steady_repeat":
            mean_gap, max_orders = 52, 5
        elif arch == "occasional":
            mean_gap, max_orders = 88, 3
        else:
            mean_gap, max_orders = 999, 1

        cur_dt = first_order_dt
        for order_num in range(max_orders):
            if order_num > 0:
                gap = int(max(7, rng.exponential(mean_gap)))
                cur_dt = cur_dt + timedelta(days=gap)
                if cur_dt > end_dt:
                    break

            cat = acq_cat if (order_num == 0 or rng.random() < 0.52) else str(rng.choice(CATEGORIES))
            base = CAT_AOV[cat]
            if arch == "power_buyer":
                base *= 1.18
            amount = round(float(max(349.0, rng.normal(base, base * 0.26))), 2)

            orders.append(
                {
                    "order_id": f"ORD_{oid:06d}",
                    "customer_id": cust_id,
                    "order_date": cur_dt.isoformat(),
                    "category": cat,
                    "order_amount_inr": amount,
                }
            )
            oid += 1

    cust_path = output_dir / "customers.csv"
    ord_path = output_dir / "orders.csv"

    for path, rows in [(cust_path, customers), (ord_path, orders)]:
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    return {"customers": cust_path, "orders": ord_path}


if __name__ == "__main__":
    out = generate_cohort_orders(Path(__file__).resolve().parents[1] / "data")
    print(f"Generated cohort & RFM data: {[p.name for p in out.values()]}")
