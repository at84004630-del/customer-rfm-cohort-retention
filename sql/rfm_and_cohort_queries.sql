-- ============================================================================
-- Customer RFM Segmentation & Monthly Cohort Retention SQL Queries
-- Demonstrates: CTEs, NTILE(5) Window Functions, LAG(), Cohort Indexing
-- ============================================================================

-- Q1: Monthly Cohort Retention Matrix
WITH cohort_activity AS (
    SELECT DISTINCT
        c.customer_id,
        c.cohort_month,
        STRFTIME('%Y-%m', o.order_date) AS activity_month,
        (CAST(STRFTIME('%Y', o.order_date) AS INTEGER) - CAST(SUBSTR(c.cohort_month, 1, 4) AS INTEGER)) * 12
        + (CAST(STRFTIME('%m', o.order_date) AS INTEGER) - CAST(SUBSTR(c.cohort_month, 6, 2) AS INTEGER)) AS month_index
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
),
cohort_sizes AS (
    SELECT
        cohort_month,
        COUNT(DISTINCT customer_id) AS cohort_size
    FROM customers
    GROUP BY cohort_month
)
SELECT
    ca.cohort_month,
    cs.cohort_size,
    ca.month_index,
    COUNT(DISTINCT ca.customer_id) AS active_customers,
    ROUND(COUNT(DISTINCT ca.customer_id) * 100.0 / cs.cohort_size, 2) AS retention_rate_pct
FROM cohort_activity ca
JOIN cohort_sizes cs ON ca.cohort_month = cs.cohort_month
WHERE ca.month_index >= 0
GROUP BY ca.cohort_month, cs.cohort_size, ca.month_index
ORDER BY ca.cohort_month, ca.month_index;


-- Q2: RFM Scoring & Customer Segmentation (NTILE Quintiles)
WITH rfm_raw AS (
    SELECT
        o.customer_id,
        CAST(JULIANDAY('2026-01-01') - JULIANDAY(MAX(o.order_date)) AS INTEGER) AS recency_days,
        COUNT(o.order_id) AS frequency,
        ROUND(SUM(o.order_amount_inr), 2) AS monetary_inr
    FROM orders o
    GROUP BY o.customer_id
),
rfm_scores AS (
    SELECT
        customer_id,
        recency_days,
        frequency,
        monetary_inr,
        -- Higher R score = more recent purchase (smaller recency_days)
        NTILE(5) OVER (ORDER BY recency_days DESC) AS r_score,
        NTILE(5) OVER (ORDER BY frequency ASC, monetary_inr ASC) AS f_score,
        NTILE(5) OVER (ORDER BY monetary_inr ASC) AS m_score
    FROM rfm_raw
),
segmented AS (
    SELECT
        *,
        CASE
            WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champions'
            WHEN r_score >= 3 AND f_score >= 3 THEN 'Loyal Customers'
            WHEN r_score >= 4 AND f_score <= 2 THEN 'Recent / Potential Loyalists'
            WHEN r_score <= 2 AND f_score >= 3 THEN 'At-Risk High Value'
            ELSE 'Hibernating / One-Time'
        END AS rfm_segment
    FROM rfm_scores
)
SELECT
    rfm_segment,
    COUNT(*) AS customer_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS customer_share_pct,
    ROUND(AVG(recency_days), 1) AS avg_recency_days,
    ROUND(AVG(frequency), 2) AS avg_orders,
    ROUND(AVG(monetary_inr), 2) AS avg_clv_inr,
    ROUND(SUM(monetary_inr), 2) AS total_revenue_inr,
    ROUND(SUM(monetary_inr) * 100.0 / SUM(SUM(monetary_inr)) OVER (), 2) AS revenue_share_pct
FROM segmented
GROUP BY rfm_segment
ORDER BY total_revenue_inr DESC;


-- Q3: Repeat Purchase Latency Using LAG() Window Function
WITH ordered_tx AS (
    SELECT
        customer_id,
        order_date,
        LAG(order_date) OVER (PARTITION BY customer_id ORDER BY order_date) AS prev_order_date,
        ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date) AS order_seq
    FROM orders
)
SELECT
    order_seq,
    COUNT(*) AS repeat_order_count,
    ROUND(AVG(JULIANDAY(order_date) - JULIANDAY(prev_order_date)), 1) AS avg_days_since_prev_order
FROM ordered_tx
WHERE prev_order_date IS NOT NULL AND order_seq <= 6
GROUP BY order_seq
ORDER BY order_seq;


-- Q4: Repeat Rate & CLV by Acquisition Category
WITH cust_totals AS (
    SELECT
        c.customer_id,
        c.acquisition_category,
        COUNT(o.order_id) AS total_orders,
        SUM(o.order_amount_inr) AS total_spend
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
    GROUP BY c.customer_id, c.acquisition_category
)
SELECT
    acquisition_category,
    COUNT(*) AS acquired_customers,
    SUM(CASE WHEN total_orders > 1 THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(SUM(CASE WHEN total_orders > 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS repeat_rate_pct,
    ROUND(AVG(total_orders), 2) AS avg_orders_per_customer,
    ROUND(AVG(total_spend), 2) AS avg_clv_inr
FROM cust_totals
GROUP BY acquisition_category
ORDER BY avg_clv_inr DESC;
