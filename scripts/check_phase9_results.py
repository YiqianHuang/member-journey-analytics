"""Validate Phase 9 business-driver diagnostics and report outputs."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "phase9"
NOTEBOOK = ROOT / "notebooks" / "09_business_driver_diagnostics.ipynb"
REPORT_ARTIFACT = REPORT_DIR / "report_artifact.json"

REQUIRED_FILES = {
    "ab_test_plan.csv",
    "ab_test_sizing.csv",
    "adjusted_target_association.csv",
    "advanced_analysis_contract.csv",
    "analysis_contract.csv",
    "brand_priority.csv",
    "category_price_priority.csv",
    "changepoint_boundaries.csv",
    "changepoint_sensitivity.csv",
    "daily_mix_baseline.csv",
    "driver_multiple_comparisons.csv",
    "driver_segments.csv",
    "evidence_summary.csv",
    "experiment_cluster_adjustment.csv",
    "metric_definitions.csv",
    "observed_rate_blocks.csv",
    "opportunity_scenarios.csv",
    "overall_summary.csv",
    "product_priority.csv",
    "qa_checks.csv",
    "recommendation_register.csv",
    "report_artifact.json",
    "run_metadata.csv",
    "selected_test_target.csv",
    "target_clustered_uncertainty.csv",
    "target_stability_by_block.csv",
}

FORBIDDEN_EXPORTED_COLUMNS = {
    "user_id",
    "user_session",
    "representative_user_id",
}


def read_rows(filename: str) -> list[dict[str, str]]:
    with (REPORT_DIR / filename).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def close(actual: float, expected: float, tolerance: float = 1e-12) -> bool:
    return math.isclose(actual, expected, rel_tol=0, abs_tol=tolerance)


def main() -> int:
    errors: list[str] = []

    if not REPORT_DIR.exists():
        errors.append("missing reports/phase9 directory")
    else:
        missing = REQUIRED_FILES - {path.name for path in REPORT_DIR.iterdir()}
        if missing:
            errors.append(f"missing Phase 9 files: {sorted(missing)}")

    required_code = [
        ROOT / "sql" / "09_business_driver_diagnostics.sql",
        ROOT / "scripts" / "build_phase9_notebook.py",
        ROOT / "scripts" / "phase9_advanced_analysis.py",
        ROOT / "scripts" / "build_phase9_report_artifact.py",
        NOTEBOOK,
        ROOT / "docs" / "phase9_business_driver_diagnostics.md",
    ]
    for path in required_code:
        if not path.exists():
            errors.append(f"missing required artifact: {path.relative_to(ROOT)}")

    if errors:
        print("Phase 9 result validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    metadata_rows = read_rows("run_metadata.csv")
    if len(metadata_rows) != 1:
        errors.append("run_metadata.csv must contain exactly one row")
    else:
        metadata = metadata_rows[0]
        hash_targets = {
            "phase3_sql_sha256": ROOT / "sql" / "03_profile.sql",
            "phase4_sql_sha256": ROOT / "sql" / "04_event_dictionary_replay.sql",
            "phase5_sql_sha256": ROOT / "sql" / "05_session_funnel.sql",
            "phase9_sql_sha256": (
                ROOT / "sql" / "09_business_driver_diagnostics.sql"
            ),
            "phase9_advanced_sha256": (
                ROOT / "scripts" / "phase9_advanced_analysis.py"
            ),
            "notebook_builder_sha256": (
                ROOT / "scripts" / "build_phase9_notebook.py"
            ),
        }
        for field, path in hash_targets.items():
            actual_hash = sha256_file(path)
            if metadata[field] != actual_hash:
                errors.append(
                    f"{field} is stale: metadata={metadata[field]} "
                    f"actual={actual_hash}"
                )
        source = ROOT / "data" / "raw" / "2019-Oct.csv.gz"
        if source.exists() and metadata["source_sha256"] != sha256_file(source):
            errors.append("source_sha256 is stale relative to the raw source")

    summary_rows = read_rows("overall_summary.csv")
    if len(summary_rows) != 1:
        errors.append("overall_summary.csv must contain exactly one row")
        summary = {}
    else:
        summary = summary_rows[0]
        view_sessions = int(summary["view_sessions"])
        vtoc_sessions = int(summary["vtoc_sessions"])
        view_loss = int(summary["view_stage_loss"])
        vtoc_rate = float(summary["vtoc_rate"])
        if view_sessions - vtoc_sessions != view_loss:
            errors.append("overall View-stage loss does not reconstruct")
        if not close(vtoc_rate, vtoc_sessions / view_sessions):
            errors.append("overall VtoC rate does not reconstruct")
        for field in ("unknown_category_share", "unknown_brand_share"):
            value = float(summary[field])
            if not 0 <= value <= 1:
                errors.append(f"{field} is outside [0, 1]")

    qa_rows = read_rows("qa_checks.csv")
    if len(qa_rows) != 14:
        errors.append(f"expected 14 Phase 9.1 QA checks, found {len(qa_rows)}")
    failed_qa = [
        row["check_id"]
        for row in qa_rows
        if row["passed"].casefold() != "true"
    ]
    if failed_qa:
        errors.append(f"executed Phase 9 QA checks failed: {failed_qa}")

    daily_rows = read_rows("daily_mix_baseline.csv")
    if len(daily_rows) != 31:
        errors.append(f"expected 31 daily rows, found {len(daily_rows)}")
    if daily_rows and summary:
        daily_views = sum(int(row["view_sessions"]) for row in daily_rows)
        daily_vtoc = sum(int(row["vtoc_sessions"]) for row in daily_rows)
        if daily_views != int(summary["view_sessions"]):
            errors.append("daily View-session counts do not reconcile")
        if daily_vtoc != int(summary["vtoc_sessions"]):
            errors.append("daily VtoC-session counts do not reconcile")
        for row in daily_rows:
            actual = float(row["actual_vtoc_rate"])
            expected = float(row["entry_mix_expected_vtoc_rate"])
            residual = float(row["residual_vs_entry_mix"])
            if not close(residual, actual - expected):
                errors.append(
                    f"daily residual does not reconstruct: "
                    f"{row['first_view_date']}"
                )
            if not (0 <= actual <= 1 and 0 <= expected <= 1):
                errors.append(
                    f"daily rate outside [0, 1]: {row['first_view_date']}"
                )

    block_rows = read_rows("observed_rate_blocks.csv")
    if len(block_rows) != 5:
        errors.append(f"expected 5 observed rate blocks, found {len(block_rows)}")
    if block_rows and daily_rows:
        expected_start = date.fromisoformat(daily_rows[0]["first_view_date"])
        total_days = 0
        total_views = 0
        for row in block_rows:
            start = date.fromisoformat(row["block_start_date"])
            end = date.fromisoformat(row["block_end_date"])
            if start != expected_start:
                errors.append(
                    f"rate blocks are not contiguous at {row['block_id']}"
                )
            observed_days = int(row["observed_days"])
            if observed_days != (end - start).days + 1:
                errors.append(
                    f"block day count does not reconstruct: {row['block_id']}"
                )
            expected_start = end + timedelta(days=1)
            total_days += observed_days
            total_views += int(row["view_sessions"])
        if total_days != len(daily_rows):
            errors.append("rate-block days do not cover all daily rows")
        if summary and total_views != int(summary["view_sessions"]):
            errors.append("rate-block View counts do not reconcile")

    target_rows = read_rows("selected_test_target.csv")
    if len(target_rows) != 1:
        errors.append("selected_test_target.csv must contain exactly one row")
    else:
        target = target_rows[0]
        if target["category_value"] == "unknown":
            errors.append("selected test target has unknown category")
        if target["price_band_value"] not in {"Q1", "Q2", "Q3", "Q4"}:
            errors.append("selected test target has invalid price band")
        if float(target["vtoc_rate"]) >= float(target["overall_vtoc_rate"]):
            errors.append("selected test target is not below benchmark")
        expected_gap = int(target["eligible_sessions"]) * (
            float(target["overall_vtoc_rate"]) - float(target["vtoc_rate"])
        )
        if not close(
            float(target["benchmark_gap_sessions"]),
            expected_gap,
            tolerance=1e-9,
        ):
            errors.append("selected target benchmark-gap sessions do not reconstruct")

    stability_rows = read_rows("target_stability_by_block.csv")
    if len(stability_rows) != 5:
        errors.append(
            "target_stability_by_block.csv must contain five observed blocks"
        )
    elif target_rows:
        if sum(
            int(row["target_eligible_sessions"]) for row in stability_rows
        ) != int(target_rows[0]["eligible_sessions"]):
            errors.append(
                "block target denominators do not reconcile to selected target"
            )
        for row in stability_rows:
            target_rate = float(row["target_vtoc_rate"])
            comparator_rate = float(row["comparator_vtoc_rate"])
            if row["target_below_block"].casefold() != "true":
                errors.append(
                    f"selected target is not below block {row['block_id']}"
                )
            if row["target_below_comparator"].casefold() != "true":
                errors.append(
                    f"selected target is not below comparator "
                    f"in block {row['block_id']}"
                )
            if not close(
                float(row["target_gap_vs_comparator"]),
                target_rate - comparator_rate,
            ):
                errors.append(
                    f"target-comparator gap does not reconstruct "
                    f"in block {row['block_id']}"
                )
            if not (
                float(row["target_cluster_95_low"])
                <= target_rate
                <= float(row["target_cluster_95_high"])
            ):
                errors.append(
                    f"cluster interval misses target rate "
                    f"in block {row['block_id']}"
                )

    clustered_rows = read_rows("target_clustered_uncertainty.csv")
    if len(clustered_rows) != 1:
        errors.append(
            "target_clustered_uncertainty.csv must contain exactly one row"
        )
    elif target_rows:
        clustered = clustered_rows[0]
        if int(clustered["eligible_sessions"]) != int(
            target_rows[0]["eligible_sessions"]
        ):
            errors.append(
                "clustered target denominator does not match selected target"
            )
        if not close(
            float(clustered["vtoc_rate"]),
            float(target_rows[0]["vtoc_rate"]),
        ):
            errors.append("clustered target rate does not match selected target")
        if float(clustered["planning_design_effect"]) < 1:
            errors.append("planning design effect must be at least one")
        if float(clustered["cluster_standard_error"]) <= 0:
            errors.append("cluster standard error must be positive")

    adjusted_rows = read_rows("adjusted_target_association.csv")
    if len(adjusted_rows) != 1:
        errors.append(
            "adjusted_target_association.csv must contain exactly one row"
        )
    else:
        adjusted = adjusted_rows[0]
        for field in (
            "crude_target_rate",
            "crude_comparator_rate",
            "standardized_target_rate",
            "standardized_comparator_rate",
            "covered_population_share",
        ):
            if not 0 <= float(adjusted[field]) <= 1:
                errors.append(f"{field} is outside [0, 1]")
        if float(adjusted["covered_population_share"]) < 0.99:
            errors.append("direct standardization common support is below 99%")
        if float(adjusted["standardized_rate_gap"]) >= 0:
            errors.append("standardized target association is not negative")

    comparison_rows = read_rows("driver_multiple_comparisons.csv")
    comparison_families = {
        row["driver_name"] for row in comparison_rows
    }
    if comparison_families != {"brand", "product"}:
        errors.append(
            "multiple-comparison output must contain brand and product families"
        )
    for driver_name in sorted(comparison_families):
        family = [
            row for row in comparison_rows
            if row["driver_name"] == driver_name
        ]
        ordered_family = sorted(
            family, key=lambda row: float(row["two_sided_p_value"])
        )
        previous_q = 0.0
        for row in ordered_family:
            p_value = float(row["two_sided_p_value"])
            q_value = float(row["bh_fdr_q_value"])
            if not (0 <= p_value <= 1 and 0 <= q_value <= 1):
                errors.append(
                    f"{driver_name} multiple-comparison values are outside [0, 1]"
                )
            if q_value + 1e-15 < p_value:
                errors.append(
                    f"{driver_name} BH-FDR q-value is below its p-value"
                )
            if q_value + 1e-15 < previous_q:
                errors.append(
                    f"{driver_name} BH-FDR q-values are not monotone"
                )
            previous_q = q_value

    cluster_sizing_rows = read_rows("experiment_cluster_adjustment.csv")
    if len(cluster_sizing_rows) != 3:
        errors.append(
            "experiment_cluster_adjustment.csv must contain three MDE rows"
        )
    for row in cluster_sizing_rows:
        if int(row["cluster_adjusted_sessions_per_arm"]) < int(
            row["independent_sessions_per_arm"]
        ):
            errors.append(
                "cluster adjustment reduces the independent sample bound"
            )
        if int(row["planning_minimum_calendar_days"]) < 14:
            errors.append("experiment plan does not enforce 14 complete days")

    changepoint_rows = read_rows("changepoint_sensitivity.csv")
    if len(changepoint_rows) != 3:
        errors.append(
            "changepoint_sensitivity.csv must contain three penalty policies"
        )
    for row in changepoint_rows:
        if int(row["minimum_segment_days"]) != 3:
            errors.append("change-point minimum segment length is not three")
        if int(row["changepoint_count"]) <= 0:
            errors.append(
                f"no change point found for {row['penalty_policy']}"
            )

    boundary_rows = read_rows("changepoint_boundaries.csv")
    if not boundary_rows:
        errors.append("changepoint_boundaries.csv is empty")
    elif len(
        {row["penalty_policy"] for row in boundary_rows}
    ) != len(changepoint_rows):
        errors.append("change-point boundary policies do not reconcile")

    sizing_rows = read_rows("ab_test_sizing.csv")
    if len(sizing_rows) != 3:
        errors.append("ab_test_sizing.csv must contain three MDE rows")
    else:
        ordered = sorted(sizing_rows, key=lambda row: float(row["absolute_mde"]))
        sizes = [int(row["sessions_per_arm_lower_bound"]) for row in ordered]
        if not all(value > 0 for value in sizes):
            errors.append("experiment sample sizes must be positive")
        if sizes != sorted(sizes, reverse=True):
            errors.append("sample size must decrease as MDE increases")

    plan_rows = read_rows("ab_test_plan.csv")
    expected_plan_items = {
        "Decision",
        "Eligibility and exposure",
        "Randomization",
        "Primary metric",
        "Secondary metrics",
        "Guardrails",
        "Planning MDE",
        "Minimum run rule",
        "Decision rule",
        "Launch / iterate / kill",
    }
    if {row["plan_item"] for row in plan_rows} != expected_plan_items:
        errors.append("A/B test plan items differ from the locked contract")

    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    unrun_cells = []
    error_outputs = []
    for index, cell in enumerate(notebook.get("cells", [])):
        if cell.get("cell_type") != "code":
            continue
        if cell.get("execution_count") is None:
            unrun_cells.append(index)
        error_outputs.extend(
            output
            for output in cell.get("outputs", [])
            if output.get("output_type") == "error"
        )
    if unrun_cells:
        errors.append(f"unrun notebook code cells: {unrun_cells}")
    if error_outputs:
        errors.append(f"notebook error outputs: {len(error_outputs)}")

    artifact = json.loads(REPORT_ARTIFACT.read_text(encoding="utf-8"))
    manifest = artifact.get("manifest", {})
    snapshot = artifact.get("snapshot", {})
    blocks_manifest = manifest.get("blocks", [])
    charts = manifest.get("charts", [])
    tables = manifest.get("tables", [])
    datasets = snapshot.get("datasets", {})

    if artifact.get("surface") != "report":
        errors.append("report artifact surface must be report")
    if manifest.get("title") != "Phase 9 Business Driver Diagnostics":
        errors.append("report artifact title is not canonical")
    if len(blocks_manifest) < 2:
        errors.append("report artifact must include title and executive summary")
    else:
        if (
            blocks_manifest[0].get("body")
            != "# Phase 9 Business Driver Diagnostics"
        ):
            errors.append("report artifact first block must be the visible title")
        if not blocks_manifest[1].get("body", "").startswith(
            "## Executive Summary"
        ):
            errors.append(
                "report artifact second block must be Executive Summary"
            )
    if not charts:
        errors.append("report artifact must include at least one chart")
    required_chart_ids = {
        "chart_daily_actual_expected",
        "chart_target_stability",
        "chart_known_segment_gaps",
        "chart_opportunity_scenarios",
    }
    if required_chart_ids - {
        chart.get("id") for chart in charts
    }:
        errors.append("report artifact is missing Phase 9.1 chart evidence")
    required_table_ids = {
        "table_blocks",
        "table_consensus_changepoints",
        "table_adjusted_association",
        "table_driver_scan",
        "table_recommendations",
        "table_test_plan",
        "table_sizing",
    }
    if required_table_ids - {
        table.get("id") for table in tables
    }:
        errors.append("report artifact is missing Phase 9.1 table evidence")
    if snapshot.get("status") != "ready":
        errors.append("report artifact snapshot must be ready")
    if not isinstance(datasets, dict) or len(datasets) > 50:
        errors.append("report artifact datasets must be a bounded object")
    else:
        required_datasets = {
            "daily_rates",
            "target_stability_rates",
            "consensus_boundary_rows",
            "adjusted_rows",
            "driver_scan_rows",
            "sizing_rows",
        }
        if required_datasets - set(datasets):
            errors.append(
                "report artifact is missing Phase 9.1 reviewed datasets"
            )
        for dataset_id, rows in datasets.items():
            if not isinstance(rows, list) or len(rows) > 2_000:
                errors.append(
                    f"report artifact dataset {dataset_id} is not bounded"
                )
                continue
            for row in rows:
                forbidden = FORBIDDEN_EXPORTED_COLUMNS & set(row)
                if forbidden:
                    errors.append(
                        f"report artifact dataset {dataset_id} exports "
                        f"raw identifiers: {sorted(forbidden)}"
                    )
    if REPORT_ARTIFACT.stat().st_size > 3 * 1024 * 1024:
        errors.append("report artifact exceeds the 3 MB snapshot bound")

    for chart in charts:
        encodings = chart.get("encodings", {})
        if not chart.get("sourceId"):
            errors.append(f"chart {chart.get('id')} has no source provenance")
        if not encodings.get("x", {}).get("field"):
            errors.append(f"chart {chart.get('id')} has no x encoding")
        if not (
            encodings.get("y", {}).get("field")
            or encodings.get("y", {}).get("fields")
        ):
            errors.append(f"chart {chart.get('id')} has no y encoding")

    for table in tables:
        declared_fields = {
            column.get("field") for column in table.get("columns", [])
        }
        sort_field = table.get("defaultSort", {}).get("field")
        if not table.get("sourceId"):
            errors.append(f"table {table.get('id')} has no source provenance")
        if sort_field not in declared_fields:
            errors.append(
                f"table {table.get('id')} default sort is not a column"
            )

    evidence_rows = read_rows("evidence_summary.csv")
    if len(evidence_rows) != 1:
        errors.append("evidence_summary.csv must contain exactly one row")
    elif evidence_rows[0]["all_qa_passed"].casefold() != "true":
        errors.append("Phase 9 evidence summary is not QA-ready")
    else:
        evidence = evidence_rows[0]
        if int(evidence["evaluated_target_blocks"]) != 5:
            errors.append("evidence summary does not cover all target blocks")
        if int(evidence["changepoint_policy_count"]) != 3:
            errors.append(
                "evidence summary change-point policy count is not three"
            )
        if int(evidence["consensus_changepoint_count"]) != 5:
            errors.append(
                "evidence summary consensus change-point count is not five"
            )

    if errors:
        print("Phase 9 result validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(
        "Phase 9.1 result validation passed: provenance hashes, aggregate "
        "reconciliation, entry-mix baselines, contiguous rate blocks, "
        "selected-target stability, user-clustered uncertainty, adjusted "
        "association, FDR-controlled scans, change-point sensitivity, "
        "experiment sizing, notebook execution, identifier safety, and "
        "bounded report structure are consistent."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
