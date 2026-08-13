from pathlib import Path

import nbformat as nbf


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "notebooks" / "04_event_dictionary_replay.ipynb"


def code(source: str):
    return nbf.v4.new_code_cell(source.strip())


def markdown(source: str):
    return nbf.v4.new_markdown_cell(source.strip())


cells = [
    markdown(
        """
# Phase 4 — Event dictionary, session replay, and diagnostic question preregistration

## tl;dr

October contains three observable event types (`view`, `cart`, `purchase`);
`remove_from_cart` is unavailable. Eight deterministic, de-identified,
illustrative session examples cover normal progression, abandonment,
cross-regime cases, missing cart history, duplicates, timestamp ties, and a
multi-user quality anomaly. They are not a representative sample.
H1/H2 diagnostic questions and their required evidence are registered here
before Phase 5 outcome calculation. Post-purchase return remains a later,
separate user-level analysis.
"""
    ),
    markdown(
        """
## Context & Methods

This notebook turns the Phase 3 quality findings into a safe event contract and
an inspectable set of session-replay examples. Raw `user_id` and `user_session`
values never leave the ignored local DuckDB cache; exports use sample-local
`S-001` / `U-001` aliases that cannot be joined back to the source identifiers.

### Key assumptions

- Phase 3 must be current and tied to the same source cache and profile SQL.
- Strict order uses `<`; events at the same second are not ordered evidence.
- Repeated purchase rows are item lines, not independently identified orders.
- Replay candidates are deliberately limited to readable 2-20 event sessions
  (3-20 for browse/converter examples); they do not describe long sessions.
- H1/H2 use absolute losses, rates, uncertainty, transition time, segments, and
  sensitivities; no fixed conversion-rate threshold determines priority.
- Phase 4 preregisters diagnostic questions but does not evaluate them before
  Phase 5.
- Phase 5 uses `View sessions → VtoC sessions → VtoCtoP sessions`; VtoP is a
  separate cart-optional diagnostic, not a main-funnel stage.
- Phase 5 does not include a user-level funnel, cross-session matching, or
  journey classification.
"""
    ),
    code(
        r'''
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import time
import duckdb
from IPython.display import Markdown, display

ROOT = Path.cwd()
if not (ROOT / "README.md").exists():
    ROOT = Path.cwd().parent

SOURCE = ROOT / "data" / "raw" / "2019-Oct.csv.gz"
DATABASE = ROOT / "data" / "processed" / "member_journey.duckdb"
PHASE3_SQL = ROOT / "sql" / "03_profile.sql"
PHASE4_SQL = ROOT / "sql" / "04_event_dictionary_replay.sql"
EXPORT_DIR = ROOT / "reports" / "phase4"

assert SOURCE.exists(), f"Missing source: {SOURCE}"
assert DATABASE.exists(), f"Missing cache: {DATABASE}; run Phase 3 first"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

def sha256_file(path):
    hasher = hashlib.sha256()
    with path.open("rb") as source_file:
        for chunk in iter(lambda: source_file.read(8 * 1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest().upper()

def show_query(connection, sql, title=None, limit=None):
    result = connection.execute(sql)
    columns = [item[0] for item in result.description]
    rows = result.fetchall()
    if limit is not None:
        rows = rows[:limit]
    def fmt(value):
        if value is None:
            return "—"
        return str(value).replace("|", "\\|")
    lines = ["| " + " | ".join(columns) + " |",
             "| " + " | ".join(["---"] * len(columns)) + " |"]
    lines.extend("| " + " | ".join(fmt(value) for value in row) + " |" for row in rows)
    if title:
        display(Markdown(f"### {title}"))
    display(Markdown("\n".join(lines)))

source_sha256 = sha256_file(SOURCE)
source_size_bytes = SOURCE.stat().st_size
phase3_sql_sha256 = hashlib.sha256(PHASE3_SQL.read_bytes()).hexdigest().upper()
phase4_sql_text = PHASE4_SQL.read_text(encoding="utf-8")
phase4_sql_sha256 = hashlib.sha256(PHASE4_SQL.read_bytes()).hexdigest().upper()

con = duckdb.connect(str(DATABASE))
con.execute("PRAGMA threads=4")
con.execute("PRAGMA preserve_insertion_order=false")

manifest = con.execute("""
    SELECT source_path, source_size_bytes, source_sha256, row_count,
           cache_schema_version, loaded_at_utc
    FROM fact_events_cache_manifest
""").fetchone()
current_path = str(SOURCE.relative_to(ROOT)).replace("\\", "/")
assert manifest[0] == current_path
assert manifest[1] == source_size_bytes
assert manifest[2] == source_sha256
assert manifest[3] == con.execute("SELECT COUNT(*) FROM fact_events").fetchone()[0]

phase3_metadata = con.execute("""
    SELECT source_sha256, source_row_count, profile_sql_sha256
    FROM phase3.run_metadata
""").fetchone()
assert phase3_metadata == (source_sha256, manifest[3], phase3_sql_sha256), \
    "Phase 3 is stale relative to source or sql/03_profile.sql; rerun Phase 3"

print(f"Source SHA256 verified: {source_sha256}")
print(f"Phase 3 SQL verified: {phase3_sql_sha256}")
print(f"Phase 4 SQL: {phase4_sql_sha256}")
'''
    ),
    markdown(
        """
## Data

### 1. Build Phase 4 artifacts

The SQL rebuilds the complete `phase4` schema, constructs qualifying ordered
steps, selects one deterministic session per replay type, and writes only
de-identified replay tables.
"""
    ),
    code(
        r'''
started = time.time()
con.execute(phase4_sql_text)
phase4_seconds = time.time() - started

con.execute("""
    CREATE TABLE phase4.run_metadata (
        source_sha256 VARCHAR,
        source_row_count BIGINT,
        phase3_sql_sha256 VARCHAR,
        phase4_sql_sha256 VARCHAR,
        engine VARCHAR,
        built_at_utc TIMESTAMP,
        phase4_sql_seconds DOUBLE
    )
""")
con.execute("INSERT INTO phase4.run_metadata VALUES (?, ?, ?, ?, ?, ?, ?)", [
    source_sha256,
    manifest[3],
    phase3_sql_sha256,
    phase4_sql_sha256,
    f"DuckDB {duckdb.__version__}",
    datetime.now(timezone.utc).replace(tzinfo=None),
    phase4_seconds,
])
print(f"Rebuilt all Phase 4 tables in {phase4_seconds:,.1f} seconds")
'''
    ),
    markdown("## Results"),
    code(
        r'''
show_query(con, "SELECT * FROM phase4.event_type_dictionary", "Event-type dictionary")
show_query(con, "SELECT * FROM phase4.field_dictionary", "Field dictionary")
'''
    ),
    code(
        r'''
show_query(con, "SELECT * FROM phase4.cart_intensity_regimes", "Phase 3 cart-intensity regimes")
show_query(con, "SELECT * FROM phase4.replay_design", "Locked replay design")
show_query(con, "SELECT * FROM phase4.replay_candidate_counts", "Deterministic replay candidate pools")
show_query(con, "SELECT * FROM phase4.replay_summary", "Selected illustrative session examples")
'''
    ),
    code(
        r'''
show_query(con, """
    SELECT replay_type, session_alias, display_sequence, timestamp_group,
           display_position_within_timestamp, event_time_utc,
           seconds_from_session_start, events_at_same_timestamp,
           timestamp_order_status, timestamp_tie_note,
           event_type, product_id, category_code, brand, price
    FROM phase4.session_replay
    ORDER BY replay_type, display_sequence
""", "De-identified session replay", limit=160)
'''
    ),
    code(
        r'''
show_query(con, "SELECT * FROM phase4.metric_preregistration", "Locked metric definitions")
show_query(con, "SELECT * FROM phase4.segment_preregistration", "Locked segment operation rules")
show_query(
    con,
    "SELECT * FROM phase4.diagnostic_question_preregistration",
    "H1/H2 diagnostic questions and evidence rules",
)
'''
    ),
    markdown("### 2. Reconciliation checks"),
    code(
        r'''
expected_replay_types = {
    'ordered_converter',
    'multi_view_browse_only',
    'ordered_cart_no_purchase_lower_regime',
    'ordered_cart_no_purchase_higher_regime',
    'purchase_session_without_cart_before_first_purchase',
    'exact_duplicate_cart',
    'tied_first_view_cart_timestamp',
    'multi_user_session_quality_anomaly',
}
selected_types = {row[0] for row in con.execute("SELECT replay_type FROM phase4.replay_summary").fetchall()}
assert selected_types == expected_replay_types
assert con.execute("SELECT COUNT(*) FROM phase4.replay_design").fetchone()[0] == 5
assert con.execute("SELECT COUNT(*) FROM phase4.metric_preregistration").fetchone()[0] == 10
assert con.execute("SELECT COUNT(*) FROM phase4.segment_preregistration").fetchone()[0] == 2
assert con.execute(
    "SELECT COUNT(*) FROM phase4.diagnostic_question_preregistration"
).fetchone()[0] == 2
assert con.execute("SELECT COUNT(*) FROM phase4.event_type_dictionary").fetchone()[0] == 4
assert con.execute("SELECT SUM(observed_rows) FROM phase4.event_type_dictionary").fetchone()[0] == manifest[3]
assert con.execute("SELECT COUNT(*) FROM phase4.replay_candidate_counts WHERE candidate_sessions = 0").fetchone()[0] == 0
expected_funnel_metrics = {
    "M-FUNNEL-VTOC",
    "M-FUNNEL-CTOP",
    "M-FUNNEL-VTOCTOP",
    "M-FUNNEL-VTOP",
}
actual_funnel_metrics = {
    row[0]
    for row in con.execute("""
        SELECT metric_id
        FROM phase4.metric_preregistration
        WHERE metric_id LIKE 'M-FUNNEL-%'
    """).fetchall()
}
assert actual_funnel_metrics == expected_funnel_metrics
registered_formulas = dict(con.execute("""
    SELECT metric_name, formula
    FROM phase4.metric_preregistration
    WHERE metric_id LIKE 'M-FUNNEL-%'
""").fetchall())
assert registered_formulas == {
    "VtoC rate": "VtoC sessions / View sessions",
    "CtoP rate": "VtoCtoP sessions / VtoC sessions",
    "VtoCtoP rate": "VtoCtoP sessions / View sessions",
    "VtoP rate": "VtoP sessions / View sessions",
}
return_metric = con.execute("""
    SELECT metric_name, formula
    FROM phase4.metric_preregistration
    WHERE metric_id = 'M-RETURN-D1-7'
""").fetchall()
assert return_metric == [(
    "Purchase-indexed D1-7 observable session return",
    "eligible users with any later session on UTC calendar day 1-7 / users indexed on first-observed purchase date",
)]
loss_metrics = dict(con.execute("""
    SELECT metric_id, formula
    FROM phase4.metric_preregistration
    WHERE metric_id IN ('M-LOSS-VTOC', 'M-LOSS-CTOP')
""").fetchall())
assert loss_metrics == {
    "M-LOSS-VTOC": "View sessions - VtoC sessions",
    "M-LOSS-CTOP": "VtoC sessions - VtoCtoP sessions",
}
diagnostic_ids = {
    row[0]
    for row in con.execute("""
        SELECT diagnostic_id
        FROM phase4.diagnostic_question_preregistration
    """).fetchall()
}
assert diagnostic_ids == {"H1", "H2"}
assert con.execute("""
    SELECT COUNT(*) FROM phase4.replay_summary
    WHERE replay_type = 'ordered_converter'
      AND NOT (first_view_time < first_ordered_cart_time
               AND first_ordered_cart_time < first_ordered_purchase_time)
""").fetchone()[0] == 0
assert con.execute("""
    SELECT COUNT(*) FROM phase4.session_replay
    WHERE session_alias NOT LIKE 'S-%' OR user_alias NOT LIKE 'U-%'
""").fetchone()[0] == 0
assert con.execute("""
    SELECT COUNT(*)
    FROM phase4.replay_selection_internal selected
    JOIN phase4.ordered_steps steps USING (user_session)
    WHERE selected.replay_type = 'purchase_session_without_cart_before_first_purchase'
      AND steps.first_cart_time < steps.first_purchase_time
""").fetchone()[0] == 0
tied_display = con.execute("""
    SELECT event_type, timestamp_order_status
    FROM phase4.session_replay
    WHERE replay_type = 'tied_first_view_cart_timestamp'
      AND events_at_same_timestamp > 1
    ORDER BY display_sequence
""").fetchall()
assert tied_display[:2] == [('view', 'unknown_within_second'),
                            ('cart', 'unknown_within_second')]
print("All dictionary, candidate, ordering, tie-display, de-identification, and diagnostic-question checks passed.")
'''
    ),
    markdown(
        """
### 3. Export bounded Phase 4 evidence

Internal raw session selections remain only in the ignored DuckDB file. Exports
contain aliases and small aggregate/dictionary tables.
"""
    ),
    code(
        r'''
exports = {
    "event_type_dictionary.csv": "SELECT * FROM phase4.event_type_dictionary",
    "field_dictionary.csv": "SELECT * FROM phase4.field_dictionary",
    "cart_intensity_regimes.csv": "SELECT * FROM phase4.cart_intensity_regimes",
    "replay_design.csv": "SELECT * FROM phase4.replay_design",
    "replay_candidate_counts.csv": "SELECT * FROM phase4.replay_candidate_counts",
    "replay_summary.csv": "SELECT * FROM phase4.replay_summary ORDER BY replay_type",
    "session_replay.csv": "SELECT * FROM phase4.session_replay ORDER BY replay_type, display_sequence",
    "metric_preregistration.csv": "SELECT * FROM phase4.metric_preregistration",
    "segment_preregistration.csv": "SELECT * FROM phase4.segment_preregistration",
    "diagnostic_question_preregistration.csv":
        "SELECT * FROM phase4.diagnostic_question_preregistration",
    "run_metadata.csv": "SELECT * FROM phase4.run_metadata",
}

retired_export = EXPORT_DIR / "diagnostic_hypothesis_preregistration.csv"
if retired_export.exists():
    retired_export.unlink()

for filename, query in exports.items():
    destination = EXPORT_DIR / filename
    destination_sql = destination.as_posix().replace("'", "''")
    con.execute(f"COPY ({query}) TO '{destination_sql}' (HEADER, DELIMITER ',')")

print(f"Exported {len(exports)} files to {EXPORT_DIR.relative_to(ROOT)}")
'''
    ),
    markdown(
        """
## Takeaways

- Event names describe observed telemetry, not psychological intent or checkout state.
- Tied timestamps cannot support strict within-second ordering; view-before-cart
  within a tie is explicitly a display convention only.
- Replay examples are deterministic, sample-locally aliased, and illustrative;
  the readability filter excludes long sessions and quality anomalies are not
  treated as normal session examples.
- H1/H2 questions require rates, absolute losses, uncertainty, transition time,
  segment coverage, and registered sensitivities. Evidence strength is Robust,
  Directional, or Insufficient; no fixed percentage band determines priority.
- Post-purchase D1–7 observable return is deferred to a separate user-level
  phase and is not scored alongside the Phase 5 funnel.
- The active Phase 5 funnel names and formulas match `docs/ANALYSIS_CONTRACT.md`;
  journey classification remains deferred.
- Phase 5 must use the qualifying view → later cart → later purchase chain already
  constructed here, with segment/regime sensitivity and no causal overclaim.
"""
    ),
    code("con.close()\nprint('Phase 4 notebook completed successfully.')"),
]

notebook = nbf.v4.new_notebook(
    cells=cells,
    metadata={
        "kernelspec": {
            "display_name": "Python 3 (member-journey)",
            "language": "python",
            "name": "python3",
        },
        "language_info": {"name": "python", "version": "3.12"},
    },
)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
nbf.write(notebook, OUTPUT)
print(f"Wrote {OUTPUT}")
