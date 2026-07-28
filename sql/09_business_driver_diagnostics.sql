-- Phase 9: business-driver diagnostics and prospective experiment design.
-- Analytical grain: one valid provider-defined session with a first view.
-- Primary outcome: canonical same-session ordered View-to-Cart progression.
-- Driver attributes are fixed at the first view to avoid post-outcome leakage.
-- Requires current Phase 3, Phase 4, and Phase 5 schemas.

DROP SCHEMA IF EXISTS phase9 CASCADE;
CREATE SCHEMA phase9;

CREATE TABLE phase9.analysis_contract AS
SELECT * FROM (VALUES
    (
        'decision',
        'Prioritize observable entry slices and operational periods for investigation, then define a prospective test.'
    ),
    (
        'population',
        'Valid non-null provider sessions tied to exactly one user and containing at least one view.'
    ),
    (
        'primary_metric',
        'VtoC rate = sessions with a strictly later cart / View sessions.'
    ),
    (
        'driver_timing',
        'Category, price, brand, product, date, weekday, and hour are assigned from the deterministic first view.'
    ),
    (
        'benchmark',
        'Full-month VtoC rate; daily mix expectations use leave-one-day-out category-price cell rates.'
    ),
    (
        'interpretation',
        'Observed associations and benchmark gaps prioritize investigation; they are not independent causal effects or forecasts.'
    ),
    (
        'excluded_scope',
        'No channel, device, geography, promotion, inventory, page performance, UI error, order value, revenue, or cross-session journey claims.'
    )
) contract(contract_item, locked_definition)
ORDER BY contract_item;

CREATE TABLE phase9.metric_definitions AS
SELECT * FROM (VALUES
    (
        'VtoC rate',
        'VtoC sessions / View sessions',
        'session',
        'Same valid session; cart timestamp must be strictly later than first view.'
    ),
    (
        'benchmark gap',
        'MAX(0, full-month VtoC rate - segment VtoC rate)',
        'rate',
        'Descriptive comparison to the monthly portfolio average; not a causal uplift estimate.'
    ),
    (
        'benchmark-gap sessions',
        'eligible sessions * benchmark gap',
        'session-equivalent',
        'Prioritization quantity only; not recoverable sessions or a forecast.'
    ),
    (
        'daily entry-mix expected rate',
        'SUM(daily cell sessions * leave-one-day-out category-price cell rate) / daily View sessions',
        'rate',
        'Controls only for observed first-view category and registered price band.'
    ),
    (
        'daily residual',
        'daily actual VtoC rate - daily entry-mix expected rate',
        'percentage-point difference',
        'Unexplained by the observed category-price entry mix; not proof of a specific business cause.'
    )
) definitions(metric_name, formula, unit, interpretation)
ORDER BY metric_name;

CREATE TABLE phase9.base_view_sessions AS
WITH cutpoints AS (
    SELECT q25_price, median_price, q75_price
    FROM phase5.price_band_cutpoints
    WHERE diagnostic_id = 'H1'
)
SELECT
    funnel.user_session,
    funnel.representative_user_id,
    funnel.first_view_time,
    funnel.first_view_date,
    EXTRACT(hour FROM funnel.first_view_time)::INTEGER AS first_view_hour_utc,
    EXTRACT(isodow FROM funnel.first_view_time)::INTEGER
        AS first_view_weekday_number,
    DAYNAME(funnel.first_view_time) AS first_view_weekday,
    funnel.first_view_product_id,
    funnel.first_view_top_category,
    COALESCE(NULLIF(TRIM(attributes.first_view_brand), ''), 'unknown')
        AS first_view_brand,
    funnel.first_view_price,
    CASE
        WHEN funnel.first_view_price IS NULL THEN 'unknown'
        WHEN funnel.first_view_price <= 0 THEN 'zero_or_invalid'
        WHEN funnel.first_view_price <= cutpoints.q25_price THEN 'Q1'
        WHEN funnel.first_view_price <= cutpoints.median_price THEN 'Q2'
        WHEN funnel.first_view_price <= cutpoints.q75_price THEN 'Q3'
        ELSE 'Q4'
    END AS first_view_price_band,
    funnel.is_vtoc_session,
    same_product.is_same_product_vtoc_session
FROM phase5.session_funnel funnel
JOIN phase5.first_view_attributes attributes USING (user_session)
JOIN phase5.same_product_steps same_product USING (user_session)
CROSS JOIN cutpoints
WHERE funnel.is_view_session;

CREATE TABLE phase9.overall_summary AS
WITH counts AS (
    SELECT
        COUNT(*) AS view_sessions,
        COUNT(*) FILTER (WHERE is_vtoc_session) AS vtoc_sessions,
        COUNT(*) FILTER (WHERE is_same_product_vtoc_session)
            AS same_product_vtoc_sessions,
        COUNT(DISTINCT representative_user_id) AS distinct_users,
        COUNT(DISTINCT first_view_date) AS observed_calendar_days,
        COUNT(*) FILTER (WHERE first_view_top_category = 'unknown')
            AS unknown_category_sessions,
        COUNT(*) FILTER (WHERE first_view_brand = 'unknown')
            AS unknown_brand_sessions
    FROM phase9.base_view_sessions
)
SELECT
    view_sessions,
    vtoc_sessions,
    view_sessions - vtoc_sessions AS view_stage_loss,
    vtoc_sessions::DOUBLE / view_sessions AS vtoc_rate,
    same_product_vtoc_sessions,
    same_product_vtoc_sessions::DOUBLE / view_sessions
        AS same_product_vtoc_rate,
    distinct_users,
    view_sessions::DOUBLE / distinct_users AS view_sessions_per_user,
    observed_calendar_days,
    unknown_category_sessions,
    unknown_category_sessions::DOUBLE / view_sessions
        AS unknown_category_share,
    unknown_brand_sessions,
    unknown_brand_sessions::DOUBLE / view_sessions AS unknown_brand_share
FROM counts;

CREATE TABLE phase9.driver_segments AS
WITH segment_input AS (
    SELECT
        'category' AS driver_name,
        first_view_top_category AS segment_value,
        first_view_top_category AS category_value,
        NULL::VARCHAR AS price_band_value,
        is_vtoc_session,
        is_same_product_vtoc_session
    FROM phase9.base_view_sessions
    UNION ALL
    SELECT
        'price_band',
        first_view_price_band,
        NULL,
        first_view_price_band,
        is_vtoc_session,
        is_same_product_vtoc_session
    FROM phase9.base_view_sessions
    UNION ALL
    SELECT
        'brand',
        first_view_brand,
        NULL,
        NULL,
        is_vtoc_session,
        is_same_product_vtoc_session
    FROM phase9.base_view_sessions
    UNION ALL
    SELECT
        'product',
        CAST(first_view_product_id AS VARCHAR),
        NULL,
        NULL,
        is_vtoc_session,
        is_same_product_vtoc_session
    FROM phase9.base_view_sessions
    UNION ALL
    SELECT
        'category_price',
        first_view_top_category || ' | ' || first_view_price_band,
        first_view_top_category,
        first_view_price_band,
        is_vtoc_session,
        is_same_product_vtoc_session
    FROM phase9.base_view_sessions
    UNION ALL
    SELECT
        'hour_utc',
        LPAD(CAST(first_view_hour_utc AS VARCHAR), 2, '0') || ':00',
        NULL,
        NULL,
        is_vtoc_session,
        is_same_product_vtoc_session
    FROM phase9.base_view_sessions
    UNION ALL
    SELECT
        'weekday',
        LPAD(CAST(first_view_weekday_number AS VARCHAR), 2, '0')
            || ' ' || first_view_weekday,
        NULL,
        NULL,
        is_vtoc_session,
        is_same_product_vtoc_session
    FROM phase9.base_view_sessions
), counts AS (
    SELECT
        driver_name,
        segment_value,
        category_value,
        price_band_value,
        COUNT(*) AS eligible_sessions,
        COUNT(*) FILTER (WHERE is_vtoc_session) AS progressed_sessions,
        COUNT(*) FILTER (WHERE is_same_product_vtoc_session)
            AS same_product_progressed_sessions
    FROM segment_input
    GROUP BY
        driver_name,
        segment_value,
        category_value,
        price_band_value
), totals AS (
    SELECT driver_name, SUM(eligible_sessions) AS total_eligible_sessions
    FROM counts
    GROUP BY driver_name
), estimates AS (
    SELECT
        counts.*,
        totals.total_eligible_sessions,
        progressed_sessions::DOUBLE / eligible_sessions AS vtoc_rate,
        same_product_progressed_sessions::DOUBLE / eligible_sessions
            AS same_product_vtoc_rate,
        eligible_sessions::DOUBLE / totals.total_eligible_sessions
            AS denominator_share,
        CASE
            WHEN driver_name IN ('category', 'price_band', 'hour_utc', 'weekday')
                THEN TRUE
            WHEN driver_name = 'category_price'
                THEN eligible_sessions >= 1000
                    AND eligible_sessions >= 0.01
                        * totals.total_eligible_sessions
            WHEN driver_name = 'brand'
                THEN eligible_sessions >= 10000
            WHEN driver_name = 'product'
                THEN eligible_sessions >= 5000
            ELSE FALSE
        END AS material_segment,
        CASE
            WHEN driver_name = 'category'
                THEN segment_value <> 'unknown'
            WHEN driver_name = 'price_band'
                THEN segment_value NOT IN ('unknown', 'zero_or_invalid')
            WHEN driver_name = 'brand'
                THEN segment_value <> 'unknown'
            WHEN driver_name = 'category_price'
                THEN category_value <> 'unknown'
                    AND price_band_value IN ('Q1', 'Q2', 'Q3', 'Q4')
            ELSE TRUE
        END AS well_instrumented
    FROM counts
    JOIN totals USING (driver_name)
), benchmarked AS (
    SELECT
        estimates.*,
        summary.vtoc_rate AS overall_vtoc_rate,
        estimates.vtoc_rate - summary.vtoc_rate
            AS rate_difference_vs_overall,
        GREATEST(0.0, summary.vtoc_rate - estimates.vtoc_rate)
            AS benchmark_gap,
        estimates.eligible_sessions
            * GREATEST(0.0, summary.vtoc_rate - estimates.vtoc_rate)
            AS benchmark_gap_sessions,
        estimates.eligible_sessions - estimates.progressed_sessions
            AS lost_sessions
    FROM estimates
    CROSS JOIN phase9.overall_summary summary
), intervals AS (
    SELECT
        *,
        (vtoc_rate + 1.959963984540054 * 1.959963984540054
            / (2.0 * eligible_sessions))
            / (1.0 + 1.959963984540054 * 1.959963984540054
                / eligible_sessions) AS wilson_center,
        1.959963984540054 * SQRT(
            vtoc_rate * (1.0 - vtoc_rate) / eligible_sessions
            + 1.959963984540054 * 1.959963984540054
              / (4.0 * eligible_sessions * eligible_sessions)
        ) / (1.0 + 1.959963984540054 * 1.959963984540054
            / eligible_sessions) AS wilson_half_width
    FROM benchmarked
)
SELECT
    driver_name,
    segment_value,
    category_value,
    price_band_value,
    eligible_sessions,
    progressed_sessions,
    lost_sessions,
    same_product_progressed_sessions,
    vtoc_rate,
    wilson_center - wilson_half_width AS wilson_95_low,
    wilson_center + wilson_half_width AS wilson_95_high,
    same_product_vtoc_rate,
    denominator_share,
    overall_vtoc_rate,
    rate_difference_vs_overall,
    benchmark_gap,
    benchmark_gap_sessions,
    material_segment,
    well_instrumented,
    ROW_NUMBER() OVER (
        PARTITION BY driver_name
        ORDER BY
            CASE WHEN material_segment THEN benchmark_gap_sessions ELSE -1 END
                DESC,
            eligible_sessions DESC,
            segment_value
    ) AS benchmark_gap_rank,
    ROW_NUMBER() OVER (
        PARTITION BY driver_name
        ORDER BY eligible_sessions DESC, segment_value
    ) AS volume_rank
FROM intervals
ORDER BY driver_name, eligible_sessions DESC, segment_value;

CREATE TABLE phase9.selected_test_target AS
WITH target AS (
    SELECT *
    FROM phase9.driver_segments
    WHERE driver_name = 'category_price'
      AND material_segment
      AND well_instrumented
      AND benchmark_gap > 0
    QUALIFY ROW_NUMBER() OVER (
        ORDER BY benchmark_gap_sessions DESC, eligible_sessions DESC,
                 segment_value
    ) = 1
), user_counts AS (
    SELECT
        target.segment_value,
        COUNT(DISTINCT sessions.representative_user_id) AS distinct_users
    FROM target
    JOIN phase9.base_view_sessions sessions
      ON sessions.first_view_top_category = target.category_value
     AND sessions.first_view_price_band = target.price_band_value
    GROUP BY target.segment_value
)
SELECT
    target.segment_value AS target_segment,
    target.category_value,
    target.price_band_value,
    target.eligible_sessions,
    target.progressed_sessions,
    target.lost_sessions,
    target.vtoc_rate,
    target.same_product_vtoc_rate,
    target.denominator_share,
    target.overall_vtoc_rate,
    target.rate_difference_vs_overall,
    target.benchmark_gap_sessions,
    user_counts.distinct_users,
    target.eligible_sessions::DOUBLE / user_counts.distinct_users
        AS eligible_sessions_per_user,
    target.eligible_sessions::DOUBLE / summary.observed_calendar_days
        AS average_daily_eligible_sessions,
    'Investigation and prospective test target; historical association is not causal.'
        AS interpretation
FROM target
JOIN user_counts USING (segment_value)
CROSS JOIN phase9.overall_summary summary;

CREATE TABLE phase9.daily_mix_baseline AS
WITH cell_day AS (
    SELECT
        first_view_date,
        first_view_top_category,
        first_view_price_band,
        COUNT(*) AS eligible_sessions,
        COUNT(*) FILTER (WHERE is_vtoc_session) AS progressed_sessions
    FROM phase9.base_view_sessions
    GROUP BY first_view_date, first_view_top_category, first_view_price_band
), cell_month AS (
    SELECT
        first_view_top_category,
        first_view_price_band,
        COUNT(*) AS eligible_sessions,
        COUNT(*) FILTER (WHERE is_vtoc_session) AS progressed_sessions
    FROM phase9.base_view_sessions
    GROUP BY first_view_top_category, first_view_price_band
), day_total AS (
    SELECT
        first_view_date,
        COUNT(*) AS eligible_sessions,
        COUNT(*) FILTER (WHERE is_vtoc_session) AS progressed_sessions
    FROM phase9.base_view_sessions
    GROUP BY first_view_date
), month_total AS (
    SELECT
        COUNT(*) AS eligible_sessions,
        COUNT(*) FILTER (WHERE is_vtoc_session) AS progressed_sessions
    FROM phase9.base_view_sessions
), scored AS (
    SELECT
        day.*,
        CASE
            WHEN month.eligible_sessions > day.eligible_sessions
                THEN (month.progressed_sessions - day.progressed_sessions)::DOUBLE
                    / (month.eligible_sessions - day.eligible_sessions)
            ELSE
                (month_total.progressed_sessions
                    - day_total.progressed_sessions)::DOUBLE
                    / (month_total.eligible_sessions
                        - day_total.eligible_sessions)
        END AS leave_one_day_out_cell_rate
    FROM cell_day day
    JOIN cell_month month
      USING (first_view_top_category, first_view_price_band)
    JOIN day_total USING (first_view_date)
    CROSS JOIN month_total
), daily AS (
    SELECT
        first_view_date,
        SUM(eligible_sessions) AS view_sessions,
        SUM(progressed_sessions) AS vtoc_sessions,
        vtoc_sessions::DOUBLE / view_sessions AS actual_vtoc_rate,
        SUM(eligible_sessions * leave_one_day_out_cell_rate)
            / view_sessions AS entry_mix_expected_vtoc_rate
    FROM scored
    GROUP BY first_view_date
)
SELECT
    daily.*,
    summary.vtoc_rate AS monthly_vtoc_rate,
    daily.actual_vtoc_rate - summary.vtoc_rate
        AS difference_vs_monthly_rate,
    daily.actual_vtoc_rate - daily.entry_mix_expected_vtoc_rate
        AS residual_vs_entry_mix,
    ABS(daily.actual_vtoc_rate - daily.entry_mix_expected_vtoc_rate)
        AS absolute_residual_vs_entry_mix
FROM daily
CROSS JOIN phase9.overall_summary summary
ORDER BY first_view_date;

CREATE TABLE phase9.observed_rate_blocks AS
WITH classified AS (
    SELECT
        *,
        CASE
            WHEN actual_vtoc_rate >= monthly_vtoc_rate
                THEN 'at_or_above_monthly'
            ELSE 'below_monthly'
        END AS rate_state
    FROM phase9.daily_mix_baseline
), changes AS (
    SELECT
        *,
        CASE
            WHEN LAG(rate_state) OVER (ORDER BY first_view_date) = rate_state
                THEN 0
            ELSE 1
        END AS starts_new_block
    FROM classified
), numbered AS (
    SELECT
        *,
        SUM(starts_new_block) OVER (
            ORDER BY first_view_date ROWS UNBOUNDED PRECEDING
        ) AS block_id
    FROM changes
)
SELECT
    block_id,
    MIN(first_view_date) AS block_start_date,
    MAX(first_view_date) AS block_end_date,
    COUNT(*) AS observed_days,
    MIN(rate_state) AS rate_state,
    SUM(view_sessions) AS view_sessions,
    SUM(vtoc_sessions) AS vtoc_sessions,
    SUM(vtoc_sessions)::DOUBLE / SUM(view_sessions) AS actual_vtoc_rate,
    SUM(view_sessions * entry_mix_expected_vtoc_rate) / SUM(view_sessions)
        AS entry_mix_expected_vtoc_rate,
    SUM(vtoc_sessions)::DOUBLE / SUM(view_sessions)
        - SUM(view_sessions * entry_mix_expected_vtoc_rate)
            / SUM(view_sessions)
        AS residual_vs_entry_mix
FROM numbered
GROUP BY block_id
ORDER BY block_id;

CREATE TABLE phase9.opportunity_scenarios AS
WITH deltas AS (
    SELECT * FROM (VALUES
        ('S1', 0.0025, 'Illustrative +0.25 percentage-point VtoC change'),
        ('S2', 0.0050, 'Illustrative +0.50 percentage-point VtoC change'),
        ('S3', 0.0100, 'Illustrative +1.00 percentage-point VtoC change')
    ) scenarios(scenario_id, absolute_vtoc_delta, scenario_label)
), ctop AS (
    SELECT rate AS observed_ctop_rate
    FROM phase5.funnel_metrics
    WHERE metric_id = 'M-FUNNEL-CTOP'
)
SELECT
    scenario_id,
    scenario_label,
    absolute_vtoc_delta,
    summary.view_sessions,
    ROUND(summary.view_sessions * absolute_vtoc_delta)
        AS additional_vtoc_sessions,
    ctop.observed_ctop_rate,
    ROUND(summary.view_sessions * absolute_vtoc_delta
        * ctop.observed_ctop_rate) AS downstream_vtoctop_sessions_if_ctop_stable,
    'Arithmetic scenario, not a forecast; assumes the observed CtoP rate remains stable.'
        AS interpretation
FROM deltas
CROSS JOIN phase9.overall_summary summary
CROSS JOIN ctop
ORDER BY absolute_vtoc_delta;

CREATE TABLE phase9.ab_test_sizing AS
WITH deltas AS (
    SELECT * FROM (VALUES
        (0.0025, '+0.25 pp'),
        (0.0050, '+0.50 pp'),
        (0.0100, '+1.00 pp')
    ) values_to_test(absolute_mde, mde_label)
), inputs AS (
    SELECT
        target.*,
        deltas.absolute_mde,
        deltas.mde_label,
        target.vtoc_rate + deltas.absolute_mde AS treatment_rate,
        (target.vtoc_rate + target.vtoc_rate + deltas.absolute_mde) / 2.0
            AS pooled_rate
    FROM phase9.selected_test_target target
    CROSS JOIN deltas
), sizes AS (
    SELECT
        *,
        CEIL(POWER(
            1.959963984540054
                * SQRT(2.0 * pooled_rate * (1.0 - pooled_rate))
            + 0.8416212335729143
                * SQRT(
                    vtoc_rate * (1.0 - vtoc_rate)
                    + treatment_rate * (1.0 - treatment_rate)
                ),
            2
        ) / POWER(absolute_mde, 2))::BIGINT AS sessions_per_arm_lower_bound
    FROM inputs
)
SELECT
    target_segment,
    vtoc_rate AS baseline_vtoc_rate,
    absolute_mde,
    mde_label,
    treatment_rate,
    0.05 AS two_sided_alpha,
    0.80 AS target_power,
    sessions_per_arm_lower_bound,
    2 * sessions_per_arm_lower_bound AS total_sessions_lower_bound,
    average_daily_eligible_sessions,
    CEIL(
        2.0 * sessions_per_arm_lower_bound / average_daily_eligible_sessions
    )::BIGINT AS unadjusted_calendar_days_lower_bound,
    'Independent-session lower bound only; final sizing must adjust for user-level randomization, repeat sessions, ramp, exclusions, and weekly coverage.'
        AS interpretation
FROM sizes
ORDER BY absolute_mde;

CREATE TABLE phase9.ab_test_plan AS
WITH target AS (
    SELECT * FROM phase9.selected_test_target
), sizing AS (
    SELECT *
    FROM phase9.ab_test_sizing
    WHERE absolute_mde = 0.005
)
SELECT * FROM (
    SELECT
        1 AS plan_order,
        'Decision' AS plan_item,
        'Does a clearer purchase-readiness module and primary add-to-cart action improve same-session ordered View-to-Cart progression for '
            || target.target_segment || '?' AS locked_definition
    FROM target
    UNION ALL
    SELECT
        2,
        'Eligibility and exposure',
        'First qualifying view in ' || target.target_segment
            || '; log exposure before any cart event.'
    FROM target
    UNION ALL
    SELECT
        3,
        'Randomization',
        'Sticky 50/50 assignment by user_id; analyze by assigned variant and cluster uncertainty at user_id.'
    UNION ALL
    SELECT
        4,
        'Primary metric',
        'Canonical VtoC rate: VtoC sessions / View sessions within the eligible exposed population.'
    UNION ALL
    SELECT
        5,
        'Secondary metrics',
        'Same-product VtoC rate, CtoP rate, and VtoCtoP rate; no historical revenue metric is available.'
    UNION ALL
    SELECT
        6,
        'Guardrails',
        'Sample-ratio mismatch, exposure logging completeness, category/brand completeness, CtoP rate, and VtoCtoP rate.'
    UNION ALL
    SELECT
        7,
        'Planning MDE',
        '+0.50 percentage point absolute VtoC change; '
            || sizing.total_sessions_lower_bound::VARCHAR
            || ' sessions is the independent-session lower bound before clustering and operational adjustments.'
    FROM sizing
    UNION ALL
    SELECT
        8,
        'Minimum run rule',
        'Run at least 14 complete days and until the cluster-adjusted sample target is met; do not stop early on nominal significance.'
    UNION ALL
    SELECT
        9,
        'Decision rule',
        'Ship only if the predeclared primary analysis is positive, sample-ratio and telemetry checks pass, and CtoP/VtoCtoP guardrails show no material harm.'
    UNION ALL
    SELECT
        10,
        'Launch / iterate / kill',
        'Launch: primary is positive and all gates pass. Iterate: primary is inconclusive with no guardrail harm. Kill: primary is negative or a material guardrail harms. Mixed result: do not ship when VtoC improves but CtoP or VtoCtoP materially declines; diagnose the downstream tradeoff.'
)
ORDER BY plan_order;

CREATE TABLE phase9.recommendation_register AS
WITH unknowns AS (
    SELECT
        unknown_category_share,
        unknown_brand_share
    FROM phase9.overall_summary
), target AS (
    SELECT * FROM phase9.selected_test_target
), blocks AS (
    SELECT
        COUNT(*) AS observed_blocks,
        MAX(ABS(residual_vs_entry_mix)) AS largest_block_residual
    FROM phase9.observed_rate_blocks
)
SELECT * FROM (
    SELECT
        1 AS priority,
        'Audit entry-attribute instrumentation and upstream event changes'
            AS recommendation,
        'Unknown first-view category affects '
            || ROUND(100.0 * unknown_category_share, 2)::VARCHAR
            || '% of View sessions and unknown brand affects '
            || ROUND(100.0 * unknown_brand_share, 2)::VARCHAR || '%.'
            AS evidence,
        'Data-quality and operational diagnosis' AS evidence_type,
        'Map rate-block boundaries to release, tracking, catalog, traffic, and campaign logs; reconcile category/brand completeness by source.'
            AS next_action,
        'Do not interpret unknown-segment rates as customer behavior until provenance is reconciled.'
            AS decision_gate
    FROM unknowns
    UNION ALL
    SELECT
        2,
        'Run targeted discovery and a prospective PDP-to-cart test for '
            || target_segment,
        target_segment || ' contributes '
            || ROUND(benchmark_gap_sessions)::BIGINT::VARCHAR
            || ' benchmark-gap session-equivalents at a '
            || ROUND(100.0 * vtoc_rate, 2)::VARCHAR || '% VtoC rate.',
        'Observed first-view segment association',
        'Review product-page and add-to-cart friction in this segment, then test a clearer purchase-readiness module and primary add-to-cart action.',
        'Ship only after telemetry QA; treat the historical segment gap as prioritization evidence, not expected uplift.'
    FROM target
    UNION ALL
    SELECT
        3,
        'Use observed rate blocks as the operating baseline',
        observed_blocks::VARCHAR
            || ' consecutive above/below-monthly rate blocks remain after controlling for first-view category-price mix; the largest block residual is '
            || ROUND(100.0 * largest_block_residual, 2)::VARCHAR
            || ' percentage points.',
        'Time-series diagnostic',
        'Annotate the five observed blocks with external release, merchandising, inventory, campaign, and tracking logs before attributing the shifts.',
        'No business cause can be assigned from the event file alone.'
    FROM blocks
) recommendations
ORDER BY priority;

CREATE TABLE phase9.qa_checks AS
WITH base AS (
    SELECT
        COUNT(*) AS view_sessions,
        COUNT(DISTINCT user_session) AS distinct_sessions,
        COUNT(*) FILTER (WHERE user_session IS NULL) AS null_sessions,
        COUNT(*) FILTER (WHERE representative_user_id IS NULL) AS null_users,
        COUNT(*) FILTER (WHERE is_vtoc_session) AS vtoc_sessions
    FROM phase9.base_view_sessions
), summary AS (
    SELECT * FROM phase9.overall_summary
), daily AS (
    SELECT
        SUM(view_sessions) AS view_sessions,
        SUM(vtoc_sessions) AS vtoc_sessions,
        COUNT(*) AS observed_days,
        BOOL_AND(entry_mix_expected_vtoc_rate BETWEEN 0 AND 1)
            AS valid_expected_rates
    FROM phase9.daily_mix_baseline
), targets AS (
    SELECT
        COUNT(*) AS target_rows,
        BOOL_AND(category_value <> 'unknown')
            AS target_has_known_category,
        BOOL_AND(price_band_value IN ('Q1', 'Q2', 'Q3', 'Q4'))
            AS target_has_valid_price_band,
        BOOL_AND(vtoc_rate < overall_vtoc_rate)
            AS target_is_below_benchmark
    FROM phase9.selected_test_target
), driver_reconciliation AS (
    SELECT
        BOOL_AND(driver_total = summary.view_sessions) AS reconciles
    FROM (
        SELECT driver_name, SUM(eligible_sessions) AS driver_total
        FROM phase9.driver_segments
        GROUP BY driver_name
    ) drivers
    CROSS JOIN summary
)
SELECT * FROM (
    SELECT
        'QA-01' AS check_id,
        'Base table is one row per View session' AS check_name,
        base.view_sessions = base.distinct_sessions AS passed,
        base.view_sessions::VARCHAR AS expected_value,
        base.distinct_sessions::VARCHAR AS observed_value
    FROM base
    UNION ALL
    SELECT
        'QA-02',
        'No null session or user identifiers in analysis base',
        base.null_sessions = 0 AND base.null_users = 0,
        '0',
        (base.null_sessions + base.null_users)::VARCHAR
    FROM base
    UNION ALL
    SELECT
        'QA-03',
        'Overall counts reconcile to Phase 9 base',
        base.view_sessions = summary.view_sessions
            AND base.vtoc_sessions = summary.vtoc_sessions,
        base.view_sessions::VARCHAR || '/' || base.vtoc_sessions::VARCHAR,
        summary.view_sessions::VARCHAR || '/' || summary.vtoc_sessions::VARCHAR
    FROM base CROSS JOIN summary
    UNION ALL
    SELECT
        'QA-04',
        'Daily counts reconcile to overall counts',
        daily.view_sessions = summary.view_sessions
            AND daily.vtoc_sessions = summary.vtoc_sessions,
        summary.view_sessions::VARCHAR || '/' || summary.vtoc_sessions::VARCHAR,
        daily.view_sessions::VARCHAR || '/' || daily.vtoc_sessions::VARCHAR
    FROM daily CROSS JOIN summary
    UNION ALL
    SELECT
        'QA-05',
        'Daily baseline covers every observed date',
        daily.observed_days = summary.observed_calendar_days
            AND daily.valid_expected_rates,
        summary.observed_calendar_days::VARCHAR || '/TRUE',
        daily.observed_days::VARCHAR || '/'
            || daily.valid_expected_rates::VARCHAR
    FROM daily CROSS JOIN summary
    UNION ALL
    SELECT
        'QA-06',
        'Every driver partitions the full View denominator',
        driver_reconciliation.reconciles,
        'TRUE',
        driver_reconciliation.reconciles::VARCHAR
    FROM driver_reconciliation
    UNION ALL
    SELECT
        'QA-07',
        'Exactly one well-instrumented below-benchmark test target is selected',
        targets.target_rows = 1
            AND targets.target_has_known_category
            AND targets.target_has_valid_price_band
            AND targets.target_is_below_benchmark,
        '1/TRUE/TRUE/TRUE',
        targets.target_rows::VARCHAR || '/'
            || targets.target_has_known_category::VARCHAR || '/'
            || targets.target_has_valid_price_band::VARCHAR || '/'
            || targets.target_is_below_benchmark::VARCHAR
    FROM targets
    UNION ALL
    SELECT
        'QA-08',
        'All experiment sizing rows are positive',
        COUNT(*) = 3
            AND BOOL_AND(sessions_per_arm_lower_bound > 0)
            AND BOOL_AND(unadjusted_calendar_days_lower_bound > 0),
        '3/TRUE/TRUE',
        COUNT(*)::VARCHAR || '/'
            || BOOL_AND(sessions_per_arm_lower_bound > 0)::VARCHAR || '/'
            || BOOL_AND(unadjusted_calendar_days_lower_bound > 0)::VARCHAR
    FROM phase9.ab_test_sizing
) checks
ORDER BY check_id;

CREATE TABLE phase9.evidence_summary AS
WITH summary AS (
    SELECT * FROM phase9.overall_summary
), target AS (
    SELECT * FROM phase9.selected_test_target
), residuals AS (
    SELECT
        MAX(absolute_residual_vs_entry_mix) AS max_daily_absolute_residual,
        AVG(absolute_residual_vs_entry_mix) AS mean_daily_absolute_residual
    FROM phase9.daily_mix_baseline
), blocks AS (
    SELECT COUNT(*) AS observed_rate_blocks
    FROM phase9.observed_rate_blocks
), qa AS (
    SELECT BOOL_AND(passed) AS all_qa_passed
    FROM phase9.qa_checks
)
SELECT
    summary.view_sessions,
    summary.vtoc_sessions,
    summary.view_stage_loss,
    summary.vtoc_rate,
    summary.unknown_category_share,
    summary.unknown_brand_share,
    target.target_segment,
    target.eligible_sessions AS target_eligible_sessions,
    target.denominator_share AS target_denominator_share,
    target.vtoc_rate AS target_vtoc_rate,
    target.rate_difference_vs_overall AS target_rate_difference_vs_overall,
    target.benchmark_gap_sessions AS target_benchmark_gap_sessions,
    residuals.max_daily_absolute_residual,
    residuals.mean_daily_absolute_residual,
    blocks.observed_rate_blocks,
    qa.all_qa_passed,
    CASE
        WHEN qa.all_qa_passed THEN
            'Entry mix does not explain the observed time shifts; audit operational changes and instrument quality, while using the selected known category-price segment for prospective discovery and testing.'
        ELSE 'Phase 9 evidence is not ready because one or more QA checks failed.'
    END AS decision_summary
FROM summary
CROSS JOIN target
CROSS JOIN residuals
CROSS JOIN blocks
CROSS JOIN qa;
