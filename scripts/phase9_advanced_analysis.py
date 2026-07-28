"""Build the Phase 9.1 business-readiness diagnostics in DuckDB.

The core Phase 9 SQL owns the registered session population, outcome, entry
attributes, descriptive driver ranks, and paper experiment. This module adds
the robustness checks that are easier to express as a small reproducible
analysis layer:

* selected-target stability across the five observed rate blocks;
* user-clustered uncertainty and experiment design-effect adjustment;
* direct standardization over observed time and brand-completeness strata;
* Benjamini-Hochberg false-discovery-rate control for brand/product scans; and
* penalized binomial change-point sensitivity on the 31 daily observations.

Only aggregate Phase 9.1 tables are created. Raw user or session identifiers
remain inside the local DuckDB cache and are never returned or exported.
"""

from __future__ import annotations

import argparse
import math
from collections.abc import Sequence
from typing import Any


Z_95 = 1.959963984540054
MIN_SEGMENT_DAYS = 3
CHANGEPOINT_PENALTY_MULTIPLIERS = (1.0, 4.0, 10.0)


def _create_target_stability(con: Any) -> None:
    con.execute(
        f"""
        CREATE OR REPLACE TABLE phase9.target_stability_by_block AS
        WITH labelled AS (
            SELECT
                blocks.block_id,
                blocks.block_start_date,
                blocks.block_end_date,
                blocks.rate_state,
                sessions.representative_user_id,
                sessions.is_vtoc_session::INTEGER AS progressed,
                sessions.is_same_product_vtoc_session::INTEGER
                    AS same_product_progressed,
                sessions.first_view_top_category = target.category_value
                    AND sessions.first_view_price_band
                        = target.price_band_value AS is_target
            FROM phase9.base_view_sessions sessions
            JOIN phase9.observed_rate_blocks blocks
              ON sessions.first_view_date BETWEEN blocks.block_start_date
                                              AND blocks.block_end_date
            CROSS JOIN phase9.selected_test_target target
        ), counts AS (
            SELECT
                block_id,
                MIN(block_start_date) AS block_start_date,
                MIN(block_end_date) AS block_end_date,
                MIN(rate_state) AS rate_state,
                COUNT(*) AS block_view_sessions,
                SUM(progressed) AS block_vtoc_sessions,
                COUNT(*) FILTER (WHERE is_target) AS target_eligible_sessions,
                SUM(progressed) FILTER (WHERE is_target)
                    AS target_progressed_sessions,
                SUM(same_product_progressed) FILTER (WHERE is_target)
                    AS target_same_product_progressed_sessions,
                COUNT(*) FILTER (WHERE NOT is_target)
                    AS comparator_eligible_sessions,
                SUM(progressed) FILTER (WHERE NOT is_target)
                    AS comparator_progressed_sessions
            FROM labelled
            GROUP BY block_id
        ), rates AS (
            SELECT
                *,
                block_vtoc_sessions::DOUBLE / block_view_sessions
                    AS block_vtoc_rate,
                target_progressed_sessions::DOUBLE
                    / target_eligible_sessions AS target_vtoc_rate,
                target_same_product_progressed_sessions::DOUBLE
                    / target_eligible_sessions
                    AS target_same_product_vtoc_rate,
                comparator_progressed_sessions::DOUBLE
                    / comparator_eligible_sessions AS comparator_vtoc_rate
            FROM counts
        ), user_influence AS (
            SELECT
                labelled.block_id,
                labelled.representative_user_id,
                SUM(
                    CASE WHEN is_target
                        THEN progressed - rates.target_vtoc_rate
                        ELSE 0.0
                    END
                ) / rates.target_eligible_sessions AS target_influence,
                SUM(
                    CASE WHEN is_target
                        THEN progressed - rates.target_vtoc_rate
                        ELSE 0.0
                    END
                ) / rates.target_eligible_sessions
                    - SUM(
                        CASE WHEN NOT is_target
                            THEN progressed - rates.comparator_vtoc_rate
                            ELSE 0.0
                        END
                    ) / rates.comparator_eligible_sessions
                    AS difference_influence
            FROM labelled
            JOIN rates USING (block_id)
            GROUP BY
                labelled.block_id,
                labelled.representative_user_id,
                rates.target_eligible_sessions,
                rates.comparator_eligible_sessions
        ), cluster_variance AS (
            SELECT
                block_id,
                COUNT(*) AS cluster_users,
                COUNT(*)::DOUBLE / NULLIF(COUNT(*) - 1, 0)
                    * SUM(POWER(target_influence, 2))
                    AS target_cluster_variance,
                COUNT(*)::DOUBLE / NULLIF(COUNT(*) - 1, 0)
                    * SUM(POWER(difference_influence, 2))
                    AS difference_cluster_variance
            FROM user_influence
            GROUP BY block_id
        ), wilson AS (
            SELECT
                rates.*,
                (
                    target_vtoc_rate
                    + {Z_95 * Z_95}
                        / (2.0 * target_eligible_sessions)
                ) / (
                    1.0 + {Z_95 * Z_95}
                        / target_eligible_sessions
                ) AS wilson_center,
                {Z_95} * SQRT(
                    target_vtoc_rate * (1.0 - target_vtoc_rate)
                        / target_eligible_sessions
                    + {Z_95 * Z_95}
                        / (
                            4.0 * target_eligible_sessions
                                * target_eligible_sessions
                        )
                ) / (
                    1.0 + {Z_95 * Z_95}
                        / target_eligible_sessions
                ) AS wilson_half_width
            FROM rates
        )
        SELECT
            wilson.block_id,
            wilson.block_start_date,
            wilson.block_end_date,
            wilson.rate_state,
            target.target_segment,
            wilson.block_view_sessions,
            wilson.block_vtoc_sessions,
            wilson.block_vtoc_rate,
            wilson.target_eligible_sessions,
            wilson.target_progressed_sessions,
            wilson.target_vtoc_rate,
            wilson.wilson_center - wilson.wilson_half_width
                AS target_wilson_95_low,
            wilson.wilson_center + wilson.wilson_half_width
                AS target_wilson_95_high,
            wilson.target_same_product_vtoc_rate,
            wilson.comparator_eligible_sessions,
            wilson.comparator_progressed_sessions,
            wilson.comparator_vtoc_rate,
            cluster_variance.cluster_users,
            SQRT(cluster_variance.target_cluster_variance)
                AS target_cluster_standard_error,
            GREATEST(
                0.0,
                wilson.target_vtoc_rate
                    - {Z_95}
                        * SQRT(cluster_variance.target_cluster_variance)
            ) AS target_cluster_95_low,
            LEAST(
                1.0,
                wilson.target_vtoc_rate
                    + {Z_95}
                        * SQRT(cluster_variance.target_cluster_variance)
            ) AS target_cluster_95_high,
            wilson.target_vtoc_rate - wilson.block_vtoc_rate
                AS target_gap_vs_block,
            wilson.target_vtoc_rate - wilson.comparator_vtoc_rate
                AS target_gap_vs_comparator,
            SQRT(cluster_variance.difference_cluster_variance)
                AS gap_cluster_standard_error,
            wilson.target_vtoc_rate - wilson.comparator_vtoc_rate
                - {Z_95} * SQRT(
                    cluster_variance.difference_cluster_variance
                ) AS gap_cluster_95_low,
            wilson.target_vtoc_rate - wilson.comparator_vtoc_rate
                + {Z_95} * SQRT(
                    cluster_variance.difference_cluster_variance
                ) AS gap_cluster_95_high,
            wilson.target_vtoc_rate < wilson.block_vtoc_rate
                AS target_below_block,
            wilson.target_vtoc_rate < wilson.comparator_vtoc_rate
                AS target_below_comparator,
            'Post-selection descriptive stability; the target was selected on the full month, so these blocks are not an independent holdout.'
                AS interpretation
        FROM wilson
        JOIN cluster_variance USING (block_id)
        CROSS JOIN phase9.selected_test_target target
        ORDER BY wilson.block_id
        """
    )


def _create_clustered_uncertainty(con: Any) -> None:
    con.execute(
        f"""
        CREATE OR REPLACE TABLE phase9.target_clustered_uncertainty AS
        WITH target_sessions AS (
            SELECT
                sessions.representative_user_id,
                sessions.is_vtoc_session::INTEGER AS progressed
            FROM phase9.base_view_sessions sessions
            CROSS JOIN phase9.selected_test_target target
            WHERE sessions.first_view_top_category = target.category_value
              AND sessions.first_view_price_band = target.price_band_value
        ), totals AS (
            SELECT
                COUNT(*) AS eligible_sessions,
                SUM(progressed) AS progressed_sessions,
                COUNT(DISTINCT representative_user_id) AS distinct_users,
                SUM(progressed)::DOUBLE / COUNT(*) AS vtoc_rate
            FROM target_sessions
        ), user_residuals AS (
            SELECT
                representative_user_id,
                COUNT(*) AS user_sessions,
                SUM(progressed - totals.vtoc_rate) AS cluster_residual
            FROM target_sessions
            CROSS JOIN totals
            GROUP BY representative_user_id
        ), variance AS (
            SELECT
                totals.*,
                totals.vtoc_rate * (1.0 - totals.vtoc_rate)
                    / totals.eligible_sessions AS naive_variance,
                totals.distinct_users::DOUBLE
                    / NULLIF(totals.distinct_users - 1, 0)
                    * SUM(POWER(user_residuals.cluster_residual, 2))
                    / POWER(totals.eligible_sessions, 2)
                    AS cluster_variance,
                AVG(user_residuals.user_sessions)
                    AS mean_sessions_per_user,
                MAX(user_residuals.user_sessions)
                    AS max_sessions_per_user
            FROM user_residuals
            CROSS JOIN totals
            GROUP BY
                totals.eligible_sessions,
                totals.progressed_sessions,
                totals.distinct_users,
                totals.vtoc_rate
        )
        SELECT
            target.target_segment,
            variance.eligible_sessions,
            variance.progressed_sessions,
            variance.distinct_users,
            variance.mean_sessions_per_user,
            variance.max_sessions_per_user,
            variance.vtoc_rate,
            SQRT(variance.naive_variance) AS naive_standard_error,
            GREATEST(
                0.0,
                variance.vtoc_rate
                    - {Z_95} * SQRT(variance.naive_variance)
            ) AS naive_95_low,
            LEAST(
                1.0,
                variance.vtoc_rate
                    + {Z_95} * SQRT(variance.naive_variance)
            ) AS naive_95_high,
            SQRT(variance.cluster_variance) AS cluster_standard_error,
            GREATEST(
                0.0,
                variance.vtoc_rate
                    - {Z_95} * SQRT(variance.cluster_variance)
            ) AS cluster_95_low,
            LEAST(
                1.0,
                variance.vtoc_rate
                    + {Z_95} * SQRT(variance.cluster_variance)
            ) AS cluster_95_high,
            variance.cluster_variance / NULLIF(variance.naive_variance, 0.0)
                AS observed_design_effect,
            GREATEST(
                1.0,
                variance.cluster_variance
                    / NULLIF(variance.naive_variance, 0.0)
            ) AS planning_design_effect,
            variance.eligible_sessions / GREATEST(
                1.0,
                variance.cluster_variance
                    / NULLIF(variance.naive_variance, 0.0)
            ) AS effective_independent_sessions,
            'Intercept-only user-cluster sandwich variance. The planning design effect is floored at 1.0 so historical clustering cannot reduce an independent-session sample bound.'
                AS interpretation
        FROM variance
        CROSS JOIN phase9.selected_test_target target
        """
    )

    con.execute(
        """
        CREATE OR REPLACE TABLE phase9.experiment_cluster_adjustment AS
        SELECT
            sizing.target_segment,
            sizing.mde_label,
            sizing.baseline_vtoc_rate,
            sizing.absolute_mde,
            sizing.treatment_rate,
            sizing.two_sided_alpha,
            sizing.target_power,
            sizing.sessions_per_arm_lower_bound
                AS independent_sessions_per_arm,
            sizing.total_sessions_lower_bound
                AS independent_total_sessions,
            uncertainty.observed_design_effect,
            uncertainty.planning_design_effect,
            CEIL(
                sizing.sessions_per_arm_lower_bound
                    * uncertainty.planning_design_effect
            )::BIGINT AS cluster_adjusted_sessions_per_arm,
            2 * CEIL(
                sizing.sessions_per_arm_lower_bound
                    * uncertainty.planning_design_effect
            )::BIGINT AS cluster_adjusted_total_sessions,
            sizing.average_daily_eligible_sessions,
            CEIL(
                2.0 * sizing.sessions_per_arm_lower_bound
                    * uncertainty.planning_design_effect
                    / sizing.average_daily_eligible_sessions
            )::BIGINT AS cluster_adjusted_calendar_days,
            GREATEST(
                14,
                CEIL(
                    2.0 * sizing.sessions_per_arm_lower_bound
                        * uncertainty.planning_design_effect
                        / sizing.average_daily_eligible_sessions
                )::BIGINT
            ) AS planning_minimum_calendar_days,
            'Historical user clustering adjustment; production sizing must still include ramp, exclusions, allocation loss, and full-week coverage.'
                AS interpretation
        FROM phase9.ab_test_sizing sizing
        CROSS JOIN phase9.target_clustered_uncertainty uncertainty
        ORDER BY sizing.absolute_mde
        """
    )


def _create_adjusted_association(con: Any) -> None:
    con.execute(
        """
        CREATE OR REPLACE TABLE phase9.adjusted_target_association AS
        WITH labelled AS (
            SELECT
                blocks.block_id,
                CASE
                    WHEN sessions.first_view_hour_utc BETWEEN 0 AND 5
                        THEN '00-05'
                    WHEN sessions.first_view_hour_utc BETWEEN 6 AND 11
                        THEN '06-11'
                    WHEN sessions.first_view_hour_utc BETWEEN 12 AND 17
                        THEN '12-17'
                    ELSE '18-23'
                END AS hour_band_utc,
                sessions.first_view_weekday_number,
                CASE
                    WHEN sessions.first_view_brand = 'unknown'
                        THEN 'unknown_brand'
                    ELSE 'known_brand'
                END AS brand_completeness,
                sessions.first_view_top_category = target.category_value
                    AND sessions.first_view_price_band
                        = target.price_band_value AS is_target,
                sessions.is_vtoc_session::INTEGER AS progressed
            FROM phase9.base_view_sessions sessions
            JOIN phase9.observed_rate_blocks blocks
              ON sessions.first_view_date BETWEEN blocks.block_start_date
                                              AND blocks.block_end_date
            CROSS JOIN phase9.selected_test_target target
        ), strata AS (
            SELECT
                block_id,
                hour_band_utc,
                first_view_weekday_number,
                brand_completeness,
                COUNT(*) AS total_sessions,
                COUNT(*) FILTER (WHERE is_target) AS target_sessions,
                SUM(progressed) FILTER (WHERE is_target)
                    AS target_progressed,
                COUNT(*) FILTER (WHERE NOT is_target) AS comparator_sessions,
                SUM(progressed) FILTER (WHERE NOT is_target)
                    AS comparator_progressed
            FROM labelled
            GROUP BY
                block_id,
                hour_band_utc,
                first_view_weekday_number,
                brand_completeness
        ), common_support AS (
            SELECT
                *,
                target_progressed::DOUBLE / target_sessions
                    AS target_rate,
                comparator_progressed::DOUBLE / comparator_sessions
                    AS comparator_rate
            FROM strata
            WHERE target_sessions > 0
              AND comparator_sessions > 0
        ), totals AS (
            SELECT
                COUNT(*) AS all_sessions,
                COUNT(*) FILTER (WHERE is_target) AS target_sessions,
                SUM(progressed) FILTER (WHERE is_target)
                    AS target_progressed,
                COUNT(*) FILTER (WHERE NOT is_target) AS comparator_sessions,
                SUM(progressed) FILTER (WHERE NOT is_target)
                    AS comparator_progressed
            FROM labelled
        ), standardized AS (
            SELECT
                COUNT(*) AS covered_strata,
                SUM(total_sessions) AS covered_population_sessions,
                SUM(total_sessions * target_rate)
                    / SUM(total_sessions) AS standardized_target_rate,
                SUM(total_sessions * comparator_rate)
                    / SUM(total_sessions) AS standardized_comparator_rate
            FROM common_support
        )
        SELECT
            target.target_segment,
            totals.target_sessions,
            totals.target_progressed,
            totals.target_progressed::DOUBLE / totals.target_sessions
                AS crude_target_rate,
            totals.comparator_sessions,
            totals.comparator_progressed,
            totals.comparator_progressed::DOUBLE / totals.comparator_sessions
                AS crude_comparator_rate,
            totals.target_progressed::DOUBLE / totals.target_sessions
                - totals.comparator_progressed::DOUBLE
                    / totals.comparator_sessions AS crude_rate_gap,
            standardized.standardized_target_rate,
            standardized.standardized_comparator_rate,
            standardized.standardized_target_rate
                - standardized.standardized_comparator_rate
                    AS standardized_rate_gap,
            standardized.covered_strata,
            standardized.covered_population_sessions,
            standardized.covered_population_sessions::DOUBLE
                / totals.all_sessions AS covered_population_share,
            'Direct standardization to the portfolio distribution over observed rate block, 6-hour UTC band, weekday, and brand completeness.'
                AS adjustment_set,
            'Adjusted association, not a causal effect. Specific brand/product, channel, device, promotion, inventory, performance, and UI conditions remain uncontrolled or unavailable.'
                AS interpretation
        FROM totals
        CROSS JOIN standardized
        CROSS JOIN phase9.selected_test_target target
        """
    )


def _benjamini_hochberg(p_values: Sequence[float]) -> list[float]:
    count = len(p_values)
    order = sorted(range(count), key=lambda index: p_values[index])
    adjusted = [1.0] * count
    running = 1.0
    for reverse_rank in range(count - 1, -1, -1):
        index = order[reverse_rank]
        rank = reverse_rank + 1
        running = min(running, p_values[index] * count / rank)
        adjusted[index] = min(1.0, running)
    return adjusted


def _create_multiple_comparisons(con: Any) -> None:
    raw_rows = con.execute(
        """
        SELECT
            segments.driver_name,
            segments.segment_value,
            segments.eligible_sessions,
            segments.progressed_sessions,
            segments.vtoc_rate,
            summary.view_sessions - segments.eligible_sessions
                AS rest_eligible_sessions,
            summary.vtoc_sessions - segments.progressed_sessions
                AS rest_progressed_sessions,
            segments.material_segment,
            segments.well_instrumented,
            segments.benchmark_gap_sessions,
            segments.benchmark_gap_rank,
            segments.volume_rank
        FROM phase9.driver_segments segments
        CROSS JOIN phase9.overall_summary summary
        WHERE segments.driver_name IN ('brand', 'product')
          AND segments.material_segment
        ORDER BY segments.driver_name, segments.segment_value
        """
    ).fetchall()

    columns = [
        "driver_name",
        "segment_value",
        "eligible_sessions",
        "progressed_sessions",
        "vtoc_rate",
        "rest_eligible_sessions",
        "rest_progressed_sessions",
        "material_segment",
        "well_instrumented",
        "benchmark_gap_sessions",
        "benchmark_gap_rank",
        "volume_rank",
    ]
    records = [dict(zip(columns, row, strict=True)) for row in raw_rows]

    for record in records:
        rest_rate = (
            record["rest_progressed_sessions"]
            / record["rest_eligible_sessions"]
        )
        pooled_rate = (
            record["progressed_sessions"]
            + record["rest_progressed_sessions"]
        ) / (
            record["eligible_sessions"]
            + record["rest_eligible_sessions"]
        )
        standard_error = math.sqrt(
            pooled_rate
            * (1.0 - pooled_rate)
            * (
                1.0 / record["eligible_sessions"]
                + 1.0 / record["rest_eligible_sessions"]
            )
        )
        rate_difference = record["vtoc_rate"] - rest_rate
        z_score = rate_difference / standard_error
        p_value = math.erfc(abs(z_score) / math.sqrt(2.0))
        record.update(
            {
                "rest_vtoc_rate": rest_rate,
                "rate_difference_vs_rest": rate_difference,
                "pooled_standard_error": standard_error,
                "z_score": z_score,
                "two_sided_p_value": p_value,
            }
        )

    for driver_name in ("brand", "product"):
        family = [
            record
            for record in records
            if record["driver_name"] == driver_name
        ]
        q_values = _benjamini_hochberg(
            [record["two_sided_p_value"] for record in family]
        )
        for record, q_value in zip(family, q_values, strict=True):
            record["bh_fdr_q_value"] = q_value
            record["significant_fdr_05"] = q_value <= 0.05
            record["test_family_size"] = len(family)

    con.execute("DROP TABLE IF EXISTS phase9.driver_multiple_comparisons")
    con.execute(
        """
        CREATE TABLE phase9.driver_multiple_comparisons (
            driver_name VARCHAR,
            segment_value VARCHAR,
            eligible_sessions BIGINT,
            progressed_sessions BIGINT,
            vtoc_rate DOUBLE,
            rest_eligible_sessions BIGINT,
            rest_progressed_sessions BIGINT,
            rest_vtoc_rate DOUBLE,
            rate_difference_vs_rest DOUBLE,
            pooled_standard_error DOUBLE,
            z_score DOUBLE,
            two_sided_p_value DOUBLE,
            bh_fdr_q_value DOUBLE,
            significant_fdr_05 BOOLEAN,
            test_family_size BIGINT,
            material_segment BOOLEAN,
            well_instrumented BOOLEAN,
            benchmark_gap_sessions DOUBLE,
            benchmark_gap_rank BIGINT,
            volume_rank BIGINT,
            interpretation VARCHAR
        )
        """
    )
    con.executemany(
        """
        INSERT INTO phase9.driver_multiple_comparisons VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
        )
        """,
        [
            (
                record["driver_name"],
                record["segment_value"],
                record["eligible_sessions"],
                record["progressed_sessions"],
                record["vtoc_rate"],
                record["rest_eligible_sessions"],
                record["rest_progressed_sessions"],
                record["rest_vtoc_rate"],
                record["rate_difference_vs_rest"],
                record["pooled_standard_error"],
                record["z_score"],
                record["two_sided_p_value"],
                record["bh_fdr_q_value"],
                record["significant_fdr_05"],
                record["test_family_size"],
                record["material_segment"],
                record["well_instrumented"],
                record["benchmark_gap_sessions"],
                record["benchmark_gap_rank"],
                record["volume_rank"],
                "Exploratory segment-versus-rest two-proportion comparison with Benjamini-Hochberg FDR control within the material brand or product family; not a causal estimate.",
            )
            for record in records
        ],
    )


def _binomial_deviance_cost(
    prefix_sessions: Sequence[int],
    prefix_progressed: Sequence[int],
    start: int,
    stop: int,
) -> float:
    sessions = prefix_sessions[stop] - prefix_sessions[start]
    progressed = prefix_progressed[stop] - prefix_progressed[start]
    failures = sessions - progressed
    rate = progressed / sessions
    log_likelihood = 0.0
    if progressed:
        log_likelihood += progressed * math.log(rate)
    if failures:
        log_likelihood += failures * math.log1p(-rate)
    return -2.0 * log_likelihood


def _optimal_segments(
    daily_rows: Sequence[tuple[Any, int, int]],
    penalty: float,
) -> tuple[list[tuple[int, int]], float]:
    count = len(daily_rows)
    prefix_sessions = [0]
    prefix_progressed = [0]
    for _, sessions, progressed in daily_rows:
        prefix_sessions.append(prefix_sessions[-1] + sessions)
        prefix_progressed.append(prefix_progressed[-1] + progressed)

    best = [math.inf] * (count + 1)
    previous: list[int | None] = [None] * (count + 1)
    best[0] = -penalty

    for stop in range(MIN_SEGMENT_DAYS, count + 1):
        for start in range(0, stop - MIN_SEGMENT_DAYS + 1):
            if start and start < MIN_SEGMENT_DAYS:
                continue
            if not math.isfinite(best[start]):
                continue
            value = (
                best[start]
                + _binomial_deviance_cost(
                    prefix_sessions,
                    prefix_progressed,
                    start,
                    stop,
                )
                + penalty
            )
            if value < best[stop]:
                best[stop] = value
                previous[stop] = start

    if previous[count] is None:
        raise RuntimeError("No valid change-point segmentation was found")

    segments: list[tuple[int, int]] = []
    stop = count
    while stop:
        start = previous[stop]
        if start is None:
            raise RuntimeError("Change-point backtracking failed")
        segments.append((start, stop))
        stop = start
    segments.reverse()
    return segments, best[count]


def _create_changepoints(con: Any) -> None:
    daily_rows = con.execute(
        """
        SELECT first_view_date, view_sessions, vtoc_sessions
        FROM phase9.daily_mix_baseline
        ORDER BY first_view_date
        """
    ).fetchall()
    total_sessions = sum(row[1] for row in daily_rows)
    base_penalty = math.log(total_sessions)

    summary_rows: list[tuple[Any, ...]] = []
    boundary_rows: list[dict[str, Any]] = []
    boundary_sets: dict[str, set[Any]] = {}

    for multiplier in CHANGEPOINT_PENALTY_MULTIPLIERS:
        policy = f"{multiplier:g}x session-BIC"
        penalty = multiplier * base_penalty
        segments, objective = _optimal_segments(daily_rows, penalty)
        boundaries = {daily_rows[start][0] for start, _ in segments[1:]}
        boundary_sets[policy] = boundaries
        summary_rows.append(
            (
                policy,
                multiplier,
                penalty,
                MIN_SEGMENT_DAYS,
                len(segments),
                len(segments) - 1,
                ", ".join(str(item) for item in sorted(boundaries)),
                objective,
                "Global dynamic-programming segmentation of daily binomial View-to-Cart outcomes. Sensitivity policies vary the penalty; boundaries are diagnostic candidates, not named business regimes.",
            )
        )

        for boundary_order, segment_index in enumerate(
            range(1, len(segments)),
            start=1,
        ):
            previous_start, previous_stop = segments[segment_index - 1]
            current_start, current_stop = segments[segment_index]
            previous_sessions = sum(
                row[1] for row in daily_rows[previous_start:previous_stop]
            )
            previous_progressed = sum(
                row[2] for row in daily_rows[previous_start:previous_stop]
            )
            current_sessions = sum(
                row[1] for row in daily_rows[current_start:current_stop]
            )
            current_progressed = sum(
                row[2] for row in daily_rows[current_start:current_stop]
            )
            boundary_rows.append(
                {
                    "penalty_policy": policy,
                    "penalty_multiplier": multiplier,
                    "changepoint_order": boundary_order,
                    "boundary_date": daily_rows[current_start][0],
                    "previous_segment_start": daily_rows[previous_start][0],
                    "previous_segment_end": daily_rows[previous_stop - 1][0],
                    "current_segment_start": daily_rows[current_start][0],
                    "current_segment_end": daily_rows[current_stop - 1][0],
                    "previous_segment_days": previous_stop - previous_start,
                    "current_segment_days": current_stop - current_start,
                    "previous_view_sessions": previous_sessions,
                    "current_view_sessions": current_sessions,
                    "previous_vtoc_rate": (
                        previous_progressed / previous_sessions
                    ),
                    "current_vtoc_rate": current_progressed / current_sessions,
                    "rate_change": (
                        current_progressed / current_sessions
                        - previous_progressed / previous_sessions
                    ),
                }
            )

    policy_count = len(boundary_sets)
    for row in boundary_rows:
        support = sum(
            row["boundary_date"] in boundaries
            for boundaries in boundary_sets.values()
        )
        row["sensitivity_support_count"] = support
        row["supported_by_all_policies"] = support == policy_count

    con.execute("DROP TABLE IF EXISTS phase9.changepoint_sensitivity")
    con.execute(
        """
        CREATE TABLE phase9.changepoint_sensitivity (
            penalty_policy VARCHAR,
            penalty_multiplier DOUBLE,
            penalty_value DOUBLE,
            minimum_segment_days BIGINT,
            segment_count BIGINT,
            changepoint_count BIGINT,
            changepoint_dates VARCHAR,
            penalized_objective DOUBLE,
            interpretation VARCHAR
        )
        """
    )
    con.executemany(
        "INSERT INTO phase9.changepoint_sensitivity VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        summary_rows,
    )

    con.execute("DROP TABLE IF EXISTS phase9.changepoint_boundaries")
    con.execute(
        """
        CREATE TABLE phase9.changepoint_boundaries (
            penalty_policy VARCHAR,
            penalty_multiplier DOUBLE,
            changepoint_order BIGINT,
            boundary_date DATE,
            previous_segment_start DATE,
            previous_segment_end DATE,
            current_segment_start DATE,
            current_segment_end DATE,
            previous_segment_days BIGINT,
            current_segment_days BIGINT,
            previous_view_sessions BIGINT,
            current_view_sessions BIGINT,
            previous_vtoc_rate DOUBLE,
            current_vtoc_rate DOUBLE,
            rate_change DOUBLE,
            sensitivity_support_count BIGINT,
            supported_by_all_policies BOOLEAN,
            interpretation VARCHAR
        )
        """
    )
    con.executemany(
        """
        INSERT INTO phase9.changepoint_boundaries VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
        )
        """,
        [
            (
                row["penalty_policy"],
                row["penalty_multiplier"],
                row["changepoint_order"],
                row["boundary_date"],
                row["previous_segment_start"],
                row["previous_segment_end"],
                row["current_segment_start"],
                row["current_segment_end"],
                row["previous_segment_days"],
                row["current_segment_days"],
                row["previous_view_sessions"],
                row["current_view_sessions"],
                row["previous_vtoc_rate"],
                row["current_vtoc_rate"],
                row["rate_change"],
                row["sensitivity_support_count"],
                row["supported_by_all_policies"],
                "Formal sensitivity boundary from penalized daily binomial segmentation; investigate against external operational logs before assigning a business cause.",
            )
            for row in boundary_rows
        ],
    )


def _create_contract_qa_and_summary(con: Any) -> None:
    con.execute(
        """
        CREATE OR REPLACE TABLE phase9.advanced_analysis_contract AS
        SELECT * FROM (VALUES
            (
                'target_stability',
                'Evaluate the full-month-selected apparel Q1 target in each observed rate block; descriptive post-selection stability, not holdout confirmation.'
            ),
            (
                'clustered_uncertainty',
                'Estimate intercept-only user-cluster sandwich variance and use a planning design effect floored at 1.0.'
            ),
            (
                'adjusted_association',
                'Directly standardize target and all-other-session rates over rate block, 6-hour UTC band, weekday, and brand completeness.'
            ),
            (
                'multiple_comparisons',
                'Compare each material brand/product segment with its complement and control Benjamini-Hochberg FDR within each driver family.'
            ),
            (
                'changepoint_sensitivity',
                'Use global penalized binomial segmentation with at least three days per segment and 1x, 4x, and 10x session-BIC penalties.'
            ),
            (
                'causal_boundary',
                'All historical outputs remain associative. Only a prospective randomized test can estimate product lift.'
            )
        ) contract(contract_item, locked_definition)
        ORDER BY contract_item
        """
    )

    con.execute(
        """
        CREATE OR REPLACE TABLE phase9.qa_checks_v91 AS
        WITH target_blocks AS (
            SELECT
                COUNT(*) AS block_rows,
                BOOL_AND(target_below_block) AS below_block_all,
                BOOL_AND(target_below_comparator) AS below_comparator_all,
                BOOL_AND(target_eligible_sessions > 0) AS positive_denominators
            FROM phase9.target_stability_by_block
        ), cluster AS (
            SELECT
                COUNT(*) AS rows_found,
                BOOL_AND(cluster_standard_error > 0) AS positive_cluster_se,
                BOOL_AND(planning_design_effect >= 1.0)
                    AS conservative_design_effect,
                BOOL_AND(cluster_95_low <= vtoc_rate
                    AND vtoc_rate <= cluster_95_high) AS interval_contains_rate
            FROM phase9.target_clustered_uncertainty
        ), adjusted AS (
            SELECT
                COUNT(*) AS rows_found,
                BOOL_AND(covered_population_share >= 0.99)
                    AS sufficient_common_support,
                BOOL_AND(standardized_target_rate BETWEEN 0 AND 1)
                    AS target_rate_valid,
                BOOL_AND(standardized_comparator_rate BETWEEN 0 AND 1)
                    AS comparator_rate_valid
            FROM phase9.adjusted_target_association
        ), multiplicity AS (
            SELECT
                COUNT(DISTINCT driver_name) AS driver_families,
                BOOL_AND(two_sided_p_value BETWEEN 0 AND 1) AS p_values_valid,
                BOOL_AND(bh_fdr_q_value BETWEEN 0 AND 1) AS q_values_valid,
                BOOL_AND(bh_fdr_q_value + 1e-15 >= two_sided_p_value)
                    AS q_not_below_p
            FROM phase9.driver_multiple_comparisons
        ), changepoints AS (
            SELECT
                COUNT(*) AS policy_rows,
                BOOL_AND(changepoint_count > 0) AS boundaries_found,
                BOOL_AND(minimum_segment_days = 3) AS minimum_days_locked
            FROM phase9.changepoint_sensitivity
        ), sizing AS (
            SELECT
                COUNT(*) AS sizing_rows,
                BOOL_AND(
                    cluster_adjusted_sessions_per_arm
                        >= independent_sessions_per_arm
                ) AS no_downward_adjustment,
                BOOL_AND(planning_minimum_calendar_days >= 14)
                    AS minimum_duration_enforced
            FROM phase9.experiment_cluster_adjustment
        ), advanced_checks AS (
            SELECT
                'QA-09' AS check_id,
                'Selected target is represented and below both block and non-target rates in all five observed blocks'
                    AS check_name,
                block_rows = 5
                    AND below_block_all
                    AND below_comparator_all
                    AND positive_denominators AS passed,
                '5/TRUE/TRUE/TRUE' AS expected_value,
                block_rows::VARCHAR || '/'
                    || below_block_all::VARCHAR || '/'
                    || below_comparator_all::VARCHAR || '/'
                    || positive_denominators::VARCHAR AS observed_value
            FROM target_blocks
            UNION ALL
            SELECT
                'QA-10',
                'User-clustered target uncertainty and conservative planning design effect are valid',
                rows_found = 1
                    AND positive_cluster_se
                    AND conservative_design_effect
                    AND interval_contains_rate,
                '1/TRUE/TRUE/TRUE',
                rows_found::VARCHAR || '/'
                    || positive_cluster_se::VARCHAR || '/'
                    || conservative_design_effect::VARCHAR || '/'
                    || interval_contains_rate::VARCHAR
            FROM cluster
            UNION ALL
            SELECT
                'QA-11',
                'Direct standardization has sufficient common support and valid rates',
                rows_found = 1
                    AND sufficient_common_support
                    AND target_rate_valid
                    AND comparator_rate_valid,
                '1/TRUE/TRUE/TRUE',
                rows_found::VARCHAR || '/'
                    || sufficient_common_support::VARCHAR || '/'
                    || target_rate_valid::VARCHAR || '/'
                    || comparator_rate_valid::VARCHAR
            FROM adjusted
            UNION ALL
            SELECT
                'QA-12',
                'Brand and product multiple-comparison families have valid p and BH-FDR q values',
                driver_families = 2
                    AND p_values_valid
                    AND q_values_valid
                    AND q_not_below_p,
                '2/TRUE/TRUE/TRUE',
                driver_families::VARCHAR || '/'
                    || p_values_valid::VARCHAR || '/'
                    || q_values_valid::VARCHAR || '/'
                    || q_not_below_p::VARCHAR
            FROM multiplicity
            UNION ALL
            SELECT
                'QA-13',
                'Three formal change-point sensitivity policies execute with the locked minimum segment length',
                policy_rows = 3
                    AND boundaries_found
                    AND minimum_days_locked,
                '3/TRUE/TRUE',
                policy_rows::VARCHAR || '/'
                    || boundaries_found::VARCHAR || '/'
                    || minimum_days_locked::VARCHAR
            FROM changepoints
            UNION ALL
            SELECT
                'QA-14',
                'Cluster-adjusted experiment sizing never reduces the independent bound and enforces 14 days',
                sizing_rows = 3
                    AND no_downward_adjustment
                    AND minimum_duration_enforced,
                '3/TRUE/TRUE',
                sizing_rows::VARCHAR || '/'
                    || no_downward_adjustment::VARCHAR || '/'
                    || minimum_duration_enforced::VARCHAR
            FROM sizing
        )
        SELECT * FROM phase9.qa_checks
        UNION ALL
        SELECT * FROM advanced_checks
        ORDER BY check_id
        """
    )

    con.execute(
        """
        CREATE OR REPLACE TABLE phase9.evidence_summary_v91 AS
        WITH base AS (
            SELECT * FROM phase9.evidence_summary
        ), stability AS (
            SELECT
                COUNT(*) AS evaluated_target_blocks,
                BOOL_AND(target_below_block) AS target_below_all_blocks,
                BOOL_AND(target_below_comparator)
                    AS target_below_all_comparators,
                MIN(target_vtoc_rate) AS minimum_block_target_vtoc_rate,
                MAX(target_vtoc_rate) AS maximum_block_target_vtoc_rate
            FROM phase9.target_stability_by_block
        ), cluster AS (
            SELECT * FROM phase9.target_clustered_uncertainty
        ), adjusted AS (
            SELECT * FROM phase9.adjusted_target_association
        ), multiplicity AS (
            SELECT
                COUNT(*) FILTER (
                    WHERE driver_name = 'brand'
                      AND significant_fdr_05
                ) AS significant_material_brands_fdr_05,
                COUNT(*) FILTER (
                    WHERE driver_name = 'product'
                      AND significant_fdr_05
                ) AS significant_material_products_fdr_05
            FROM phase9.driver_multiple_comparisons
        ), changepoints AS (
            SELECT
                COUNT(DISTINCT penalty_policy) AS changepoint_policy_count,
                COUNT(DISTINCT boundary_date) FILTER (
                    WHERE supported_by_all_policies
                ) AS consensus_changepoint_count
            FROM phase9.changepoint_boundaries
        ), qa AS (
            SELECT BOOL_AND(passed) AS all_qa_passed_v91
            FROM phase9.qa_checks_v91
        )
        SELECT
            base.* EXCLUDE (all_qa_passed, decision_summary),
            base.all_qa_passed AS base_qa_passed,
            stability.evaluated_target_blocks,
            stability.target_below_all_blocks,
            stability.target_below_all_comparators,
            stability.minimum_block_target_vtoc_rate,
            stability.maximum_block_target_vtoc_rate,
            cluster.cluster_standard_error AS target_cluster_standard_error,
            cluster.cluster_95_low AS target_cluster_95_low,
            cluster.cluster_95_high AS target_cluster_95_high,
            cluster.observed_design_effect,
            cluster.planning_design_effect,
            adjusted.crude_rate_gap AS target_crude_rate_gap,
            adjusted.standardized_target_rate,
            adjusted.standardized_comparator_rate,
            adjusted.standardized_rate_gap,
            adjusted.covered_population_share
                AS standardization_covered_population_share,
            multiplicity.significant_material_brands_fdr_05,
            multiplicity.significant_material_products_fdr_05,
            changepoints.changepoint_policy_count,
            changepoints.consensus_changepoint_count,
            qa.all_qa_passed_v91 AS all_qa_passed,
            CASE
                WHEN qa.all_qa_passed_v91 THEN
                    'The selected apparel Q1 slice remains below portfolio and non-target rates in every observed block, and its standardized association remains negative. User-clustered uncertainty, FDR-controlled scans, and formal change-point sensitivity strengthen prioritization but do not establish cause; audit operational boundaries and validate a specific remedy prospectively.'
                ELSE
                    'Phase 9.1 evidence is not ready because one or more QA checks failed.'
            END AS decision_summary
        FROM base
        CROSS JOIN stability
        CROSS JOIN cluster
        CROSS JOIN adjusted
        CROSS JOIN multiplicity
        CROSS JOIN changepoints
        CROSS JOIN qa
        """
    )


def build_advanced_tables(con: Any) -> None:
    """Create all aggregate Phase 9.1 tables on an executed Phase 9 schema."""

    _create_target_stability(con)
    _create_clustered_uncertainty(con)
    _create_adjusted_association(con)
    _create_multiple_comparisons(con)
    _create_changepoints(con)
    _create_contract_qa_and_summary(con)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build Phase 9.1 tables in an existing DuckDB database."
    )
    parser.add_argument("database", help="Path to the project DuckDB database")
    args = parser.parse_args()

    import duckdb

    con = duckdb.connect(args.database)
    try:
        con.execute("PRAGMA threads=4")
        build_advanced_tables(con)
        rows = con.execute(
            """
            SELECT check_id, passed, observed_value
            FROM phase9.qa_checks_v91
            ORDER BY check_id
            """
        ).fetchall()
        for check_id, passed, observed_value in rows:
            print(f"{check_id}: {'PASS' if passed else 'FAIL'} ({observed_value})")
        return 0 if all(row[1] for row in rows) else 1
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
