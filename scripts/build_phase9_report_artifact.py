from __future__ import annotations

import csv
import json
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
target = read_rows("selected_investigation_target.csv")[0]
evidence = read_rows("evidence_summary.csv")[0]
daily = read_rows("daily_mix_baseline.csv")
blocks = read_rows("observed_rate_blocks.csv")
stability = read_rows("target_stability_by_block.csv")
adjusted = read_rows("adjusted_target_association.csv")[0]
boundaries = read_rows("changepoint_boundaries.csv")
category_price = read_rows("category_price_priority.csv")
comparisons = read_rows("driver_multiple_comparisons.csv")
recommendations = read_rows("recommendation_register.csv")

generated_at = run["built_at_utc"]
engine = run["engine"]
overall_rate = number(summary["vtoc_rate"])
target_rate = number(target["vtoc_rate"])
target_share = number(target["denominator_share"])
standardized_gap = number(adjusted["standardized_rate_gap"])

daily_rows: list[dict[str, object]] = []
for row in daily:
    daily_rows.extend(
        [
            {
                "first_view_date": row["first_view_date"],
                "series": "Actual",
                "rate": number(row["actual_vtoc_rate"]),
            },
            {
                "first_view_date": row["first_view_date"],
                "series": "Entry-mix expected",
                "rate": number(row["entry_mix_expected_vtoc_rate"]),
            },
        ]
    )

stability_rows: list[dict[str, object]] = []
for row in stability:
    label = f"{row['block_start_date']} to {row['block_end_date']}"
    stability_rows.extend(
        [
            {
                "block_label": label,
                "series": "Investigation target",
                "rate": number(row["target_vtoc_rate"]),
            },
            {
                "block_label": label,
                "series": "All other View sessions",
                "rate": number(row["comparator_vtoc_rate"]),
            },
        ]
    )

segment_rows = [
    {
        "segment": row["segment_value"],
        "eligible_sessions": integer(row["eligible_sessions"]),
        "vtoc_rate": number(row["vtoc_rate"]),
        "benchmark_gap_sessions": number(row["benchmark_gap_sessions"]),
    }
    for row in category_price
    if row["material_segment"].casefold() == "true"
    and row["well_instrumented"].casefold() == "true"
    and number(row["benchmark_gap_sessions"]) > 0
]
segment_rows.sort(key=lambda row: row["benchmark_gap_sessions"], reverse=True)

block_rows = [
    {
        "block_id": integer(row["block_id"]),
        "period": f"{row['block_start_date']} to {row['block_end_date']}",
        "actual_vtoc_rate": number(row["actual_vtoc_rate"]),
        "entry_mix_expected_vtoc_rate": number(
            row["entry_mix_expected_vtoc_rate"]
        ),
        "residual_vs_entry_mix": number(row["residual_vs_entry_mix"]),
    }
    for row in blocks
]

consensus_rows = []
seen_dates: set[str] = set()
for row in boundaries:
    if row["supported_by_all_policies"].casefold() != "true":
        continue
    if row["boundary_date"] in seen_dates:
        continue
    seen_dates.add(row["boundary_date"])
    consensus_rows.append(
        {
            "boundary_date": row["boundary_date"],
            "previous_vtoc_rate": number(row["previous_vtoc_rate"]),
            "current_vtoc_rate": number(row["current_vtoc_rate"]),
            "rate_change": number(row["rate_change"]),
        }
    )

adjusted_rows = [
    {
        "comparison_group": target["target_segment"],
        "crude_vtoc_rate": number(adjusted["crude_target_rate"]),
        "standardized_vtoc_rate": number(adjusted["standardized_target_rate"]),
    },
    {
        "comparison_group": "All other View sessions",
        "crude_vtoc_rate": number(adjusted["crude_comparator_rate"]),
        "standardized_vtoc_rate": number(
            adjusted["standardized_comparator_rate"]
        ),
    },
]

driver_rows = [
    {
        "driver_name": row["driver_name"],
        "segment_value": row["segment_value"],
        "eligible_sessions": integer(row["eligible_sessions"]),
        "vtoc_rate": number(row["vtoc_rate"]),
        "rate_difference_vs_rest": number(row["rate_difference_vs_rest"]),
        "bh_fdr_q_value": number(row["bh_fdr_q_value"]),
    }
    for row in comparisons
    if number(row["rate_difference_vs_rest"]) < 0
]
driver_rows.sort(key=lambda row: row["rate_difference_vs_rest"])
driver_rows = driver_rows[:20]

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

source_specs = {
    "source_daily": "reports/phase9/daily_mix_baseline.csv",
    "source_stability": "reports/phase9/target_stability_by_block.csv",
    "source_segments": "reports/phase9/category_price_priority.csv",
    "source_blocks": "reports/phase9/observed_rate_blocks.csv",
    "source_changepoints": "reports/phase9/changepoint_boundaries.csv",
    "source_adjusted": "reports/phase9/adjusted_target_association.csv",
    "source_driver_scan": "reports/phase9/driver_multiple_comparisons.csv",
    "source_recommendations": "reports/phase9/recommendation_register.csv",
}
sources = [
    {
        "id": source_id,
        "label": source_id.removeprefix("source_").replace("_", " ").title(),
        "path": path,
        "query": {
            "engine": engine,
            "language": "SQL/Python",
            "executed_at": generated_at,
            "description": "Reviewed aggregate Phase 9 diagnostic evidence.",
        },
    }
    for source_id, path in source_specs.items()
]


def chart(
    chart_id: str,
    title: str,
    dataset: str,
    source_id: str,
    x_field: str,
    y_field: str,
    color_field: str | None = None,
) -> dict[str, object]:
    encodings: dict[str, object] = {
        "x": {"field": x_field, "type": "nominal"},
        "y": {"field": y_field, "type": "quantitative"},
    }
    if color_field:
        encodings["color"] = {"field": color_field, "type": "nominal"}
    return {
        "id": chart_id,
        "title": title,
        "type": "line" if chart_id == "chart_daily_actual_expected" else "bar",
        "dataset": dataset,
        "sourceId": source_id,
        "encodings": encodings,
    }


def table(
    table_id: str,
    title: str,
    dataset: str,
    source_id: str,
    fields: list[str],
) -> dict[str, object]:
    return {
        "id": table_id,
        "title": title,
        "dataset": dataset,
        "sourceId": source_id,
        "defaultSort": {"field": fields[0], "direction": "asc"},
        "columns": [
            {"field": field, "label": field.replace("_", " ").title()}
            for field in fields
        ],
    }


charts = [
    chart(
        "chart_daily_actual_expected",
        "Daily actual and entry-mix expected VtoC rates",
        "daily_rates",
        "source_daily",
        "first_view_date",
        "rate",
        "series",
    ),
    chart(
        "chart_target_stability",
        "Investigation target and comparator VtoC rates across blocks",
        "target_stability_rates",
        "source_stability",
        "block_label",
        "rate",
        "series",
    ),
    chart(
        "chart_known_segment_gaps",
        "Benchmark-gap session-equivalents for known entry slices",
        "segment_gaps",
        "source_segments",
        "segment",
        "benchmark_gap_sessions",
    ),
]

tables = [
    table(
        "table_blocks",
        "Observed VtoC rate blocks",
        "block_rows",
        "source_blocks",
        ["block_id", "period", "actual_vtoc_rate", "residual_vs_entry_mix"],
    ),
    table(
        "table_consensus_changepoints",
        "Consensus formal change-point boundaries",
        "consensus_boundary_rows",
        "source_changepoints",
        ["boundary_date", "previous_vtoc_rate", "current_vtoc_rate", "rate_change"],
    ),
    table(
        "table_adjusted_association",
        "Crude and standardized target association",
        "adjusted_rows",
        "source_adjusted",
        ["comparison_group", "crude_vtoc_rate", "standardized_vtoc_rate"],
    ),
    table(
        "table_driver_scan",
        "Largest negative material driver associations",
        "driver_scan_rows",
        "source_driver_scan",
        [
            "driver_name",
            "segment_value",
            "eligible_sessions",
            "vtoc_rate",
            "rate_difference_vs_rest",
            "bh_fdr_q_value",
        ],
    ),
    table(
        "table_recommendations",
        "Root-cause discovery recommendations",
        "recommendation_rows",
        "source_recommendations",
        ["priority", "recommendation", "evidence", "next_action", "decision_gate"],
    ),
]

blocks_manifest = [
    {
        "id": "title",
        "type": "markdown",
        "body": "# Phase 9 Business Driver Diagnostics",
    },
    {
        "id": "executive_summary",
        "type": "markdown",
        "body": (
            "## Executive Summary\n\n"
            f"- View-to-Cart is the primary observed session-loss stage at "
            f"{percent(overall_rate)}.\n"
            f"- `{target['target_segment']}` is the selected investigation slice: "
            f"{integer(target['eligible_sessions']):,} sessions, "
            f"{percent(target_share)} of View sessions, and "
            f"{percent(target_rate)} VtoC.\n"
            f"- Its standardized association remains {100.0 * standardized_gap:.2f} "
            "percentage points below all other View sessions.\n"
            "- The available fields locate where and when non-progression occurs, "
            "but do not identify a causal mechanism. The next step is root-cause "
            "discovery through telemetry, qualitative review, and external logs."
        ),
    },
    {
        "id": "diagnostic_boundary",
        "type": "markdown",
        "body": (
            "## Diagnostic boundary\n\n"
            "The project concludes at session-level funnel loss and observable "
            "segment prioritization. Product-page design, delivery, returns, sizing, "
            "availability, and CTA explanations remain unvalidated because the "
            "source does not observe those mechanisms."
        ),
    },
    *[
        {"id": f"chart_block_{item['id']}", "type": "chart", "chartId": item["id"]}
        for item in charts
    ],
    *[
        {"id": f"table_block_{item['id']}", "type": "table", "tableId": item["id"]}
        for item in tables
    ],
]

datasets = {
    "daily_rates": daily_rows,
    "target_stability_rates": stability_rows,
    "segment_gaps": segment_rows,
    "block_rows": block_rows,
    "consensus_boundary_rows": consensus_rows,
    "adjusted_rows": adjusted_rows,
    "driver_scan_rows": driver_rows,
    "recommendation_rows": recommendation_rows,
}

artifact = {
    "surface": "report",
    "manifest": {
        "version": 1,
        "surface": "report",
        "title": "Phase 9 Business Driver Diagnostics",
        "description": (
            "Session-loss, time-pattern, and observable segment diagnostics with "
            "root-cause discovery recommendations."
        ),
        "generatedAt": generated_at,
        "sources": sources,
        "charts": charts,
        "tables": tables,
        "blocks": blocks_manifest,
    },
    "snapshot": {
        "version": 1,
        "generatedAt": generated_at,
        "status": "ready" if evidence["all_qa_passed"].casefold() == "true" else "blocked",
        "datasets": datasets,
    },
}

OUTPUT.write_text(
    json.dumps(artifact, indent=2, ensure_ascii=False) + "\n",
    encoding="utf-8",
)
print(f"Wrote {OUTPUT}")
