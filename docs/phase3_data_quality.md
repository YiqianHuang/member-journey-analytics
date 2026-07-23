# Phase 3 data-quality assessment

## Readiness decision

The October 2019 file is **conditionally usable** for the locked ordered session
funnel, observable-return analysis, and first-view segmentation. It is not safe
to use `remove_from_cart`, and time-sensitive V→C interpretation requires a
regime sensitivity check because cart-session intensity changes abruptly during
the month. With October data only, D7 eligibility ends on **2019-10-24**.

## Dataset and grain

| Item | Observed value |
|---|---:|
| Rows / intended grain | 42,448,764 events |
| Users | 3,022,290 |
| Non-null sessions | 9,244,421 |
| Products | 166,794 |
| Coverage | 2019-10-01 00:00:00–2019-10-31 23:59:59 UTC |
| Calendar days | 31 |
| Sampling | None; full file |

The source has no event ID. Exact duplicates therefore mean identical values
across all nine source columns and are not automatically proven ingestion errors.

## Checks performed

- Schema and type conformance
- Date boundaries and daily volume
- Null and blank values
- Allowed event types and positive identifiers
- Exact nine-column duplicates
- Event composition
- User/session cardinality and session duration
- Price validity and distribution
- Pairwise session sequence checks
- Daily cart and purchase intensity shifts

## Findings and downstream handling

| Severity | Finding and evidence | Why it matters | Required handling |
|---|---|---|---|
| High | `remove_from_cart` has **0 rows**; the file contains only view, cart, and purchase. | The README's remove-rate diagnostic cannot be computed from this month. | Mark the metric unavailable; do not report a 0% removal rate or use it as M2 evidence. |
| High | Cart-session intensity changes abruptly on Oct 4 (**+85.4%**), Oct 7 (**−40.2%**), Oct 14 (**+104.3%**), and Oct 28 (**−46.5%**) day over day. Purchase-session intensity is much steadier. | A month-wide V→C average may mix different behavioral, campaign, platform, or logging regimes. No release/campaign logs exist to identify the cause. | In Phase 5, report the full-month funnel and sensitivity by the observed time regimes; avoid causal attribution. |
| High | **339,331 / 629,560 purchase sessions (53.8997%)** have no cart before any purchase; **348,910 (55.4212%)** have no cart before the first purchase. | The two pairwise definitions differ by 9,579 sessions, and neither proves a complete view → cart → purchase chain. | Keep both diagnostics distinctly named. Phase 5 must build the full qualifying sequence and report user-level progression separately. |
| Medium | `category_code` is missing on **13,515,609 rows (31.8398%)** and `brand` on **6,113,008 (14.4009%)**. | Dropping these rows would bias segment comparisons and shrink denominators unevenly. | Preserve explicit `unknown` groups and show segment coverage. |
| Medium | **30,220 excess exact-identical rows (0.071192%)** occur; **28,073** are cart rows, equal to **3.02995%** of cart events. | Event-count metrics are inflated, especially for cart, although binary session-presence metrics are mostly insensitive. | Prefer binary session funnel metrics. For event-count diagnostics, compare raw and exact-deduplicated results. |
| Medium | **68,673 rows (0.1618%)** have price = 0; none are purchases. | Zero prices may be legitimate placeholders or invalid telemetry and can distort first-view price quartiles. | Keep the locked default visible and add a Phase 7 sensitivity that isolates zero-price first views. |
| Low | Two rows have null session IDs; **348 sessions (0.0038%)** contain more than one user. | These rows/sessions violate the intended session-to-user relationship but are too rare to threaten aggregate results. | Isolate them from session funnel denominators and report exclusions. |
| Phase 6 prerequisite | With data ending Oct 31, purchase- or cart-indexed D7 cohorts have complete day 1–7 observation only when the index date is **Oct 24 or earlier**. | Index dates Oct 25–31 are right-censored in the October-only file. | Exclude those index dates from D7 denominators or add November observation; never treat them as non-returners. |
| Context | **3,269,577 sessions (35.3681%)** contain one event; median session has 2 events and lasts 63 seconds. | Many sessions cannot progress through a multi-step funnel; this is a journey property, not automatically a quality failure. | Retain them in eligible view denominators and interpret as observed short journeys. |

## Temporal anomaly detail

The abrupt cart changes are present in distinct daily session counts, so the
pattern is not explained by the concentration of exact duplicate cart rows.
Candidate explanations include promotions, assortment or traffic-mix changes,
client/platform instrumentation differences, or source export behavior. The
public dataset provides no internal logs to distinguish these causes; the cause
is therefore **inconclusive** at Phase 3.

## Recommended stable tests

- Source checksum equals the registered SHA256.
- All event times fall inside the registered month.
- `event_type` remains inside the documented allowed set, while event-type
  availability is reported separately.
- Required IDs and timestamps remain non-null; null sessions are isolated.
- Multi-user sessions and exact duplicate rates are reported on every refresh.
- Daily cart-session intensity is monitored with a change-point warning rather
  than a fixed business threshold.
- Segment outputs reconcile to the overall denominator, including `unknown`.

## Reproduction

1. Create the environment and install `requirements.txt`.
2. Generate the notebook with `scripts/build_phase3_notebook.py`.
3. Execute it with `scripts/run_notebook.py notebooks/03_data_profile.ipynb`.

Normal runs fail closed when the current source does not match the persistent
`fact_events_cache_manifest`. To intentionally rebuild that ignored local cache,
set `PHASE3_REFRESH_SOURCE_CACHE=1` for one execution, then rerun normally to
confirm validated cache reuse.

The notebook writes only bounded aggregate evidence to `reports/phase3/`. Raw
events and the local DuckDB cache remain gitignored.
