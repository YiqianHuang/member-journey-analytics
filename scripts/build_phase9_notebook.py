from pathlib import Path

import nbformat as nbf


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_PATH = ROOT / "notebooks" / "09_business_driver_diagnostics.ipynb"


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
        """# Phase 9.1 — Business Driver Diagnostics

Full-month October 2019 diagnostics at the valid View-session grain. This
notebook rebuilds the `phase9` schema, exports aggregate evidence, validates the
analysis contract, stress-tests the selected target, and defines an
evidence-bounded prospective A/B test."""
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
PHASE9_SQL = ROOT / "sql" / "09_business_driver_diagnostics.sql"
PHASE9_ADVANCED = ROOT / "scripts" / "phase9_advanced_analysis.py"
NOTEBOOK_BUILDER = ROOT / "scripts" / "build_phase9_notebook.py"
EXPORT_DIR = ROOT / "reports" / "phase9"

assert DATABASE.exists(), f"Missing cache: {DATABASE}; run Phase 3 first"
assert PHASE9_SQL.exists(), f"Missing SQL: {PHASE9_SQL}"
assert PHASE9_ADVANCED.exists(), f"Missing analysis: {PHASE9_ADVANCED}"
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
        return f"{value:,.6f}".rstrip("0").rstrip(".")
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
phase9_sql_sha256 = sha256_file(PHASE9_SQL)
phase9_advanced_sha256 = sha256_file(PHASE9_ADVANCED)
notebook_builder_sha256 = sha256_file(NOTEBOOK_BUILDER)

from scripts.phase9_advanced_analysis import build_advanced_tables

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

phase5_metadata = con.execute("""
    SELECT
        source_sha256,
        source_row_count,
        phase3_sql_sha256,
        phase4_sql_sha256,
        phase5_sql_sha256
    FROM phase5.run_metadata
""").fetchone()
assert phase5_metadata == (
    source_sha256,
    manifest[3],
    phase3_sql_sha256,
    phase4_sql_sha256,
    phase5_sql_sha256,
), "Phase 5 is stale relative to source or SQL"
''',
        hidden=True,
    ),
    markdown("## Executive readout"),
    code(
        r'''started = time.time()
con.execute(PHASE9_SQL.read_text(encoding="utf-8"))
phase9_seconds = time.time() - started

advanced_started = time.time()
build_advanced_tables(con)
phase9_advanced_seconds = time.time() - advanced_started

built_at_utc = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

con.execute("DROP TABLE IF EXISTS phase9.run_metadata")
con.execute("""
    CREATE TABLE phase9.run_metadata AS
    SELECT
        ?::VARCHAR AS source_sha256,
        ?::BIGINT AS source_row_count,
        ?::VARCHAR AS phase3_sql_sha256,
        ?::VARCHAR AS phase4_sql_sha256,
        ?::VARCHAR AS phase5_sql_sha256,
        ?::VARCHAR AS phase9_sql_sha256,
        ?::VARCHAR AS phase9_advanced_sha256,
        ?::VARCHAR AS notebook_builder_sha256,
        ?::VARCHAR AS engine,
        ?::VARCHAR AS built_at_utc,
        ?::DOUBLE AS phase9_sql_seconds,
        ?::DOUBLE AS phase9_advanced_seconds
""", [
    source_sha256,
    manifest[3],
    phase3_sql_sha256,
    phase4_sql_sha256,
    phase5_sql_sha256,
    phase9_sql_sha256,
    phase9_advanced_sha256,
    notebook_builder_sha256,
    f"DuckDB {duckdb.__version__}",
    built_at_utc,
    phase9_seconds,
    phase9_advanced_seconds,
])

display_query("""
    SELECT
        ROUND(100.0 * vtoc_rate, 3) AS overall_vtoc_percent,
        view_stage_loss,
        ROUND(100.0 * unknown_category_share, 2)
            AS unknown_category_percent,
        ROUND(100.0 * unknown_brand_share, 2)
            AS unknown_brand_percent
    FROM phase9.overall_summary
""", "Portfolio baseline")

display_query("""
    SELECT
        target_segment,
        eligible_sessions,
        ROUND(100.0 * denominator_share, 2) AS denominator_percent,
        ROUND(100.0 * vtoc_rate, 2) AS vtoc_percent,
        ROUND(benchmark_gap_sessions) AS benchmark_gap_session_equivalents
    FROM phase9.selected_test_target
""", "Selected known entry slice")

display_query("""
    SELECT
        block_id,
        block_start_date,
        block_end_date,
        rate_state,
        ROUND(100.0 * actual_vtoc_rate, 2) AS actual_vtoc_percent,
        ROUND(100.0 * entry_mix_expected_vtoc_rate, 2)
            AS entry_mix_expected_percent,
        ROUND(100.0 * residual_vs_entry_mix, 2)
            AS residual_percentage_points
    FROM phase9.observed_rate_blocks
    ORDER BY block_id
""", "Observed rate blocks")

display_query("""
    SELECT
        block_id,
        block_start_date,
        block_end_date,
        target_eligible_sessions,
        ROUND(100.0 * target_vtoc_rate, 3) AS target_vtoc_percent,
        ROUND(100.0 * comparator_vtoc_rate, 3) AS comparator_vtoc_percent,
        ROUND(100.0 * target_gap_vs_comparator, 3)
            AS target_gap_percentage_points,
        target_below_comparator
    FROM phase9.target_stability_by_block
    ORDER BY block_id
""", "Selected-target stability across observed blocks")

display_query("""
    SELECT
        target_segment,
        ROUND(100.0 * vtoc_rate, 3) AS target_vtoc_percent,
        ROUND(100.0 * cluster_95_low, 3) AS cluster_95_low_percent,
        ROUND(100.0 * cluster_95_high, 3) AS cluster_95_high_percent,
        ROUND(observed_design_effect, 4) AS observed_design_effect,
        ROUND(planning_design_effect, 4) AS planning_design_effect
    FROM phase9.target_clustered_uncertainty
""", "User-clustered uncertainty")
'''
    ),
    markdown(
        """## Driver interpretation

`benchmark-gap sessions` is a prioritization quantity: the number of
session-equivalents between an observed segment rate and the full-month
portfolio rate. It is not a causal effect, recoverable volume, or forecast.
Category, price, brand, product, and time are correlated entry descriptors, not
independent explanations."""
    ),
    code(
        r'''display_query("""
    SELECT
        segment_value,
        eligible_sessions,
        ROUND(100.0 * denominator_share, 2) AS denominator_percent,
        ROUND(100.0 * vtoc_rate, 2) AS vtoc_percent,
        ROUND(benchmark_gap_sessions) AS benchmark_gap_session_equivalents,
        ROUND(100.0 * same_product_vtoc_rate, 2)
            AS same_product_vtoc_percent
    FROM phase9.driver_segments
    WHERE driver_name = 'category_price'
      AND material_segment
      AND well_instrumented
    ORDER BY benchmark_gap_sessions DESC, eligible_sessions DESC
""", "Material category-price slices")

display_query("""
    SELECT
        priority,
        recommendation,
        evidence,
        decision_gate
    FROM phase9.recommendation_register
    ORDER BY priority
""", "Evidence-bounded recommendations")

display_query("""
    SELECT
        ROUND(100.0 * crude_target_rate, 3) AS crude_target_percent,
        ROUND(100.0 * crude_comparator_rate, 3) AS crude_comparator_percent,
        ROUND(100.0 * crude_rate_gap, 3) AS crude_gap_percentage_points,
        ROUND(100.0 * standardized_target_rate, 3)
            AS standardized_target_percent,
        ROUND(100.0 * standardized_comparator_rate, 3)
            AS standardized_comparator_percent,
        ROUND(100.0 * standardized_rate_gap, 3)
            AS standardized_gap_percentage_points,
        ROUND(100.0 * covered_population_share, 2)
            AS covered_population_percent
    FROM phase9.adjusted_target_association
""", "Crude and standardized target association")

display_query("""
    SELECT
        driver_name,
        COUNT(*) AS material_segments_tested,
        COUNT(*) FILTER (WHERE significant_fdr_05)
            AS significant_after_bh_fdr_05
    FROM phase9.driver_multiple_comparisons
    GROUP BY driver_name
    ORDER BY driver_name
""", "Multiplicity-controlled exploratory scans")
'''
    ),
    markdown("## Prospective paper A/B plan"),
    code(
        r'''display_query("""
    SELECT plan_order, plan_item, locked_definition
    FROM phase9.ab_test_plan
    ORDER BY plan_order
""", "Test contract")

display_query("""
    SELECT
        mde_label,
        ROUND(100.0 * baseline_vtoc_rate, 3)
            AS baseline_vtoc_percent,
        sessions_per_arm_lower_bound,
        total_sessions_lower_bound,
        unadjusted_calendar_days_lower_bound
    FROM phase9.ab_test_sizing
    ORDER BY absolute_mde
""", "Independent-session sizing lower bounds")

display_query("""
    SELECT
        mde_label,
        ROUND(planning_design_effect, 4) AS planning_design_effect,
        independent_total_sessions,
        cluster_adjusted_total_sessions,
        cluster_adjusted_calendar_days,
        planning_minimum_calendar_days
    FROM phase9.experiment_cluster_adjustment
    ORDER BY absolute_mde
""", "User-cluster-adjusted experiment planning")

display_query("""
    SELECT
        penalty_policy,
        minimum_segment_days,
        segment_count,
        changepoint_count,
        changepoint_dates
    FROM phase9.changepoint_sensitivity
    ORDER BY penalty_multiplier
""", "Formal change-point sensitivity")
'''
    ),
    markdown("## Export aggregate evidence and validate"),
    code(
        r'''exports = {
    "analysis_contract.csv": """
        SELECT * FROM phase9.analysis_contract ORDER BY contract_item
    """,
    "metric_definitions.csv": """
        SELECT * FROM phase9.metric_definitions ORDER BY metric_name
    """,
    "overall_summary.csv": """
        SELECT * FROM phase9.overall_summary
    """,
    "driver_segments.csv": """
        SELECT *
        FROM phase9.driver_segments
        WHERE material_segment
        ORDER BY driver_name, benchmark_gap_rank, volume_rank
    """,
    "category_price_priority.csv": """
        SELECT *
        FROM phase9.driver_segments
        WHERE driver_name = 'category_price'
          AND material_segment
        ORDER BY benchmark_gap_sessions DESC, eligible_sessions DESC,
                 segment_value
    """,
    "brand_priority.csv": """
        SELECT
            segments.*,
            comparisons.rest_vtoc_rate,
            comparisons.rate_difference_vs_rest,
            comparisons.two_sided_p_value,
            comparisons.bh_fdr_q_value,
            comparisons.significant_fdr_05,
            comparisons.test_family_size
        FROM phase9.driver_segments segments
        JOIN phase9.driver_multiple_comparisons comparisons
          USING (driver_name, segment_value)
        WHERE segments.driver_name = 'brand'
          AND segments.material_segment
        ORDER BY segments.benchmark_gap_sessions DESC,
                 segments.eligible_sessions DESC,
                 segments.segment_value
    """,
    "product_priority.csv": """
        SELECT
            segments.*,
            comparisons.rest_vtoc_rate,
            comparisons.rate_difference_vs_rest,
            comparisons.two_sided_p_value,
            comparisons.bh_fdr_q_value,
            comparisons.significant_fdr_05,
            comparisons.test_family_size
        FROM phase9.driver_segments segments
        JOIN phase9.driver_multiple_comparisons comparisons
          USING (driver_name, segment_value)
        WHERE segments.driver_name = 'product'
          AND segments.material_segment
        ORDER BY segments.benchmark_gap_sessions DESC,
                 segments.eligible_sessions DESC,
                 segments.segment_value
    """,
    "daily_mix_baseline.csv": """
        SELECT * FROM phase9.daily_mix_baseline ORDER BY first_view_date
    """,
    "observed_rate_blocks.csv": """
        SELECT * FROM phase9.observed_rate_blocks ORDER BY block_id
    """,
    "selected_test_target.csv": """
        SELECT * FROM phase9.selected_test_target
    """,
    "opportunity_scenarios.csv": """
        SELECT * FROM phase9.opportunity_scenarios ORDER BY absolute_vtoc_delta
    """,
    "ab_test_sizing.csv": """
        SELECT * FROM phase9.ab_test_sizing ORDER BY absolute_mde
    """,
    "ab_test_plan.csv": """
        SELECT * FROM phase9.ab_test_plan ORDER BY plan_order
    """,
    "advanced_analysis_contract.csv": """
        SELECT *
        FROM phase9.advanced_analysis_contract
        ORDER BY contract_item
    """,
    "target_stability_by_block.csv": """
        SELECT *
        FROM phase9.target_stability_by_block
        ORDER BY block_id
    """,
    "target_clustered_uncertainty.csv": """
        SELECT * FROM phase9.target_clustered_uncertainty
    """,
    "adjusted_target_association.csv": """
        SELECT * FROM phase9.adjusted_target_association
    """,
    "driver_multiple_comparisons.csv": """
        SELECT *
        FROM phase9.driver_multiple_comparisons
        ORDER BY driver_name, bh_fdr_q_value, segment_value
    """,
    "experiment_cluster_adjustment.csv": """
        SELECT *
        FROM phase9.experiment_cluster_adjustment
        ORDER BY absolute_mde
    """,
    "changepoint_sensitivity.csv": """
        SELECT *
        FROM phase9.changepoint_sensitivity
        ORDER BY penalty_multiplier
    """,
    "changepoint_boundaries.csv": """
        SELECT *
        FROM phase9.changepoint_boundaries
        ORDER BY penalty_multiplier, changepoint_order
    """,
    "recommendation_register.csv": """
        SELECT * FROM phase9.recommendation_register ORDER BY priority
    """,
    "qa_checks.csv": """
        SELECT * FROM phase9.qa_checks_v91 ORDER BY check_id
    """,
    "evidence_summary.csv": """
        SELECT * FROM phase9.evidence_summary_v91
    """,
    "run_metadata.csv": """
        SELECT * FROM phase9.run_metadata
    """,
}

for filename, query in exports.items():
    output_path = (EXPORT_DIR / filename).resolve().as_posix().replace("'", "''")
    con.execute(
        f"COPY ({query}) TO '{output_path}' "
        "(HEADER, DELIMITER ',', QUOTE '\"', ESCAPE '\"')"
    )

failed_checks = con.execute("""
    SELECT check_id, check_name, expected_value, observed_value
    FROM phase9.qa_checks_v91
    WHERE NOT passed
    ORDER BY check_id
""").fetchall()
assert not failed_checks, f"Phase 9 QA failed: {failed_checks}"

display_query("""
    SELECT check_id, check_name, passed
    FROM phase9.qa_checks_v91
    ORDER BY check_id
""", "QA checks")

display_query("""
    SELECT
        decision_summary,
        all_qa_passed,
        ROUND(phase9_sql_seconds, 3) AS phase9_sql_seconds,
        ROUND(phase9_advanced_seconds, 3) AS phase9_advanced_seconds,
        built_at_utc
    FROM phase9.evidence_summary_v91
    CROSS JOIN phase9.run_metadata
""", "Run status")

con.close()
'''
    ),
    markdown(
        """## Interpretation boundary

The source contains event time, event type, product, category, brand, price,
user, and session identifiers. It does not contain traffic channel, device,
geography, promotion exposure, inventory, page performance, UI errors,
experiment assignment, order ID, currency metadata, refunds, or margin.
Accordingly, Phase 9 prioritizes where to investigate and what to test; it does
not claim why the historical differences occurred."""
    ),
]

nbf.write(notebook, NOTEBOOK_PATH)
print(f"Wrote {NOTEBOOK_PATH}")
