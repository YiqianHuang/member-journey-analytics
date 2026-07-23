-- Phase 3: full-month data profile for the REES46 October 2019 event log.
-- Run after fact_events has been loaded by notebooks/03_data_profile.ipynb.
-- fact_events is a source-fingerprinted cache. Every execution rebuilds the
-- complete phase3 schema so SQL changes cannot leave stale profile tables.

DROP SCHEMA IF EXISTS phase3 CASCADE;
CREATE SCHEMA phase3;

CREATE TABLE phase3.dataset_summary AS
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT user_id) AS user_count,
    COUNT(DISTINCT user_session) AS session_count,
    COUNT(DISTINCT product_id) AS product_count,
    COUNT(DISTINCT category_id) AS category_id_count,
    COUNT(DISTINCT category_code) AS category_code_count,
    COUNT(DISTINCT brand) AS brand_count,
    MIN(event_time) AS min_event_time_utc,
    MAX(event_time) AS max_event_time_utc,
    COUNT(DISTINCT CAST(event_time AS DATE)) AS observed_calendar_days
FROM fact_events;

CREATE TABLE phase3.schema_profile AS
SELECT
    cid AS ordinal_position,
    name AS column_name,
    "type" AS duckdb_type,
    "notnull" AS declared_not_null
FROM pragma_table_info('fact_events')
ORDER BY cid;

CREATE TABLE phase3.null_profile AS
WITH counts AS (
    SELECT
        COUNT(*) AS rows_total,
        COUNT(*) FILTER (WHERE event_time IS NULL) AS event_time_nulls,
        COUNT(*) FILTER (WHERE event_type IS NULL OR TRIM(event_type) = '') AS event_type_nulls,
        COUNT(*) FILTER (WHERE product_id IS NULL) AS product_id_nulls,
        COUNT(*) FILTER (WHERE category_id IS NULL) AS category_id_nulls,
        COUNT(*) FILTER (WHERE category_code IS NULL OR TRIM(category_code) = '') AS category_code_nulls,
        COUNT(*) FILTER (WHERE brand IS NULL OR TRIM(brand) = '') AS brand_nulls,
        COUNT(*) FILTER (WHERE price IS NULL) AS price_nulls,
        COUNT(*) FILTER (WHERE user_id IS NULL) AS user_id_nulls,
        COUNT(*) FILTER (WHERE user_session IS NULL OR TRIM(user_session) = '') AS user_session_nulls
    FROM fact_events
)
SELECT column_name, null_count, ROUND(100.0 * null_count / rows_total, 4) AS null_pct
FROM counts,
LATERAL (VALUES
    ('event_time', event_time_nulls),
    ('event_type', event_type_nulls),
    ('product_id', product_id_nulls),
    ('category_id', category_id_nulls),
    ('category_code', category_code_nulls),
    ('brand', brand_nulls),
    ('price', price_nulls),
    ('user_id', user_id_nulls),
    ('user_session', user_session_nulls)
) AS v(column_name, null_count)
ORDER BY null_pct DESC, column_name;

CREATE TABLE phase3.event_mix AS
SELECT
    event_type,
    COUNT(*) AS event_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 4) AS event_pct,
    COUNT(DISTINCT user_id) AS users,
    COUNT(DISTINCT user_session) AS sessions
FROM fact_events
GROUP BY event_type
ORDER BY event_count DESC;

CREATE TABLE phase3.daily_event_mix AS
SELECT
    CAST(event_time AS DATE) AS event_date,
    event_type,
    COUNT(*) AS event_count,
    COUNT(DISTINCT user_id) AS users,
    COUNT(DISTINCT user_session) AS sessions
FROM fact_events
GROUP BY 1, 2
ORDER BY 1, 2;

CREATE TABLE phase3.daily_quality_rates AS
WITH daily AS (
    SELECT
        event_date,
        SUM(event_count) FILTER (WHERE event_type = 'view') AS view_events,
        SUM(event_count) FILTER (WHERE event_type = 'cart') AS cart_events,
        SUM(event_count) FILTER (WHERE event_type = 'purchase') AS purchase_events,
        SUM(sessions) FILTER (WHERE event_type = 'view') AS view_sessions,
        SUM(sessions) FILTER (WHERE event_type = 'cart') AS cart_sessions,
        SUM(sessions) FILTER (WHERE event_type = 'purchase') AS purchase_sessions
    FROM phase3.daily_event_mix
    GROUP BY event_date
), rates AS (
    SELECT
        *,
        1000.0 * cart_events / view_events AS carts_per_1k_views,
        1000.0 * purchase_events / view_events AS purchases_per_1k_views,
        1000.0 * cart_sessions / view_sessions AS cart_sessions_per_1k_view_sessions,
        1000.0 * purchase_sessions / view_sessions AS purchase_sessions_per_1k_view_sessions,
        LAG(1000.0 * cart_sessions / view_sessions) OVER (ORDER BY event_date) AS prior_cart_session_rate
    FROM daily
)
SELECT
    event_date,
    view_events,
    cart_events,
    purchase_events,
    view_sessions,
    cart_sessions,
    purchase_sessions,
    ROUND(carts_per_1k_views, 2) AS carts_per_1k_views,
    ROUND(purchases_per_1k_views, 2) AS purchases_per_1k_views,
    ROUND(cart_sessions_per_1k_view_sessions, 2) AS cart_sessions_per_1k_view_sessions,
    ROUND(purchase_sessions_per_1k_view_sessions, 2) AS purchase_sessions_per_1k_view_sessions,
    ROUND(100.0 * (cart_sessions_per_1k_view_sessions - prior_cart_session_rate)
          / prior_cart_session_rate, 1) AS cart_session_rate_dod_pct,
    ABS((cart_sessions_per_1k_view_sessions - prior_cart_session_rate)
        / prior_cart_session_rate) >= 0.30 AS cart_session_rate_shift_over_30pct
FROM rates
ORDER BY event_date;

CREATE TABLE phase3.domain_validity AS
SELECT 'unexpected_event_type' AS check_name,
       COUNT(*) FILTER (WHERE event_type NOT IN ('view', 'cart', 'remove_from_cart', 'purchase')) AS failing_rows,
       ROUND(100.0 * failing_rows / COUNT(*), 6) AS failing_pct
FROM fact_events
UNION ALL
SELECT 'nonpositive_product_id', COUNT(*) FILTER (WHERE product_id <= 0),
       ROUND(100.0 * COUNT(*) FILTER (WHERE product_id <= 0) / COUNT(*), 6)
FROM fact_events
UNION ALL
SELECT 'nonpositive_category_id', COUNT(*) FILTER (WHERE category_id <= 0),
       ROUND(100.0 * COUNT(*) FILTER (WHERE category_id <= 0) / COUNT(*), 6)
FROM fact_events
UNION ALL
SELECT 'nonpositive_user_id', COUNT(*) FILTER (WHERE user_id <= 0),
       ROUND(100.0 * COUNT(*) FILTER (WHERE user_id <= 0) / COUNT(*), 6)
FROM fact_events
UNION ALL
SELECT 'event_outside_oct_2019',
       COUNT(*) FILTER (WHERE event_time < TIMESTAMP '2019-10-01 00:00:00'
                         OR event_time >= TIMESTAMP '2019-11-01 00:00:00'),
       ROUND(100.0 * COUNT(*) FILTER (WHERE event_time < TIMESTAMP '2019-10-01 00:00:00'
                                      OR event_time >= TIMESTAMP '2019-11-01 00:00:00') / COUNT(*), 6)
FROM fact_events
UNION ALL
SELECT 'null_or_blank_session',
       COUNT(*) FILTER (WHERE user_session IS NULL OR TRIM(user_session) = ''),
       ROUND(100.0 * COUNT(*) FILTER (WHERE user_session IS NULL OR TRIM(user_session) = '') / COUNT(*), 6)
FROM fact_events
ORDER BY check_name;

CREATE TABLE phase3.price_profile AS
SELECT
    COALESCE(event_type, 'ALL') AS event_type,
    COUNT(*) AS rows_total,
    COUNT(*) FILTER (WHERE price IS NULL) AS null_price_rows,
    COUNT(*) FILTER (WHERE price <= 0) AS nonpositive_price_rows,
    ROUND(MIN(price), 2) AS min_price,
    ROUND(QUANTILE_CONT(price, 0.25), 2) AS p25_price,
    ROUND(QUANTILE_CONT(price, 0.50), 2) AS median_price,
    ROUND(QUANTILE_CONT(price, 0.75), 2) AS p75_price,
    ROUND(QUANTILE_CONT(price, 0.99), 2) AS p99_price,
    ROUND(MAX(price), 2) AS max_price
FROM fact_events
GROUP BY GROUPING SETS ((event_type), ())
ORDER BY CASE WHEN event_type = 'ALL' THEN 0 ELSE 1 END, event_type;

CREATE TABLE phase3.zero_price_by_top_category AS
WITH zero_price_events AS MATERIALIZED (
    SELECT
        CASE
            WHEN category_code IS NULL OR TRIM(category_code) = '' THEN 'unknown'
            ELSE SPLIT_PART(category_code, '.', 1)
        END AS top_category,
        product_id
    FROM fact_events
    WHERE price <= 0
), row_counts AS (
    SELECT top_category, COUNT(*) AS zero_price_rows
    FROM zero_price_events
    GROUP BY top_category
), product_counts AS (
    SELECT top_category, COUNT(*) AS affected_products
    FROM (SELECT DISTINCT top_category, product_id FROM zero_price_events)
    GROUP BY top_category
)
SELECT
    row_counts.top_category,
    row_counts.zero_price_rows,
    product_counts.affected_products
FROM row_counts
JOIN product_counts USING (top_category)
ORDER BY zero_price_rows DESC;

CREATE TABLE phase3.session_profile AS
SELECT
    user_session,
    MIN(user_id) AS representative_user_id,
    COUNT(DISTINCT user_id) AS distinct_users,
    COUNT(*) AS event_count,
    MIN(event_time) AS first_event_time,
    MAX(event_time) AS last_event_time,
    DATE_DIFF('second', MIN(event_time), MAX(event_time)) AS duration_seconds,
    COUNT(*) FILTER (WHERE event_type = 'view') AS view_events,
    COUNT(*) FILTER (WHERE event_type = 'cart') AS cart_events,
    COUNT(*) FILTER (WHERE event_type = 'remove_from_cart') AS remove_events,
    COUNT(*) FILTER (WHERE event_type = 'purchase') AS purchase_events,
    MIN(event_time) FILTER (WHERE event_type = 'view') AS first_view_time,
    MAX(event_time) FILTER (WHERE event_type = 'view') AS last_view_time,
    MIN(event_time) FILTER (WHERE event_type = 'cart') AS first_cart_time,
    MAX(event_time) FILTER (WHERE event_type = 'cart') AS last_cart_time,
    MIN(event_time) FILTER (WHERE event_type = 'remove_from_cart') AS first_remove_time,
    MAX(event_time) FILTER (WHERE event_type = 'remove_from_cart') AS last_remove_time,
    MIN(event_time) FILTER (WHERE event_type = 'purchase') AS first_purchase_time,
    MAX(event_time) FILTER (WHERE event_type = 'purchase') AS last_purchase_time
FROM fact_events
WHERE user_session IS NOT NULL AND TRIM(user_session) <> ''
GROUP BY user_session;

CREATE TABLE phase3.session_summary AS
SELECT
    COUNT(*) AS sessions,
    COUNT(*) FILTER (WHERE distinct_users > 1) AS multi_user_sessions,
    COUNT(*) FILTER (WHERE event_count = 1) AS single_event_sessions,
    ROUND(100.0 * COUNT(*) FILTER (WHERE event_count = 1) / COUNT(*), 4) AS single_event_session_pct,
    ROUND(QUANTILE_CONT(event_count, 0.50), 2) AS median_events_per_session,
    ROUND(QUANTILE_CONT(event_count, 0.95), 2) AS p95_events_per_session,
    ROUND(QUANTILE_CONT(duration_seconds, 0.50), 2) AS median_duration_seconds,
    ROUND(QUANTILE_CONT(duration_seconds, 0.95), 2) AS p95_duration_seconds
FROM phase3.session_profile;

CREATE TABLE phase3.user_summary AS
WITH per_user AS (
    SELECT
        representative_user_id AS user_id,
        COUNT(*) AS sessions,
        SUM(event_count) AS events
    FROM phase3.session_profile
    WHERE distinct_users = 1
    GROUP BY representative_user_id
)
SELECT
    COUNT(*) AS users_in_single_user_sessions,
    COUNT(*) FILTER (WHERE sessions > 1) AS users_with_multiple_sessions,
    ROUND(100.0 * COUNT(*) FILTER (WHERE sessions > 1) / COUNT(*), 4) AS users_with_multiple_sessions_pct,
    ROUND(QUANTILE_CONT(sessions, 0.50), 2) AS median_sessions_per_user,
    ROUND(QUANTILE_CONT(sessions, 0.95), 2) AS p95_sessions_per_user,
    ROUND(QUANTILE_CONT(events, 0.50), 2) AS median_events_per_user,
    ROUND(QUANTILE_CONT(events, 0.95), 2) AS p95_events_per_user
FROM per_user;

CREATE TABLE phase3.duplicate_summary AS
WITH duplicate_groups AS (
    SELECT
        event_time, event_type, product_id, category_id, category_code,
        brand, price, user_id, user_session, COUNT(*) AS occurrences
    FROM fact_events
    GROUP BY ALL
    HAVING COUNT(*) > 1
)
SELECT
    COUNT(*) AS exact_duplicate_groups,
    COALESCE(SUM(occurrences), 0) AS rows_in_duplicate_groups,
    COALESCE(SUM(occurrences - 1), 0) AS excess_duplicate_rows,
    ROUND(100.0 * COALESCE(SUM(occurrences - 1), 0)
          / (SELECT COUNT(*) FROM fact_events), 6) AS excess_duplicate_row_pct,
    MAX(occurrences) AS max_group_occurrences
FROM duplicate_groups;

CREATE TABLE phase3.duplicate_by_event_type AS
WITH duplicate_groups AS (
    SELECT
        event_type, event_time, product_id, category_id, category_code,
        brand, price, user_id, user_session, COUNT(*) AS occurrences
    FROM fact_events
    GROUP BY ALL
    HAVING COUNT(*) > 1
)
SELECT
    event_type,
    SUM(occurrences - 1) AS excess_duplicate_rows,
    ROUND(100.0 * SUM(occurrences - 1)
          / (SELECT COUNT(*) FROM fact_events f WHERE f.event_type = duplicate_groups.event_type), 5)
          AS excess_duplicate_pct_within_event_type
FROM duplicate_groups
GROUP BY event_type
ORDER BY excess_duplicate_rows DESC;

CREATE TABLE phase3.sequence_anomalies AS
WITH metrics AS (
    SELECT
        COUNT(*) AS all_sessions,
        COUNT(*) FILTER (WHERE cart_events > 0) AS cart_sessions,
        COUNT(*) FILTER (WHERE purchase_events > 0) AS purchase_sessions,
        COUNT(*) FILTER (WHERE remove_events > 0) AS remove_sessions,
        COUNT(*) FILTER (
            WHERE cart_events > 0
              AND NOT (first_view_time IS NOT NULL AND first_view_time < last_cart_time)
        ) AS cart_without_strictly_earlier_view,
        COUNT(*) FILTER (
            WHERE purchase_events > 0
              AND NOT (first_cart_time IS NOT NULL AND first_cart_time < last_purchase_time)
        ) AS purchase_without_cart_before_any_purchase,
        COUNT(*) FILTER (
            WHERE purchase_events > 0
              AND NOT (first_cart_time IS NOT NULL AND first_cart_time < first_purchase_time)
        ) AS purchase_without_cart_before_first_purchase,
        COUNT(*) FILTER (
            WHERE purchase_events > 0
              AND NOT (first_view_time IS NOT NULL AND first_view_time < last_purchase_time)
        ) AS purchase_without_strictly_earlier_view,
        COUNT(*) FILTER (
            WHERE remove_events > 0
              AND NOT (first_cart_time IS NOT NULL AND first_cart_time < last_remove_time)
        ) AS remove_without_strictly_earlier_cart,
        COUNT(*) FILTER (WHERE first_view_time IS NOT NULL AND first_view_time = first_cart_time) AS tied_first_view_cart,
        COUNT(*) FILTER (WHERE first_cart_time IS NOT NULL AND first_cart_time = first_purchase_time) AS tied_first_cart_purchase
    FROM phase3.session_profile
)
SELECT check_name, eligible_sessions, failing_sessions,
       ROUND(100.0 * failing_sessions / NULLIF(eligible_sessions, 0), 4) AS failing_pct
FROM metrics,
LATERAL (VALUES
    ('cart_without_strictly_earlier_view', cart_sessions, cart_without_strictly_earlier_view),
    ('purchase_without_cart_before_any_purchase', purchase_sessions, purchase_without_cart_before_any_purchase),
    ('purchase_without_cart_before_first_purchase', purchase_sessions, purchase_without_cart_before_first_purchase),
    ('purchase_without_strictly_earlier_view', purchase_sessions, purchase_without_strictly_earlier_view),
    ('remove_without_strictly_earlier_cart', remove_sessions, remove_without_strictly_earlier_cart),
    ('tied_first_view_cart_timestamp', cart_sessions, tied_first_view_cart),
    ('tied_first_cart_purchase_timestamp', purchase_sessions, tied_first_cart_purchase)
) AS v(check_name, eligible_sessions, failing_sessions)
ORDER BY check_name;
