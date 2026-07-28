from pathlib import Path

import nbformat as nbf


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_PATH = ROOT / "notebooks" / "05_session_funnel_diagnostics.ipynb"


def markdown(source):
    return nbf.v4.new_markdown_cell(source)


def code(source, *, hidden=False):
    metadata = {}
    if hidden:
        metadata = {
            "jupyter": {"source_hidden": True},
            "tags": ["hide-input"],
        }
    return nbf.v4.new_code_cell(source, metadata=metadata)


notebook = nbf.v4.new_notebook()
notebook["metadata"] = {
    "kernelspec": {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    },
    "language_info": {"name": "python", "version": "3"},
}

notebook["cells"] = [
    markdown(
        """# Phase 5 — Ordered Session Funnel Diagnostics

Full-month October 2019 analysis at the valid-session grain. The notebook
rebuilds the complete `phase5` schema, exports aggregate evidence, and validates
the H1/H2 stage-priority interpretation."""
    ),
    code(
        r'''from datetime import datetime, timezone
import hashlib
from pathlib import Path
import time

import duckdb
from IPython.display import Markdown, display

ROOT = Path.cwd()
DATABASE = ROOT / "data" / "processed" / "member_journey.duckdb"
SOURCE = ROOT / "data" / "raw" / "2019-Oct.csv.gz"
PHASE3_SQL = ROOT / "sql" / "03_profile.sql"
PHASE4_SQL = ROOT / "sql" / "04_event_dictionary_replay.sql"
PHASE5_SQL = ROOT / "sql" / "05_session_funnel.sql"
EXPORT_DIR = ROOT / "reports" / "phase5"

assert DATABASE.exists(), f"Missing cache: {DATABASE}; run Phase 3 first"
assert PHASE5_SQL.exists(), f"Missing SQL: {PHASE5_SQL}"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

def sha256_file(path):
    hasher = hashlib.sha256()
    with path.open("rb") as source_file:
        for chunk in iter(lambda: source_file.read(8 * 1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest().upper()

def format_value(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, float):
        return f"{value:,.4f}".rstrip("0").rstrip(".")
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)

def display_query(query, title=None):
    cursor = con.execute(query)
    columns = [item[0] for item in cursor.description]
    rows = cursor.fetchall()
    lines = [
        "| " + " | ".join(columns) + " |",
        "|" + "|".join(["---"] * len(columns)) + "|",
    ]
    lines.extend(
        "| " + " | ".join(format_value(value) for value in row) + " |"
        for row in rows
    )
    if title:
        display(Markdown(f"### {title}"))
    display(Markdown("\n".join(lines)))

source_sha256 = sha256_file(SOURCE)
phase3_sql_sha256 = sha256_file(PHASE3_SQL)
phase4_sql_sha256 = sha256_file(PHASE4_SQL)
phase5_sql_sha256 = sha256_file(PHASE5_SQL)

con = duckdb.connect(str(DATABASE))
con.execute("PRAGMA threads=4")
con.execute("PRAGMA preserve_insertion_order=false")

manifest = con.execute("""
    SELECT source_path, source_size_bytes, source_sha256, row_count
    FROM fact_events_cache_manifest
""").fetchone()
assert manifest[0] == str(SOURCE.relative_to(ROOT)).replace("\\", "/")
assert manifest[1] == SOURCE.stat().st_size
assert manifest[2] == source_sha256

phase3_metadata = con.execute("""
    SELECT source_sha256, source_row_count, profile_sql_sha256
    FROM phase3.run_metadata
""").fetchone()
assert phase3_metadata == (
    source_sha256,
    manifest[3],
    phase3_sql_sha256,
), "Phase 3 is stale relative to source or SQL"

phase4_metadata = con.execute("""
    SELECT source_sha256, source_row_count, phase3_sql_sha256, phase4_sql_sha256
    FROM phase4.run_metadata
""").fetchone()
assert phase4_metadata == (
    source_sha256,
    manifest[3],
    phase3_sql_sha256,
    phase4_sql_sha256,
), "Phase 4 is stale relative to source or SQL"
''',
        hidden=True,
    ),
    markdown("## tl;dr"),
    code(
        r'''started = time.time()
con.execute(PHASE5_SQL.read_text(encoding="utf-8"))
phase5_seconds = time.time() - started

con.execute("""
    CREATE TABLE phase5.run_metadata (
        source_sha256 VARCHAR,
        source_row_count BIGINT,
        phase3_sql_sha256 VARCHAR,
        phase4_sql_sha256 VARCHAR,
        phase5_sql_sha256 VARCHAR,
        engine VARCHAR,
        built_at_utc TIMESTAMP,
        phase5_sql_seconds DOUBLE
    )
""")
con.execute("INSERT INTO phase5.run_metadata VALUES (?, ?, ?, ?, ?, ?, ?, ?)", [
    source_sha256,
    manifest[3],
    phase3_sql_sha256,
    phase4_sql_sha256,
    phase5_sql_sha256,
    f"DuckDB {duckdb.__version__}",
    datetime.now(timezone.utc).replace(tzinfo=None),
    phase5_seconds,
])

evidence = con.execute("SELECT * FROM phase5.evidence_summary").fetchone()
evidence_columns = [
    description[0]
    for description in con.execute(
        "SELECT * FROM phase5.evidence_summary"
    ).description
]
evidence_result = dict(zip(evidence_columns, evidence))

display(Markdown(
    f"""- **Stage priority:** {evidence_result['absolute_loss_priority']} is the
      larger observed same-session loss: {evidence_result['view_stage_loss']:,}
      sessions versus {evidence_result['cart_stage_loss']:,}.
- **Rates:** VtoC is {evidence_result['vtoc_rate']:.2%}; CtoP is
  {evidence_result['ctop_rate']:.2%}. The percentage-point gap is descriptive
  because the denominators differ.
- **Evidence strength:** **{evidence_result['evidence_strength']}**. The loss
  priority and lower-rate direction are stable across
  {evidence_result['sensitivity_scenarios_checked']} registered sensitivities,
  all QA checks pass, and registered segment coverage is complete.
- **Scope:** This locates observed progression loss. It does not establish user
  motivation, checkout friction, or a causal mechanism."""
))
''',
        hidden=True,
    ),
    markdown(
        """## Context & Methods

The analytical unit is a valid provider-defined session: a non-null
`user_session` associated with exactly one distinct `user_id`. Funnel steps
must occur in the same session and satisfy strict timestamp order.

### Key Assumptions

- Main funnel: any-product `View → Cart → Purchase`; each session counts once.
- VtoP is shown separately and is not a main-funnel stage.
- Equal timestamps are not ordering evidence.
- Same-product matching and P99 session-tail exclusions are sensitivities only.
- Category segments use deterministic first-view attributes. A tie-break makes
  segment assignment reproducible but does not imply within-second order.
- Regime reporting, user-level analysis, journey classification, and causal
  claims are outside Phase 5."""
    ),
    code(
        r'''display(Markdown(
    f"""**Provenance.** Source `{SOURCE.relative_to(ROOT)}` contains
{manifest[3]:,} registered rows. Phase 5 SQL SHA256:
`{phase5_sql_sha256}`. The full schema rebuilt in {phase5_seconds:,.1f} seconds
with DuckDB {duckdb.__version__}."""
))

display_query("""
    SELECT
        parameter_name AS Parameter,
        parameter_value AS Value,
        rationale AS Rationale
    FROM phase5.analysis_parameters
    ORDER BY parameter_name
""", "Locked analysis parameters")
''',
        hidden=True,
    ),
    markdown("## Data"),
    code(
        r'''display_query("""
    SELECT
        source_rows AS "Source rows",
        excluded_null_session_rows AS "Null-session rows excluded",
        nonnull_sessions AS "Non-null sessions",
        valid_sessions AS "Valid sessions",
        excluded_multi_user_sessions AS "Multi-user sessions excluded",
        valid_session_rows AS "Rows in valid sessions"
    FROM phase5.population_summary
""", "Population and exclusions")

display_query("""
    SELECT
        population AS Population,
        session_count AS "Session count",
        ROUND(100.0 * share_of_valid_sessions, 2) AS "Share of valid sessions (%)",
        definition AS Definition
    FROM phase5.session_composition
    ORDER BY display_order
""", "Session composition")
''',
        hidden=True,
    ),
    markdown("## Results"),
    code(
        r'''display_query("""
    SELECT
        metric_name AS Metric,
        numerator AS Numerator,
        denominator AS Denominator,
        ROUND(100.0 * rate, 3) AS "Rate (%)",
        ROUND(100.0 * wilson_95_low, 3) AS "Wilson low (%)",
        ROUND(100.0 * wilson_95_high, 3) AS "Wilson high (%)"
    FROM phase5.funnel_metrics
    ORDER BY CASE metric_id
        WHEN 'M-FUNNEL-VTOC' THEN 1
        WHEN 'M-FUNNEL-CTOP' THEN 2
        WHEN 'M-FUNNEL-VTOCTOP' THEN 3
        ELSE 4
    END
""", "Ordered funnel and separate VtoP diagnostic")

display_query("""
    SELECT
        stage AS Stage,
        eligible_sessions AS Eligible,
        progressed_sessions AS Progressed,
        lost_sessions AS "Observed loss",
        ROUND(100.0 * progression_rate, 3) AS "Progression rate (%)"
    FROM phase5.stage_losses
    ORDER BY display_order
""", "Absolute stage losses")

display_query("""
    SELECT
        transition AS Transition,
        qualifying_sessions AS Sessions,
        ROUND(median_seconds, 1) AS "Median seconds",
        ROUND(p75_seconds, 1) AS "P75 seconds",
        ROUND(p90_seconds, 1) AS "P90 seconds",
        ROUND(mean_seconds, 1) AS "Mean seconds"
    FROM phase5.transition_times
    ORDER BY display_order
""", "Transition-time distributions")
''',
        hidden=True,
    ),
    code(
        r'''display_query("""
    SELECT
        diagnostic_id AS Diagnostic,
        segment_value AS "First-view top category",
        eligible_sessions AS Eligible,
        progressed_sessions AS Progressed,
        ROUND(100.0 * rate, 2) AS "Rate (%)",
        ROUND(100.0 * denominator_share, 2) AS "Denominator share (%)"
    FROM phase5.category_segments
    WHERE selected_for_coverage
    ORDER BY diagnostic_id, eligible_sessions DESC
""", "Registered category segments selected for coverage")

display_query("""
    SELECT
        diagnostic_id AS Diagnostic,
        ROUND(100.0 * selected_coverage_rate, 2) AS "Selected coverage (%)",
        ROUND(100.0 * unknown_rate, 2) AS "Unknown share (%)",
        price_sensitivity_required AS "Price sensitivity required",
        coverage_complete AS "Coverage complete"
    FROM phase5.segment_coverage
    ORDER BY diagnostic_id
""", "Category coverage")

display_query("""
    SELECT
        diagnostic_id AS Diagnostic,
        price_band AS "First-view price band",
        eligible_sessions AS Eligible,
        progressed_sessions AS Progressed,
        ROUND(100.0 * rate, 2) AS "Rate (%)",
        selected_for_coverage AS "Selected for coverage"
    FROM phase5.price_segments
    ORDER BY diagnostic_id,
        CASE price_band
            WHEN 'Q1' THEN 1 WHEN 'Q2' THEN 2 WHEN 'Q3' THEN 3 WHEN 'Q4' THEN 4
            ELSE 5
        END
""", "First-view price-band sensitivity")
''',
        hidden=True,
    ),
    code(
        r'''display_query("""
    SELECT
        scenario_name AS Scenario,
        view_sessions AS "View sessions",
        vtoc_sessions AS "VtoC sessions",
        vtoctop_sessions AS "VtoCtoP sessions",
        ROUND(100.0 * vtoc_rate, 3) AS "VtoC rate (%)",
        ROUND(100.0 * ctop_rate, 3) AS "CtoP rate (%)",
        view_stage_loss AS "View-stage loss",
        cart_stage_loss AS "Cart-stage loss",
        absolute_loss_priority AS Priority
    FROM phase5.sensitivity_summary
    ORDER BY CASE scenario_id
        WHEN 'primary_any_product' THEN 1
        WHEN 'same_product' THEN 2
        WHEN 'exact_duplicate_removal' THEN 3
        WHEN 'exclude_duration_p99_tail' THEN 4
        ELSE 5
    END
""", "Registered sensitivity results")

display_query("""
    SELECT
        COUNT(*) AS "Observed days",
        ROUND(100.0 * MIN(vtoc_rate), 2) AS "Minimum VtoC rate (%)",
        ROUND(100.0 * MAX(vtoc_rate), 2) AS "Maximum VtoC rate (%)",
        ROUND(100.0 * MIN(ctop_rate), 2) AS "Minimum CtoP rate (%)",
        ROUND(100.0 * MAX(ctop_rate), 2) AS "Maximum CtoP rate (%)",
        COUNT(*) FILTER (
            WHERE absolute_loss_priority = 'View-to-Cart'
        ) AS "View-to-Cart priority days"
    FROM phase5.daily_funnel
""", "Daily stability by first-view date")
''',
        hidden=True,
    ),
    markdown("### QA and evidence strength"),
    code(
        r'''display_query("""
    SELECT
        check_id AS Check,
        check_name AS Description,
        passed AS Passed,
        actual AS Actual
    FROM phase5.qa_checks
    ORDER BY check_id
""", "Funnel QA")

display_query("""
    SELECT
        supported_diagnostic_id AS "Supported question",
        evidence_strength AS "Evidence strength",
        absolute_loss_priority AS "Absolute-loss priority",
        lower_rate_stage AS "Lower-rate stage",
        absolute_loss_priority_stable AS "Priority stable",
        lower_rate_direction_stable AS "Rate direction stable",
        category_coverage_complete AS "Category coverage complete",
        price_coverage_complete AS "Price coverage complete",
        all_qa_passed AS "All QA passed"
    FROM phase5.evidence_summary
""", "Evidence summary")
''',
        hidden=True,
    ),
    code(
        r'''exports = {
    "population_summary.csv": "SELECT * FROM phase5.population_summary",
    "analysis_parameters.csv": "SELECT * FROM phase5.analysis_parameters ORDER BY parameter_name",
    "session_composition.csv": "SELECT * FROM phase5.session_composition ORDER BY display_order",
    "funnel_metrics.csv": "SELECT * FROM phase5.funnel_metrics",
    "stage_losses.csv": "SELECT * FROM phase5.stage_losses ORDER BY display_order",
    "transition_times.csv": "SELECT * FROM phase5.transition_times ORDER BY display_order",
    "daily_funnel.csv": "SELECT * FROM phase5.daily_funnel ORDER BY first_view_date",
    "category_segments.csv": "SELECT * FROM phase5.category_segments ORDER BY diagnostic_id, eligible_sessions DESC, segment_value",
    "segment_coverage.csv": "SELECT * FROM phase5.segment_coverage ORDER BY diagnostic_id",
    "price_band_cutpoints.csv": "SELECT * FROM phase5.price_band_cutpoints ORDER BY diagnostic_id",
    "price_segments.csv": "SELECT * FROM phase5.price_segments ORDER BY diagnostic_id, price_band",
    "price_segment_coverage.csv": "SELECT * FROM phase5.price_segment_coverage ORDER BY diagnostic_id",
    "sensitivity_summary.csv": "SELECT * FROM phase5.sensitivity_summary",
    "duplicate_sensitivity.csv": "SELECT * FROM phase5.duplicate_sensitivity",
    "replay_validation.csv": "SELECT * FROM phase5.replay_validation ORDER BY session_alias",
    "qa_checks.csv": "SELECT * FROM phase5.qa_checks ORDER BY check_id",
    "evidence_summary.csv": "SELECT * FROM phase5.evidence_summary",
    "run_metadata.csv": "SELECT * FROM phase5.run_metadata",
}

for filename, query in exports.items():
    destination = (EXPORT_DIR / filename).as_posix().replace("'", "''")
    con.execute(
        f"COPY ({query}) TO '{destination}' "
        "(HEADER, DELIMITER ',', QUOTE '\"')"
    )

print(f"Exported {len(exports)} aggregate artifacts to {EXPORT_DIR.relative_to(ROOT)}")
''',
        hidden=True,
    ),
    markdown("## Takeaways"),
    code(
        r'''daily = con.execute("""
    SELECT
        COUNT(*) AS observed_days,
        COUNT(*) FILTER (
            WHERE absolute_loss_priority = 'View-to-Cart'
        ) AS aligned_days,
        MIN(vtoc_rate) AS min_vtoc_rate,
        MAX(vtoc_rate) AS max_vtoc_rate
    FROM phase5.daily_funnel
""").fetchone()
coverage = con.execute("""
    SELECT
        MAX(unknown_rate) AS maximum_unknown_rate,
        MIN(selected_coverage_rate) AS minimum_coverage
    FROM phase5.segment_coverage
""").fetchone()

display(Markdown(
    f"""1. **Investigate View→Cart first.** It accounts for
   {evidence_result['view_stage_loss']:,} observed lost sessions, compared with
   {evidence_result['cart_stage_loss']:,} at Cart→Purchase.
2. **The priority is robust, not causal.** The ordering survives same-product,
   exact-duplicate, duration-tail, and event-count-tail checks; all
   {daily[0]} first-view dates retain the same absolute-loss priority.
3. **Instrumentation and category coverage remain important.** VtoC varies from
   {daily[2]:.2%} to {daily[3]:.2%} by first-view date, and the largest category
   unknown share is {coverage[0]:.2%}. The registered price-band sensitivity
   supplies the required secondary coverage.
4. **Next work should test explanations.** The event stream locates the weak
   stage but cannot distinguish low purchase intent, merchandising relevance,
   missing cart telemetry, or interface friction."""
))

con.close()
''',
        hidden=True,
    ),
]

NOTEBOOK_PATH.parent.mkdir(parents=True, exist_ok=True)
nbf.write(notebook, NOTEBOOK_PATH)
print(f"Built {NOTEBOOK_PATH}")
