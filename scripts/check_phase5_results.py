"""Validate executed Phase 5 outputs and reproducibility metadata."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "phase5"
NOTEBOOK = ROOT / "notebooks" / "05_session_funnel_diagnostics.ipynb"
REPORT_ARTIFACT = REPORT_DIR / "report_artifact.json"

REQUIRED_REPORTS = {
    "analysis_parameters.csv",
    "category_segments.csv",
    "daily_funnel.csv",
    "duplicate_sensitivity.csv",
    "evidence_summary.csv",
    "funnel_metrics.csv",
    "population_summary.csv",
    "price_band_cutpoints.csv",
    "price_segment_coverage.csv",
    "price_segments.csv",
    "qa_checks.csv",
    "replay_validation.csv",
    "run_metadata.csv",
    "segment_coverage.csv",
    "sensitivity_summary.csv",
    "session_composition.csv",
    "stage_losses.csv",
    "transition_times.csv",
}

FORBIDDEN_EXPORTED_COLUMNS = {
    "user_id",
    "user_session",
    "representative_user_id",
}


def read_rows(filename: str) -> list[dict[str, str]]:
    path = REPORT_DIR / filename
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def as_int(value: str) -> int:
    return int(value)


def as_float(value: str) -> float:
    return float(value)


def as_bool(value: str) -> bool:
    normalized = value.strip().casefold()
    if normalized not in {"true", "false"}:
        raise ValueError(f"Expected Boolean text, got {value!r}")
    return normalized == "true"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def approximately_equal(left: float, right: float, tolerance: float = 1e-12) -> bool:
    return math.isclose(left, right, rel_tol=tolerance, abs_tol=tolerance)


def main() -> int:
    errors: list[str] = []

    actual_reports = {path.name for path in REPORT_DIR.glob("*.csv")}
    missing_reports = REQUIRED_REPORTS - actual_reports
    if missing_reports:
        errors.append(f"missing Phase 5 reports: {sorted(missing_reports)}")

    if missing_reports:
        for error in errors:
            print(f"- {error}")
        return 1

    metadata = read_rows("run_metadata.csv")
    if len(metadata) != 1:
        errors.append("run_metadata.csv must contain exactly one row")
    else:
        hash_targets = {
            "phase3_sql_sha256": ROOT / "sql" / "03_profile.sql",
            "phase4_sql_sha256": ROOT / "sql" / "04_event_dictionary_replay.sql",
            "phase5_sql_sha256": ROOT / "sql" / "05_session_funnel.sql",
        }
        for field, path in hash_targets.items():
            actual_hash = sha256(path)
            if metadata[0][field] != actual_hash:
                errors.append(
                    f"{field} mismatch: metadata={metadata[0][field]} "
                    f"actual={actual_hash}"
                )

    metrics = {
        row["metric_id"]: row
        for row in read_rows("funnel_metrics.csv")
    }
    expected_metric_ids = {
        "M-FUNNEL-VTOC",
        "M-FUNNEL-CTOP",
        "M-FUNNEL-VTOCTOP",
        "M-FUNNEL-VTOP",
    }
    if set(metrics) != expected_metric_ids:
        errors.append(
            f"funnel metric IDs differ: expected={sorted(expected_metric_ids)} "
            f"actual={sorted(metrics)}"
        )

    for metric_id, row in metrics.items():
        numerator = as_int(row["numerator"])
        denominator = as_int(row["denominator"])
        rate = as_float(row["rate"])
        low = as_float(row["wilson_95_low"])
        high = as_float(row["wilson_95_high"])
        if denominator <= 0 or numerator < 0 or numerator > denominator:
            errors.append(f"{metric_id} has invalid numerator/denominator")
        if not approximately_equal(rate, numerator / denominator):
            errors.append(f"{metric_id} rate does not reconstruct")
        if not (0 <= low <= rate <= high <= 1):
            errors.append(f"{metric_id} Wilson interval does not contain the rate")

    if not errors:
        view_sessions = as_int(metrics["M-FUNNEL-VTOC"]["denominator"])
        vtoc_sessions = as_int(metrics["M-FUNNEL-VTOC"]["numerator"])
        vtoctop_sessions = as_int(metrics["M-FUNNEL-CTOP"]["numerator"])
        vtop_sessions = as_int(metrics["M-FUNNEL-VTOP"]["numerator"])
        if not (
            view_sessions >= vtoc_sessions >= vtoctop_sessions
            and view_sessions >= vtop_sessions >= vtoctop_sessions
        ):
            errors.append("canonical funnel count hierarchy failed")

    losses = {
        row["diagnostic_id"]: row
        for row in read_rows("stage_losses.csv")
    }
    if set(losses) != {"H1", "H2"}:
        errors.append("stage_losses.csv must contain H1 and H2")
    else:
        h1_loss = as_int(losses["H1"]["lost_sessions"])
        h2_loss = as_int(losses["H2"]["lost_sessions"])
        if h1_loss != (
            as_int(losses["H1"]["eligible_sessions"])
            - as_int(losses["H1"]["progressed_sessions"])
        ):
            errors.append("H1 absolute loss does not reconstruct")
        if h2_loss != (
            as_int(losses["H2"]["eligible_sessions"])
            - as_int(losses["H2"]["progressed_sessions"])
        ):
            errors.append("H2 absolute loss does not reconstruct")

    for row in read_rows("transition_times.csv"):
        median = as_float(row["median_seconds"])
        p75 = as_float(row["p75_seconds"])
        p90 = as_float(row["p90_seconds"])
        if not (0 <= median <= p75 <= p90):
            errors.append(
                f"{row['transition']} transition quantiles are not ordered"
            )

    sensitivities = read_rows("sensitivity_summary.csv")
    primary_rows = [
        row for row in sensitivities
        if row["scenario_id"] == "primary_any_product"
    ]
    if len(primary_rows) != 1:
        errors.append("sensitivity_summary.csv must contain one primary row")
        primary_priority = None
        primary_rate_direction = None
    else:
        primary_priority = primary_rows[0]["absolute_loss_priority"]
        primary_rate_direction = primary_rows[0]["lower_rate_stage"]
        for row in sensitivities:
            if row["absolute_loss_priority"] != primary_priority:
                errors.append(
                    f"{row['scenario_id']} changes absolute-loss priority"
                )
            if row["lower_rate_stage"] != primary_rate_direction:
                errors.append(
                    f"{row['scenario_id']} changes lower-rate direction"
                )

    category_coverage = read_rows("segment_coverage.csv")
    price_coverage = {
        row["diagnostic_id"]: row
        for row in read_rows("price_segment_coverage.csv")
    }
    for row in category_coverage:
        diagnostic_id = row["diagnostic_id"]
        if not as_bool(row["coverage_complete"]):
            errors.append(f"{diagnostic_id} category coverage is incomplete")
        if as_bool(row["price_sensitivity_required"]):
            price_row = price_coverage.get(diagnostic_id)
            if price_row is None or not as_bool(price_row["coverage_complete"]):
                errors.append(
                    f"{diagnostic_id} required price sensitivity is incomplete"
                )

    failed_qa = [
        row for row in read_rows("qa_checks.csv")
        if not as_bool(row["passed"])
    ]
    if failed_qa:
        errors.append(
            "Phase 5 QA failures: "
            + ", ".join(row["check_id"] for row in failed_qa)
        )

    failed_replays = [
        row for row in read_rows("replay_validation.csv")
        if not as_bool(row["passed"])
    ]
    if failed_replays:
        errors.append(
            "replay validation failures: "
            + ", ".join(row["session_alias"] for row in failed_replays)
        )

    evidence_rows = read_rows("evidence_summary.csv")
    if len(evidence_rows) != 1:
        errors.append("evidence_summary.csv must contain exactly one row")
    elif primary_priority is not None:
        evidence = evidence_rows[0]
        expected_diagnostic = {
            "View-to-Cart": "H1",
            "Cart-to-Purchase": "H2",
        }.get(primary_priority, "")
        if evidence["supported_diagnostic_id"] != expected_diagnostic:
            errors.append("supported diagnostic does not match loss priority")
        if evidence["evidence_strength"] not in {
            "Robust",
            "Directional",
            "Insufficient",
        }:
            errors.append("evidence strength label is invalid")
        if not as_bool(evidence["all_qa_passed"]):
            errors.append("evidence summary reports incomplete QA")

    daily_rows = read_rows("daily_funnel.csv")
    if len(daily_rows) != 31:
        errors.append(f"daily_funnel.csv has {len(daily_rows)} rows, expected 31")
    if primary_priority is not None:
        daily_mismatches = [
            row["first_view_date"]
            for row in daily_rows
            if row["absolute_loss_priority"] != primary_priority
        ]
        if daily_mismatches:
            errors.append(
                "daily absolute-loss priority differs on: "
                + ", ".join(daily_mismatches)
            )

    for filename in REQUIRED_REPORTS:
        rows = read_rows(filename)
        if rows:
            forbidden = FORBIDDEN_EXPORTED_COLUMNS & set(rows[0])
            if forbidden:
                errors.append(
                    f"{filename} exports raw identifier columns: {sorted(forbidden)}"
                )

    if not NOTEBOOK.exists():
        errors.append("missing executed Phase 5 notebook")
    else:
        notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
        error_outputs = []
        unrun_cells = []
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

    if not REPORT_ARTIFACT.exists():
        errors.append("missing Phase 5 stakeholder report artifact")
    else:
        artifact = json.loads(REPORT_ARTIFACT.read_text(encoding="utf-8"))
        manifest = artifact.get("manifest", {})
        snapshot = artifact.get("snapshot", {})
        blocks = manifest.get("blocks", [])
        charts = manifest.get("charts", [])
        tables = manifest.get("tables", [])
        datasets = snapshot.get("datasets", {})

        if artifact.get("surface") != "report":
            errors.append("report artifact surface must be report")
        if manifest.get("title") != "Phase 5 Funnel Diagnostics":
            errors.append("report artifact title is not canonical")
        if len(blocks) < 2:
            errors.append("report artifact must include title and executive summary")
        else:
            if blocks[0].get("body") != "# Phase 5 Funnel Diagnostics":
                errors.append("report artifact first block must be the visible title")
            if not blocks[1].get("body", "").startswith("## Executive Summary"):
                errors.append("report artifact second block must be Executive Summary")
        if not charts:
            errors.append("report artifact must include at least one chart")
        if snapshot.get("status") != "ready":
            errors.append("report artifact snapshot must be ready")
        if not isinstance(datasets, dict) or len(datasets) > 50:
            errors.append("report artifact datasets must be a bounded object")
        else:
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

    if errors:
        print("Phase 5 result validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(
        "Phase 5 result validation passed: provenance, rate reconstruction, "
        "funnel hierarchy, losses, uncertainty, sensitivities, coverage, "
        "daily stability, replay examples, exported identifiers, and notebook "
        "execution are consistent; the stakeholder report artifact is bounded "
        "and structurally complete."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
