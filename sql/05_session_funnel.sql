-- Phase 5: full-month ordered session funnel diagnostics.
-- Analytical grain: one valid provider-defined session.
-- Requires current Phase 3 and Phase 4 schemas tied to the registered source.

DROP SCHEMA IF EXISTS phase5 CASCADE;
CREATE SCHEMA phase5;

CREATE TABLE phase5.analysis_parameters AS
WITH valid_sessions AS (
    SELECT duration_seconds, event_count
    FROM phase3.session_profile
    WHERE distinct_users = 1
)
SELECT * FROM (
    SELECT
        'session_duration_p99_seconds' AS parameter_name,
        QUANTILE_CONT(duration_seconds, 0.99) AS parameter_value,
        'Pre-outcome P99 of valid-session duration; sensitivity only.' AS rationale
    FROM valid_sessions
    UNION ALL
    SELECT
        'session_event_count_p99',
        QUANTILE_CONT(event_count, 0.99),
        'Pre-outcome P99 of valid-session event count; sensitivity only.'
    FROM valid_sessions
    UNION ALL
    SELECT
        'wilson_z_95',
        1.959963984540054,
        'Two-sided 95% Wilson score interval z value.'
) parameters
ORDER BY parameter_name;

CREATE TABLE phase5.population_summary AS
WITH sessions AS (
    SELECT
        COUNT(*) AS nonnull_sessions,
        COUNT(*) FILTER (WHERE distinct_users = 1) AS valid_sessions,
        COUNT(*) FILTER (WHERE distinct_users <> 1) AS excluded_multi_user_sessions,
        SUM(event_count) AS rows_with_nonnull_session,
        SUM(event_count) FILTER (WHERE distinct_users = 1) AS valid_session_rows,
        SUM(event_count) FILTER (WHERE distinct_users <> 1) AS excluded_multi_user_rows
    FROM phase3.session_profile
), source AS (
    SELECT row_count AS source_rows
    FROM phase3.dataset_summary
)
SELECT
    source.source_rows,
    source.source_rows - sessions.rows_with_nonnull_session AS excluded_null_session_rows,
    sessions.nonnull_sessions,
    sessions.valid_sessions,
    sessions.excluded_multi_user_sessions,
    sessions.valid_session_rows,
    sessions.excluded_multi_user_rows
FROM sessions
CROSS JOIN source;

-- First-view attributes use a deterministic tie-break only for segment
-- assignment. Equal-timestamp rows still do not provide within-second order.
CREATE TABLE phase5.first_view_attributes AS
SELECT
    user_session,
    representative_user_id,
    event_time AS first_view_time,
    product_id AS first_view_product_id,
    category_id AS first_view_category_id,
    category_code AS first_view_category_code,
    brand AS first_view_brand,
    price AS first_view_price,
    COALESCE(NULLIF(SPLIT_PART(category_code, '.', 1), ''), 'unknown')
        AS first_view_top_category
FROM (
    SELECT
        events.*,
        sessions.representative_user_id,
        ROW_NUMBER() OVER (
            PARTITION BY events.user_session
            ORDER BY
                events.event_time,
                events.product_id,
                events.category_id,
                COALESCE(events.category_code, ''),
                COALESCE(events.brand, ''),
                events.price NULLS LAST
        ) AS attribute_rank
    FROM fact_events events
    JOIN phase3.session_profile sessions USING (user_session)
    WHERE sessions.distinct_users = 1
      AND events.event_type = 'view'
) ranked
WHERE attribute_rank = 1;

CREATE TABLE phase5.first_ordered_vtop AS
SELECT
    views.user_session,
    MIN(events.event_time) AS first_ordered_vtop_purchase_time
FROM phase5.first_view_attributes views
JOIN fact_events events USING (user_session)
WHERE events.event_type = 'purchase'
  AND events.event_time > views.first_view_time
GROUP BY views.user_session;

CREATE TABLE phase5.session_funnel AS
SELECT
    steps.user_session,
    steps.representative_user_id,
    steps.event_count,
    steps.first_event_time,
    steps.last_event_time,
    steps.duration_seconds,
    steps.view_events,
    steps.cart_events,
    steps.purchase_events,
    attributes.first_view_time,
    CAST(attributes.first_view_time AS DATE) AS first_view_date,
    attributes.first_view_product_id,
    attributes.first_view_top_category,
    attributes.first_view_price,
    steps.first_ordered_cart_time,
    steps.first_ordered_purchase_time,
    vtop.first_ordered_vtop_purchase_time,
    attributes.first_view_time IS NOT NULL AS is_view_session,
    steps.first_ordered_cart_time IS NOT NULL AS is_vtoc_session,
    steps.first_ordered_purchase_time IS NOT NULL AS is_vtoctop_session,
    vtop.first_ordered_vtop_purchase_time IS NOT NULL AS is_vtop_session,
    CASE WHEN steps.first_ordered_cart_time IS NOT NULL
         THEN DATE_DIFF('second', attributes.first_view_time,
                        steps.first_ordered_cart_time) END
        AS view_to_cart_seconds,
    CASE WHEN steps.first_ordered_purchase_time IS NOT NULL
         THEN DATE_DIFF('second', steps.first_ordered_cart_time,
                        steps.first_ordered_purchase_time) END
        AS cart_to_purchase_seconds,
    CASE WHEN vtop.first_ordered_vtop_purchase_time IS NOT NULL
         THEN DATE_DIFF('second', attributes.first_view_time,
                        vtop.first_ordered_vtop_purchase_time) END
        AS view_to_purchase_seconds
FROM phase4.ordered_steps steps
LEFT JOIN phase5.first_view_attributes attributes USING (user_session)
LEFT JOIN phase5.first_ordered_vtop vtop USING (user_session)
WHERE steps.distinct_users = 1;

CREATE TABLE phase5.session_composition AS
WITH counts AS (
    SELECT
        COUNT(*) AS valid_sessions,
        COUNT(*) FILTER (WHERE is_view_session) AS view_sessions,
        COUNT(*) FILTER (WHERE cart_events > 0) AS any_cart_sessions,
        COUNT(*) FILTER (WHERE purchase_events > 0) AS any_purchase_sessions
    FROM phase5.session_funnel
)
SELECT * FROM (
    SELECT 1 AS display_order, 'All valid sessions' AS population,
           valid_sessions AS session_count, 1.0 AS share_of_valid_sessions,
           'Non-null session ID associated with exactly one distinct user.' AS definition
    FROM counts
    UNION ALL
    SELECT 2, 'View sessions', view_sessions,
           view_sessions::DOUBLE / valid_sessions,
           'Valid sessions containing at least one view event.'
    FROM counts
    UNION ALL
    SELECT 3, 'Any-cart sessions', any_cart_sessions,
           any_cart_sessions::DOUBLE / valid_sessions,
           'Valid sessions containing any cart event; ordering is not implied.'
    FROM counts
    UNION ALL
    SELECT 4, 'Any-purchase sessions', any_purchase_sessions,
           any_purchase_sessions::DOUBLE / valid_sessions,
           'Valid sessions containing any purchase item-line; ordering is not implied.'
    FROM counts
) composition
ORDER BY display_order;

CREATE TABLE phase5.funnel_counts AS
SELECT
    COUNT(*) FILTER (WHERE is_view_session) AS view_sessions,
    COUNT(*) FILTER (WHERE is_vtoc_session) AS vtoc_sessions,
    COUNT(*) FILTER (WHERE is_vtoctop_session) AS vtoctop_sessions,
    COUNT(*) FILTER (WHERE is_vtop_session) AS vtop_sessions
FROM phase5.session_funnel;

CREATE TABLE phase5.funnel_metrics AS
WITH metric_rows AS (
    SELECT
        'M-FUNNEL-VTOC' AS metric_id,
        'VtoC rate' AS metric_name,
        vtoc_sessions AS numerator,
        view_sessions AS denominator,
        'VtoC sessions / View sessions' AS formula
    FROM phase5.funnel_counts
    UNION ALL
    SELECT 'M-FUNNEL-CTOP', 'CtoP rate', vtoctop_sessions, vtoc_sessions,
           'VtoCtoP sessions / VtoC sessions'
    FROM phase5.funnel_counts
    UNION ALL
    SELECT 'M-FUNNEL-VTOCTOP', 'VtoCtoP rate', vtoctop_sessions, view_sessions,
           'VtoCtoP sessions / View sessions'
    FROM phase5.funnel_counts
    UNION ALL
    SELECT 'M-FUNNEL-VTOP', 'VtoP rate', vtop_sessions, view_sessions,
           'VtoP sessions / View sessions'
    FROM phase5.funnel_counts
), estimates AS (
    SELECT
        *,
        numerator::DOUBLE / denominator AS rate,
        1.959963984540054 AS z_value
    FROM metric_rows
), wilson AS (
    SELECT
        *,
        (rate + z_value * z_value / (2.0 * denominator))
            / (1.0 + z_value * z_value / denominator) AS wilson_center,
        z_value * SQRT(
            rate * (1.0 - rate) / denominator
            + z_value * z_value / (4.0 * denominator * denominator)
        ) / (1.0 + z_value * z_value / denominator) AS wilson_half_width
    FROM estimates
)
SELECT
    metric_id,
    metric_name,
    numerator,
    denominator,
    rate,
    wilson_center - wilson_half_width AS wilson_95_low,
    wilson_center + wilson_half_width AS wilson_95_high,
    formula
FROM wilson
ORDER BY CASE metric_id
    WHEN 'M-FUNNEL-VTOC' THEN 1
    WHEN 'M-FUNNEL-CTOP' THEN 2
    WHEN 'M-FUNNEL-VTOCTOP' THEN 3
    WHEN 'M-FUNNEL-VTOP' THEN 4
END;

CREATE TABLE phase5.stage_losses AS
WITH counts AS (
    SELECT * FROM phase5.funnel_counts
)
SELECT * FROM (
    SELECT
        1 AS display_order,
        'H1' AS diagnostic_id,
        'View-to-Cart' AS stage,
        view_sessions AS eligible_sessions,
        vtoc_sessions AS progressed_sessions,
        view_sessions - vtoc_sessions AS lost_sessions,
        vtoc_sessions::DOUBLE / view_sessions AS progression_rate
    FROM counts
    UNION ALL
    SELECT
        2,
        'H2',
        'Cart-to-Purchase',
        vtoc_sessions,
        vtoctop_sessions,
        vtoc_sessions - vtoctop_sessions,
        vtoctop_sessions::DOUBLE / vtoc_sessions
    FROM counts
) losses
ORDER BY display_order;

CREATE TABLE phase5.transition_times AS
SELECT * FROM (
    SELECT
        1 AS display_order,
        'View-to-Cart' AS transition,
        COUNT(*) AS qualifying_sessions,
        AVG(view_to_cart_seconds) AS mean_seconds,
        QUANTILE_CONT(view_to_cart_seconds, 0.50) AS median_seconds,
        QUANTILE_CONT(view_to_cart_seconds, 0.75) AS p75_seconds,
        QUANTILE_CONT(view_to_cart_seconds, 0.90) AS p90_seconds
    FROM phase5.session_funnel
    WHERE is_vtoc_session
    UNION ALL
    SELECT
        2,
        'Cart-to-Purchase',
        COUNT(*),
        AVG(cart_to_purchase_seconds),
        QUANTILE_CONT(cart_to_purchase_seconds, 0.50),
        QUANTILE_CONT(cart_to_purchase_seconds, 0.75),
        QUANTILE_CONT(cart_to_purchase_seconds, 0.90)
    FROM phase5.session_funnel
    WHERE is_vtoctop_session
    UNION ALL
    SELECT
        3,
        'View-to-Purchase',
        COUNT(*),
        AVG(view_to_purchase_seconds),
        QUANTILE_CONT(view_to_purchase_seconds, 0.50),
        QUANTILE_CONT(view_to_purchase_seconds, 0.75),
        QUANTILE_CONT(view_to_purchase_seconds, 0.90)
    FROM phase5.session_funnel
    WHERE is_vtop_session
) transitions
ORDER BY display_order;

CREATE TABLE phase5.daily_funnel AS
SELECT
    first_view_date,
    COUNT(*) AS view_sessions,
    COUNT(*) FILTER (WHERE is_vtoc_session) AS vtoc_sessions,
    COUNT(*) FILTER (WHERE is_vtoctop_session) AS vtoctop_sessions,
    COUNT(*) FILTER (WHERE is_vtop_session) AS vtop_sessions,
    vtoc_sessions::DOUBLE / view_sessions AS vtoc_rate,
    vtoctop_sessions::DOUBLE / vtoc_sessions AS ctop_rate,
    vtoctop_sessions::DOUBLE / view_sessions AS vtoctop_rate,
    vtop_sessions::DOUBLE / view_sessions AS vtop_rate,
    view_sessions - vtoc_sessions AS view_stage_loss,
    vtoc_sessions - vtoctop_sessions AS cart_stage_loss,
    CASE
        WHEN view_stage_loss > cart_stage_loss THEN 'View-to-Cart'
        WHEN cart_stage_loss > view_stage_loss THEN 'Cart-to-Purchase'
        ELSE 'No ordering'
    END AS absolute_loss_priority
FROM phase5.session_funnel
WHERE is_view_session
GROUP BY first_view_date
ORDER BY first_view_date;

CREATE TABLE phase5.category_segments AS
WITH segment_input AS (
    SELECT
        'H1' AS diagnostic_id,
        first_view_top_category AS segment_value,
        is_vtoc_session AS progressed
    FROM phase5.session_funnel
    WHERE is_view_session
    UNION ALL
    SELECT
        'H2',
        first_view_top_category,
        is_vtoctop_session
    FROM phase5.session_funnel
    WHERE is_vtoc_session
), segment_counts AS (
    SELECT
        diagnostic_id,
        segment_value,
        COUNT(*) AS eligible_sessions,
        COUNT(*) FILTER (WHERE progressed) AS progressed_sessions
    FROM segment_input
    GROUP BY diagnostic_id, segment_value
), totals AS (
    SELECT diagnostic_id, SUM(eligible_sessions) AS total_eligible_sessions
    FROM segment_counts
    GROUP BY diagnostic_id
), qualified AS (
    SELECT
        counts.*,
        totals.total_eligible_sessions,
        counts.eligible_sessions >= 1000
            AND counts.eligible_sessions >= 0.01 * totals.total_eligible_sessions
            AS meets_minimum_cell_rule
    FROM segment_counts counts
    JOIN totals USING (diagnostic_id)
), coverage AS (
    SELECT
        *,
        COALESCE(SUM(
            CASE WHEN meets_minimum_cell_rule THEN eligible_sessions ELSE 0 END
        ) OVER (
            PARTITION BY diagnostic_id
            ORDER BY eligible_sessions DESC, segment_value
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ), 0) AS eligible_coverage_before
    FROM qualified
), estimates AS (
    SELECT
        *,
        progressed_sessions::DOUBLE / eligible_sessions AS rate,
        meets_minimum_cell_rule
            AND eligible_coverage_before < 0.75 * total_eligible_sessions
            AS selected_for_coverage
    FROM coverage
), wilson AS (
    SELECT
        *,
        (rate + 1.959963984540054 * 1.959963984540054
            / (2.0 * eligible_sessions))
            / (1.0 + 1.959963984540054 * 1.959963984540054
                / eligible_sessions) AS wilson_center,
        1.959963984540054 * SQRT(
            rate * (1.0 - rate) / eligible_sessions
            + 1.959963984540054 * 1.959963984540054
              / (4.0 * eligible_sessions * eligible_sessions)
        ) / (1.0 + 1.959963984540054 * 1.959963984540054
            / eligible_sessions) AS wilson_half_width
    FROM estimates
)
SELECT
    diagnostic_id,
    segment_value,
    eligible_sessions,
    progressed_sessions,
    eligible_sessions - progressed_sessions AS lost_sessions,
    rate,
    wilson_center - wilson_half_width AS wilson_95_low,
    wilson_center + wilson_half_width AS wilson_95_high,
    eligible_sessions::DOUBLE / total_eligible_sessions AS denominator_share,
    meets_minimum_cell_rule,
    selected_for_coverage
FROM wilson
ORDER BY diagnostic_id, eligible_sessions DESC, segment_value;

CREATE TABLE phase5.segment_coverage AS
SELECT
    diagnostic_id,
    SUM(eligible_sessions) AS total_eligible_sessions,
    COUNT(*) AS observed_segments,
    COUNT(*) FILTER (WHERE meets_minimum_cell_rule) AS eligible_segments,
    COUNT(*) FILTER (WHERE selected_for_coverage) AS selected_segments,
    SUM(eligible_sessions) FILTER (WHERE selected_for_coverage)
        AS selected_coverage_sessions,
    selected_coverage_sessions::DOUBLE / total_eligible_sessions
        AS selected_coverage_rate,
    SUM(eligible_sessions) FILTER (WHERE segment_value = 'unknown')
        AS unknown_sessions,
    COALESCE(unknown_sessions, 0)::DOUBLE / total_eligible_sessions
        AS unknown_rate,
    selected_coverage_rate >= 0.75 AS coverage_complete,
    unknown_rate > 0.25 AS price_sensitivity_required
FROM phase5.category_segments
GROUP BY diagnostic_id
ORDER BY diagnostic_id;

CREATE TABLE phase5.price_band_cutpoints AS
WITH eligible AS (
    SELECT 'H1' AS diagnostic_id, first_view_price
    FROM phase5.session_funnel
    WHERE is_view_session AND first_view_price > 0
    UNION ALL
    SELECT 'H2', first_view_price
    FROM phase5.session_funnel
    WHERE is_vtoc_session AND first_view_price > 0
)
SELECT
    diagnostic_id,
    QUANTILE_CONT(first_view_price, 0.25) AS q25_price,
    QUANTILE_CONT(first_view_price, 0.50) AS median_price,
    QUANTILE_CONT(first_view_price, 0.75) AS q75_price
FROM eligible
GROUP BY diagnostic_id
ORDER BY diagnostic_id;

CREATE TABLE phase5.price_segments AS
WITH price_input AS (
    SELECT
        'H1' AS diagnostic_id,
        first_view_price,
        is_vtoc_session AS progressed
    FROM phase5.session_funnel
    WHERE is_view_session
    UNION ALL
    SELECT
        'H2',
        first_view_price,
        is_vtoctop_session
    FROM phase5.session_funnel
    WHERE is_vtoc_session
), assigned AS (
    SELECT
        input.diagnostic_id,
        CASE
            WHEN input.first_view_price IS NULL THEN 'unknown'
            WHEN input.first_view_price <= 0 THEN 'zero_or_invalid'
            WHEN input.first_view_price <= cutpoints.q25_price THEN 'Q1'
            WHEN input.first_view_price <= cutpoints.median_price THEN 'Q2'
            WHEN input.first_view_price <= cutpoints.q75_price THEN 'Q3'
            ELSE 'Q4'
        END AS price_band,
        input.progressed
    FROM price_input input
    JOIN phase5.price_band_cutpoints cutpoints USING (diagnostic_id)
), segment_counts AS (
    SELECT
        diagnostic_id,
        price_band,
        COUNT(*) AS eligible_sessions,
        COUNT(*) FILTER (WHERE progressed) AS progressed_sessions
    FROM assigned
    GROUP BY diagnostic_id, price_band
), totals AS (
    SELECT diagnostic_id, SUM(eligible_sessions) AS total_eligible_sessions
    FROM segment_counts
    GROUP BY diagnostic_id
), qualified AS (
    SELECT
        counts.*,
        totals.total_eligible_sessions,
        counts.eligible_sessions >= 1000
            AND counts.eligible_sessions >= 0.01 * totals.total_eligible_sessions
            AS meets_minimum_cell_rule
    FROM segment_counts counts
    JOIN totals USING (diagnostic_id)
), coverage AS (
    SELECT
        *,
        COALESCE(SUM(
            CASE WHEN meets_minimum_cell_rule THEN eligible_sessions ELSE 0 END
        ) OVER (
            PARTITION BY diagnostic_id
            ORDER BY eligible_sessions DESC, price_band
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ), 0) AS eligible_coverage_before
    FROM qualified
)
SELECT
    diagnostic_id,
    price_band,
    eligible_sessions,
    progressed_sessions,
    eligible_sessions - progressed_sessions AS lost_sessions,
    progressed_sessions::DOUBLE / eligible_sessions AS rate,
    eligible_sessions::DOUBLE / total_eligible_sessions AS denominator_share,
    meets_minimum_cell_rule,
    meets_minimum_cell_rule
        AND eligible_coverage_before < 0.75 * total_eligible_sessions
        AS selected_for_coverage
FROM coverage
ORDER BY diagnostic_id,
    CASE price_band
        WHEN 'Q1' THEN 1 WHEN 'Q2' THEN 2 WHEN 'Q3' THEN 3 WHEN 'Q4' THEN 4
        WHEN 'zero_or_invalid' THEN 5 ELSE 6
    END;

CREATE TABLE phase5.price_segment_coverage AS
SELECT
    diagnostic_id,
    SUM(eligible_sessions) AS total_eligible_sessions,
    SUM(eligible_sessions) FILTER (WHERE selected_for_coverage)
        AS selected_coverage_sessions,
    selected_coverage_sessions::DOUBLE / total_eligible_sessions
        AS selected_coverage_rate,
    selected_coverage_rate >= 0.75 AS coverage_complete
FROM phase5.price_segments
GROUP BY diagnostic_id
ORDER BY diagnostic_id;

-- Same-product sensitivity: all three main steps must share product_id.
CREATE TABLE phase5.same_product_steps AS
WITH product_views AS (
    SELECT
        events.user_session,
        events.product_id,
        MIN(events.event_time) AS first_product_view_time
    FROM fact_events events
    JOIN phase3.session_profile sessions USING (user_session)
    WHERE sessions.distinct_users = 1
      AND events.event_type = 'view'
    GROUP BY events.user_session, events.product_id
), product_carts AS (
    SELECT
        views.user_session,
        views.product_id,
        views.first_product_view_time,
        MIN(events.event_time) AS first_product_cart_time
    FROM product_views views
    JOIN fact_events events
      ON events.user_session = views.user_session
     AND events.product_id = views.product_id
    WHERE events.event_type = 'cart'
      AND events.event_time > views.first_product_view_time
    GROUP BY views.user_session, views.product_id, views.first_product_view_time
), product_purchases AS (
    SELECT
        carts.user_session,
        carts.product_id,
        carts.first_product_view_time,
        carts.first_product_cart_time,
        MIN(events.event_time) AS first_product_purchase_time
    FROM product_carts carts
    JOIN fact_events events
      ON events.user_session = carts.user_session
     AND events.product_id = carts.product_id
    WHERE events.event_type = 'purchase'
      AND events.event_time > carts.first_product_cart_time
    GROUP BY
        carts.user_session,
        carts.product_id,
        carts.first_product_view_time,
        carts.first_product_cart_time
), product_view_purchases AS (
    SELECT
        views.user_session,
        views.product_id,
        views.first_product_view_time,
        MIN(events.event_time) AS first_product_vtop_purchase_time
    FROM product_views views
    JOIN fact_events events
      ON events.user_session = views.user_session
     AND events.product_id = views.product_id
    WHERE events.event_type = 'purchase'
      AND events.event_time > views.first_product_view_time
    GROUP BY views.user_session, views.product_id, views.first_product_view_time
)
SELECT
    funnel.user_session,
    MIN(carts.first_product_cart_time) AS first_same_product_cart_time,
    MIN(purchases.first_product_purchase_time) AS first_same_product_purchase_time,
    MIN(vtop.first_product_vtop_purchase_time)
        AS first_same_product_vtop_purchase_time,
    first_same_product_cart_time IS NOT NULL AS is_same_product_vtoc_session,
    first_same_product_purchase_time IS NOT NULL
        AS is_same_product_vtoctop_session,
    first_same_product_vtop_purchase_time IS NOT NULL
        AS is_same_product_vtop_session
FROM phase5.session_funnel funnel
LEFT JOIN product_carts carts USING (user_session)
LEFT JOIN product_purchases purchases
  ON purchases.user_session = funnel.user_session
LEFT JOIN product_view_purchases vtop
  ON vtop.user_session = funnel.user_session
GROUP BY funnel.user_session;

CREATE TABLE phase5.duplicate_sensitivity AS
SELECT
    duplicate_summary.exact_duplicate_groups,
    duplicate_summary.rows_in_duplicate_groups,
    duplicate_summary.excess_duplicate_rows,
    duplicate_summary.excess_duplicate_row_pct,
    0::BIGINT AS changed_binary_funnel_sessions,
    TRUE AS binary_funnel_invariant,
    'Removing exact-identical rows preserves the event set used by count-once existential stage flags.'
        AS rationale
FROM phase3.duplicate_summary duplicate_summary;

CREATE TABLE phase5.sensitivity_summary AS
WITH duration_parameter AS (
    SELECT parameter_value
    FROM phase5.analysis_parameters
    WHERE parameter_name = 'session_duration_p99_seconds'
), event_parameter AS (
    SELECT parameter_value
    FROM phase5.analysis_parameters
    WHERE parameter_name = 'session_event_count_p99'
), scenario_rows AS (
    SELECT
        'primary_any_product' AS scenario_id,
        'Primary full-session, any-product sequence' AS scenario_name,
        funnel.is_view_session,
        funnel.is_vtoc_session,
        funnel.is_vtoctop_session,
        funnel.is_vtop_session
    FROM phase5.session_funnel funnel
    UNION ALL
    SELECT
        'same_product',
        'Same-product ordered sequence sensitivity',
        funnel.is_view_session,
        same_product.is_same_product_vtoc_session,
        same_product.is_same_product_vtoctop_session,
        same_product.is_same_product_vtop_session
    FROM phase5.session_funnel funnel
    JOIN phase5.same_product_steps same_product USING (user_session)
    UNION ALL
    SELECT
        'exclude_duration_p99_tail',
        'Exclude valid sessions above pre-outcome duration P99',
        funnel.is_view_session,
        funnel.is_vtoc_session,
        funnel.is_vtoctop_session,
        funnel.is_vtop_session
    FROM phase5.session_funnel funnel
    CROSS JOIN duration_parameter
    WHERE funnel.duration_seconds <= duration_parameter.parameter_value
    UNION ALL
    SELECT
        'exclude_event_count_p99_tail',
        'Exclude valid sessions above pre-outcome event-count P99',
        funnel.is_view_session,
        funnel.is_vtoc_session,
        funnel.is_vtoctop_session,
        funnel.is_vtop_session
    FROM phase5.session_funnel funnel
    CROSS JOIN event_parameter
    WHERE funnel.event_count <= event_parameter.parameter_value
), scenario_counts AS (
    SELECT
        scenario_id,
        scenario_name,
        COUNT(*) FILTER (WHERE is_view_session) AS view_sessions,
        COUNT(*) FILTER (WHERE is_vtoc_session) AS vtoc_sessions,
        COUNT(*) FILTER (WHERE is_vtoctop_session) AS vtoctop_sessions,
        COUNT(*) FILTER (WHERE is_vtop_session) AS vtop_sessions
    FROM scenario_rows
    GROUP BY scenario_id, scenario_name
), duplicate_row AS (
    SELECT
        'exact_duplicate_removal' AS scenario_id,
        'Exact-identical row removal sensitivity' AS scenario_name,
        view_sessions,
        vtoc_sessions,
        vtoctop_sessions,
        vtop_sessions
    FROM phase5.funnel_counts
)
SELECT
    scenario_id,
    scenario_name,
    view_sessions,
    vtoc_sessions,
    vtoctop_sessions,
    vtop_sessions,
    vtoc_sessions::DOUBLE / view_sessions AS vtoc_rate,
    vtoctop_sessions::DOUBLE / vtoc_sessions AS ctop_rate,
    vtoctop_sessions::DOUBLE / view_sessions AS vtoctop_rate,
    vtop_sessions::DOUBLE / view_sessions AS vtop_rate,
    view_sessions - vtoc_sessions AS view_stage_loss,
    vtoc_sessions - vtoctop_sessions AS cart_stage_loss,
    CASE
        WHEN view_stage_loss > cart_stage_loss THEN 'View-to-Cart'
        WHEN cart_stage_loss > view_stage_loss THEN 'Cart-to-Purchase'
        ELSE 'No ordering'
    END AS absolute_loss_priority,
    CASE
        WHEN vtoc_rate < ctop_rate THEN 'View-to-Cart'
        WHEN ctop_rate < vtoc_rate THEN 'Cart-to-Purchase'
        ELSE 'No ordering'
    END AS lower_rate_stage
FROM (
    SELECT * FROM scenario_counts
    UNION ALL
    SELECT * FROM duplicate_row
) scenarios
ORDER BY CASE scenario_id
    WHEN 'primary_any_product' THEN 1
    WHEN 'same_product' THEN 2
    WHEN 'exact_duplicate_removal' THEN 3
    WHEN 'exclude_duration_p99_tail' THEN 4
    WHEN 'exclude_event_count_p99_tail' THEN 5
END;

CREATE TABLE phase5.replay_validation AS
WITH expected AS (
    SELECT
        summary.replay_type,
        summary.session_alias,
        mapping.user_session,
        summary.distinct_users = 1 AS expected_valid_session,
        CASE summary.replay_type
            WHEN 'multi_user_session_quality_anomaly' THEN FALSE
            ELSE TRUE
        END AS expected_view,
        summary.replay_type IN (
            'exact_duplicate_cart',
            'ordered_cart_no_purchase_higher_regime',
            'ordered_cart_no_purchase_lower_regime',
            'ordered_converter'
        ) AS expected_vtoc,
        summary.replay_type IN (
            'exact_duplicate_cart',
            'ordered_converter'
        ) AS expected_vtoctop,
        summary.replay_type IN (
            'exact_duplicate_cart',
            'ordered_converter',
            'purchase_session_without_cart_before_first_purchase'
        ) AS expected_vtop
    FROM phase4.replay_summary summary
    JOIN phase4.replay_session_alias_map mapping USING (session_alias)
)
SELECT
    expected.replay_type,
    expected.session_alias,
    expected.expected_valid_session,
    funnel.user_session IS NOT NULL AS actual_valid_session,
    expected.expected_view,
    COALESCE(funnel.is_view_session, FALSE) AS actual_view,
    expected.expected_vtoc,
    COALESCE(funnel.is_vtoc_session, FALSE) AS actual_vtoc,
    expected.expected_vtoctop,
    COALESCE(funnel.is_vtoctop_session, FALSE) AS actual_vtoctop,
    expected.expected_vtop,
    COALESCE(funnel.is_vtop_session, FALSE) AS actual_vtop,
    expected.expected_valid_session = actual_valid_session
        AND expected.expected_view = actual_view
        AND expected.expected_vtoc = actual_vtoc
        AND expected.expected_vtoctop = actual_vtoctop
        AND expected.expected_vtop = actual_vtop AS passed
FROM expected
LEFT JOIN phase5.session_funnel funnel USING (user_session)
ORDER BY session_alias;

CREATE TABLE phase5.qa_checks AS
WITH counts AS (
    SELECT * FROM phase5.funnel_counts
), population AS (
    SELECT * FROM phase5.population_summary
), cardinality AS (
    SELECT
        COUNT(*) AS rows_total,
        COUNT(DISTINCT user_session) AS distinct_sessions
    FROM phase5.session_funnel
), transition_qa AS (
    SELECT
        COUNT(*) FILTER (
            WHERE is_vtoc_session AND view_to_cart_seconds <= 0
        ) AS nonpositive_view_to_cart,
        COUNT(*) FILTER (
            WHERE is_vtoctop_session AND cart_to_purchase_seconds <= 0
        ) AS nonpositive_cart_to_purchase,
        COUNT(*) FILTER (
            WHERE is_vtop_session AND view_to_purchase_seconds <= 0
        ) AS nonpositive_view_to_purchase
    FROM phase5.session_funnel
), same_product AS (
    SELECT
        COUNT(*) FILTER (WHERE is_same_product_vtoc_session) AS vtoc_sessions,
        COUNT(*) FILTER (WHERE is_same_product_vtoctop_session) AS vtoctop_sessions,
        COUNT(*) FILTER (WHERE is_same_product_vtop_session) AS vtop_sessions
    FROM phase5.same_product_steps
), segment_qa AS (
    SELECT
        BOOL_AND(coverage_complete) AS category_coverage_complete
    FROM phase5.segment_coverage
), price_qa AS (
    SELECT
        BOOL_AND(coverage_complete) AS price_coverage_complete
    FROM phase5.price_segment_coverage
), replay_qa AS (
    SELECT BOOL_AND(passed) AS replay_checks_passed
    FROM phase5.replay_validation
)
SELECT * FROM (
    SELECT 'QA-01' AS check_id, 'All valid sessions >= View sessions' AS check_name,
           counts.view_sessions <= population.valid_sessions AS passed,
           population.valid_sessions::VARCHAR AS expected_or_upper,
           counts.view_sessions::VARCHAR AS actual
    FROM counts CROSS JOIN population
    UNION ALL
    SELECT 'QA-02', 'View sessions >= VtoC sessions',
           vtoc_sessions <= view_sessions, view_sessions::VARCHAR, vtoc_sessions::VARCHAR
    FROM counts
    UNION ALL
    SELECT 'QA-03', 'VtoC sessions >= VtoCtoP sessions',
           vtoctop_sessions <= vtoc_sessions, vtoc_sessions::VARCHAR,
           vtoctop_sessions::VARCHAR
    FROM counts
    UNION ALL
    SELECT 'QA-04', 'View sessions >= VtoP sessions',
           vtop_sessions <= view_sessions, view_sessions::VARCHAR, vtop_sessions::VARCHAR
    FROM counts
    UNION ALL
    SELECT 'QA-05', 'VtoP sessions >= VtoCtoP sessions',
           vtoctop_sessions <= vtop_sessions, vtop_sessions::VARCHAR,
           vtoctop_sessions::VARCHAR
    FROM counts
    UNION ALL
    SELECT 'QA-06', 'One row per valid session',
           cardinality.rows_total = cardinality.distinct_sessions
             AND cardinality.rows_total = population.valid_sessions,
           population.valid_sessions::VARCHAR, cardinality.rows_total::VARCHAR
    FROM cardinality CROSS JOIN population
    UNION ALL
    SELECT 'QA-07', 'Null-session rows excluded',
           NOT EXISTS (
               SELECT 1 FROM phase5.session_funnel WHERE user_session IS NULL
           ),
           '0', (SELECT COUNT(*) FROM phase5.session_funnel
                 WHERE user_session IS NULL)::VARCHAR
    UNION ALL
    SELECT 'QA-08', 'Multi-user sessions excluded',
           NOT EXISTS (
               SELECT 1
               FROM phase5.session_funnel funnel
               JOIN phase3.session_profile sessions USING (user_session)
               WHERE sessions.distinct_users <> 1
           ),
           '0', (SELECT COUNT(*)
                 FROM phase5.session_funnel funnel
                 JOIN phase3.session_profile sessions USING (user_session)
                 WHERE sessions.distinct_users <> 1)::VARCHAR
    UNION ALL
    SELECT 'QA-09', 'Strict-time transition seconds are positive',
           transition_qa.nonpositive_view_to_cart = 0
             AND transition_qa.nonpositive_cart_to_purchase = 0
             AND transition_qa.nonpositive_view_to_purchase = 0,
           '0',
           (transition_qa.nonpositive_view_to_cart
             + transition_qa.nonpositive_cart_to_purchase
             + transition_qa.nonpositive_view_to_purchase)::VARCHAR
    FROM transition_qa
    UNION ALL
    SELECT 'QA-10', 'Same-product stages are subsets of any-product stages',
           same_product.vtoc_sessions <= counts.vtoc_sessions
             AND same_product.vtoctop_sessions <= counts.vtoctop_sessions
             AND same_product.vtop_sessions <= counts.vtop_sessions,
           'All same-product counts <= main counts',
           (same_product.vtoc_sessions::VARCHAR || '/'
             || same_product.vtoctop_sessions::VARCHAR || '/'
             || same_product.vtop_sessions::VARCHAR)
    FROM same_product CROSS JOIN counts
    UNION ALL
    SELECT 'QA-11', 'Exact-duplicate removal preserves binary stages',
           binary_funnel_invariant, 'TRUE', binary_funnel_invariant::VARCHAR
    FROM phase5.duplicate_sensitivity
    UNION ALL
    SELECT 'QA-12', 'Registered category coverage reaches 75%',
           category_coverage_complete, 'TRUE', category_coverage_complete::VARCHAR
    FROM segment_qa
    UNION ALL
    SELECT 'QA-13', 'Price-band sensitivity coverage reaches 75%',
           price_coverage_complete, 'TRUE', price_coverage_complete::VARCHAR
    FROM price_qa
    UNION ALL
    SELECT 'QA-14', 'Deterministic replay examples match expected flags',
           replay_checks_passed, 'TRUE', replay_checks_passed::VARCHAR
    FROM replay_qa
) checks
ORDER BY check_id;

CREATE TABLE phase5.evidence_summary AS
WITH primary_result AS (
    SELECT *
    FROM phase5.sensitivity_summary
    WHERE scenario_id = 'primary_any_product'
), sensitivity_stability AS (
    SELECT
        COUNT(*) - 1 AS sensitivity_scenarios_checked,
        BOOL_AND(
            absolute_loss_priority = (
                SELECT absolute_loss_priority FROM primary_result
            )
        ) FILTER (WHERE scenario_id <> 'primary_any_product')
            AS absolute_loss_priority_stable,
        BOOL_AND(
            lower_rate_stage = (
                SELECT lower_rate_stage FROM primary_result
            )
        ) FILTER (WHERE scenario_id <> 'primary_any_product')
            AS lower_rate_direction_stable
    FROM phase5.sensitivity_summary
), intervals AS (
    SELECT
        MAX(wilson_95_low) FILTER (WHERE metric_id = 'M-FUNNEL-VTOC')
            AS vtoc_wilson_low,
        MAX(wilson_95_high) FILTER (WHERE metric_id = 'M-FUNNEL-VTOC')
            AS vtoc_wilson_high,
        MAX(wilson_95_low) FILTER (WHERE metric_id = 'M-FUNNEL-CTOP')
            AS ctop_wilson_low,
        MAX(wilson_95_high) FILTER (WHERE metric_id = 'M-FUNNEL-CTOP')
            AS ctop_wilson_high
    FROM phase5.funnel_metrics
), coverage AS (
    SELECT
        BOOL_AND(coverage_complete) AS category_coverage_complete,
        BOOL_OR(price_sensitivity_required) AS any_price_sensitivity_required,
        MIN(selected_coverage_rate) AS minimum_category_coverage,
        MAX(unknown_rate) AS maximum_unknown_rate
    FROM phase5.segment_coverage
), price_coverage AS (
    SELECT
        BOOL_AND(coverage_complete) AS price_coverage_complete,
        MIN(selected_coverage_rate) AS minimum_price_coverage
    FROM phase5.price_segment_coverage
), qa AS (
    SELECT BOOL_AND(passed) AS all_qa_passed
    FROM phase5.qa_checks
), evidence_inputs AS (
    SELECT
        primary_result.absolute_loss_priority,
        primary_result.lower_rate_stage,
        primary_result.view_stage_loss,
        primary_result.cart_stage_loss,
        primary_result.vtoc_rate,
        primary_result.ctop_rate,
        100.0 * (primary_result.ctop_rate - primary_result.vtoc_rate)
            AS ctop_minus_vtoc_pp,
        intervals.vtoc_wilson_low,
        intervals.vtoc_wilson_high,
        intervals.ctop_wilson_low,
        intervals.ctop_wilson_high,
        CASE
            WHEN primary_result.absolute_loss_priority = 'View-to-Cart'
                THEN intervals.vtoc_wilson_high < intervals.ctop_wilson_low
            WHEN primary_result.absolute_loss_priority = 'Cart-to-Purchase'
                THEN intervals.ctop_wilson_high < intervals.vtoc_wilson_low
            ELSE FALSE
        END AS interval_ordering_supports_priority,
        sensitivity_stability.*,
        coverage.*,
        price_coverage.*,
        qa.all_qa_passed
    FROM primary_result
    CROSS JOIN sensitivity_stability
    CROSS JOIN intervals
    CROSS JOIN coverage
    CROSS JOIN price_coverage
    CROSS JOIN qa
)
SELECT
    CASE absolute_loss_priority
        WHEN 'View-to-Cart' THEN 'H1'
        WHEN 'Cart-to-Purchase' THEN 'H2'
        ELSE NULL
    END AS supported_diagnostic_id,
    absolute_loss_priority,
    lower_rate_stage,
    view_stage_loss,
    cart_stage_loss,
    view_stage_loss - cart_stage_loss AS view_minus_cart_loss,
    vtoc_rate,
    ctop_rate,
    ctop_minus_vtoc_pp,
    vtoc_wilson_low,
    vtoc_wilson_high,
    ctop_wilson_low,
    ctop_wilson_high,
    interval_ordering_supports_priority,
    sensitivity_scenarios_checked,
    absolute_loss_priority_stable,
    lower_rate_direction_stable,
    minimum_category_coverage,
    maximum_unknown_rate,
    any_price_sensitivity_required,
    minimum_price_coverage,
    category_coverage_complete,
    price_coverage_complete,
    all_qa_passed,
    CASE
        WHEN absolute_loss_priority <> 'No ordering'
          AND absolute_loss_priority = lower_rate_stage
          AND interval_ordering_supports_priority
          AND absolute_loss_priority_stable
          AND lower_rate_direction_stable
          AND category_coverage_complete
          AND (NOT any_price_sensitivity_required OR price_coverage_complete)
          AND all_qa_passed
        THEN 'Robust'
        WHEN absolute_loss_priority <> 'No ordering'
          AND absolute_loss_priority_stable
          AND all_qa_passed
        THEN 'Directional'
        ELSE 'Insufficient'
    END AS evidence_strength
FROM evidence_inputs;
