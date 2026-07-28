"""Build the bounded Phase 5 stakeholder report artifact."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "phase5"
OUTPUT = REPORT_DIR / "report_artifact.json"


def read_csv(filename: str) -> list[dict[str, str]]:
    with (REPORT_DIR / filename).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def integer(value: str) -> int:
    return int(value)


def number(value: str) -> float:
    return float(value)


def stage_loss_rows() -> list[dict[str, object]]:
    return [
        {
            "diagnostic_id": row["diagnostic_id"],
            "stage": row["stage"],
            "eligible_sessions": integer(row["eligible_sessions"]),
            "progressed_sessions": integer(row["progressed_sessions"]),
            "lost_sessions": integer(row["lost_sessions"]),
            "progression_rate": number(row["progression_rate"]),
        }
        for row in read_csv("stage_losses.csv")
    ]


def sensitivity_rows() -> list[dict[str, object]]:
    return [
        {
            "scenario_id": row["scenario_id"],
            "scenario_name": row["scenario_name"],
            "view_sessions": integer(row["view_sessions"]),
            "vtoc_sessions": integer(row["vtoc_sessions"]),
            "vtoctop_sessions": integer(row["vtoctop_sessions"]),
            "vtop_sessions": integer(row["vtop_sessions"]),
            "vtoc_rate": number(row["vtoc_rate"]),
            "ctop_rate": number(row["ctop_rate"]),
            "vtoctop_rate": number(row["vtoctop_rate"]),
            "vtop_rate": number(row["vtop_rate"]),
            "view_stage_loss": integer(row["view_stage_loss"]),
            "cart_stage_loss": integer(row["cart_stage_loss"]),
            "absolute_loss_priority": row["absolute_loss_priority"],
            "lower_rate_stage": row["lower_rate_stage"],
        }
        for row in read_csv("sensitivity_summary.csv")
    ]


def daily_rate_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for row in read_csv("daily_funnel.csv"):
        context = {
            "first_view_date": row["first_view_date"],
            "view_sessions": integer(row["view_sessions"]),
            "vtoc_sessions": integer(row["vtoc_sessions"]),
            "vtoctop_sessions": integer(row["vtoctop_sessions"]),
            "vtop_sessions": integer(row["vtop_sessions"]),
            "view_stage_loss": integer(row["view_stage_loss"]),
            "cart_stage_loss": integer(row["cart_stage_loss"]),
            "absolute_loss_priority": row["absolute_loss_priority"],
        }
        rows.append(
            {
                **context,
                "series": "View-to-Cart",
                "rate": number(row["vtoc_rate"]),
            }
        )
        rows.append(
            {
                **context,
                "series": "Cart-to-Purchase",
                "rate": number(row["ctop_rate"]),
            }
        )
    return rows


def category_rows() -> list[dict[str, object]]:
    diagnostic_labels = {
        "H1": "View-to-Cart",
        "H2": "Cart-to-Purchase",
    }
    return [
        {
            "diagnostic_id": row["diagnostic_id"],
            "diagnostic_label": diagnostic_labels[row["diagnostic_id"]],
            "segment_value": row["segment_value"],
            "eligible_sessions": integer(row["eligible_sessions"]),
            "progressed_sessions": integer(row["progressed_sessions"]),
            "lost_sessions": integer(row["lost_sessions"]),
            "rate": number(row["rate"]),
            "wilson_95_low": number(row["wilson_95_low"]),
            "wilson_95_high": number(row["wilson_95_high"]),
            "denominator_share": number(row["denominator_share"]),
        }
        for row in read_csv("category_segments.csv")
        if row["selected_for_coverage"].casefold() == "true"
    ]


def transition_rows() -> list[dict[str, object]]:
    return [
        {
            "transition": row["transition"],
            "qualifying_sessions": integer(row["qualifying_sessions"]),
            "mean_seconds": number(row["mean_seconds"]),
            "median_seconds": number(row["median_seconds"]),
            "p75_seconds": number(row["p75_seconds"]),
            "p90_seconds": number(row["p90_seconds"]),
        }
        for row in read_csv("transition_times.csv")
    ]


def canonical_sources(executed_at: str) -> list[dict[str, object]]:
    shared_filters = [
        "Source window is 2019-10-01 through 2019-10-31.",
        "Sessions with null session IDs or more than one user ID are excluded.",
        "Stage order is strict within a session; primary analysis allows any product.",
    ]
    return [
        {
            "id": "source_stage_losses",
            "label": "Phase 5 stage-loss output",
            "path": "reports/phase5/stage_losses.csv",
            "query": {
                "engine": "DuckDB 1.3.2",
                "language": "SQL",
                "executed_at": executed_at,
                "description": "Counts eligible, progressed, and lost sessions for the two registered stage diagnostics.",
                "sql": "SELECT * FROM phase5.stage_losses ORDER BY display_order;",
                "tables_used": ["phase5.stage_losses"],
                "filters": shared_filters,
                "metric_definitions": [
                    "Progression rate = progressed sessions / eligible sessions.",
                    "Absolute stage loss = eligible sessions - progressed sessions.",
                    "H1 is View-to-Cart; H2 is Cart-to-Purchase after an ordered View-to-Cart.",
                ],
            },
        },
        {
            "id": "source_sensitivity",
            "label": "Phase 5 registered sensitivity output",
            "path": "reports/phase5/sensitivity_summary.csv",
            "query": {
                "engine": "DuckDB 1.3.2",
                "language": "SQL",
                "executed_at": executed_at,
                "description": "Compares the primary funnel with the registered same-product, duplicate, duration-tail, and event-count-tail sensitivities.",
                "sql": "SELECT * FROM phase5.sensitivity_summary ORDER BY scenario_id;",
                "tables_used": ["phase5.sensitivity_summary"],
                "filters": shared_filters,
                "metric_definitions": [
                    "View-to-Cart rate = ordered View-to-Cart sessions / View sessions.",
                    "Cart-to-Purchase rate = ordered View-to-Cart-to-Purchase sessions / ordered View-to-Cart sessions.",
                    "Tail exclusions use pre-outcome P99 thresholds: 4,714 seconds and 32 events.",
                ],
            },
        },
        {
            "id": "source_daily",
            "label": "Phase 5 daily funnel output",
            "path": "reports/phase5/daily_funnel.csv",
            "query": {
                "engine": "DuckDB 1.3.2",
                "language": "SQL",
                "executed_at": executed_at,
                "description": "Computes daily funnel rates and absolute losses by each session's first-view date.",
                "sql": "SELECT * FROM phase5.daily_funnel ORDER BY first_view_date;",
                "tables_used": ["phase5.daily_funnel"],
                "filters": shared_filters + [
                    "Date is assigned from the session's first ordered view event."
                ],
                "metric_definitions": [
                    "Daily View-to-Cart and Cart-to-Purchase rates use the same denominators as the primary monthly diagnostics.",
                    "Daily priority is the stage with the larger absolute session loss.",
                ],
            },
        },
        {
            "id": "source_categories",
            "label": "Phase 5 selected category segments",
            "path": "reports/phase5/category_segments.csv",
            "query": {
                "engine": "DuckDB 1.3.2",
                "language": "SQL",
                "executed_at": executed_at,
                "description": "Returns category segments selected by the preregistered minimum-cell and denominator-coverage rules.",
                "sql": "SELECT * FROM phase5.category_segments WHERE selected_for_coverage ORDER BY diagnostic_id, denominator_share DESC;",
                "tables_used": ["phase5.category_segments"],
                "filters": shared_filters + [
                    "Only segments selected for cumulative denominator coverage are displayed."
                ],
                "metric_definitions": [
                    "Segment rate uses the relevant H1 or H2 eligible-session denominator.",
                    "Denominator share = segment eligible sessions / diagnostic eligible sessions.",
                    "Wilson intervals are 95% binomial score intervals.",
                ],
            },
        },
        {
            "id": "source_transitions",
            "label": "Phase 5 transition-time output",
            "path": "reports/phase5/transition_times.csv",
            "query": {
                "engine": "DuckDB 1.3.2",
                "language": "SQL",
                "executed_at": executed_at,
                "description": "Summarizes elapsed seconds for sessions that complete each ordered transition.",
                "sql": "SELECT * FROM phase5.transition_times ORDER BY display_order;",
                "tables_used": ["phase5.transition_times"],
                "filters": shared_filters + [
                    "Timing summaries include only sessions that complete the named transition."
                ],
                "metric_definitions": [
                    "Elapsed seconds are measured between the first events that establish the ordered transition.",
                    "Reported summaries are mean, median, P75, and P90 seconds.",
                ],
            },
        },
    ]


def build_artifact() -> dict[str, object]:
    metadata = read_csv("run_metadata.csv")
    if len(metadata) != 1:
        raise ValueError("run_metadata.csv must contain exactly one row")
    built_at = datetime.fromisoformat(metadata[0]["built_at_utc"]).replace(
        tzinfo=timezone.utc
    )
    generated_at = built_at.isoformat().replace("+00:00", "Z")

    manifest: dict[str, object] = {
        "version": 1,
        "surface": "report",
        "title": "Phase 5 Funnel Diagnostics",
        "description": (
            "A session-level diagnosis of the October 2019 e-commerce journey, "
            "with registered uncertainty, sensitivity, coverage, and QA checks."
        ),
        "generatedAt": generated_at,
        "sources": canonical_sources(generated_at),
        "charts": [
            {
                "id": "chart_stage_losses",
                "title": "Absolute session loss by funnel stage",
                "subtitle": "View-to-Cart accounts for 8.67M lost sessions versus 281k at Cart-to-Purchase.",
                "type": "bar",
                "dataset": "stage_losses",
                "sourceId": "source_stage_losses",
                "encodings": {
                    "x": {
                        "field": "stage",
                        "type": "nominal",
                        "label": "Stage",
                    },
                    "y": {
                        "field": "lost_sessions",
                        "type": "quantitative",
                        "format": "compact",
                        "label": "Lost sessions",
                    },
                },
                "xAxisTitle": "Stage",
                "yAxisTitle": "Lost sessions",
                "valueFormat": "compact",
                "layout": "full",
            },
            {
                "id": "chart_daily_rates",
                "title": "Daily progression rates",
                "subtitle": "Rates vary through October, but View-to-Cart remains the lower-rate stage on every first-view date.",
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
                        "label": "Progression rate",
                    },
                    "color": {
                        "field": "series",
                        "type": "nominal",
                        "label": "Stage",
                    },
                },
                "xAxisTitle": "First-view date",
                "yAxisTitle": "Progression rate",
                "valueFormat": "percent",
                "layout": "full",
            },
            {
                "id": "chart_category_rates",
                "title": "Progression rates by selected category segment",
                "subtitle": "The priority is broad, while the large unknown-category share makes instrumentation quality part of the next investigation.",
                "type": "bar",
                "dataset": "category_rates",
                "sourceId": "source_categories",
                "encodings": {
                    "x": {
                        "field": "segment_value",
                        "type": "nominal",
                        "label": "Category segment",
                    },
                    "y": {
                        "field": "rate",
                        "type": "quantitative",
                        "format": "percent",
                        "label": "Progression rate",
                    },
                    "color": {
                        "field": "diagnostic_label",
                        "type": "nominal",
                        "label": "Diagnostic",
                    },
                },
                "xAxisTitle": "Category segment",
                "yAxisTitle": "Progression rate",
                "valueFormat": "percent",
                "layout": "full",
            },
        ],
        "tables": [
            {
                "id": "table_sensitivity",
                "title": "Registered sensitivity results",
                "subtitle": "Every registered scenario preserves View-to-Cart as the larger absolute loss and lower-rate stage.",
                "dataset": "sensitivity",
                "sourceId": "source_sensitivity",
                "defaultSort": {
                    "field": "view_stage_loss",
                    "direction": "desc",
                },
                "density": "dense",
                "layout": "full",
                "columns": [
                    {
                        "field": "scenario_name",
                        "label": "Scenario",
                        "type": "text",
                    },
                    {
                        "field": "vtoc_rate",
                        "label": "View-to-Cart",
                        "format": "percent",
                    },
                    {
                        "field": "ctop_rate",
                        "label": "Cart-to-Purchase",
                        "format": "percent",
                    },
                    {
                        "field": "view_stage_loss",
                        "label": "View-stage loss",
                        "format": "compact",
                    },
                    {
                        "field": "cart_stage_loss",
                        "label": "Cart-stage loss",
                        "format": "compact",
                    },
                    {
                        "field": "absolute_loss_priority",
                        "label": "Priority",
                        "type": "text",
                    },
                ],
            },
            {
                "id": "table_transitions",
                "title": "Observed transition times",
                "subtitle": "Timing is descriptive for sessions that complete a transition; it does not measure the experience of sessions that drop out.",
                "dataset": "transitions",
                "sourceId": "source_transitions",
                "defaultSort": {
                    "field": "median_seconds",
                    "direction": "asc",
                },
                "density": "dense",
                "layout": "full",
                "columns": [
                    {
                        "field": "transition",
                        "label": "Transition",
                        "type": "text",
                    },
                    {
                        "field": "qualifying_sessions",
                        "label": "Qualifying sessions",
                        "format": "compact",
                    },
                    {
                        "field": "median_seconds",
                        "label": "Median seconds",
                        "format": "number",
                    },
                    {
                        "field": "p75_seconds",
                        "label": "P75 seconds",
                        "format": "number",
                    },
                    {
                        "field": "p90_seconds",
                        "label": "P90 seconds",
                        "format": "number",
                    },
                    {
                        "field": "mean_seconds",
                        "label": "Mean seconds",
                        "format": "number",
                    },
                ],
            },
        ],
        "blocks": [
            {
                "id": "title",
                "type": "markdown",
                "body": "# Phase 5 Funnel Diagnostics",
                "layout": "full",
            },
            {
                "id": "executive_summary",
                "type": "markdown",
                "body": (
                    "## Executive Summary\n\n"
                    "- **H1 is supported with Robust evidence:** View-to-Cart is the clear diagnostic priority.\n"
                    "- **Scale:** 8.67M view sessions do not progress to an ordered cart, versus 281k ordered cart sessions that do not progress to purchase.\n"
                    "- **Rates:** View-to-Cart is 6.17% (95% Wilson interval 6.15%–6.18%); Cart-to-Purchase is 50.67% (50.54%–50.80%). The rate gap is descriptive because the stages use different denominators.\n"
                    "- **Stability:** the priority is unchanged across all four registered sensitivity scenarios and all 31 first-view dates.\n"
                    "- **Decision:** investigate the View-to-Cart journey and event instrumentation first. The observational evidence does not identify a causal defect or prove a specific remedy."
                ),
                "layout": "full",
            },
            {
                "id": "stage_priority",
                "type": "markdown",
                "body": (
                    "## View-to-Cart is the clear stage priority\n\n"
                    "Of 9.24M sessions with a view, 569.9k complete an ordered View-to-Cart transition. This produces 8.67M lost sessions at H1. Among those ordered cart sessions, 288.8k reach purchase, leaving 281.1k lost sessions at H2. The absolute loss difference is 8.39M sessions."
                ),
                "sourceId": "source_stage_losses",
                "layout": "full",
            },
            {
                "id": "stage_priority_chart",
                "type": "chart",
                "chartId": "chart_stage_losses",
                "layout": "full",
            },
            {
                "id": "sensitivity",
                "type": "markdown",
                "body": (
                    "## The priority survives registered sensitivities\n\n"
                    "Same-product ordering, exact duplicate removal, exclusion of sessions above the duration P99, and exclusion above the event-count P99 all preserve both the larger absolute loss and the lower progression rate at View-to-Cart."
                ),
                "sourceId": "source_sensitivity",
                "layout": "full",
            },
            {
                "id": "sensitivity_table",
                "type": "table",
                "tableId": "table_sensitivity",
                "layout": "full",
            },
            {
                "id": "daily_stability",
                "type": "markdown",
                "body": (
                    "## Time variation does not reverse the priority\n\n"
                    "Daily View-to-Cart rates range from 3.71% to 9.28%, while daily Cart-to-Purchase rates range from 41.92% to 57.52%. View-to-Cart remains the larger absolute loss on every one of the 31 first-view dates."
                ),
                "sourceId": "source_daily",
                "layout": "full",
            },
            {
                "id": "daily_chart",
                "type": "chart",
                "chartId": "chart_daily_rates",
                "layout": "full",
            },
            {
                "id": "segments",
                "type": "markdown",
                "body": (
                    "## Segment coverage is sufficient, with one important unknown\n\n"
                    "Selected category segments cover 84.00% of the H1 denominator and 83.47% of H2. For H1, the unknown-category segment represents 31.41% of eligible sessions and progresses at 2.56%, so the preregistered price-band sensitivity was required and completed. This pattern warrants an instrumentation audit before treating category differences as product behavior."
                ),
                "sourceId": "source_categories",
                "layout": "full",
            },
            {
                "id": "segment_chart",
                "type": "chart",
                "chartId": "chart_category_rates",
                "layout": "full",
            },
            {
                "id": "transition_timing",
                "type": "markdown",
                "body": (
                    "## Transition timing adds context, not a competing priority\n\n"
                    "Among sessions that progress, the median is 63 seconds from View to Cart, 92 seconds from Cart to Purchase, and 178 seconds from View to Purchase. These conditional timing summaries cannot explain why non-progressing sessions drop out."
                ),
                "sourceId": "source_transitions",
                "layout": "full",
            },
            {
                "id": "transition_table",
                "type": "table",
                "tableId": "table_transitions",
                "layout": "full",
            },
            {
                "id": "next_steps",
                "type": "markdown",
                "body": (
                    "## Recommended Next Steps\n\n"
                    "1. Audit view and cart event completeness, especially for unknown categories and dates with sharp rate changes.\n"
                    "2. Review the product-detail-to-cart experience and merchandise availability as hypotheses, not established causes.\n"
                    "3. Convert the strongest actionable hypothesis into a prospective experiment with a primary conversion metric and instrumentation guardrails.\n"
                    "4. Keep Cart-to-Purchase monitored as a secondary diagnostic rather than the first intervention target."
                ),
                "layout": "full",
            },
            {
                "id": "further_questions",
                "type": "markdown",
                "body": (
                    "## Further Questions\n\n"
                    "- Do unknown categories reflect missing taxonomy, missing product metadata, or a distinct traffic source?\n"
                    "- Are daily shifts associated with campaigns, inventory changes, site releases, or collection quality?\n"
                    "- Which product-detail or cart-entry hypothesis is specific enough to test prospectively?\n"
                    "- What guardrail would detect a measurement change masquerading as a conversion lift?"
                ),
                "layout": "full",
            },
            {
                "id": "caveats",
                "type": "markdown",
                "body": (
                    "## Caveats and Assumptions\n\n"
                    "- Results are observational diagnostics for October 2019 and do not establish causality.\n"
                    "- Stage rates have different denominators; their percentage-point difference is descriptive only.\n"
                    "- Primary sequencing is within-session and any-product. Same-product sequencing is a registered sensitivity.\n"
                    "- Session ties without a deterministic event-order field are not claimed as ordered transitions.\n"
                    "- Category assignment uses the first view with deterministic tie-breaking only for segmentation.\n"
                    "- Multi-user and null-ID sessions are excluded; no raw user or session identifiers are exported."
                ),
                "layout": "full",
            },
        ],
    }

    snapshot = {
        "version": 1,
        "generatedAt": generated_at,
        "status": "ready",
        "datasets": {
            "stage_losses": stage_loss_rows(),
            "sensitivity": sensitivity_rows(),
            "daily_rates": daily_rate_rows(),
            "category_rates": category_rows(),
            "transitions": transition_rows(),
        },
    }
    return {
        "surface": "report",
        "manifest": manifest,
        "snapshot": snapshot,
    }


def main() -> None:
    artifact = build_artifact()
    OUTPUT.write_text(
        json.dumps(artifact, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    dataset_count = len(artifact["snapshot"]["datasets"])
    row_count = sum(
        len(rows) for rows in artifact["snapshot"]["datasets"].values()
    )
    print(
        f"Wrote {OUTPUT.relative_to(ROOT)} with "
        f"{dataset_count} datasets and {row_count} rows."
    )


if __name__ == "__main__":
    main()
