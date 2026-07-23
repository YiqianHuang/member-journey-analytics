from pathlib import Path

import nbformat as nbf


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "notebooks" / "03_data_profile.ipynb"


def code(source: str):
    return nbf.v4.new_code_cell(source.strip())


def markdown(source: str):
    return nbf.v4.new_markdown_cell(source.strip())


cells = [
    markdown(
        """
# Phase 3 — Full-month data profile

## tl;dr

The full file contains **42,448,764 events**, **3,022,290 users**, and
**9,244,421 sessions** across all 31 days of October 2019. It is conditionally
usable for the locked ordered-funnel work, but four safeguards are required:
`remove_from_cart` is absent; cart-session intensity has four >30% daily change
points; 53.90% of purchase sessions have no cart before any purchase while
55.42% have no cart before the first purchase; and missing category/brand values
must remain visible as `unknown`. October-only D7 eligibility ends on Oct 24.
See `docs/phase3_data_quality.md` for severity and downstream handling.
"""
    ),
    markdown(
        """
## Context & Methods

The intended raw grain is one ecommerce event. Phase 3 tests whether the source
is safe to use for the locked session funnel and observable-return analyses.

### Key assumptions

- Event timestamps are interpreted as UTC, as encoded by the source text.
- The full October file is analyzed; no user sampling is applied.
- There is no source event ID. “Exact duplicates” therefore means identical
  values across all nine supplied columns; such rows cannot automatically be
  classified as ingestion errors.
- Sequence checks are diagnostic pairwise checks, not the Phase 5 ordered funnel.
- With an Oct 31 data maximum, a D7 index must be on or before Oct 24 to have
  seven complete follow-up calendar days.
"""
    ),
    code(
        r"""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import os
import time
import duckdb
from IPython.display import Markdown, display

ROOT = Path.cwd()
if not (ROOT / "README.md").exists():
    ROOT = Path.cwd().parent

SOURCE = ROOT / "data" / "raw" / "2019-Oct.csv.gz"
DATABASE = ROOT / "data" / "processed" / "member_journey.duckdb"
PROFILE_SQL = ROOT / "sql" / "03_profile.sql"
EXPORT_DIR = ROOT / "reports" / "phase3"
CACHE_SCHEMA_VERSION = 1
REFRESH_SOURCE_CACHE = os.environ.get("PHASE3_REFRESH_SOURCE_CACHE", "0") == "1"

assert SOURCE.exists(), f"Missing source file: {SOURCE}"
DATABASE.parent.mkdir(parents=True, exist_ok=True)
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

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

hasher = hashlib.sha256()
with SOURCE.open("rb") as source_file:
    for chunk in iter(lambda: source_file.read(8 * 1024 * 1024), b""):
        hasher.update(chunk)
source_sha256 = hasher.hexdigest().upper()
source_size_bytes = SOURCE.stat().st_size
source_relative_path = str(SOURCE.relative_to(ROOT)).replace("\\", "/")
profile_sql_text = PROFILE_SQL.read_text(encoding="utf-8")
profile_sql_sha256 = hashlib.sha256(profile_sql_text.encode("utf-8")).hexdigest().upper()

con = duckdb.connect(str(DATABASE))
con.execute("PRAGMA threads=4")
con.execute("PRAGMA preserve_insertion_order=false")

print(f"DuckDB: {duckdb.__version__}")
print(f"Source: {SOURCE.relative_to(ROOT)}")
print(f"Size: {source_size_bytes:,} bytes")
print(f"SHA256: {source_sha256}")
print(f"Profile SQL SHA256: {profile_sql_sha256}")
print(f"Explicit source-cache refresh: {REFRESH_SOURCE_CACHE}")
"""
    ),
    markdown(
        """
## Data

### 1. Load the typed event table

The first run scans the compressed CSV once and caches a typed local table. A
subsequent run reuses it only when path, size, SHA256, row count, and cache schema
version match its manifest. A mismatch stops by default. Set the environment
variable `PHASE3_REFRESH_SOURCE_CACHE=1` for an explicit atomic rebuild.
"""
    ),
    code(
        r'''
fact_table_exists = con.execute("""
    SELECT COUNT(*)
    FROM information_schema.tables
    WHERE table_schema = 'main' AND table_name = 'fact_events'
""").fetchone()[0] == 1

manifest_exists = con.execute("""
    SELECT COUNT(*)
    FROM information_schema.tables
    WHERE table_schema = 'main' AND table_name = 'fact_events_cache_manifest'
""").fetchone()[0] == 1

manifest = None
if manifest_exists:
    manifest_rows = con.execute("SELECT COUNT(*) FROM fact_events_cache_manifest").fetchone()[0]
    if manifest_rows == 1:
        manifest = con.execute("""
            SELECT source_path, source_size_bytes, source_sha256, row_count,
                   cache_schema_version, loaded_at_utc
            FROM fact_events_cache_manifest
        """).fetchone()

cache_problems = []
if fact_table_exists:
    actual_cached_rows = con.execute("SELECT COUNT(*) FROM fact_events").fetchone()[0]
else:
    actual_cached_rows = None
    cache_problems.append("fact_events is missing")

if manifest is None:
    cache_problems.append("cache manifest is missing or does not contain exactly one row")
else:
    manifest_path, manifest_size, manifest_sha256, manifest_rows, manifest_version, _ = manifest
    if manifest_path != source_relative_path:
        cache_problems.append(f"source path changed: {manifest_path!r} -> {source_relative_path!r}")
    if manifest_size != source_size_bytes:
        cache_problems.append(f"source size changed: {manifest_size} -> {source_size_bytes}")
    if manifest_sha256 != source_sha256:
        cache_problems.append("source SHA256 changed")
    if manifest_version != CACHE_SCHEMA_VERSION:
        cache_problems.append(f"cache schema version changed: {manifest_version} -> {CACHE_SCHEMA_VERSION}")
    if actual_cached_rows is not None and manifest_rows != actual_cached_rows:
        cache_problems.append(f"cached row count differs from manifest: {actual_cached_rows} != {manifest_rows}")

cache_present = fact_table_exists or manifest_exists
cache_valid = cache_present and not cache_problems

if cache_present and not cache_valid and not REFRESH_SOURCE_CACHE:
    details = "\n- ".join(cache_problems)
    raise RuntimeError(
        "Source cache validation failed; refusing to analyze stale or unproven data.\n"
        f"- {details}\n"
        "Rerun explicitly with PHASE3_REFRESH_SOURCE_CACHE=1 to rebuild the cache."
    )

if not cache_valid:
    started = time.time()
    con.execute("DROP TABLE IF EXISTS fact_events_rebuild")
    con.execute("""
        CREATE TABLE fact_events_rebuild AS
        SELECT
            event_time::TIMESTAMP AS event_time,
            event_type::VARCHAR AS event_type,
            product_id::BIGINT AS product_id,
            category_id::BIGINT AS category_id,
            category_code::VARCHAR AS category_code,
            brand::VARCHAR AS brand,
            price::DOUBLE AS price,
            user_id::BIGINT AS user_id,
            user_session::VARCHAR AS user_session
        FROM read_csv_auto(?, header=true, sample_size=100000)
    """, [str(SOURCE)])
    rebuilt_row_count = con.execute("SELECT COUNT(*) FROM fact_events_rebuild").fetchone()[0]
    loaded_at_utc = datetime.now(timezone.utc).replace(tzinfo=None)

    con.execute("BEGIN TRANSACTION")
    try:
        con.execute("DROP TABLE IF EXISTS fact_events")
        con.execute("ALTER TABLE fact_events_rebuild RENAME TO fact_events")
        con.execute("DROP TABLE IF EXISTS fact_events_cache_manifest")
        con.execute("""
            CREATE TABLE fact_events_cache_manifest (
                source_path VARCHAR,
                source_size_bytes BIGINT,
                source_sha256 VARCHAR,
                row_count BIGINT,
                cache_schema_version INTEGER,
                loaded_at_utc TIMESTAMP
            )
        """)
        con.execute("INSERT INTO fact_events_cache_manifest VALUES (?, ?, ?, ?, ?, ?)", [
            source_relative_path,
            source_size_bytes,
            source_sha256,
            rebuilt_row_count,
            CACHE_SCHEMA_VERSION,
            loaded_at_utc,
        ])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise

    cache_reused = False
    print(f"Rebuilt fact_events atomically in {(time.time() - started):,.1f} seconds")
else:
    cache_reused = True
    print("Reusing source-fingerprinted fact_events cache")

cached_row_count = con.execute("SELECT COUNT(*) FROM fact_events").fetchone()[0]
cache_manifest = con.execute("SELECT * FROM fact_events_cache_manifest").fetchone()
print(f"Cached rows: {cached_row_count:,}")
print(f"Cache loaded at UTC: {cache_manifest[5]}")
'''
    ),
    markdown(
        """
### 2. Build the quality profile

The SQL drops and recreates the complete `phase3` schema on every run. This keeps
profile outputs synchronized with both the validated source cache and the current
profile SQL rather than silently reusing stale aggregate tables.
"""
    ),
    code(
        r'''
started = time.time()
con.execute(profile_sql_text)
profile_seconds = time.time() - started

con.execute("""
    CREATE TABLE phase3.run_metadata (
        source_path VARCHAR,
        source_size_bytes BIGINT,
        source_sha256 VARCHAR,
        source_row_count BIGINT,
        source_cache_schema_version INTEGER,
        source_cache_loaded_at_utc TIMESTAMP,
        source_cache_reused BOOLEAN,
        sample_rule VARCHAR,
        engine VARCHAR,
        profile_sql_sha256 VARCHAR,
        profiled_at_utc TIMESTAMP,
        profile_sql_seconds DOUBLE
    )
""")
con.execute("""
    INSERT INTO phase3.run_metadata VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
""", [
    source_relative_path,
    source_size_bytes,
    source_sha256,
    cached_row_count,
    CACHE_SCHEMA_VERSION,
    cache_manifest[5],
    cache_reused,
    "none — full file",
    f"DuckDB {duckdb.__version__}",
    profile_sql_sha256,
    datetime.now(timezone.utc).replace(tzinfo=None),
    profile_seconds,
])
print(f"Rebuilt all Phase 3 profile tables in {profile_seconds:,.1f} seconds")
'''
    ),
    markdown("## Results"),
    code(
        r'''
show_query(con, "SELECT * FROM phase3.dataset_summary", "Dataset and grain summary")
show_query(con, "SELECT * FROM phase3.schema_profile", "Schema")
show_query(con, "SELECT * FROM phase3.null_profile", "Completeness")
'''
    ),
    code(
        r'''
show_query(con, "SELECT * FROM phase3.event_mix", "Event composition")
show_query(con, "SELECT * FROM phase3.domain_validity", "Domain validity")
show_query(con, "SELECT * FROM phase3.daily_quality_rates", "Daily volume and cart-rate shifts", limit=40)
'''
    ),
    code(
        r'''
show_query(con, "SELECT * FROM phase3.session_summary", "Session relations")
show_query(con, "SELECT * FROM phase3.user_summary", "User relations")
show_query(con, "SELECT * FROM phase3.price_profile", "Price validity and distribution")
show_query(con, "SELECT * FROM phase3.zero_price_by_top_category ORDER BY zero_price_rows DESC LIMIT 15", "Zero-price concentration")
'''
    ),
    code(
        r'''
show_query(con, "SELECT * FROM phase3.duplicate_summary", "Exact duplicate rows")
show_query(con, "SELECT * FROM phase3.duplicate_by_event_type", "Duplicates by event type")
show_query(con, "SELECT * FROM phase3.sequence_anomalies", "Pairwise sequence diagnostics (not the Phase 5 funnel)")
'''
    ),
    markdown("### 3. Reconciliation checks"),
    code(
        r'''
row_count = con.execute("SELECT row_count FROM phase3.dataset_summary").fetchone()[0]
session_count = con.execute("SELECT session_count FROM phase3.dataset_summary").fetchone()[0]
assert con.execute("SELECT SUM(event_count) FROM phase3.event_mix").fetchone()[0] == row_count
assert con.execute("SELECT SUM(event_count) FROM phase3.daily_event_mix").fetchone()[0] == row_count
assert con.execute("SELECT sessions FROM phase3.session_summary").fetchone()[0] == session_count
assert con.execute("SELECT SUM(excess_duplicate_rows) FROM phase3.duplicate_by_event_type").fetchone()[0] == \
       con.execute("SELECT excess_duplicate_rows FROM phase3.duplicate_summary").fetchone()[0]
assert con.execute("SELECT SUM(zero_price_rows) FROM phase3.zero_price_by_top_category").fetchone()[0] == \
       con.execute("SELECT nonpositive_price_rows FROM phase3.price_profile WHERE event_type = 'ALL'").fetchone()[0]
manifest_check = con.execute("SELECT source_sha256, row_count FROM fact_events_cache_manifest").fetchone()
assert manifest_check == (source_sha256, row_count)
metadata_check = con.execute("SELECT source_sha256, source_row_count, profile_sql_sha256 FROM phase3.run_metadata").fetchone()
assert metadata_check == (source_sha256, row_count, profile_sql_sha256)
sequence_counts = dict(con.execute("SELECT check_name, failing_sessions FROM phase3.sequence_anomalies").fetchall())
assert sequence_counts["purchase_without_cart_before_first_purchase"] >= \
       sequence_counts["purchase_without_cart_before_any_purchase"]
print("All source-manifest, profile-hash, row, session, duplicate, sequence, and zero-price reconciliations passed.")
'''
    ),
    markdown(
        """
### 4. Export bounded evidence tables

Only small aggregate outputs are exported. Raw events and the local DuckDB file
remain ignored by Git.
"""
    ),
    code(
        r'''
exports = {
    "dataset_summary.csv": "SELECT * FROM phase3.dataset_summary",
    "schema_profile.csv": "SELECT * FROM phase3.schema_profile",
    "null_profile.csv": "SELECT * FROM phase3.null_profile",
    "event_mix.csv": "SELECT * FROM phase3.event_mix",
    "daily_event_mix.csv": "SELECT * FROM phase3.daily_event_mix",
    "daily_quality_rates.csv": "SELECT * FROM phase3.daily_quality_rates",
    "domain_validity.csv": "SELECT * FROM phase3.domain_validity",
    "price_profile.csv": "SELECT * FROM phase3.price_profile",
    "zero_price_by_top_category.csv": "SELECT * FROM phase3.zero_price_by_top_category ORDER BY zero_price_rows DESC",
    "session_summary.csv": "SELECT * FROM phase3.session_summary",
    "user_summary.csv": "SELECT * FROM phase3.user_summary",
    "duplicate_summary.csv": "SELECT * FROM phase3.duplicate_summary",
    "duplicate_by_event_type.csv": "SELECT * FROM phase3.duplicate_by_event_type",
    "sequence_anomalies.csv": "SELECT * FROM phase3.sequence_anomalies",
    "cache_manifest.csv": "SELECT * FROM fact_events_cache_manifest",
    "run_metadata.csv": "SELECT * FROM phase3.run_metadata",
}

for filename, query in exports.items():
    destination = EXPORT_DIR / filename
    destination_sql = destination.as_posix().replace("'", "''")
    con.execute(f"COPY ({query}) TO '{destination_sql}' (HEADER, DELIMITER ',')")

print(f"Exported {len(exports)} aggregate files to {EXPORT_DIR.relative_to(ROOT)}")
'''
    ),
    markdown(
        """
## Takeaways

- Use the executed counts and rates above as the Phase 3 evidence base.
- Missing `category_code` and `brand` values must flow to documented unknown
  segments rather than causing silent row loss.
- Exact identical rows require a declared handling rule because the source has
  no event ID; Phase 5 should test sensitivity rather than assume all are errors.
- `cart before any purchase` and `cart before first purchase` are separate
  diagnostics. Neither is the Phase 5 funnel definition.
- Phase 5 must construct the full qualifying chain: first view → first later cart
  → first later purchase, as locked in README §5.1.
- For October-only D7, exclude index dates Oct 25–31 unless November observation
  is added; the latest fully observable index date is Oct 24.
"""
    ),
    code("con.close()\nprint('Phase 3 notebook completed successfully.')"),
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
