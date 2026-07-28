from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "phase9"
OUTPUT = REPORT_DIR / "report_artifact.json"


def read_rows(filename: str) -> list[dict[str, str]]:
    with (REPORT_DIR / filename).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def number(value: str) -> float:
    return float(value)


def integer(value: str) -> int:
    return int(round(float(value)))


def percent(value: float) -> str:
    return f"{100.0 * value:.2f}%"


run = read_rows("run_metadata.csv")[0]
summary = read_rows("overall_summary.csv")[0]
target = read_rows("selected_test_target.csv")[0]
evidence = read_rows("evidence_summary.csv")[0]
daily = read_rows("daily_mix_baseline.csv")
blocks = read_rows("observed_rate_blocks.csv")
stability = read_rows("target_stability_by_block.csv")
clustered = read_rows("target_clustered_uncertainty.csv")[0]
adjusted = read_rows("adjusted_target_association.csv")[0]
multiple_comparisons = read_rows("driver_multiple_comparisons.csv")
cluster_sizing = read_rows("experiment_cluster_adjustment.csv")
changepoints = read_rows("changepoint_sensitivity.csv")
changepoint_boundaries = read_rows("changepoint_boundaries.csv")
category_price = read_rows("category_price_priority.csv")
recommendations = read_rows("recommendation_register.csv")
test_plan = read_rows("ab_test_plan.csv")
sizing = read_rows("ab_test_sizing.csv")
scenarios = read_rows("opportunity_scenarios.csv")

generated_at = (
    run["built_at_utc"]
    if run["built_at_utc"].endswith("Z")
    else run["built_at_utc"].replace("+00:00", "Z")
)
engine = run["engine"]

common_filters = [
    "Source window is October 1 through October 31, 2019 (UTC).",
    "Sessions with null session IDs or more than one user ID are excluded.",
    "Primary outcome requires a cart event strictly later than the first view in the same session.",
    "Driver attributes are assigned at the deterministic first view.",
]

sources = [
    {
        "id": "source_summary",
        "label": "Phase 9 portfolio summary",
        "path": "reports/phase9/overall_summary.csv",
        "query": {
            "engine": engine,
            "language": "SQL",
            "executed_at": generated_at,
            "description": "Returns the valid View-session population, ordered View-to-Cart outcome, losses, users, and entry-attribute completeness.",
            "sql": "SELECT * FROM phase9.overall_summary;",
            "tables_used": ["phase9.overall_summary"],
            "filters": common_filters,
            "metric_definitions": [
                "VtoC rate = VtoC sessions / View sessions.",
                "View-stage loss = View sessions - VtoC sessions.",
                "Unknown shares use the first-view category or brand assignment.",
            ],
        },
    },
    {
        "id": "source_daily",
        "label": "Phase 9 daily entry-mix baseline",
        "path": "reports/phase9/daily_mix_baseline.csv",
        "query": {
            "engine": engine,
            "language": "SQL",
            "executed_at": generated_at,
            "description": "Returns daily actual VtoC rates and leave-one-day-out expected rates based on the observed first-view category-price mix.",
            "sql": "SELECT * FROM phase9.daily_mix_baseline ORDER BY first_view_date;",
            "tables_used": ["phase9.daily_mix_baseline"],
            "filters": common_filters,
            "metric_definitions": [
                "Daily actual VtoC rate = daily VtoC sessions / daily View sessions.",
                "Entry-mix expected rate = the daily category-price composition weighted by leave-one-day-out monthly cell rates.",
                "Residual = actual VtoC rate - entry-mix expected VtoC rate.",
            ],
        },
    },
    {
        "id": "source_blocks",
        "label": "Phase 9 observed rate blocks",
        "path": "reports/phase9/observed_rate_blocks.csv",
        "query": {
            "engine": engine,
            "language": "SQL",
            "executed_at": generated_at,
            "description": "Groups consecutive dates whose VtoC rate is on the same side of the full-month rate.",
            "sql": "SELECT * FROM phase9.observed_rate_blocks ORDER BY block_id;",
            "tables_used": ["phase9.observed_rate_blocks"],
            "filters": common_filters,
            "metric_definitions": [
                "Rate state is at-or-above or below the full-month VtoC rate.",
                "Block residual = block actual VtoC rate - weighted entry-mix expected VtoC rate.",
            ],
        },
    },
    {
        "id": "source_stability",
        "label": "Phase 9.1 selected-target stability",
        "path": "reports/phase9/target_stability_by_block.csv",
        "query": {
            "engine": engine,
            "language": "SQL",
            "executed_at": generated_at,
            "description": "Returns apparel Q1 and all-other-session VtoC rates, user-clustered intervals, and rate gaps in each observed block.",
            "sql": "SELECT * FROM phase9.target_stability_by_block ORDER BY block_id;",
            "tables_used": ["phase9.target_stability_by_block"],
            "filters": common_filters
            + [
                "The target was selected on the full month and then evaluated descriptively in all five observed blocks.",
            ],
            "metric_definitions": [
                "Target VtoC rate = target progressed sessions / target eligible sessions within the block.",
                "Comparator VtoC rate = all non-target progressed sessions / all non-target eligible sessions within the block.",
                "Uncertainty uses a user-cluster sandwich variance; this is post-selection stability, not holdout confirmation.",
            ],
        },
    },
    {
        "id": "source_adjusted",
        "label": "Phase 9.1 adjusted target association",
        "path": "reports/phase9/adjusted_target_association.csv",
        "query": {
            "engine": engine,
            "language": "SQL",
            "executed_at": generated_at,
            "description": "Returns crude and directly standardized apparel Q1 versus all-other-session VtoC rates.",
            "sql": "SELECT * FROM phase9.adjusted_target_association;",
            "tables_used": ["phase9.adjusted_target_association"],
            "filters": common_filters,
            "metric_definitions": [
                "Direct standardization uses the portfolio distribution over observed rate block, 6-hour UTC band, weekday, and brand completeness.",
                "The standardized gap is an adjusted historical association, not a causal product effect.",
            ],
        },
    },
    {
        "id": "source_multiplicity",
        "label": "Phase 9.1 multiplicity-controlled driver scans",
        "path": "reports/phase9/driver_multiple_comparisons.csv",
        "query": {
            "engine": engine,
            "language": "SQL",
            "executed_at": generated_at,
            "description": "Returns material brand and product rates versus their complements with Benjamini-Hochberg FDR control.",
            "sql": (
                "SELECT * FROM phase9.driver_multiple_comparisons "
                "ORDER BY driver_name, bh_fdr_q_value, segment_value;"
            ),
            "tables_used": ["phase9.driver_multiple_comparisons"],
            "filters": common_filters
            + [
                "Brand tests require at least 10,000 View sessions; product tests require at least 5,000.",
            ],
            "metric_definitions": [
                "Each segment is compared with all other sessions in the same material driver family.",
                "BH-FDR q-values control the expected false-discovery proportion within brand and product families.",
            ],
        },
    },
    {
        "id": "source_changepoints",
        "label": "Phase 9.1 formal change-point sensitivity",
        "path": "reports/phase9/changepoint_sensitivity.csv",
        "query": {
            "engine": engine,
            "language": "SQL",
            "executed_at": generated_at,
            "description": "Returns global penalized binomial daily change-point solutions under three penalty strengths.",
            "sql": (
                "SELECT * FROM phase9.changepoint_sensitivity "
                "ORDER BY penalty_multiplier;"
            ),
            "tables_used": [
                "phase9.changepoint_sensitivity",
                "phase9.changepoint_boundaries",
            ],
            "filters": common_filters
            + [
                "Every fitted segment contains at least three complete days.",
            ],
            "metric_definitions": [
                "Change points minimize daily binomial deviance plus a session-BIC penalty.",
                "Consensus boundaries appear under all 1x, 4x, and 10x session-BIC policies.",
            ],
        },
    },
    {
        "id": "source_segments",
        "label": "Phase 9 category-price priority output",
        "path": "reports/phase9/category_price_priority.csv",
        "query": {
            "engine": engine,
            "language": "SQL",
            "executed_at": generated_at,
            "description": "Returns material first-view category-price slices with ordered and same-product VtoC rates and descriptive benchmark gaps.",
            "sql": (
                "SELECT * FROM phase9.driver_segments "
                "WHERE driver_name = 'category_price' AND material_segment "
                "ORDER BY benchmark_gap_sessions DESC, eligible_sessions DESC, segment_value;"
            ),
            "tables_used": ["phase9.driver_segments"],
            "filters": common_filters
            + [
                "Material category-price cells have at least 1,000 View sessions and at least 1% of all View sessions.",
                "The report chart excludes unknown categories and invalid price bands.",
            ],
            "metric_definitions": [
                "Benchmark gap = MAX(0, full-month VtoC rate - segment VtoC rate).",
                "Benchmark-gap sessions = eligible sessions * benchmark gap.",
                "Benchmark-gap sessions are a prioritization quantity, not recoverable sessions or a forecast.",
            ],
        },
    },
    {
        "id": "source_recommendations",
        "label": "Phase 9 recommendation register",
        "path": "reports/phase9/recommendation_register.csv",
        "query": {
            "engine": engine,
            "language": "SQL",
            "executed_at": generated_at,
            "description": "Returns evidence-bounded recommendations, actions, and decision gates.",
            "sql": "SELECT * FROM phase9.recommendation_register ORDER BY priority;",
            "tables_used": ["phase9.recommendation_register"],
            "filters": common_filters,
            "metric_definitions": [
                "Recommendations separate historical association, data quality, and prospective validation.",
            ],
        },
    },
    {
        "id": "source_test_plan",
        "label": "Phase 9 prospective A/B plan",
        "path": "reports/phase9/ab_test_plan.csv",
        "query": {
            "engine": engine,
            "language": "SQL",
            "executed_at": generated_at,
            "description": "Returns the locked decision, exposure, randomization, metrics, guardrails, duration, and decision rule for a prospective test.",
            "sql": "SELECT * FROM phase9.ab_test_plan ORDER BY plan_order;",
            "tables_used": ["phase9.ab_test_plan"],
            "filters": common_filters,
            "metric_definitions": [
                "Primary metric uses the canonical same-session ordered VtoC definition.",
                "Randomization is sticky 50/50 by user_id with user-clustered inference.",
            ],
        },
    },
    {
        "id": "source_sizing",
        "label": "Phase 9.1 user-cluster-adjusted experiment sizing",
        "path": "reports/phase9/experiment_cluster_adjustment.csv",
        "query": {
            "engine": engine,
            "language": "SQL",
            "executed_at": generated_at,
            "description": "Returns independent-session bounds and their historical user-clustering adjustments for the selected segment.",
            "sql": (
                "SELECT * FROM phase9.experiment_cluster_adjustment "
                "ORDER BY absolute_mde;"
            ),
            "tables_used": [
                "phase9.ab_test_sizing",
                "phase9.target_clustered_uncertainty",
                "phase9.experiment_cluster_adjustment",
            ],
            "filters": common_filters,
            "metric_definitions": [
                "Two-sided alpha = 0.05 and target power = 0.80.",
                "The historical planning design effect is user-cluster variance divided by independent-session variance, floored at 1.0.",
                "Production sizing must still account for ramp, exclusions, allocation loss, and full-week coverage.",
            ],
        },
    },
    {
        "id": "source_scenarios",
        "label": "Phase 9 arithmetic opportunity scenarios",
        "path": "reports/phase9/opportunity_scenarios.csv",
        "query": {
            "engine": engine,
            "language": "SQL",
            "executed_at": generated_at,
            "description": "Returns portfolio-wide arithmetic session equivalents for illustrative absolute VtoC changes.",
            "sql": "SELECT * FROM phase9.opportunity_scenarios ORDER BY absolute_vtoc_delta;",
            "tables_used": ["phase9.opportunity_scenarios"],
            "filters": common_filters,
            "metric_definitions": [
                "Additional VtoC sessions = View sessions * illustrative absolute VtoC change.",
                "Downstream VtoCtoP session equivalents assume the observed CtoP rate remains stable.",
                "Scenarios are arithmetic illustrations, not forecasts.",
            ],
        },
    },
]

daily_rates = []
for row in daily:
    context = {
        "first_view_date": row["first_view_date"],
        "view_sessions": integer(row["view_sessions"]),
        "vtoc_sessions": integer(row["vtoc_sessions"]),
        "actual_vtoc_rate": number(row["actual_vtoc_rate"]),
        "entry_mix_expected_vtoc_rate": number(
            row["entry_mix_expected_vtoc_rate"]
        ),
        "residual_vs_entry_mix": number(row["residual_vs_entry_mix"]),
    }
    daily_rates.append(
        {
            **context,
            "series": "Actual VtoC",
            "rate": context["actual_vtoc_rate"],
        }
    )
    daily_rates.append(
        {
            **context,
            "series": "Entry-mix expected",
            "rate": context["entry_mix_expected_vtoc_rate"],
        }
    )

known_gap_rows = [
    row
    for row in category_price
    if row["well_instrumented"].lower() == "true"
    and number(row["benchmark_gap_sessions"]) > 0
]
known_gap_rows.sort(
    key=lambda row: (
        -number(row["benchmark_gap_sessions"]),
        -integer(row["eligible_sessions"]),
        row["segment_value"],
    )
)
segment_gaps = [
    {
        "segment": row["segment_value"],
        "category": row["category_value"],
        "price_band": row["price_band_value"],
        "eligible_sessions": integer(row["eligible_sessions"]),
        "progressed_sessions": integer(row["progressed_sessions"]),
        "vtoc_rate": number(row["vtoc_rate"]),
        "same_product_vtoc_rate": number(row["same_product_vtoc_rate"]),
        "denominator_share": number(row["denominator_share"]),
        "benchmark_gap_sessions": number(row["benchmark_gap_sessions"]),
        "overall_vtoc_rate": number(row["overall_vtoc_rate"]),
    }
    for row in known_gap_rows[:6]
]

block_rows = [
    {
        "block_id": integer(row["block_id"]),
        "period": f"{row['block_start_date']} to {row['block_end_date']}",
        "block_start_date": row["block_start_date"],
        "block_end_date": row["block_end_date"],
        "observed_days": integer(row["observed_days"]),
        "rate_state": row["rate_state"].replace("_", " "),
        "view_sessions": integer(row["view_sessions"]),
        "actual_vtoc_rate": number(row["actual_vtoc_rate"]),
        "entry_mix_expected_vtoc_rate": number(
            row["entry_mix_expected_vtoc_rate"]
        ),
        "residual_vs_entry_mix": number(row["residual_vs_entry_mix"]),
    }
    for row in blocks
]

target_stability_rates = []
for row in stability:
    block_label = (
        f"B{integer(row['block_id'])}: Oct "
        f"{integer(row['block_start_date'][-2:])}–"
        f"{integer(row['block_end_date'][-2:])}"
    )
    context = {
        "block_id": integer(row["block_id"]),
        "block_label": block_label,
        "block_start_date": row["block_start_date"],
        "block_end_date": row["block_end_date"],
        "target_eligible_sessions": integer(row["target_eligible_sessions"]),
        "comparator_eligible_sessions": integer(
            row["comparator_eligible_sessions"]
        ),
        "target_cluster_95_low": number(row["target_cluster_95_low"]),
        "target_cluster_95_high": number(row["target_cluster_95_high"]),
        "target_gap_vs_comparator": number(
            row["target_gap_vs_comparator"]
        ),
    }
    target_stability_rates.append(
        {
            **context,
            "series": target["target_segment"],
            "rate": number(row["target_vtoc_rate"]),
        }
    )
    target_stability_rates.append(
        {
            **context,
            "series": "All other View sessions",
            "rate": number(row["comparator_vtoc_rate"]),
        }
    )

adjusted_rows = [
    {
        "comparison_group": target["target_segment"],
        "eligible_sessions": integer(adjusted["target_sessions"]),
        "crude_vtoc_rate": number(adjusted["crude_target_rate"]),
        "standardized_vtoc_rate": number(
            adjusted["standardized_target_rate"]
        ),
        "covered_population_share": number(
            adjusted["covered_population_share"]
        ),
    },
    {
        "comparison_group": "All other View sessions",
        "eligible_sessions": integer(adjusted["comparator_sessions"]),
        "crude_vtoc_rate": number(adjusted["crude_comparator_rate"]),
        "standardized_vtoc_rate": number(
            adjusted["standardized_comparator_rate"]
        ),
        "covered_population_share": number(
            adjusted["covered_population_share"]
        ),
    },
]

driver_scan_rows = []
for driver_name in ("brand", "product"):
    family = [
        row
        for row in multiple_comparisons
        if row["driver_name"] == driver_name
        and row["well_instrumented"].casefold() == "true"
    ]
    family.sort(
        key=lambda row: (
            number(row["rate_difference_vs_rest"]),
            -integer(row["eligible_sessions"]),
            row["segment_value"],
        )
    )
    for row in family[:5]:
        driver_scan_rows.append(
            {
                "driver": driver_name,
                "segment": row["segment_value"],
                "eligible_sessions": integer(row["eligible_sessions"]),
                "segment_vtoc_rate": number(row["vtoc_rate"]),
                "rest_vtoc_rate": number(row["rest_vtoc_rate"]),
                "rate_difference_vs_rest": number(
                    row["rate_difference_vs_rest"]
                ),
                "bh_fdr_q_value": number(row["bh_fdr_q_value"]),
                "significant_fdr_05": (
                    row["significant_fdr_05"].casefold() == "true"
                ),
            }
        )

changepoint_rows = [
    {
        "penalty_policy": row["penalty_policy"],
        "minimum_segment_days": integer(row["minimum_segment_days"]),
        "segment_count": integer(row["segment_count"]),
        "changepoint_count": integer(row["changepoint_count"]),
        "changepoint_dates": row["changepoint_dates"],
    }
    for row in changepoints
]

consensus_by_date = {}
for row in changepoint_boundaries:
    if row["supported_by_all_policies"].casefold() != "true":
        continue
    consensus_by_date.setdefault(
        row["boundary_date"],
        {
            "boundary_date": row["boundary_date"],
            "previous_vtoc_rate": number(row["previous_vtoc_rate"]),
            "current_vtoc_rate": number(row["current_vtoc_rate"]),
            "rate_change": number(row["rate_change"]),
            "sensitivity_support_count": integer(
                row["sensitivity_support_count"]
            ),
        },
    )
consensus_boundary_rows = [
    consensus_by_date[key] for key in sorted(consensus_by_date)
]

recommendation_rows = [
    {
        "priority": integer(row["priority"]),
        "recommendation": row["recommendation"],
        "evidence": row["evidence"],
        "next_action": row["next_action"],
        "decision_gate": row["decision_gate"],
    }
    for row in recommendations
]

test_plan_rows = [
    {
        "plan_order": integer(row["plan_order"]),
        "plan_item": row["plan_item"],
        "locked_definition": row["locked_definition"],
    }
    for row in test_plan
]

sizing_rows = [
    {
        "mde_label": row["mde_label"],
        "baseline_vtoc_rate": number(row["baseline_vtoc_rate"]),
        "treatment_rate": number(row["treatment_rate"]),
        "planning_design_effect": number(row["planning_design_effect"]),
        "independent_sessions_per_arm": integer(
            row["independent_sessions_per_arm"]
        ),
        "cluster_adjusted_sessions_per_arm": integer(
            row["cluster_adjusted_sessions_per_arm"]
        ),
        "cluster_adjusted_total_sessions": integer(
            row["cluster_adjusted_total_sessions"]
        ),
        "cluster_adjusted_calendar_days": integer(
            row["cluster_adjusted_calendar_days"]
        ),
        "planning_minimum_calendar_days": integer(
            row["planning_minimum_calendar_days"]
        ),
        "interpretation": row["interpretation"],
    }
    for row in cluster_sizing
]

scenario_rows = [
    {
        "scenario_label": row["scenario_label"],
        "absolute_vtoc_delta": number(row["absolute_vtoc_delta"]),
        "additional_vtoc_sessions": integer(row["additional_vtoc_sessions"]),
        "observed_ctop_rate": number(row["observed_ctop_rate"]),
        "downstream_vtoctop_sessions_if_ctop_stable": integer(
            row["downstream_vtoctop_sessions_if_ctop_stable"]
        ),
    }
    for row in scenarios
]

overall_rate = number(summary["vtoc_rate"])
target_rate = number(target["vtoc_rate"])
target_share = number(target["denominator_share"])
unknown_category = number(summary["unknown_category_share"])
unknown_brand = number(summary["unknown_brand_share"])
max_residual = number(evidence["max_daily_absolute_residual"])
target_cluster_low = number(clustered["cluster_95_low"])
target_cluster_high = number(clustered["cluster_95_high"])
planning_design_effect = number(clustered["planning_design_effect"])
standardized_target_rate = number(adjusted["standardized_target_rate"])
standardized_comparator_rate = number(
    adjusted["standardized_comparator_rate"]
)
standardized_gap = number(adjusted["standardized_rate_gap"])
consensus_changepoint_count = integer(
    evidence["consensus_changepoint_count"]
)
significant_brands = integer(
    evidence["significant_material_brands_fdr_05"]
)
significant_products = integer(
    evidence["significant_material_products_fdr_05"]
)
half_point_sizing = next(
    row for row in sizing_rows if row["mde_label"] == "+0.50 pp"
)

manifest = {
    "version": 1,
    "surface": "report",
    "title": "Phase 9 Business Driver Diagnostics",
    "description": (
        "Decision-ready entry-segment and time-baseline diagnostics with "
        "evidence-bounded recommendations and a prospective A/B plan."
    ),
    "generatedAt": generated_at,
    "sources": sources,
    "charts": [
        {
            "id": "chart_daily_actual_expected",
            "title": "Daily actual and entry-mix expected VtoC rates",
            "subtitle": (
                "October 2019; expected rates use leave-one-day-out "
                "first-view category-price cell baselines."
            ),
            "type": "line",
            "dataset": "daily_rates",
            "sourceId": "source_daily",
            "encodings": {
                "x": {
                    "field": "first_view_date",
                    "type": "temporal",
                    "label": "First-view date",
                },
                "y": {
                    "field": "rate",
                    "type": "quantitative",
                    "format": "percent",
                    "label": "VtoC rate",
                },
                "color": {
                    "field": "series",
                    "type": "nominal",
                    "label": "Series",
                },
            },
            "xAxisTitle": "First-view date",
            "yAxisTitle": "VtoC rate",
            "valueFormat": "percent",
            "layout": "full",
        },
        {
            "id": "chart_target_stability",
            "title": "Selected-target and comparator VtoC rates across blocks",
            "subtitle": (
                "Apparel Q1 versus all other View sessions; five discrete "
                "October 2019 periods."
            ),
            "type": "bar",
            "dataset": "target_stability_rates",
            "sourceId": "source_stability",
            "encodings": {
                "x": {
                    "field": "block_label",
                    "type": "nominal",
                    "label": "Observed rate block",
                },
                "y": {
                    "field": "rate",
                    "type": "quantitative",
                    "format": "percent",
                    "label": "VtoC rate",
                },
                "color": {
                    "field": "series",
                    "type": "nominal",
                    "label": "Comparison group",
                },
            },
            "options": {
                "orientation": "vertical",
                "grouping": "grouped",
                "legend": {"show": True},
            },
            "xAxisTitle": "Observed rate block",
            "yAxisTitle": "VtoC rate",
            "valueFormat": "percent",
            "layout": "full",
        },
        {
            "id": "chart_known_segment_gaps",
            "title": "Benchmark-gap session-equivalents for known entry slices",
            "subtitle": (
                "Material category-price cells below the monthly portfolio "
                "rate; descriptive prioritization, not expected uplift."
            ),
            "type": "bar",
            "dataset": "segment_gaps",
            "sourceId": "source_segments",
            "encodings": {
                "x": {
                    "field": "segment",
                    "type": "nominal",
                    "label": "First-view category and price band",
                },
                "y": {
                    "field": "benchmark_gap_sessions",
                    "type": "quantitative",
                    "format": "compact",
                    "label": "Benchmark-gap session-equivalents",
                },
            },
            "xAxisTitle": "First-view category and price band",
            "yAxisTitle": "Session-equivalents",
            "valueFormat": "compact",
            "layout": "full",
        },
        {
            "id": "chart_opportunity_scenarios",
            "title": "Illustrative portfolio VtoC change scenarios",
            "subtitle": (
                "Arithmetic session-equivalents across 9.24M View sessions; "
                "not forecasts."
            ),
            "type": "bar",
            "dataset": "scenario_rows",
            "sourceId": "source_scenarios",
            "encodings": {
                "x": {
                    "field": "scenario_label",
                    "type": "nominal",
                    "label": "Absolute VtoC change",
                },
                "y": {
                    "field": "additional_vtoc_sessions",
                    "type": "quantitative",
                    "format": "compact",
                    "label": "Additional VtoC session-equivalents",
                },
            },
            "xAxisTitle": "Absolute VtoC change",
            "yAxisTitle": "VtoC session-equivalents",
            "valueFormat": "compact",
            "layout": "full",
        },
    ],
    "tables": [
        {
            "id": "table_blocks",
            "title": "Observed VtoC rate blocks",
            "subtitle": (
                "Consecutive dates on the same side of the full-month VtoC "
                "rate, compared with entry-mix expectations."
            ),
            "dataset": "block_rows",
            "sourceId": "source_blocks",
            "defaultSort": {"field": "block_id", "direction": "asc"},
            "density": "spacious",
            "layout": "full",
            "columns": [
                {"field": "block_id", "label": "Block", "format": "number"},
                {"field": "period", "label": "Observed period", "type": "text"},
                {"field": "observed_days", "label": "Days", "format": "number"},
                {"field": "rate_state", "label": "State", "type": "text"},
                {
                    "field": "actual_vtoc_rate",
                    "label": "Actual VtoC",
                    "format": "percent",
                },
                {
                    "field": "entry_mix_expected_vtoc_rate",
                    "label": "Mix expected",
                    "format": "percent",
                },
                {
                    "field": "residual_vs_entry_mix",
                    "label": "Residual",
                    "format": "percent",
                },
            ],
        },
        {
            "id": "table_consensus_changepoints",
            "title": "Consensus daily change-point boundaries",
            "subtitle": (
                "Boundaries retained by all three session-BIC penalty "
                "policies; minimum three days per segment."
            ),
            "dataset": "consensus_boundary_rows",
            "sourceId": "source_changepoints",
            "defaultSort": {"field": "boundary_date", "direction": "asc"},
            "density": "spacious",
            "layout": "full",
            "columns": [
                {
                    "field": "boundary_date",
                    "label": "Boundary date",
                    "type": "date",
                },
                {
                    "field": "previous_vtoc_rate",
                    "label": "Before",
                    "format": "percent",
                },
                {
                    "field": "current_vtoc_rate",
                    "label": "After",
                    "format": "percent",
                },
                {
                    "field": "rate_change",
                    "label": "Change",
                    "format": "percent",
                    "semantic": "movement",
                },
                {
                    "field": "sensitivity_support_count",
                    "label": "Policies",
                    "format": "number",
                },
            ],
        },
        {
            "id": "table_adjusted_association",
            "title": "Crude and standardized target comparison",
            "subtitle": (
                "Standardized to block, UTC hour band, weekday, and brand "
                "completeness; 100% common-support coverage."
            ),
            "dataset": "adjusted_rows",
            "sourceId": "source_adjusted",
            "defaultSort": {
                "field": "standardized_vtoc_rate",
                "direction": "asc",
            },
            "density": "spacious",
            "layout": "full",
            "columns": [
                {
                    "field": "comparison_group",
                    "label": "Comparison group",
                    "type": "text",
                },
                {
                    "field": "eligible_sessions",
                    "label": "View sessions",
                    "format": "compact",
                },
                {
                    "field": "crude_vtoc_rate",
                    "label": "Crude VtoC",
                    "format": "percent",
                },
                {
                    "field": "standardized_vtoc_rate",
                    "label": "Standardized VtoC",
                    "format": "percent",
                },
            ],
        },
        {
            "id": "table_driver_scan",
            "title": "Largest negative brand and product associations",
            "subtitle": (
                "Five material known rows per driver; q-values use "
                "within-family Benjamini-Hochberg FDR control."
            ),
            "dataset": "driver_scan_rows",
            "sourceId": "source_multiplicity",
            "defaultSort": {
                "field": "rate_difference_vs_rest",
                "direction": "asc",
            },
            "density": "dense",
            "layout": "full",
            "columns": [
                {"field": "driver", "label": "Driver", "type": "text"},
                {"field": "segment", "label": "Segment", "type": "text"},
                {
                    "field": "eligible_sessions",
                    "label": "View sessions",
                    "format": "compact",
                },
                {
                    "field": "segment_vtoc_rate",
                    "label": "Segment VtoC",
                    "format": "percent",
                },
                {
                    "field": "rest_vtoc_rate",
                    "label": "All other VtoC",
                    "format": "percent",
                },
                {
                    "field": "rate_difference_vs_rest",
                    "label": "Rate difference",
                    "format": "percent",
                    "semantic": "movement",
                },
                {
                    "field": "bh_fdr_q_value",
                    "label": "BH-FDR q",
                    "format": "number",
                },
            ],
        },
        {
            "id": "table_recommendations",
            "title": "Recommended actions and decision gates",
            "subtitle": (
                "Actions distinguish measurement work, operating diagnosis, "
                "and prospective product validation."
            ),
            "dataset": "recommendation_rows",
            "sourceId": "source_recommendations",
            "defaultSort": {"field": "priority", "direction": "asc"},
            "density": "spacious",
            "layout": "full",
            "columns": [
                {"field": "priority", "label": "Priority", "format": "number"},
                {
                    "field": "recommendation",
                    "label": "Recommendation",
                    "type": "text",
                },
                {"field": "evidence", "label": "Evidence", "type": "text"},
                {"field": "next_action", "label": "Next action", "type": "text"},
                {
                    "field": "decision_gate",
                    "label": "Decision gate",
                    "type": "text",
                },
            ],
        },
        {
            "id": "table_test_plan",
            "title": "Prospective A/B test contract",
            "subtitle": (
                "Paper design for the selected known entry slice; no "
                "experiment has been run."
            ),
            "dataset": "test_plan_rows",
            "sourceId": "source_test_plan",
            "defaultSort": {"field": "plan_order", "direction": "asc"},
            "density": "spacious",
            "layout": "full",
            "columns": [
                {"field": "plan_order", "label": "Order", "format": "number"},
                {"field": "plan_item", "label": "Plan item", "type": "text"},
                {
                    "field": "locked_definition",
                    "label": "Locked definition",
                    "type": "text",
                },
            ],
        },
        {
            "id": "table_sizing",
            "title": "User-cluster-adjusted experiment sizing",
            "subtitle": (
                "Two-sided 5% alpha and 80% power; historical planning "
                f"design effect {planning_design_effect:.3f}."
            ),
            "dataset": "sizing_rows",
            "sourceId": "source_sizing",
            "defaultSort": {
                "field": "cluster_adjusted_sessions_per_arm",
                "direction": "desc",
            },
            "density": "spacious",
            "layout": "full",
            "columns": [
                {"field": "mde_label", "label": "Absolute MDE", "type": "text"},
                {
                    "field": "baseline_vtoc_rate",
                    "label": "Baseline VtoC",
                    "format": "percent",
                },
                {
                    "field": "treatment_rate",
                    "label": "Treatment rate",
                    "format": "percent",
                },
                {
                    "field": "independent_sessions_per_arm",
                    "label": "Independent / arm",
                    "format": "compact",
                },
                {
                    "field": "cluster_adjusted_sessions_per_arm",
                    "label": "Cluster-adjusted / arm",
                    "format": "compact",
                },
                {
                    "field": "cluster_adjusted_total_sessions",
                    "label": "Adjusted total",
                    "format": "compact",
                },
                {
                    "field": "planning_minimum_calendar_days",
                    "label": "Planning minimum days",
                    "format": "number",
                },
            ],
        },
    ],
    "blocks": [
        {
            "id": "title",
            "type": "markdown",
            "body": "# Phase 9 Business Driver Diagnostics",
            "layout": "full",
        },
        {
            "id": "executive_summary",
            "type": "markdown",
            "body": (
                "## Executive Summary\n\n"
                f"- **The 6.17% View-to-Cart baseline is not stable through the month.** "
                "Five consecutive high/low rate blocks remain after controlling "
                "for the observed first-view category-price mix, so entry mix "
                "does not explain the time shifts. Formal sensitivity retains "
                f"{consensus_changepoint_count} daily boundaries under all "
                "three penalties, including an additional October 18 shift.\n"
                f"- **Measurement quality is the first operating priority.** "
                f"First-view category is unknown for {percent(unknown_category)} "
                f"of View sessions and brand is unknown for {percent(unknown_brand)}; "
                "those rows should not be interpreted as customer behavior until "
                "their provenance is reconciled.\n"
                f"- **The first well-instrumented product opportunity is "
                f"{target['target_segment']}.** It covers {percent(target_share)} "
                f"of View sessions and converts at {percent(target_rate)}, versus "
                f"{percent(overall_rate)} overall. It stays below all-other-session "
                "rates in every observed block, and the standardized gap remains "
                f"{100.0 * standardized_gap:.2f} percentage points. This is a "
                "stable association, not proof of product causality.\n"
                "- **Recommended decision:** audit the consensus rate boundaries "
                "against business and tracking logs, then run the predeclared "
                "user-randomized test only after telemetry QA. Historical user "
                f"clustering raises the paper sample target by only "
                f"{100.0 * (planning_design_effect - 1.0):.1f}%."
            ),
            "layout": "full",
        },
        {
            "id": "time_finding",
            "type": "markdown",
            "sourceId": "source_blocks",
            "body": (
                "## Entry mix does not explain the month’s rate shifts\n\n"
                "The observed month resolves into five consecutive blocks: three "
                "below the monthly VtoC rate and two at or above it. After "
                "standardizing each block to its observed first-view category-price "
                "mix, residuals still range from roughly -2.23 to +1.62 percentage "
                "points. The file therefore supports an operational change review, "
                "but it cannot identify whether the cause was tracking, releases, "
                "traffic, campaigns, merchandising, or inventory."
            ),
            "layout": "full",
        },
        {
            "id": "daily_chart_block",
            "type": "chart",
            "chartId": "chart_daily_actual_expected",
            "layout": "full",
        },
        {
            "id": "blocks_table_block",
            "type": "table",
            "tableId": "table_blocks",
            "layout": "full",
        },
        {
            "id": "changepoint_finding",
            "type": "markdown",
            "sourceId": "source_changepoints",
            "body": (
                "## Formal change-point sensitivity adds an October 18 operating boundary\n\n"
                "All three penalized binomial policies retain October 4, 7, "
                "14, 18, and 28. The less conservative policies also retain "
                "October 11. The original five-block display therefore captures "
                "the largest high/low swings but masks a material step-down "
                "within October 14–27. October 18 should be included in the "
                "release, campaign, catalog, tracking, and inventory-log review; "
                "the event file alone cannot name the cause."
            ),
            "layout": "full",
        },
        {
            "id": "changepoint_table_block",
            "type": "table",
            "tableId": "table_consensus_changepoints",
            "layout": "full",
        },
        {
            "id": "segment_finding",
            "type": "markdown",
            "sourceId": "source_segments",
            "body": (
                "## Apparel Q1 is the clearest known entry slice for discovery\n\n"
                f"`{target['target_segment']}` contains "
                f"{integer(target['eligible_sessions']):,} View sessions "
                f"({percent(target_share)} of the denominator) and a "
                f"{percent(target_rate)} ordered VtoC rate. The same-product "
                f"sensitivity is {percent(number(target['same_product_vtoc_rate']))}, "
                "so the low rate is not created by cross-product carts. The slice "
                "is suitable for targeted qualitative review and prospective "
                "testing, not a historical claim that apparel or price caused the gap."
            ),
            "layout": "full",
        },
        {
            "id": "segment_chart_block",
            "type": "chart",
            "chartId": "chart_known_segment_gaps",
            "layout": "full",
        },
        {
            "id": "stability_finding",
            "type": "markdown",
            "sourceId": "source_stability",
            "body": (
                "## The selected slice stays low in every operating period\n\n"
                f"`{target['target_segment']}` ranges from "
                f"{percent(number(evidence['minimum_block_target_vtoc_rate']))} "
                f"to {percent(number(evidence['maximum_block_target_vtoc_rate']))} "
                "across the five observed blocks and remains below the "
                "all-other-session rate each time. The full-month "
                f"user-clustered 95% interval is {percent(target_cluster_low)}–"
                f"{percent(target_cluster_high)}. This consistency makes the "
                "slice a defensible discovery and test population, but it is "
                "post-selection evidence because the target was chosen using "
                "the same month."
            ),
            "layout": "full",
        },
        {
            "id": "stability_chart_block",
            "type": "chart",
            "chartId": "chart_target_stability",
            "layout": "full",
        },
        {
            "id": "adjusted_finding",
            "type": "markdown",
            "sourceId": "source_adjusted",
            "body": (
                "## Observed time and brand completeness do not explain the target gap\n\n"
                f"After direct standardization, `{target['target_segment']}` "
                f"has a {percent(standardized_target_rate)} VtoC rate versus "
                f"{percent(standardized_comparator_rate)} for all other View "
                f"sessions, a {100.0 * standardized_gap:.2f}-percentage-point "
                "gap with full common-support coverage. The adjustment controls "
                "the observed rate block, UTC hour band, weekday, and whether "
                "brand is known. It cannot control unavailable channel, device, "
                "promotion, inventory, performance, or UI conditions, so the "
                "result remains associative."
            ),
            "layout": "full",
        },
        {
            "id": "adjusted_table_block",
            "type": "table",
            "tableId": "table_adjusted_association",
            "layout": "full",
        },
        {
            "id": "multiplicity_finding",
            "type": "markdown",
            "sourceId": "source_multiplicity",
            "body": (
                "## Statistical significance is abundant; practical priority must use size and actionability\n\n"
                f"After within-family FDR control, {significant_brands} of 90 "
                f"material brands and {significant_products} of 197 material "
                "products differ from their complements at q ≤ 0.05. With "
                "millions of sessions, significance alone is not selective. "
                "The table therefore shows the largest negative known "
                "associations, while investigation priority should still combine "
                "rate gap, denominator size, instrumentation quality, and a "
                "credible product lever."
            ),
            "layout": "full",
        },
        {
            "id": "multiplicity_table_block",
            "type": "table",
            "tableId": "table_driver_scan",
            "layout": "full",
        },
        {
            "id": "measurement_finding",
            "type": "markdown",
            "sourceId": "source_summary",
            "body": (
                "## Unknown entry attributes are a measurement queue, not a customer segment\n\n"
                f"Unknown category covers {percent(unknown_category)} of View sessions "
                f"and unknown brand covers {percent(unknown_brand)}. Because missingness "
                "is both large and associated with lower observed VtoC, the first "
                "action is to reconcile catalog mapping and event-source provenance. "
                "A product recommendation based on the unknown rows would not be "
                "decision-safe."
            ),
            "layout": "full",
        },
        {
            "id": "recommendation_intro",
            "type": "markdown",
            "body": (
                "## Recommended sequence: measure, explain, then test\n\n"
                "The actions below deliberately separate data-quality work from "
                "historical diagnosis and prospective product validation. Each "
                "step has a gate that prevents an observational association from "
                "being treated as proven uplift."
            ),
            "layout": "full",
        },
        {
            "id": "recommendations_table_block",
            "type": "table",
            "tableId": "table_recommendations",
            "layout": "full",
        },
        {
            "id": "scenario_finding",
            "type": "markdown",
            "sourceId": "source_scenarios",
            "body": (
                "## Small rate changes would be material at portfolio scale\n\n"
                "Across 9.24M View sessions, an illustrative +0.25 to +1.00 "
                "percentage-point absolute VtoC change corresponds to roughly "
                "23k–92k additional VtoC session-equivalents. These values communicate "
                "scale only; they are not forecasts and do not substitute for a "
                "targeted experiment."
            ),
            "layout": "full",
        },
        {
            "id": "scenario_chart_block",
            "type": "chart",
            "chartId": "chart_opportunity_scenarios",
            "layout": "full",
        },
        {
            "id": "test_finding",
            "type": "markdown",
            "sourceId": "source_test_plan",
            "body": (
                "## The next product decision is a prospective user-randomized test\n\n"
                f"The paper design targets `{target['target_segment']}` and tests "
                "a clearer purchase-readiness module and primary add-to-cart action. "
                "Assignment is sticky 50/50 by user, exposure is logged before any "
                "cart, and the primary metric remains the canonical same-session "
                "ordered VtoC rate. Run for at least 14 complete days and until a "
                "cluster-adjusted sample target is met."
            ),
            "layout": "full",
        },
        {
            "id": "test_plan_table_block",
            "type": "table",
            "tableId": "table_test_plan",
            "layout": "full",
        },
        {
            "id": "sizing_context",
            "type": "markdown",
            "sourceId": "source_sizing",
            "body": (
                "## User clustering barely changes sample size; the 14-day rule still governs\n\n"
                "The historical user-cluster design effect is "
                f"{planning_design_effect:.3f}. For a +0.50 percentage-point "
                "MDE, that raises the independent 8,550-session bound to "
                f"{half_point_sizing['cluster_adjusted_total_sessions']:,} "
                "sessions. Historical volume could supply that count quickly, "
                "but a short run would not cover weekday cycles or reveal "
                "telemetry drift. The predeclared 14-complete-day minimum remains "
                "the operational planning rule, with further allowance for ramp, "
                "exclusions, and allocation loss."
            ),
            "layout": "full",
        },
        {
            "id": "sizing_table_block",
            "type": "table",
            "tableId": "table_sizing",
            "layout": "full",
        },
        {
            "id": "caveats",
            "type": "markdown",
            "body": (
                "## What remains unanswered\n\n"
                "- The source cannot separate tracking changes from product, "
                "traffic, campaign, merchandising, or inventory changes.\n"
                "- Channel, device, geography, promotion exposure, stock status, "
                "page performance, UI errors, experiment assignment, order ID, "
                "currency metadata, refunds, and margin are absent.\n"
                "- The selected target and its five-block stability use the same "
                "month, so the stability check is descriptive rather than an "
                "independent holdout.\n"
                "- Direct standardization covers observed time and brand "
                "completeness only; entry descriptors remain correlated and are "
                "not independent causes.\n"
                "- FDR control addresses multiplicity, but the very large sample "
                "makes statistical significance common; effect size, volume, "
                "instrumentation, and actionability still govern priority.\n"
                "- Formal change points identify dates to investigate, not named "
                "business regimes or causes.\n"
                "- The historical file supports prioritization and test design; "
                "it does not estimate causal lift or revenue."
            ),
            "layout": "full",
        },
    ],
}

artifact = {
    "surface": "report",
    "manifest": manifest,
    "snapshot": {
        "version": 1,
        "generatedAt": generated_at,
        "status": "ready",
        "datasets": {
            "daily_rates": daily_rates,
            "segment_gaps": segment_gaps,
            "block_rows": block_rows,
            "target_stability_rates": target_stability_rates,
            "consensus_boundary_rows": consensus_boundary_rows,
            "adjusted_rows": adjusted_rows,
            "driver_scan_rows": driver_scan_rows,
            "changepoint_rows": changepoint_rows,
            "recommendation_rows": recommendation_rows,
            "test_plan_rows": test_plan_rows,
            "sizing_rows": sizing_rows,
            "scenario_rows": scenario_rows,
        },
    },
    "sources": sources,
}

OUTPUT.write_text(
    json.dumps(artifact, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)
print(f"Wrote {OUTPUT}")
