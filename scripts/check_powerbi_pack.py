"""Validate the Phase 10 Power BI import pack and its metric reconciliation."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "powerbi" / "data"
PHASE5 = ROOT / "reports" / "phase5"
PHASE9 = ROOT / "reports" / "phase9"

REQUIRED_TABLES = {
    "data_manifest.csv",
    "dim_date.csv",
    "dim_experiment_plan.csv",
    "dim_rate_block.csv",
    "fact_adjusted_association.csv",
    "fact_changepoint_consensus.csv",
    "fact_daily_vtoc.csv",
    "fact_data_quality.csv",
    "fact_driver_priority.csv",
    "fact_experiment_sizing.csv",
    "fact_funnel_stage.csv",
    "fact_rate_block.csv",
    "fact_recommendation.csv",
    "fact_target_stability.csv",
    "fact_transition_time.csv",
    "kpi_snapshot.csv",
    "metric_dictionary.csv",
    "source_manifest.csv",
}

REQUIRED_SUPPORT_FILES = {
    "powerbi/BUILD_GUIDE.md",
    "powerbi/DASHBOARD_SPEC.md",
    "powerbi/DAX_MEASURES.md",
    "powerbi/README.md",
    "powerbi/theme.json",
}

FORBIDDEN_COLUMNS = {
    "user_id",
    "user_session",
    "session_id",
    "representative_user_id",
}


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def sha256_file(path: Path) -> str:
    """Hash text content with platform-specific line endings normalized."""
    content = path.read_bytes()
    canonical = content.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(canonical).hexdigest().upper()


def close(actual: float, expected: float, tolerance: float = 1e-12) -> bool:
    return math.isclose(actual, expected, rel_tol=0, abs_tol=tolerance)


def main() -> int:
    errors: list[str] = []

    if not DATA_DIR.exists():
        errors.append("missing powerbi/data directory")
    else:
        actual = {path.name for path in DATA_DIR.glob("*.csv")}
        missing = REQUIRED_TABLES - actual
        if missing:
            errors.append(f"missing Power BI tables: {sorted(missing)}")

    for relative_path in REQUIRED_SUPPORT_FILES:
        if not (ROOT / relative_path).exists():
            errors.append(f"missing support file: {relative_path}")

    if errors:
        print("Power BI pack validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    for source_qa in (PHASE5 / "qa_checks.csv", PHASE9 / "qa_checks.csv"):
        failed = [
            row["check_id"]
            for row in read_rows(source_qa)
            if row["passed"].casefold() != "true"
        ]
        if failed:
            errors.append(f"upstream QA failed in {source_qa}: {failed}")

    all_csvs = sorted(DATA_DIR.glob("*.csv"))
    for path in all_csvs:
        rows = read_rows(path)
        headers = set(rows[0]) if rows else set()
        forbidden = headers & FORBIDDEN_COLUMNS
        if forbidden:
            errors.append(
                f"{path.name} exports forbidden identifiers: {sorted(forbidden)}"
            )

    source_manifest = read_rows(DATA_DIR / "source_manifest.csv")
    for row in source_manifest:
        path = ROOT / row["file_path"]
        if not path.exists():
            errors.append(f"manifest source missing: {row['file_path']}")
            continue
        if sha256_file(path) != row["sha256"]:
            errors.append(f"manifest source hash is stale: {row['file_path']}")
        if len(read_rows(path)) != int(row["row_count"]):
            errors.append(f"manifest source row count is stale: {row['file_path']}")

    data_manifest = read_rows(DATA_DIR / "data_manifest.csv")
    manifested_files = {Path(row["file_path"]).name for row in data_manifest}
    expected_manifested = REQUIRED_TABLES - {
        "data_manifest.csv",
        "source_manifest.csv",
    }
    if manifested_files != expected_manifested:
        errors.append(
            "data manifest table set does not match required generated tables"
        )
    for row in data_manifest:
        path = ROOT / row["file_path"]
        if not path.exists():
            errors.append(f"manifest output missing: {row['file_path']}")
            continue
        if sha256_file(path) != row["sha256"]:
            errors.append(f"manifest output hash is stale: {row['file_path']}")
        if len(read_rows(path)) != int(row["row_count"]):
            errors.append(f"manifest output row count is stale: {row['file_path']}")
        if row["contains_personal_identifiers"] != "false":
            errors.append(f"identifier flag is not false: {row['file_path']}")

    kpi = read_rows(DATA_DIR / "kpi_snapshot.csv")
    if len(kpi) != 1:
        errors.append("kpi_snapshot.csv must have one row")
        kpi_row: dict[str, str] = {}
    else:
        kpi_row = kpi[0]

    overall = read_rows(PHASE9 / "overall_summary.csv")[0]
    funnel_source = {
        row["metric_id"]: row
        for row in read_rows(PHASE5 / "funnel_metrics.csv")
    }
    if kpi_row:
        for field in (
            "view_sessions",
            "vtoc_sessions",
            "view_stage_loss",
            "vtoc_rate",
            "unknown_category_sessions",
            "unknown_category_share",
            "unknown_brand_sessions",
            "unknown_brand_share",
        ):
            if kpi_row[field] != overall[field]:
                errors.append(f"kpi snapshot does not match overall {field}")
        if (
            kpi_row["vtoctop_sessions"]
            != funnel_source["M-FUNNEL-VTOCTOP"]["numerator"]
        ):
            errors.append("kpi snapshot VtoCtoP sessions do not match Phase 5")
        if int(kpi_row["phase5_qa_passed"]) != 14:
            errors.append("kpi snapshot does not report 14 passed Phase 5 checks")
        if int(kpi_row["phase9_qa_passed"]) != 14:
            errors.append("kpi snapshot does not report 14 passed Phase 9 checks")

    daily = read_rows(DATA_DIR / "fact_daily_vtoc.csv")
    if len(daily) != 31:
        errors.append(f"expected 31 daily rows, found {len(daily)}")
    if kpi_row and daily:
        if sum(int(row["view_sessions"]) for row in daily) != int(
            kpi_row["view_sessions"]
        ):
            errors.append("daily View sessions do not reconcile to KPI snapshot")
        if sum(int(row["vtoc_sessions"]) for row in daily) != int(
            kpi_row["vtoc_sessions"]
        ):
            errors.append("daily VtoC sessions do not reconcile to KPI snapshot")
        for row in daily:
            actual = float(row["actual_vtoc_rate"])
            expected = float(row["entry_mix_expected_vtoc_rate"])
            residual = float(row["residual_vs_entry_mix"])
            if not close(residual, actual - expected):
                errors.append(
                    f"daily residual does not reconstruct: {row['date']}"
                )

    blocks = read_rows(DATA_DIR / "fact_rate_block.csv")
    if len(blocks) != 5:
        errors.append(f"expected 5 rate blocks, found {len(blocks)}")
    if kpi_row and blocks:
        if sum(int(row["view_sessions"]) for row in blocks) != int(
            kpi_row["view_sessions"]
        ):
            errors.append("block View sessions do not reconcile to KPI snapshot")
        if sum(int(row["vtoc_sessions"]) for row in blocks) != int(
            kpi_row["vtoc_sessions"]
        ):
            errors.append("block VtoC sessions do not reconcile to KPI snapshot")

    funnel = read_rows(DATA_DIR / "fact_funnel_stage.csv")
    expected_funnel_counts = [9242305, 569872, 288766]
    if [int(row["reached_sessions"]) for row in funnel] != expected_funnel_counts:
        errors.append("Power BI funnel stage counts do not match Phase 5")
    if funnel and any(
        int(row["stage_order"]) != index
        for index, row in enumerate(funnel, start=1)
    ):
        errors.append("funnel stage order is not contiguous")

    stability = read_rows(DATA_DIR / "fact_target_stability.csv")
    if len(stability) != 15:
        errors.append(
            f"expected 15 target stability rows, found {len(stability)}"
        )
    for row in stability:
        if not close(
            float(row["vtoc_rate"]),
            int(row["progressed_sessions"]) / int(row["eligible_sessions"]),
        ):
            errors.append(
                "target stability rate does not reconstruct: "
                f"block {row['block_id']} {row['comparison_group']}"
            )

    adjusted = read_rows(DATA_DIR / "fact_adjusted_association.csv")
    if len(adjusted) != 2:
        errors.append("adjusted association must have Target and All other rows")
    elif {row["comparison_group"] for row in adjusted} != {
        "Target",
        "All other",
    }:
        errors.append("adjusted association comparison groups are incorrect")

    changepoints = read_rows(DATA_DIR / "fact_changepoint_consensus.csv")
    expected_dates = {
        "2019-10-04",
        "2019-10-07",
        "2019-10-14",
        "2019-10-18",
        "2019-10-28",
    }
    if {row["boundary_date"] for row in changepoints} != expected_dates:
        errors.append("consensus change-point dates do not match Phase 9.1")
    if any(int(row["policy_count"]) != 3 for row in changepoints):
        errors.append("a consensus boundary is not supported by three policies")

    experiment = read_rows(DATA_DIR / "fact_experiment_sizing.csv")
    recommended = [
        row
        for row in experiment
        if row["recommended_scenario"].casefold() == "true"
    ]
    if len(recommended) != 1:
        errors.append("experiment sizing must have one recommended scenario")
    else:
        row = recommended[0]
        if row["mde_label"] != "+0.50 pp":
            errors.append("recommended experiment scenario is not +0.50 pp")
        if int(row["cluster_adjusted_total_sessions"]) != 8618:
            errors.append("recommended adjusted sample size is not 8,618")
        if int(row["planning_minimum_calendar_days"]) != 14:
            errors.append("recommended minimum run is not 14 complete days")

    drivers = read_rows(DATA_DIR / "fact_driver_priority.csv")
    if len(drivers) != 304:
        errors.append(f"expected 304 driver rows, found {len(drivers)}")
    selected = [
        row for row in drivers if row["is_selected_target"].casefold() == "true"
    ]
    if len(selected) != 1 or selected[0]["segment_value"] != "apparel | Q1":
        errors.append("driver table does not identify the locked target")

    with (ROOT / "powerbi" / "theme.json").open(encoding="utf-8") as handle:
        theme = json.load(handle)
    if theme.get("name") != "E-commerce Journey Diagnostics":
        errors.append("Power BI theme name is incorrect")
    if len(theme.get("dataColors", [])) < 5:
        errors.append("Power BI theme does not define enough data colors")

    dax_text = (ROOT / "powerbi" / "DAX_MEASURES.md").read_text(
        encoding="utf-8"
    )
    for required_measure in (
        "\nVtoC Rate =",
        "\nMix Expected VtoC Rate =",
        "\nBenchmark Gap Sessions =",
        "\nCluster Adjusted Total Sessions =",
    ):
        if required_measure not in dax_text:
            errors.append(
                "missing required DAX measure definition: "
                f"{required_measure.strip()}"
            )

    if errors:
        print("Power BI pack validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(
        "Power BI pack validation passed: "
        f"{len(data_manifest)} modeled tables, "
        "31 daily rows, 5 blocks, 5 consensus boundaries, "
        "and all core metrics reconcile."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
