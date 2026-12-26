-- M3 v1.1 correction, based on the v1.1 questions.md definitions.
-- Source tables are the Stage 2 processed tables in the existing read-only SQLite DB.
-- Stage 2 removed exact duplicate extra rows and test rows, preserved negative refunds,
-- and standardized city spellings. Conflicting repeated IDs are excluded from the
-- primary order scope; the cleaned delivered-row count is also reported separately.
-- Only UTC-Z timestamps converted to IST are classifiable with certainty. App rows
-- without timezone data are not assigned a timezone or included in definitive night/day
-- calculations. Their count is surfaced as a limitation in the runner's validation.

CREATE TEMP TABLE m3_v11_delivered_rows AS
SELECT *
FROM orders_cleaned
WHERE status = 'DELIVERED'
  AND COALESCE(is_test, 0) = 0
  AND COALESCE(customer_id, '') <> 'C_TEST_QA';

CREATE TEMP TABLE m3_v11_base_orders AS
SELECT *
FROM m3_v11_delivered_rows
WHERE COALESCE(conflicting_repeated_order_id, 0) = 0;

CREATE INDEX m3_v11_base_order_id_idx
    ON m3_v11_base_orders(order_id);
CREATE INDEX m3_v11_base_customer_idx
    ON m3_v11_base_orders(customer_id);

CREATE TEMP TABLE m3_v11_refunds AS
SELECT
    substr(r.order_id, 1, length(r.order_id) - 2) AS parent_order_id,
    SUM(r.gmv) AS refund_gmv_negative,
    SUM(
        (SELECT value FROM cost_constants WHERE name = 'gross_margin_on_goods')
        * (r.gmv - COALESCE(r.discount, 0.0))
        + COALESCE(r.delivery_fee, 0.0)
    ) AS refund_net_revenue,
    COUNT(*) AS refund_rows
FROM orders_cleaned AS r
JOIN m3_v11_base_orders AS o
    ON o.order_id = substr(r.order_id, 1, length(r.order_id) - 2)
WHERE r.status = 'REFUNDED'
  AND r.order_id LIKE '%-R'
  AND COALESCE(r.is_test, 0) = 0
  AND COALESCE(r.customer_id, '') <> 'C_TEST_QA'
GROUP BY substr(r.order_id, 1, length(r.order_id) - 2);

CREATE INDEX m3_v11_refund_parent_idx
    ON m3_v11_refunds(parent_order_id);

CREATE TEMP TABLE m3_v11_confirmed_ist AS
SELECT
    o.*,
    COALESCE(r.refund_gmv_negative, 0.0) AS refund_gmv_negative,
    COALESCE(r.refund_net_revenue, 0.0) AS refund_net_revenue,
    COALESCE(r.refund_rows, 0) AS linked_refund_rows,
    0.22 * (o.gmv - COALESCE(o.discount, 0.0))
        + COALESCE(o.delivery_fee, 0.0)
        + COALESCE(r.refund_net_revenue, 0.0) AS net_revenue_after_refunds,
    CAST(substr(o.created_at_ist, 12, 2) AS INTEGER) AS ist_hour
FROM m3_v11_base_orders AS o
LEFT JOIN m3_v11_refunds AS r
    ON r.parent_order_id = o.order_id
WHERE o.timezone_status = 'utc_z_converted_to_ist'
  AND substr(o.created_at_ist, 1, 19) >= '2026-09-28 00:00:00';

CREATE INDEX m3_v11_ist_customer_idx
    ON m3_v11_confirmed_ist(customer_id);
CREATE INDEX m3_v11_ist_city_idx
    ON m3_v11_confirmed_ist(city);

-- QUERY: Q01
-- Cleaned delivered row count, with conflict-free count and unresolved conflicts shown.
SELECT
    (SELECT COUNT(*) FROM m3_v11_delivered_rows) AS cleaned_delivered_rows,
    (SELECT COUNT(*) FROM m3_v11_base_orders) AS delivered_rows_excluding_conflicting_ids,
    (SELECT COUNT(DISTINCT order_id) FROM m3_v11_base_orders)
        AS distinct_conflict_free_delivered_order_ids,
    (SELECT COUNT(*) FROM m3_v11_delivered_rows
     WHERE COALESCE(conflicting_repeated_order_id, 0) = 1)
        AS delivered_rows_in_conflicting_id_groups;

-- QUERY: Q02
-- Rank confirmed-IST delivered order GMV after linked negative refund adjustments.
-- City and timestamp are taken from the delivered parent order; a refund is not an order.
SELECT
    city,
    SUM(gmv) AS delivered_gross_gmv,
    SUM(refund_gmv_negative) AS linked_refund_gmv_negative,
    SUM(gmv + refund_gmv_negative) AS net_gmv,
    COUNT(*) AS delivered_order_denominator,
    DENSE_RANK() OVER (
        ORDER BY SUM(gmv + refund_gmv_negative) DESC
    ) AS city_rank
FROM m3_v11_confirmed_ist
GROUP BY city
ORDER BY city_rank, city;

-- QUERY: Q03
-- Denominator is confirmed-IST, conflict-free delivered orders since launch.
SELECT
    COUNT(*) AS classified_delivered_orders,
    SUM(CASE WHEN ist_hour BETWEEN 0 AND 3 THEN 1 ELSE 0 END) AS night_delivered_orders,
    SUM(CASE WHEN ist_hour NOT BETWEEN 0 AND 3 THEN 1 ELSE 0 END) AS day_delivered_orders,
    100.0 * SUM(CASE WHEN ist_hour BETWEEN 0 AND 3 THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0) AS night_share_pct
FROM m3_v11_confirmed_ist;

-- QUERY: Q04
-- AOV is base delivered-order GMV, before refunds; refund rows are adjustments, not orders.
SELECT
    CASE WHEN ist_hour BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS time_band,
    COUNT(*) AS delivered_order_denominator,
    SUM(gmv) AS delivered_gmv,
    AVG(gmv) AS average_order_value_gmv
FROM m3_v11_confirmed_ist
GROUP BY time_band
ORDER BY CASE time_band WHEN 'night' THEN 0 ELSE 1 END;

-- QUERY: Q05
-- Denominator is delivered orders with confirmed IST time; on-time means actual <= promised.
SELECT
    CASE WHEN ist_hour BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS time_band,
    COUNT(*) AS delivered_order_denominator,
    SUM(CASE WHEN delivered_minutes IS NOT NULL
                   AND CAST(delivered_minutes AS REAL) <= promised_minutes
             THEN 1 ELSE 0 END) AS on_time_delivered_orders,
    100.0 * SUM(CASE WHEN delivered_minutes IS NOT NULL
                          AND CAST(delivered_minutes AS REAL) <= promised_minutes
                    THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0) AS on_time_pct
FROM m3_v11_confirmed_ist
GROUP BY time_band
ORDER BY CASE time_band WHEN 'night' THEN 0 ELSE 1 END;

-- QUERY: Q06
-- Fixed night-store expense includes all enabled store-nights from launch to the
-- last observed UTC-Z IST date, including zero-order nights. It is included in
-- period margin and divided by the classified delivered-order denominator.
WITH RECURSIVE
date_bounds AS (
    SELECT date('2026-09-28') AS start_date,
           MAX(substr(created_at_ist, 1, 10)) AS end_date
    FROM orders_cleaned
    WHERE timezone_status = 'utc_z_converted_to_ist'
),
calendar(night_date) AS (
    SELECT start_date FROM date_bounds
    UNION ALL
    SELECT date(calendar.night_date, '+1 day')
    FROM calendar, date_bounds
    WHERE calendar.night_date < date_bounds.end_date
),
all_store_nights AS (
    SELECT COUNT(*) AS store_night_count
    FROM stores
    CROSS JOIN calendar
    WHERE CAST(night_enabled AS INTEGER) = 1
),
order_costs AS (
    SELECT
        CASE WHEN o.ist_hour BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS time_band,
        COUNT(*) AS delivered_orders,
        SUM(o.net_revenue_after_refunds) AS net_revenue,
        SUM(CAST(rc.rider_cost_per_order AS REAL)) AS rider_cost,
        COUNT(*) * CAST(
            (SELECT value FROM cost_constants WHERE name = 'packaging_cost_per_order')
            AS REAL
        ) AS packaging_cost
    FROM m3_v11_confirmed_ist AS o
    LEFT JOIN rider_cost_by_hour AS rc
        ON rc.hour = o.ist_hour
    GROUP BY time_band
)
SELECT
    c.time_band,
    c.delivered_orders AS delivered_order_denominator,
    c.net_revenue,
    c.rider_cost,
    c.packaging_cost,
    CASE WHEN c.time_band = 'night' THEN n.store_night_count ELSE 0 END
        AS night_enabled_store_nights,
    CASE WHEN c.time_band = 'night' THEN n.store_night_count
             * (SELECT value FROM cost_constants
                WHERE name = 'night_store_cost_per_store_per_night_inr')
         ELSE 0 END AS night_store_cost,
    c.net_revenue - c.rider_cost - c.packaging_cost
        - CASE WHEN c.time_band = 'night' THEN n.store_night_count
                   * (SELECT value FROM cost_constants
                      WHERE name = 'night_store_cost_per_store_per_night_inr')
               ELSE 0 END AS contribution_margin_total,
    (c.net_revenue - c.rider_cost - c.packaging_cost
        - CASE WHEN c.time_band = 'night' THEN n.store_night_count
                   * (SELECT value FROM cost_constants
                      WHERE name = 'night_store_cost_per_store_per_night_inr')
               ELSE 0 END) / NULLIF(c.delivered_orders, 0)
        AS contribution_margin_per_delivered_order
FROM order_costs AS c
CROSS JOIN all_store_nights AS n
ORDER BY CASE c.time_band WHEN 'night' THEN 0 ELSE 1 END;

-- QUERY: Q07
-- City ranking uses the same confirmed-IST delivered scope and costs as Q06,
-- including each city's enabled store-nights even where that store had no orders.
WITH RECURSIVE
date_bounds AS (
    SELECT date('2026-09-28') AS start_date,
           MAX(substr(created_at_ist, 1, 10)) AS end_date
    FROM orders_cleaned
    WHERE timezone_status = 'utc_z_converted_to_ist'
),
calendar(night_date) AS (
    SELECT start_date FROM date_bounds
    UNION ALL
    SELECT date(calendar.night_date, '+1 day')
    FROM calendar, date_bounds
    WHERE calendar.night_date < date_bounds.end_date
),
city_store_nights AS (
    SELECT s.city, COUNT(*) AS store_night_count
    FROM stores AS s
    CROSS JOIN calendar
    WHERE CAST(s.night_enabled AS INTEGER) = 1
    GROUP BY s.city
),
night_orders AS (
    SELECT o.*, CAST(rc.rider_cost_per_order AS REAL) AS rider_cost
    FROM m3_v11_confirmed_ist AS o
    LEFT JOIN rider_cost_by_hour AS rc ON rc.hour = o.ist_hour
    WHERE o.ist_hour BETWEEN 0 AND 3
),
city_order_costs AS (
    SELECT
        city,
        COUNT(*) AS night_delivered_orders,
        SUM(net_revenue_after_refunds) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        COUNT(*) * CAST(
            (SELECT value FROM cost_constants WHERE name = 'packaging_cost_per_order')
            AS REAL
        ) AS packaging_cost
    FROM night_orders
    GROUP BY city
)
SELECT
    s.city,
    COALESCE(o.night_delivered_orders, 0) AS night_delivered_order_denominator,
    COALESCE(o.net_revenue, 0.0) AS net_revenue,
    COALESCE(o.rider_cost, 0.0) AS rider_cost,
    COALESCE(o.packaging_cost, 0.0) AS packaging_cost,
    s.store_night_count AS night_enabled_store_nights,
    s.store_night_count * (SELECT value FROM cost_constants
                           WHERE name = 'night_store_cost_per_store_per_night_inr')
        AS night_store_cost,
    COALESCE(o.net_revenue, 0.0) - COALESCE(o.rider_cost, 0.0)
        - COALESCE(o.packaging_cost, 0.0)
        - s.store_night_count * (SELECT value FROM cost_constants
                                 WHERE name = 'night_store_cost_per_store_per_night_inr')
        AS contribution_margin_total,
    (COALESCE(o.net_revenue, 0.0) - COALESCE(o.rider_cost, 0.0)
        - COALESCE(o.packaging_cost, 0.0)
        - s.store_night_count * (SELECT value FROM cost_constants
                                 WHERE name = 'night_store_cost_per_store_per_night_inr'))
        / NULLIF(o.night_delivered_orders, 0) AS contribution_margin_per_night_order
FROM city_store_nights AS s
LEFT JOIN city_order_costs AS o USING (city)
ORDER BY contribution_margin_per_night_order, s.city;

-- QUERY: Q08
-- Repeat customers have at least two distinct, conflict-free delivered order IDs
-- classified as night since launch.
SELECT
    COUNT(*) AS customers_with_at_least_one_night_order,
    SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END)
        AS customers_with_two_or_more_night_orders,
    100.0 * SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0) AS night_repeat_rate_pct
FROM (
    SELECT customer_id, COUNT(DISTINCT order_id) AS night_order_count
    FROM m3_v11_confirmed_ist
    WHERE ist_hour BETWEEN 0 AND 3
    GROUP BY customer_id
);

-- QUERY: Q09
-- Refund GMV stays negative and is linked to its delivered parent; report its
-- absolute amount over gross delivered GMV, attributed to the parent's IST band.
SELECT
    CASE WHEN ist_hour BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS time_band,
    COUNT(*) AS delivered_order_denominator,
    SUM(gmv) AS delivered_gross_gmv,
    SUM(refund_gmv_negative) AS linked_refund_gmv_negative,
    ABS(SUM(refund_gmv_negative)) AS refunded_gmv_absolute,
    100.0 * ABS(SUM(refund_gmv_negative)) / NULLIF(SUM(gmv), 0)
        AS refund_rate_pct
FROM m3_v11_confirmed_ist
GROUP BY time_band
ORDER BY CASE time_band WHEN 'night' THEN 0 ELSE 1 END;

-- QUERY: Q10
-- Exact duplicate extras already removed by Stage 2; conflicting IDs were retained
-- for review and are reported separately in Q01.
SELECT COUNT(*) AS exact_duplicate_extra_rows_removed
FROM orders_exact_duplicate_extras_removed;

-- QUERY: Q11
-- The trailing Z is an explicit UTC marker; the source table is loaded read-only
-- from raw orders.csv by the runner.
SELECT COUNT(*) AS raw_rows_with_utc_z_timestamp
FROM m3_v11_raw_orders
WHERE trim(created_at) LIKE '%Z';

-- QUERY: Q12
-- All assigned users are the denominator. The numerator counts only delivered,
-- conflict-free, confirmed-IST night orders; refunds are not placed orders.
SELECT
    a.experiment_group,
    COUNT(DISTINCT a.customer_id) AS assigned_user_denominator,
    COUNT(o.order_id) AS confirmed_ist_night_delivered_orders,
    1.0 * COUNT(o.order_id) / COUNT(DISTINCT a.customer_id)
        AS night_orders_per_assigned_user
FROM experiment_assignment AS a
LEFT JOIN m3_v11_confirmed_ist AS o
    ON o.customer_id = a.customer_id
   AND o.ist_hour BETWEEN 0 AND 3
GROUP BY a.experiment_group
ORDER BY a.experiment_group;
