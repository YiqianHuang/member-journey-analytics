-- Phase 4: event dictionary, deterministic journey replay, and mechanism preregistration.
-- Requires a current Phase 3 run tied to the same fact_events cache manifest.

DROP SCHEMA IF EXISTS phase4 CASCADE;
CREATE SCHEMA phase4;

CREATE TABLE phase4.cart_intensity_regimes AS
SELECT * FROM (VALUES
    ('R1', DATE '2019-10-01', DATE '2019-10-03', 'observed lower cart-session intensity'),
    ('R2', DATE '2019-10-04', DATE '2019-10-06', 'observed higher cart-session intensity'),
    ('R3', DATE '2019-10-07', DATE '2019-10-13', 'observed lower cart-session intensity'),
    ('R4', DATE '2019-10-14', DATE '2019-10-27', 'observed higher cart-session intensity'),
    ('R5', DATE '2019-10-28', DATE '2019-10-31', 'observed lower cart-session intensity')
) AS t(regime_id, start_date, end_date, diagnostic_label);

CREATE TABLE phase4.event_type_dictionary AS
WITH definitions AS (
    SELECT * FROM (VALUES
        ('view', 'Product detail or product impression event observed in the source.',
         'Use as observed exposure and the first eligible step of the ordered funnel.',
         'Does not prove attention, preference, or unique product discovery.'),
        ('cart', 'Add-to-cart event observed in the source.',
         'Use as an intent proxy only when it occurs strictly after a qualifying view.',
         'Does not represent cart state, checkout start, inventory, shipping, or payment.'),
        ('purchase', 'Purchased item-line event observed in the source.',
         'Use session purchased = at least one qualifying purchase event.',
         'No order ID exists; multiple rows are item lines and cannot be counted as orders.'),
        ('remove_from_cart', 'Documented by the provider but absent from the October file.',
         'Mark unavailable for October; do not calculate a removal rate.',
         'Zero observed rows is missing telemetry availability, not evidence of zero removals.')
    ) AS t(event_type, operational_meaning, valid_use, invalid_inference)
), observed AS (
    SELECT event_type, COUNT(*) AS observed_rows,
           COUNT(DISTINCT user_id) AS observed_users,
           COUNT(DISTINCT user_session) AS observed_sessions
    FROM fact_events
    GROUP BY event_type
)
SELECT
    definitions.event_type,
    COALESCE(observed.observed_rows, 0) > 0 AS available_in_october,
    COALESCE(observed.observed_rows, 0) AS observed_rows,
    COALESCE(observed.observed_users, 0) AS observed_users,
    COALESCE(observed.observed_sessions, 0) AS observed_sessions,
    definitions.operational_meaning,
    definitions.valid_use,
    definitions.invalid_inference
FROM definitions
LEFT JOIN observed USING (event_type)
ORDER BY CASE definitions.event_type
    WHEN 'view' THEN 1 WHEN 'cart' THEN 2 WHEN 'purchase' THEN 3 ELSE 4 END;

CREATE TABLE phase4.field_dictionary AS
WITH definitions AS (
    SELECT * FROM (VALUES
        ('event_time', 'UTC event timestamp at one-second resolution.', 'Order events with strict < comparisons.', 'Events sharing a timestamp have unknown within-second order.'),
        ('event_type', 'Observed event name.', 'Restrict to the documented event dictionary.', 'Availability differs by source month.'),
        ('product_id', 'Source product identifier.', 'Identify event-level product context.', 'Not a stable product dimension supplied with attributes.'),
        ('category_id', 'Source category identifier.', 'Retain source category context.', 'Hierarchy semantics are not documented in the file.'),
        ('category_code', 'Optional dot-delimited category label.', 'Use first-view top-level value for Phase 7 segmentation.', 'Missing values must remain an explicit unknown segment.'),
        ('brand', 'Optional brand label.', 'Use for descriptive checks only.', 'Missingness is material; do not silently filter.'),
        ('price', 'Event-level listed price in source currency.', 'Use first-view price for the locked price-band assignment.', 'Currency is not supplied; zero prices require sensitivity analysis.'),
        ('user_id', 'Source pseudonymous user identifier.', 'Use for user-level secondary journeys and cohorts.', 'First observed is not proven new; do not publish raw IDs in replay outputs.'),
        ('user_session', 'Source session UUID.', 'Primary grain for the ordered funnel.', 'Two null rows and rare multi-user sessions require isolation.')
    ) AS t(field_name, operational_meaning, valid_use, limitation)
)
SELECT
    schema_profile.ordinal_position,
    definitions.field_name,
    schema_profile.duckdb_type,
    null_profile.null_count,
    null_profile.null_pct,
    definitions.operational_meaning,
    definitions.valid_use,
    definitions.limitation
FROM definitions
JOIN phase3.schema_profile schema_profile ON definitions.field_name = schema_profile.column_name
JOIN phase3.null_profile null_profile ON definitions.field_name = null_profile.column_name
ORDER BY schema_profile.ordinal_position;

CREATE TABLE phase4.ordered_steps AS
WITH first_views AS (
    SELECT user_session, first_view_time
    FROM phase3.session_profile
    WHERE distinct_users = 1 AND first_view_time IS NOT NULL
), first_ordered_carts AS (
    SELECT
        first_views.user_session,
        first_views.first_view_time,
        MIN(events.event_time) AS first_ordered_cart_time
    FROM first_views
    JOIN fact_events events USING (user_session)
    WHERE events.event_type = 'cart'
      AND events.event_time > first_views.first_view_time
    GROUP BY first_views.user_session, first_views.first_view_time
), first_ordered_purchases AS (
    SELECT
        first_ordered_carts.user_session,
        first_ordered_carts.first_view_time,
        first_ordered_carts.first_ordered_cart_time,
        MIN(events.event_time) AS first_ordered_purchase_time
    FROM first_ordered_carts
    JOIN fact_events events USING (user_session)
    WHERE events.event_type = 'purchase'
      AND events.event_time > first_ordered_carts.first_ordered_cart_time
    GROUP BY first_ordered_carts.user_session,
             first_ordered_carts.first_view_time,
             first_ordered_carts.first_ordered_cart_time
)
SELECT
    session_profile.*,
    first_ordered_carts.first_ordered_cart_time,
    first_ordered_purchases.first_ordered_purchase_time
FROM phase3.session_profile session_profile
LEFT JOIN first_ordered_carts USING (user_session)
LEFT JOIN first_ordered_purchases USING (user_session);

CREATE TABLE phase4.exact_duplicate_cart_sessions AS
WITH duplicate_groups AS (
    SELECT
        user_session, event_time, product_id, category_id, category_code,
        brand, price, user_id, COUNT(*) AS occurrences
    FROM fact_events
    WHERE event_type = 'cart' AND user_session IS NOT NULL
    GROUP BY ALL
    HAVING COUNT(*) > 1
)
SELECT user_session, SUM(occurrences - 1) AS excess_duplicate_cart_rows
FROM duplicate_groups
GROUP BY user_session;

CREATE TABLE phase4.replay_design AS
SELECT * FROM (VALUES
    ('selection_method', 'One session per replay type; lowest MD5(user_session) within the fully specified candidate pool.'),
    ('illustration_filter', 'Only sessions with 2-20 events (3-20 for browse/converter) are eligible so replays remain readable.'),
    ('representativeness', 'Illustrative examples only; not a random sample and not evidence about long-session frequency or distribution.'),
    ('identifier_handling', 'Raw IDs stay in ignored DuckDB tables; exports use sample-local S-### and U-### aliases.'),
    ('timestamp_display', 'Within a tied second, view/cart/purchase order is a display convention only; true order remains unknown.')
) AS t(design_item, locked_rule);

CREATE TABLE phase4.replay_candidates AS
SELECT 'ordered_converter' AS replay_type, user_session
FROM phase4.ordered_steps
WHERE first_ordered_purchase_time IS NOT NULL
  AND distinct_users = 1 AND event_count BETWEEN 3 AND 20
UNION ALL
SELECT 'multi_view_browse_only', user_session
FROM phase4.ordered_steps
WHERE view_events >= 3 AND cart_events = 0 AND purchase_events = 0
  AND distinct_users = 1 AND event_count BETWEEN 3 AND 20
UNION ALL
SELECT 'ordered_cart_no_purchase_lower_regime', user_session
FROM phase4.ordered_steps
WHERE first_ordered_cart_time IS NOT NULL AND purchase_events = 0
  AND distinct_users = 1 AND event_count BETWEEN 2 AND 20
  AND (CAST(first_event_time AS DATE) BETWEEN DATE '2019-10-01' AND DATE '2019-10-03'
       OR CAST(first_event_time AS DATE) BETWEEN DATE '2019-10-07' AND DATE '2019-10-13'
       OR CAST(first_event_time AS DATE) BETWEEN DATE '2019-10-28' AND DATE '2019-10-31')
UNION ALL
SELECT 'ordered_cart_no_purchase_higher_regime', user_session
FROM phase4.ordered_steps
WHERE first_ordered_cart_time IS NOT NULL AND purchase_events = 0
  AND distinct_users = 1 AND event_count BETWEEN 2 AND 20
  AND (CAST(first_event_time AS DATE) BETWEEN DATE '2019-10-04' AND DATE '2019-10-06'
       OR CAST(first_event_time AS DATE) BETWEEN DATE '2019-10-14' AND DATE '2019-10-27')
UNION ALL
SELECT 'purchase_session_without_cart_before_first_purchase', ordered_steps.user_session
FROM phase4.ordered_steps ordered_steps
WHERE ordered_steps.purchase_events > 0
  AND ordered_steps.first_view_time < ordered_steps.first_purchase_time
  AND (ordered_steps.first_cart_time IS NULL
       OR ordered_steps.first_cart_time >= ordered_steps.first_purchase_time)
  AND ordered_steps.distinct_users = 1 AND ordered_steps.event_count BETWEEN 2 AND 20
UNION ALL
SELECT 'exact_duplicate_cart', ordered_steps.user_session
FROM phase4.ordered_steps ordered_steps
JOIN phase4.exact_duplicate_cart_sessions duplicates USING (user_session)
WHERE ordered_steps.distinct_users = 1 AND ordered_steps.event_count BETWEEN 2 AND 20
UNION ALL
SELECT 'tied_first_view_cart_timestamp', user_session
FROM phase4.ordered_steps
WHERE first_view_time IS NOT NULL AND first_view_time = first_cart_time
  AND distinct_users = 1 AND event_count BETWEEN 2 AND 20
UNION ALL
SELECT 'multi_user_session_quality_anomaly', user_session
FROM phase4.ordered_steps
WHERE distinct_users > 1 AND event_count BETWEEN 2 AND 20;

CREATE TABLE phase4.replay_candidate_counts AS
SELECT replay_type, COUNT(DISTINCT user_session) AS candidate_sessions
FROM phase4.replay_candidates
GROUP BY replay_type
ORDER BY replay_type;

CREATE TABLE phase4.replay_selection_internal AS
SELECT replay_type, user_session
FROM (
    SELECT
        replay_type,
        user_session,
        ROW_NUMBER() OVER (PARTITION BY replay_type ORDER BY MD5(user_session)) AS selection_rank
    FROM phase4.replay_candidates
)
WHERE selection_rank = 1;

CREATE TABLE phase4.replay_session_alias_map AS
SELECT
    replay_type,
    user_session,
    'S-' || LPAD(CAST(ROW_NUMBER() OVER (ORDER BY replay_type) AS VARCHAR), 3, '0') AS session_alias
FROM phase4.replay_selection_internal;

CREATE TABLE phase4.replay_user_alias_map AS
SELECT
    user_id,
    'U-' || LPAD(CAST(ROW_NUMBER() OVER (ORDER BY user_id) AS VARCHAR), 3, '0') AS user_alias
FROM (
    SELECT DISTINCT events.user_id
    FROM phase4.replay_selection_internal selection
    JOIN fact_events events USING (user_session)
);

CREATE TABLE phase4.replay_summary AS
SELECT
    selection.replay_type,
    session_aliases.session_alias,
    CASE WHEN ordered_steps.distinct_users = 1
         THEN user_aliases.user_alias
         ELSE 'multiple-users'
    END AS user_alias,
    ordered_steps.first_event_time AS session_start_utc,
    ordered_steps.last_event_time AS session_end_utc,
    ordered_steps.duration_seconds,
    ordered_steps.event_count,
    ordered_steps.distinct_users,
    ordered_steps.view_events,
    ordered_steps.cart_events,
    ordered_steps.purchase_events,
    ordered_steps.first_view_time,
    ordered_steps.first_ordered_cart_time,
    ordered_steps.first_ordered_purchase_time,
    CASE
        WHEN selection.replay_type LIKE '%quality_anomaly%' OR selection.replay_type LIKE 'exact_%'
             OR selection.replay_type LIKE 'tied_%' THEN 'quality/anomaly example'
        ELSE 'journey example'
    END AS example_role
FROM phase4.replay_selection_internal selection
JOIN phase4.ordered_steps ordered_steps USING (user_session)
JOIN phase4.replay_session_alias_map session_aliases USING (replay_type, user_session)
LEFT JOIN phase4.replay_user_alias_map user_aliases
    ON ordered_steps.representative_user_id = user_aliases.user_id
ORDER BY selection.replay_type;

CREATE TABLE phase4.session_replay AS
SELECT
    selection.replay_type,
    session_aliases.session_alias,
    user_aliases.user_alias,
    ROW_NUMBER() OVER (
        PARTITION BY selection.replay_type, selection.user_session
        ORDER BY events.event_time,
                 CASE events.event_type
                     WHEN 'view' THEN 1 WHEN 'cart' THEN 2
                     WHEN 'purchase' THEN 3 WHEN 'remove_from_cart' THEN 4 ELSE 5
                 END,
                 events.product_id, events.category_id
    ) AS display_sequence,
    DENSE_RANK() OVER (
        PARTITION BY selection.replay_type, selection.user_session
        ORDER BY events.event_time
    ) AS timestamp_group,
    ROW_NUMBER() OVER (
        PARTITION BY selection.replay_type, selection.user_session, events.event_time
        ORDER BY CASE events.event_type
                     WHEN 'view' THEN 1 WHEN 'cart' THEN 2
                     WHEN 'purchase' THEN 3 WHEN 'remove_from_cart' THEN 4 ELSE 5
                 END,
                 events.product_id, events.category_id
    ) AS display_position_within_timestamp,
    events.event_time AS event_time_utc,
    DATE_DIFF('second', MIN(events.event_time) OVER (PARTITION BY selection.user_session), events.event_time)
        AS seconds_from_session_start,
    COUNT(*) OVER (PARTITION BY selection.user_session, events.event_time) AS events_at_same_timestamp,
    CASE WHEN COUNT(*) OVER (PARTITION BY selection.user_session, events.event_time) > 1
         THEN 'unknown_within_second' ELSE 'unique_second' END AS timestamp_order_status,
    CASE WHEN COUNT(*) OVER (PARTITION BY selection.user_session, events.event_time) > 1
         THEN 'true order unknown; view/cart/purchase is a display-only convention'
         ELSE NULL END AS timestamp_tie_note,
    events.event_type,
    events.product_id,
    events.category_id,
    events.category_code,
    events.brand,
    events.price
FROM phase4.replay_selection_internal selection
JOIN fact_events events USING (user_session)
JOIN phase4.replay_session_alias_map session_aliases USING (replay_type, user_session)
JOIN phase4.replay_user_alias_map user_aliases USING (user_id)
ORDER BY selection.replay_type, display_sequence;

CREATE TABLE phase4.metric_preregistration AS
SELECT * FROM (VALUES
    ('M-FUNNEL-V2C', 'Strict session View-to-Cart rate', 'session',
     'sessions with first_ordered_cart_time not null / valid single-user sessions with at least one view',
     'Non-null session ID; exactly one user; first cart must be strictly later than first view.',
     'Full October window; also calculated separately for all five cart-intensity regimes.',
     'Binary session presence; exact duplicate event rows do not add funnel steps.'),
    ('M-FUNNEL-C2P', 'Strict session Cart-to-Purchase rate', 'session',
     'sessions with first_ordered_purchase_time not null / sessions with first_ordered_cart_time not null',
     'Valid single-user sessions with a qualifying cart after first view; purchase must be strictly later than that cart.',
     'Full October window; also calculated separately for all five cart-intensity regimes.',
     'No checkout steps or order ID; multiple purchase rows are item lines.'),
    ('M-CART-RECOVERY-D7', 'D1-7 later-session purchase recovery among cart abandoners', 'user',
     'eligible index abandoner users with a purchase in a different session on calendar day 1-7 / eligible index abandoner users',
     'One index per user via ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY first_ordered_cart_time, user_session); keep rank 1 with cart date <= 2019-10-24. Abandoner means no qualifying purchase after cart in the index session.',
     'Day 0 is excluded. Recovery requires a purchase in a different session on UTC calendar day 1-7 after the index cart date.',
     'First observed is not proven first ever; recovery is observational and does not identify why the prior session ended.'),
    ('M-COMPLETE-ADJ-D7', 'Recovery-adjusted completion after first ordered cart', 'user',
     '(eligible index users completing in the index session + eligible index abandoners recovered on day 1-7) / all eligible index users',
     'Same one-index-per-user population as M-CART-RECOVERY-D7; index session must have qualifying cart date <= 2019-10-24.',
     'Same-session completion and D1-7 recovery are mutually exclusive user states; day-0 different-session purchase is excluded.',
     'Secondary user-level metric; do not mix its denominator with full-month session C2P.'),
    ('M-RETURN-D7', 'Purchase-indexed D7 observable return', 'user',
     'eligible users with any later session on UTC calendar day 1-7 / users indexed on first-observed purchase date',
     'One index per user via earliest purchase timestamp, breaking ties by user_session; index purchase date <= 2019-10-24 and day 0 excluded.',
     'October-only complete follow-up through Oct 31.',
     'Observable return is not proven habit or causal retention.'),
    ('M-STAGE-GAP-PP', 'Stage-rate difference', 'diagnostic',
     'strict C2P percentage - strict V2C percentage, in percentage points',
     'Uses the separately defined V2C and C2P rates; computed overall and in each regime.',
     'M1-dominant if >= +15pp overall and same sign in at least 4/5 regimes; M2-dominant if <= -15pp with same-sign rule.',
     'Conditional rates have different denominators; this is a bottleneck diagnostic, not causal decomposition.')
) AS t(metric_id, metric_name, grain, formula, eligible_population, time_rule, limitation)
ORDER BY metric_id;

CREATE TABLE phase4.segment_preregistration AS
SELECT * FROM (VALUES
    ('SEG-M1-CATEGORY', 'M1',
     'COALESCE(NULLIF(SPLIT_PART(first_view_category_code, ''.'', 1), ''''), ''unknown'') for each eligible session.',
     'Eligible sessions in the segment >=1000 and >=1% of the full eligible M1 denominator.',
     'Include unknown. Order eligible segments by denominator descending and include whole segments until cumulative coverage first reaches >=75%; never split a segment.',
     'If eligible segments cover <75%, result is Inconclusive. If unknown exceeds 25%, category breadth alone cannot support/refute; first-view price-band sensitivity must have the same direction, otherwise Inconclusive.',
     'Price is secondary only: null=unknown; <=0=zero_or_invalid; positive first-view prices use overall eligible-population quantile_cont cut points at 25/50/75%, computed once and labeled Q1-Q4 with <= upper boundaries. Apply the same minimum-cell, descending coverage, >=75% breadth, and M1 per-segment threshold rules.'),
    ('SEG-M3-CATEGORY', 'M3',
     'COALESCE(NULLIF(SPLIT_PART(index_session_first_view_category_code, ''.'', 1), ''''), ''unknown'') for the session containing the user''s first-observed purchase.',
     'Eligible users in the segment >=1000 and >=1% of the full eligible M3 denominator.',
     'Include unknown. Order eligible segments by denominator descending and include whole segments until cumulative coverage first reaches >=75%; never split a segment.',
     'If eligible segments cover <75%, result is Inconclusive. If unknown exceeds 25%, category breadth alone cannot support/refute; index-session first-view price-band sensitivity must have the same direction, otherwise Inconclusive.',
     'Price is secondary only: null=unknown; <=0=zero_or_invalid; positive index-session first-view prices use overall eligible-population quantile_cont cut points at 25/50/75%, computed once and labeled Q1-Q4 with <= upper boundaries. Apply the same minimum-cell, descending coverage, >=75% breadth, and M3 per-segment threshold rules.')
) AS t(segment_rule_id, mechanism_id, assignment_rule, minimum_cell_rule,
       coverage_accumulation_rule, unknown_handling_rule, secondary_sensitivity_rule)
ORDER BY segment_rule_id;

CREATE TABLE phase4.mechanism_preregistration AS
SELECT * FROM (VALUES
    ('M1', 'Upstream intent gap', 'M-FUNNEL-V2C', 'M-STAGE-GAP-PP', 'SEG-M1-CATEGORY',
     'Valid single-user sessions with a non-null session ID and at least one view; strict cart must occur after the first view.',
     'Low progression is broad before cart: V2C is weak across cart-intensity regimes and high-volume first-view segments while C2P is not comparably weak.',
     'Supported if full-month strict V2C <20%, at least 4 of 5 cart-intensity regimes are <20%, and first-view segments covering at least 75% of eligible sessions are <25%.',
     'Refuted if full-month strict V2C >=30%, at least 4 of 5 regimes are >=25%, and first-view segments covering at least 75% of eligible sessions are >=25%.',
     'Inconclusive otherwise, or if regime/segment direction reverses materially or unknown-category coverage prevents the 75% check.',
     'M1-dominant if M-STAGE-GAP-PP >= +15pp overall and is positive in >=4/5 regimes. If M1 and M2 are both Supported but neither dominance rule passes, label coexisting/no clear dominant mechanism.',
     'Project decision bands, not industry benchmarks; observational telemetry cannot reveal motivation.'),
    ('M2', 'Cart-to-purchase completion gap', 'M-FUNNEL-C2P', 'M-CART-RECOVERY-D7; M-COMPLETE-ADJ-D7; M-STAGE-GAP-PP', NULL,
     'Sessions with a qualifying cart strictly after first view; purchase must occur strictly after that qualifying cart.',
     'High-intent sessions fail after cart across regimes, and only a minority recover with a later purchase in another session.',
     'Supported if full-month strict C2P <40%, at least 4 of 5 regimes are <50%, and D1-7 later-session purchase recovery among fully observable cart abandoners is <25%.',
     'Refuted if full-month strict C2P >=60% and at least 4 of 5 regimes are >=50%, or recovery-adjusted completion is >=75%.',
     'Inconclusive if strict C2P is 40-60%, regimes disagree, or later-session recovery cannot be measured with complete follow-up.',
     'M2-dominant if M-STAGE-GAP-PP <= -15pp overall and is negative in >=4/5 regimes. If M1 and M2 are both Supported but neither dominance rule passes, label coexisting/no clear dominant mechanism.',
     'No checkout, payment, shipping, inventory, or order ID fields; support does not prove checkout UI friction.'),
    ('M3', 'Weak observable return', 'M-RETURN-D7', NULL, 'SEG-M3-CATEGORY',
     'Users indexed on first-observed purchase date on or before 2019-10-24; return is any later session on calendar day 1-7.',
     'Return is weak even among completed purchasers and remains weak across high-coverage first-purchase segments.',
     'Supported if purchase-indexed D7 observable return <15% overall and segments covering at least 75% of eligible users are each <20%.',
     'Refuted if D7 observable return >=30% overall and segments covering at least 75% of eligible users are each >=25%.',
     'Inconclusive if overall D7 is 15-30%, segment results diverge, cells are too small, or complete follow-up coverage is insufficient.',
     'No stage-dominance comparison; M3 may coexist with M1 and/or M2.',
     'First-observed is not proven new; observable return is not habit or causal retention.' )
) AS t(mechanism_id, mechanism_name, primary_metric, secondary_metrics, segment_rule_id,
       eligible_population, distinguishing_prediction, support_rule, refute_rule,
       inconclusive_rule, comparative_interpretation_rule, limitation)
ORDER BY mechanism_id;
