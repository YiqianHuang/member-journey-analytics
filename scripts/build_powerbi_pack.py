"""Build the Phase 10 Power BI import pack from validated aggregate outputs."""

from __future__ import annotations

import csv
import hashlib
import statistics
from datetime import date, datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PHASE5 = ROOT / "reports" / "phase5"
PHASE9 = ROOT / "reports" / "phase9"
OUTPUT_DIR = ROOT / "powerbi" / "data"


SOURCE_FILES = {
    "phase5_funnel": PHASE5 / "funnel_metrics.csv",
    "phase5_transition": PHASE5 / "transition_times.csv",
    "phase5_qa": PHASE5 / "qa_checks.csv",
    "phase9_overall": PHASE9 / "overall_summary.csv",
    "phase9_daily": PHASE9 / "daily_mix_baseline.csv",
    "phase9_blocks": PHASE9 / "observed_rate_blocks.csv",
    "phase9_category_price": PHASE9 / "category_price_priority.csv",
    "phase9_brand": PHASE9 / "brand_priority.csv",
    "phase9_product": PHASE9 / "product_priority.csv",
    "phase9_target": PHASE9 / "selected_test_target.csv",
    "phase9_target_uncertainty": PHASE9 / "target_clustered_uncertainty.csv",
    "phase9_target_stability": PHASE9 / "target_stability_by_block.csv",
    "phase9_adjusted": PHASE9 / "adjusted_target_association.csv",
    "phase9_changepoints": PHASE9 / "changepoint_boundaries.csv",
    "phase9_experiment": PHASE9 / "experiment_cluster_adjustment.csv",
    "phase9_experiment_plan": PHASE9 / "ab_test_plan.csv",
    "phase9_recommendations": PHASE9 / "recommendation_register.csv",
    "phase9_qa": PHASE9 / "qa_checks.csv",
    "phase9_run": PHASE9 / "run_metadata.csv",
}


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_rows(
    filename: str,
    fieldnames: list[str],
    rows: list[dict[str, object]],
) -> Path:
    path = OUTPUT_DIR / filename
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=fieldnames,
            extrasaction="ignore",
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)
    return path


def sha256_file(path: Path) -> str:
    """Hash text content with platform-specific line endings normalized."""
    content = path.read_bytes()
    canonical = content.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(canonical).hexdigest().upper()


def relative(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def bool_text(value: bool) -> str:
    return "true" if value else "false"


def one(rows: list[dict[str, str]], label: str) -> dict[str, str]:
    if len(rows) != 1:
        raise ValueError(f"{label} must contain exactly one row")
    return rows[0]


def output(
    filename: str,
    fieldnames: list[str],
    rows: list[dict[str, object]],
    grain: str,
    sources: list[str],
    catalog: list[dict[str, object]],
) -> None:
    path = write_rows(filename, fieldnames, rows)
    catalog.append(
        {
            "table_name": path.stem,
            "file_path": relative(path),
            "row_count": len(rows),
            "sha256": sha256_file(path),
            "grain": grain,
            "source_files": "; ".join(
                relative(SOURCE_FILES[source]) for source in sources
            ),
            "contains_personal_identifiers": "false",
        }
    )


def build() -> None:
    missing = [relative(path) for path in SOURCE_FILES.values() if not path.exists()]
    if missing:
        raise FileNotFoundError(f"Missing source files: {missing}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_catalog: list[dict[str, object]] = []

    funnel_rows = read_rows(SOURCE_FILES["phase5_funnel"])
    funnel = {row["metric_id"]: row for row in funnel_rows}
    transition_rows = read_rows(SOURCE_FILES["phase5_transition"])
    phase5_qa = read_rows(SOURCE_FILES["phase5_qa"])
    overall = one(read_rows(SOURCE_FILES["phase9_overall"]), "overall_summary")
    daily_rows = read_rows(SOURCE_FILES["phase9_daily"])
    block_rows = read_rows(SOURCE_FILES["phase9_blocks"])
    target = one(read_rows(SOURCE_FILES["phase9_target"]), "selected_test_target")
    target_uncertainty = one(
        read_rows(SOURCE_FILES["phase9_target_uncertainty"]),
        "target_clustered_uncertainty",
    )
    stability_rows = read_rows(SOURCE_FILES["phase9_target_stability"])
    adjusted = one(
        read_rows(SOURCE_FILES["phase9_adjusted"]),
        "adjusted_target_association",
    )
    changepoint_rows = read_rows(SOURCE_FILES["phase9_changepoints"])
    experiment_rows = read_rows(SOURCE_FILES["phase9_experiment"])
    experiment_plan_rows = read_rows(SOURCE_FILES["phase9_experiment_plan"])
    recommendation_rows = read_rows(SOURCE_FILES["phase9_recommendations"])
    phase9_qa = read_rows(SOURCE_FILES["phase9_qa"])
    run_metadata = one(read_rows(SOURCE_FILES["phase9_run"]), "run_metadata")

    block_ranges: list[tuple[int, date, date]] = []
    for row in block_rows:
        block_ranges.append(
            (
                int(row["block_id"]),
                date.fromisoformat(row["block_start_date"]),
                date.fromisoformat(row["block_end_date"]),
            )
        )

    consensus_dates = {
        row["boundary_date"]
        for row in changepoint_rows
        if row["supported_by_all_policies"].casefold() == "true"
    }

    dim_date: list[dict[str, object]] = []
    fact_daily: list[dict[str, object]] = []
    for row in daily_rows:
        day = date.fromisoformat(row["first_view_date"])
        matching_blocks = [
            block_id
            for block_id, start, end in block_ranges
            if start <= day <= end
        ]
        if len(matching_blocks) != 1:
            raise ValueError(f"{day.isoformat()} does not map to one rate block")
        block_id = matching_blocks[0]
        dim_date.append(
            {
                "date": day.isoformat(),
                "date_key": day.strftime("%Y%m%d"),
                "day_of_month": day.day,
                "day_of_week": day.isoweekday(),
                "day_name": day.strftime("%A"),
                "month_start": day.replace(day=1).isoformat(),
                "month_label": day.strftime("%b %Y"),
            }
        )
        fact_daily.append(
            {
                "date": day.isoformat(),
                "block_id": block_id,
                "view_sessions": row["view_sessions"],
                "vtoc_sessions": row["vtoc_sessions"],
                "actual_vtoc_rate": row["actual_vtoc_rate"],
                "entry_mix_expected_vtoc_rate": row[
                    "entry_mix_expected_vtoc_rate"
                ],
                "monthly_vtoc_rate": row["monthly_vtoc_rate"],
                "difference_vs_monthly_rate": row[
                    "difference_vs_monthly_rate"
                ],
                "residual_vs_entry_mix": row["residual_vs_entry_mix"],
                "absolute_residual_vs_entry_mix": row[
                    "absolute_residual_vs_entry_mix"
                ],
                "is_consensus_changepoint": bool_text(
                    day.isoformat() in consensus_dates
                ),
            }
        )

    output(
        "dim_date.csv",
        [
            "date",
            "date_key",
            "day_of_month",
            "day_of_week",
            "day_name",
            "month_start",
            "month_label",
        ],
        dim_date,
        "One row per observed UTC date",
        ["phase9_daily"],
        output_catalog,
    )
    output(
        "fact_daily_vtoc.csv",
        [
            "date",
            "block_id",
            "view_sessions",
            "vtoc_sessions",
            "actual_vtoc_rate",
            "entry_mix_expected_vtoc_rate",
            "monthly_vtoc_rate",
            "difference_vs_monthly_rate",
            "residual_vs_entry_mix",
            "absolute_residual_vs_entry_mix",
            "is_consensus_changepoint",
        ],
        fact_daily,
        "One row per first-view UTC date",
        ["phase9_daily", "phase9_blocks", "phase9_changepoints"],
        output_catalog,
    )

    dim_block: list[dict[str, object]] = []
    fact_block: list[dict[str, object]] = []
    for row in block_rows:
        start = datetime.strptime(row["block_start_date"], "%Y-%m-%d")
        end = datetime.strptime(row["block_end_date"], "%Y-%m-%d")
        block_id = int(row["block_id"])
        dim_block.append(
            {
                "block_id": block_id,
                "block_label": (
                    f"B{block_id} | {start.strftime('%b %d')}-"
                    f"{end.strftime('%b %d')}"
                ),
                "block_start_date": row["block_start_date"],
                "block_end_date": row["block_end_date"],
                "observed_days": row["observed_days"],
                "rate_state": row["rate_state"],
                "display_order": block_id,
            }
        )
        fact_block.append(
            {
                "block_id": block_id,
                "view_sessions": row["view_sessions"],
                "vtoc_sessions": row["vtoc_sessions"],
                "actual_vtoc_rate": row["actual_vtoc_rate"],
                "entry_mix_expected_vtoc_rate": row[
                    "entry_mix_expected_vtoc_rate"
                ],
                "residual_vs_entry_mix": row["residual_vs_entry_mix"],
            }
        )
    output(
        "dim_rate_block.csv",
        [
            "block_id",
            "block_label",
            "block_start_date",
            "block_end_date",
            "observed_days",
            "rate_state",
            "display_order",
        ],
        dim_block,
        "One row per descriptive observed rate block",
        ["phase9_blocks"],
        output_catalog,
    )
    output(
        "fact_rate_block.csv",
        [
            "block_id",
            "view_sessions",
            "vtoc_sessions",
            "actual_vtoc_rate",
            "entry_mix_expected_vtoc_rate",
            "residual_vs_entry_mix",
        ],
        fact_block,
        "One row per descriptive observed rate block",
        ["phase9_blocks"],
        output_catalog,
    )

    funnel_stage = [
        {
            "stage_order": 1,
            "stage_name": "View sessions",
            "eligible_sessions": funnel["M-FUNNEL-VTOC"]["denominator"],
            "reached_sessions": funnel["M-FUNNEL-VTOC"]["denominator"],
            "lost_from_prior_stage": 0,
            "conversion_from_prior": 1,
            "conversion_from_view": 1,
        },
        {
            "stage_order": 2,
            "stage_name": "VtoC sessions",
            "eligible_sessions": funnel["M-FUNNEL-VTOC"]["denominator"],
            "reached_sessions": funnel["M-FUNNEL-VTOC"]["numerator"],
            "lost_from_prior_stage": (
                int(funnel["M-FUNNEL-VTOC"]["denominator"])
                - int(funnel["M-FUNNEL-VTOC"]["numerator"])
            ),
            "conversion_from_prior": funnel["M-FUNNEL-VTOC"]["rate"],
            "conversion_from_view": funnel["M-FUNNEL-VTOC"]["rate"],
        },
        {
            "stage_order": 3,
            "stage_name": "VtoCtoP sessions",
            "eligible_sessions": funnel["M-FUNNEL-CTOP"]["denominator"],
            "reached_sessions": funnel["M-FUNNEL-CTOP"]["numerator"],
            "lost_from_prior_stage": (
                int(funnel["M-FUNNEL-CTOP"]["denominator"])
                - int(funnel["M-FUNNEL-CTOP"]["numerator"])
            ),
            "conversion_from_prior": funnel["M-FUNNEL-CTOP"]["rate"],
            "conversion_from_view": funnel["M-FUNNEL-VTOCTOP"]["rate"],
        },
    ]
    output(
        "fact_funnel_stage.csv",
        [
            "stage_order",
            "stage_name",
            "eligible_sessions",
            "reached_sessions",
            "lost_from_prior_stage",
            "conversion_from_prior",
            "conversion_from_view",
        ],
        funnel_stage,
        "One row per ordered funnel stage",
        ["phase5_funnel"],
        output_catalog,
    )
    output(
        "fact_transition_time.csv",
        list(transition_rows[0].keys()),
        transition_rows,
        "One row per qualifying ordered transition",
        ["phase5_transition"],
        output_catalog,
    )

    driver_rows: list[dict[str, object]] = []
    driver_sources = [
        ("Category + price", "phase9_category_price"),
        ("Brand", "phase9_brand"),
        ("Product", "phase9_product"),
    ]
    for driver_level, source_name in driver_sources:
        for row in read_rows(SOURCE_FILES[source_name]):
            driver_rows.append(
                {
                    "driver_level": driver_level,
                    "segment_value": row["segment_value"],
                    "category_value": row.get("category_value", ""),
                    "price_band_value": row.get("price_band_value", ""),
                    "eligible_sessions": row["eligible_sessions"],
                    "progressed_sessions": row["progressed_sessions"],
                    "lost_sessions": row["lost_sessions"],
                    "vtoc_rate": row["vtoc_rate"],
                    "same_product_vtoc_rate": row["same_product_vtoc_rate"],
                    "wilson_95_low": row["wilson_95_low"],
                    "wilson_95_high": row["wilson_95_high"],
                    "denominator_share": row["denominator_share"],
                    "overall_vtoc_rate": row["overall_vtoc_rate"],
                    "rate_difference_vs_overall": row[
                        "rate_difference_vs_overall"
                    ],
                    "benchmark_gap_sessions": row["benchmark_gap_sessions"],
                    "material_segment": row["material_segment"],
                    "well_instrumented": row["well_instrumented"],
                    "benchmark_gap_rank": row["benchmark_gap_rank"],
                    "volume_rank": row["volume_rank"],
                    "rest_vtoc_rate": row.get("rest_vtoc_rate", ""),
                    "bh_fdr_q_value": row.get("bh_fdr_q_value", ""),
                    "significant_fdr_05": row.get("significant_fdr_05", ""),
                    "is_selected_target": bool_text(
                        driver_level == "Category + price"
                        and row["segment_value"] == target["target_segment"]
                    ),
                }
            )
    output(
        "fact_driver_priority.csv",
        [
            "driver_level",
            "segment_value",
            "category_value",
            "price_band_value",
            "eligible_sessions",
            "progressed_sessions",
            "lost_sessions",
            "vtoc_rate",
            "same_product_vtoc_rate",
            "wilson_95_low",
            "wilson_95_high",
            "denominator_share",
            "overall_vtoc_rate",
            "rate_difference_vs_overall",
            "benchmark_gap_sessions",
            "material_segment",
            "well_instrumented",
            "benchmark_gap_rank",
            "volume_rank",
            "rest_vtoc_rate",
            "bh_fdr_q_value",
            "significant_fdr_05",
            "is_selected_target",
        ],
        driver_rows,
        "One row per exported category-price, brand, or product segment",
        ["phase9_category_price", "phase9_brand", "phase9_product"],
        output_catalog,
    )

    target_stability: list[dict[str, object]] = []
    for row in stability_rows:
        common = {
            "block_id": row["block_id"],
            "target_segment": row["target_segment"],
            "rate_state": row["rate_state"],
        }
        target_stability.extend(
            [
                {
                    **common,
                    "comparison_group": "Target",
                    "group_order": 1,
                    "eligible_sessions": row["target_eligible_sessions"],
                    "progressed_sessions": row["target_progressed_sessions"],
                    "vtoc_rate": row["target_vtoc_rate"],
                    "interval_95_low": row["target_cluster_95_low"],
                    "interval_95_high": row["target_cluster_95_high"],
                    "uncertainty_method": "User-clustered",
                },
                {
                    **common,
                    "comparison_group": "All other",
                    "group_order": 2,
                    "eligible_sessions": row["comparator_eligible_sessions"],
                    "progressed_sessions": row["comparator_progressed_sessions"],
                    "vtoc_rate": row["comparator_vtoc_rate"],
                    "interval_95_low": "",
                    "interval_95_high": "",
                    "uncertainty_method": "",
                },
                {
                    **common,
                    "comparison_group": "Block portfolio",
                    "group_order": 3,
                    "eligible_sessions": row["block_view_sessions"],
                    "progressed_sessions": row["block_vtoc_sessions"],
                    "vtoc_rate": row["block_vtoc_rate"],
                    "interval_95_low": "",
                    "interval_95_high": "",
                    "uncertainty_method": "",
                },
            ]
        )
    output(
        "fact_target_stability.csv",
        [
            "block_id",
            "target_segment",
            "rate_state",
            "comparison_group",
            "group_order",
            "eligible_sessions",
            "progressed_sessions",
            "vtoc_rate",
            "interval_95_low",
            "interval_95_high",
            "uncertainty_method",
        ],
        target_stability,
        "One row per rate block and comparison group",
        ["phase9_target_stability"],
        output_catalog,
    )

    adjusted_rows = [
        {
            "comparison_group": "Target",
            "group_order": 1,
            "eligible_sessions": adjusted["target_sessions"],
            "progressed_sessions": adjusted["target_progressed"],
            "crude_vtoc_rate": adjusted["crude_target_rate"],
            "standardized_vtoc_rate": adjusted["standardized_target_rate"],
            "standardized_gap_vs_all_other": adjusted["standardized_rate_gap"],
            "covered_population_share": adjusted["covered_population_share"],
            "adjustment_set": adjusted["adjustment_set"],
            "interpretation": adjusted["interpretation"],
        },
        {
            "comparison_group": "All other",
            "group_order": 2,
            "eligible_sessions": adjusted["comparator_sessions"],
            "progressed_sessions": adjusted["comparator_progressed"],
            "crude_vtoc_rate": adjusted["crude_comparator_rate"],
            "standardized_vtoc_rate": adjusted["standardized_comparator_rate"],
            "standardized_gap_vs_all_other": 0,
            "covered_population_share": adjusted["covered_population_share"],
            "adjustment_set": adjusted["adjustment_set"],
            "interpretation": adjusted["interpretation"],
        },
    ]
    output(
        "fact_adjusted_association.csv",
        [
            "comparison_group",
            "group_order",
            "eligible_sessions",
            "progressed_sessions",
            "crude_vtoc_rate",
            "standardized_vtoc_rate",
            "standardized_gap_vs_all_other",
            "covered_population_share",
            "adjustment_set",
            "interpretation",
        ],
        adjusted_rows,
        "One row per selected-target comparison group",
        ["phase9_adjusted"],
        output_catalog,
    )

    consensus_groups: dict[str, list[dict[str, str]]] = {}
    for row in changepoint_rows:
        if row["supported_by_all_policies"].casefold() == "true":
            consensus_groups.setdefault(row["boundary_date"], []).append(row)
    consensus_rows: list[dict[str, object]] = []
    for boundary_order, boundary_date in enumerate(sorted(consensus_groups), 1):
        rows = consensus_groups[boundary_date]
        changes = [float(row["rate_change"]) for row in rows]
        consensus_rows.append(
            {
                "boundary_order": boundary_order,
                "boundary_date": boundary_date,
                "direction": "Increase" if statistics.median(changes) > 0 else "Decrease",
                "median_rate_change": statistics.median(changes),
                "minimum_rate_change": min(changes),
                "maximum_rate_change": max(changes),
                "absolute_median_rate_change": abs(statistics.median(changes)),
                "policy_count": len({row["penalty_policy"] for row in rows}),
                "supported_by_all_policies": "true",
                "interpretation": rows[0]["interpretation"],
            }
        )
    output(
        "fact_changepoint_consensus.csv",
        [
            "boundary_order",
            "boundary_date",
            "direction",
            "median_rate_change",
            "minimum_rate_change",
            "maximum_rate_change",
            "absolute_median_rate_change",
            "policy_count",
            "supported_by_all_policies",
            "interpretation",
        ],
        consensus_rows,
        "One row per boundary supported by all penalty policies",
        ["phase9_changepoints"],
        output_catalog,
    )

    experiment_output = []
    for row in experiment_rows:
        experiment_output.append(
            {
                **row,
                "recommended_scenario": bool_text(row["mde_label"] == "+0.50 pp"),
            }
        )
    output(
        "fact_experiment_sizing.csv",
        list(experiment_rows[0].keys()) + ["recommended_scenario"],
        experiment_output,
        "One row per absolute MDE planning scenario",
        ["phase9_experiment"],
        output_catalog,
    )
    output(
        "dim_experiment_plan.csv",
        list(experiment_plan_rows[0].keys()),
        experiment_plan_rows,
        "One row per locked paper A/B plan item",
        ["phase9_experiment_plan"],
        output_catalog,
    )
    output(
        "fact_recommendation.csv",
        list(recommendation_rows[0].keys()),
        recommendation_rows,
        "One row per evidence-bounded recommendation",
        ["phase9_recommendations"],
        output_catalog,
    )

    data_quality_rows = [
        {
            "quality_dimension": "Unknown first-view category",
            "affected_sessions": overall["unknown_category_sessions"],
            "eligible_sessions": overall["view_sessions"],
            "affected_share": overall["unknown_category_share"],
            "business_implication": (
                "Do not interpret unknown-category performance as customer "
                "behavior until instrumentation provenance is reconciled."
            ),
        },
        {
            "quality_dimension": "Unknown first-view brand",
            "affected_sessions": overall["unknown_brand_sessions"],
            "eligible_sessions": overall["view_sessions"],
            "affected_share": overall["unknown_brand_share"],
            "business_implication": (
                "Brand drill-down is incomplete; reconcile catalog and event "
                "mapping before operational action."
            ),
        },
    ]
    output(
        "fact_data_quality.csv",
        [
            "quality_dimension",
            "affected_sessions",
            "eligible_sessions",
            "affected_share",
            "business_implication",
        ],
        data_quality_rows,
        "One row per first-view instrumentation completeness metric",
        ["phase9_overall"],
        output_catalog,
    )

    kpi_snapshot = [
        {
            "source_period_start": daily_rows[0]["first_view_date"],
            "source_period_end": daily_rows[-1]["first_view_date"],
            "built_at_utc": run_metadata["built_at_utc"],
            "view_sessions": overall["view_sessions"],
            "vtoc_sessions": overall["vtoc_sessions"],
            "vtoc_rate": overall["vtoc_rate"],
            "view_stage_loss": overall["view_stage_loss"],
            "vtoctop_sessions": funnel["M-FUNNEL-VTOCTOP"]["numerator"],
            "ctop_rate": funnel["M-FUNNEL-CTOP"]["rate"],
            "vtoctop_rate": funnel["M-FUNNEL-VTOCTOP"]["rate"],
            "unknown_category_sessions": overall["unknown_category_sessions"],
            "unknown_category_share": overall["unknown_category_share"],
            "unknown_brand_sessions": overall["unknown_brand_sessions"],
            "unknown_brand_share": overall["unknown_brand_share"],
            "target_segment": target["target_segment"],
            "target_eligible_sessions": target["eligible_sessions"],
            "target_vtoc_sessions": target["progressed_sessions"],
            "target_vtoc_rate": target["vtoc_rate"],
            "target_denominator_share": target["denominator_share"],
            "target_benchmark_gap_sessions": target["benchmark_gap_sessions"],
            "target_cluster_95_low": target_uncertainty["cluster_95_low"],
            "target_cluster_95_high": target_uncertainty["cluster_95_high"],
            "planning_design_effect": target_uncertainty[
                "planning_design_effect"
            ],
            "standardized_target_rate": adjusted["standardized_target_rate"],
            "standardized_comparator_rate": adjusted[
                "standardized_comparator_rate"
            ],
            "standardized_rate_gap": adjusted["standardized_rate_gap"],
            "standardization_covered_population_share": adjusted[
                "covered_population_share"
            ],
            "observed_rate_blocks": len(block_rows),
            "consensus_changepoints": len(consensus_rows),
            "phase5_qa_passed": sum(
                row["passed"].casefold() == "true" for row in phase5_qa
            ),
            "phase5_qa_total": len(phase5_qa),
            "phase9_qa_passed": sum(
                row["passed"].casefold() == "true" for row in phase9_qa
            ),
            "phase9_qa_total": len(phase9_qa),
        }
    ]
    output(
        "kpi_snapshot.csv",
        list(kpi_snapshot[0].keys()),
        kpi_snapshot,
        "One row for the full October 2019 validated snapshot",
        [
            "phase5_funnel",
            "phase5_qa",
            "phase9_overall",
            "phase9_daily",
            "phase9_blocks",
            "phase9_target",
            "phase9_target_uncertainty",
            "phase9_adjusted",
            "phase9_changepoints",
            "phase9_qa",
            "phase9_run",
        ],
        output_catalog,
    )

    metric_dictionary = [
        {
            "metric_name": "VtoC rate",
            "formula": "VtoC sessions / View sessions",
            "unit": "Percent",
            "primary_use": "Primary same-session progression metric",
            "source": "reports/phase5/funnel_metrics.csv",
            "caveat": "Strict view_time < cart_time; each session counts once.",
        },
        {
            "metric_name": "CtoP rate",
            "formula": "VtoCtoP sessions / VtoC sessions",
            "unit": "Percent",
            "primary_use": "Downstream funnel guardrail",
            "source": "reports/phase5/funnel_metrics.csv",
            "caveat": "Uses a different denominator from VtoC rate.",
        },
        {
            "metric_name": "View-stage loss",
            "formula": "View sessions - VtoC sessions",
            "unit": "Sessions",
            "primary_use": "Absolute loss priority",
            "source": "reports/phase5/stage_losses.csv",
            "caveat": "Observed non-progression, not proven customer intent.",
        },
        {
            "metric_name": "Entry-mix expected VtoC rate",
            "formula": (
                "Daily first-view category-price mix weighted by "
                "leave-one-day-out monthly cell rates"
            ),
            "unit": "Percent",
            "primary_use": "Time-baseline comparator",
            "source": "reports/phase9/daily_mix_baseline.csv",
            "caveat": "Descriptive expected rate, not a forecast.",
        },
        {
            "metric_name": "Residual vs entry mix",
            "formula": "Actual VtoC rate - entry-mix expected VtoC rate",
            "unit": "Percentage points",
            "primary_use": "Time-series diagnostic",
            "source": "reports/phase9/daily_mix_baseline.csv",
            "caveat": "Requires external logs before assigning a business cause.",
        },
        {
            "metric_name": "Benchmark-gap sessions",
            "formula": (
                "Eligible sessions * max(monthly VtoC rate - segment VtoC rate, 0)"
            ),
            "unit": "Session-equivalents",
            "primary_use": "Descriptive segment prioritization",
            "source": "reports/phase9/category_price_priority.csv",
            "caveat": "Not recoverable volume, expected uplift, or a forecast.",
        },
        {
            "metric_name": "Standardized VtoC rate",
            "formula": (
                "Direct standardization over observed rate block, 6-hour UTC "
                "band, weekday, and brand completeness"
            ),
            "unit": "Percent",
            "primary_use": "Adjusted target association",
            "source": "reports/phase9/adjusted_target_association.csv",
            "caveat": "Adjusted historical association, not a causal effect.",
        },
        {
            "metric_name": "Unknown first-view share",
            "formula": "Unknown first-view sessions / View sessions",
            "unit": "Percent",
            "primary_use": "Instrumentation guardrail",
            "source": "reports/phase9/overall_summary.csv",
            "caveat": "Measure separately for category and brand.",
        },
        {
            "metric_name": "Cluster-adjusted sample size",
            "formula": "Independent-session bound * planning design effect",
            "unit": "Sessions",
            "primary_use": "Prospective experiment planning",
            "source": "reports/phase9/experiment_cluster_adjustment.csv",
            "caveat": "Still excludes ramp, allocation loss, and exclusions.",
        },
    ]
    output(
        "metric_dictionary.csv",
        [
            "metric_name",
            "formula",
            "unit",
            "primary_use",
            "source",
            "caveat",
        ],
        metric_dictionary,
        "One row per dashboard metric definition",
        [
            "phase5_funnel",
            "phase9_daily",
            "phase9_category_price",
            "phase9_adjusted",
            "phase9_overall",
            "phase9_experiment",
        ],
        output_catalog,
    )

    source_manifest_rows = []
    for source_id, path in SOURCE_FILES.items():
        source_manifest_rows.append(
            {
                "source_id": source_id,
                "file_path": relative(path),
                "row_count": len(read_rows(path)),
                "sha256": sha256_file(path),
            }
        )
    write_rows(
        "source_manifest.csv",
        ["source_id", "file_path", "row_count", "sha256"],
        source_manifest_rows,
    )
    write_rows(
        "data_manifest.csv",
        [
            "table_name",
            "file_path",
            "row_count",
            "sha256",
            "grain",
            "source_files",
            "contains_personal_identifiers",
        ],
        output_catalog,
    )

    print(
        f"Built {len(output_catalog)} Power BI tables in "
        f"{relative(OUTPUT_DIR)} from validated aggregate sources."
    )


if __name__ == "__main__":
    build()
