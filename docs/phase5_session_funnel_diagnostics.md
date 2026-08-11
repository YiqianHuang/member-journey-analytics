# Phase 5 — Ordered Session Funnel Diagnostics

- Status: Executed and validated
- Source window: 2019-10-01 through 2019-10-31 UTC
- Analytical grain: valid provider-defined session
- Executed notebook: `notebooks/05_session_funnel_diagnostics.ipynb`
- SQL: `sql/05_session_funnel.sql`
- Aggregate evidence: `reports/phase5/`

## Executive result

Phase 5 supports **H1 — View-to-Cart progression weakness** with **Robust**
evidence. View-to-Cart accounts for 8,672,433 observed lost sessions, compared
with 281,106 at Cart-to-Purchase. The lower-rate stage and larger absolute-loss
stage are both View-to-Cart, and the ordering remains stable across the
registered same-product, exact-duplicate, duration-tail, and event-count-tail
checks.

This is a stage-location result, not a causal explanation. The event stream
cannot distinguish low purchase intent, merchandising relevance, missing cart
telemetry, or interface friction.

## Population and exclusions

The source contains 42,448,764 event rows and 9,244,421 non-null session IDs.
Phase 5 retains 9,244,073 valid sessions and excludes:

- 2 rows with a null session ID; and
- 348 session IDs associated with multiple users, containing 1,183 rows.

The final `phase5.session_funnel` table contains exactly one row for each valid
session. It contains no null session ID and no multi-user session.

Session composition is separate from ordered progression:

| Population | Sessions | Share of valid sessions |
|---|---:|---:|
| All valid sessions | 9,244,073 | 100.00% |
| View sessions | 9,242,305 | 99.98% |
| Any-cart sessions | 573,092 | 6.20% |
| Any-purchase sessions | 629,558 | 6.81% |

Presence of cart or purchase in this composition table does not imply ordered
funnel qualification.

## Main ordered funnel and VtoP

The main funnel requires a strict same-session subsequence:

```text
View sessions → VtoC sessions → VtoCtoP sessions
```

The primary implementation is any-product and count-once. Intermediate and
repeated events are allowed. Equal timestamps do not qualify as ordered
evidence.

| Metric | Numerator | Denominator | Rate | 95% Wilson interval |
|---|---:|---:|---:|---:|
| VtoC rate | 569,872 | 9,242,305 | 6.166% | 6.150%–6.181% |
| CtoP rate | 288,766 | 569,872 | 50.672% | 50.542%–50.802% |
| VtoCtoP rate | 288,766 | 9,242,305 | 3.124% | 3.113%–3.136% |
| VtoP rate | 627,921 | 9,242,305 | 6.794% | 6.778%–6.810% |

VtoP requires only a strict View-to-Purchase subsequence. It remains a separate
cart-optional diagnostic and is not a stage in the main funnel. The difference
between VtoP and VtoCtoP must not be relabeled as a journey category or as
proven cart skipping.

## Absolute losses and transition time

| Stage | Eligible sessions | Progressed sessions | Observed loss |
|---|---:|---:|---:|
| View-to-Cart | 9,242,305 | 569,872 | 8,672,433 |
| Cart-to-Purchase | 569,872 | 288,766 | 281,106 |

The View-to-Cart loss exceeds the Cart-to-Purchase loss by 8,391,327 sessions.
The CtoP rate is 44.506 percentage points above the VtoC rate, but this rate
gap is descriptive context only because the two rates use different
denominators.

| Transition | Qualifying sessions | Median | P75 | P90 | Mean |
|---|---:|---:|---:|---:|---:|
| View-to-Cart | 569,872 | 63 sec | 204 sec | 560 sec | 317 sec |
| Cart-to-Purchase | 288,766 | 92 sec | 179 sec | 335 sec | 185 sec |
| View-to-Purchase | 627,921 | 178 sec | 388 sec | 828 sec | 419 sec |

Medians and upper quantiles are primary because the distributions are
right-skewed. Means are supporting context only.

## Time stability

Sessions are grouped by first-view date for daily QA, not assigned to a
preregistered regime. View-to-Cart is the larger absolute-loss stage on all 31
observed dates.

Daily VtoC rates range from 3.710% to 9.281%, while daily CtoP rates range from
41.921% to 57.521%. The stage priority is stable, but the VtoC variability is
material. Before proposing a product explanation, later work should investigate
telemetry consistency, assortment and traffic mix, and known calendar changes.

No regime result is reported because a regime assignment anchor has not been
locked.

## Registered segments

Category assignment uses the deterministic first-view top-level
`category_code`. Equal-timestamp first views use a deterministic attribute
tie-break for reproducibility; this does not imply within-second event order.

### H1 category coverage

Three selected whole segments cover 84.00% of the H1 denominator:

| First-view category | Eligible sessions | Denominator share | VtoC rate |
|---|---:|---:|---:|
| electronics | 3,964,727 | 42.90% | 10.12% |
| unknown | 2,902,890 | 31.41% | 2.56% |
| appliances | 896,317 | 9.70% | 6.33% |

The unknown share exceeds the registered 25% disclosure threshold. Therefore,
the required first-view price-band sensitivity was run and reached 75.02%
coverage. H1 VtoC rates by positive-price quartile range from 3.81% in Q1 to
7.35% in Q3. Price bands provide a coverage check; they do not explain the
category unknowns or establish price causality.

### H2 category coverage

Two selected whole segments cover 83.47% of the H2 denominator:

| First-view category | Eligible sessions | Denominator share | CtoP rate |
|---|---:|---:|---:|
| electronics | 401,355 | 70.43% | 53.87% |
| unknown | 74,338 | 13.04% | 40.92% |

H2's category unknown share is 13.04%, below the threshold that would require
price sensitivity. Price-band results are nevertheless retained as supporting
evidence and reconcile to the H2 denominator.

## Registered sensitivities

The tail thresholds were locked from the valid-session population before
inspecting funnel outcomes:

- duration P99: 4,714 seconds; and
- event-count P99: 32 events.

| Scenario | VtoC rate | CtoP rate | View-stage loss | Cart-stage loss | Priority |
|---|---:|---:|---:|---:|---|
| Primary any-product | 6.166% | 50.672% | 8,672,433 | 281,106 | View-to-Cart |
| Same-product | 6.157% | 49.822% | 8,673,215 | 285,560 | View-to-Cart |
| Exact-duplicate removal | 6.166% | 50.672% | 8,672,433 | 281,106 | View-to-Cart |
| Exclude duration above P99 | 6.140% | 50.839% | 8,588,087 | 276,191 | View-to-Cart |
| Exclude event count above P99 | 6.096% | 50.835% | 8,594,747 | 274,307 | View-to-Cart |

Exact-identical row removal cannot change existential count-once stage flags
because it preserves the distinct event set. Phase 3 records 30,220 excess
exact-identical rows; event-count analyses still require separate care.

## Evidence strength

The Phase 5 evidence label is **Robust** because:

- the primary absolute-loss priority is View-to-Cart;
- the lower-rate direction also points to View-to-Cart;
- the two 95% Wilson intervals are narrow and non-overlapping in that direction;
- all four registered sensitivity scenarios retain both directions;
- category coverage reaches at least 75% for H1 and H2;
- the required H1 price-band sensitivity reaches at least 75%; and
- all 14 funnel and replay QA checks pass.

The label describes stability and evidence quality. It is not a conversion-rate
score, industry benchmark, causal claim, or business target.

## QA and independent validation

The executed analysis verifies:

- `All valid sessions ≥ View sessions ≥ VtoC sessions ≥ VtoCtoP sessions`;
- `View sessions ≥ VtoP sessions ≥ VtoCtoP sessions`;
- one output row per valid session;
- strict positive transition times for every qualified step;
- null and multi-user exclusions;
- same-product stages as subsets of any-product stages;
- exact numerator and denominator reconstruction;
- registered category and price coverage;
- deterministic replay expectations, including the tied-timestamp and
  multi-user examples; and
- no raw `user_id` or `user_session` columns in exported Phase 5 reports.

An independent source-path spot check recomputed all four funnel numerators and
denominators from `phase4.ordered_steps` and raw purchase events. Every value
matched the Phase 5 exports exactly.

Run:

```powershell
.\.venv\Scripts\python.exe scripts\check_funnel_contract.py
.\.venv\Scripts\python.exe scripts\check_phase5_results.py
```

## Limitations and next analytical boundary

- The source has no checkout-start, payment, shipping, inventory, experiment,
  release, campaign, or order identifier.
- Purchase rows are item lines, not identified orders.
- Provider sessions are telemetry boundaries, not proven customer tasks.
- Category is unknown for 31.41% of the H1 denominator.
- The source covers one month, so the evidence does not establish seasonality
  or long-term behavior.
- The analysis locates stage loss but does not identify why sessions ended.

The next step is to turn the robust H1 priority into evidence-bounded
root-cause discovery: instrumentation review, product-detail qualitative
assessment, and reconciliation with operational logs. Any mechanism hypothesis
must remain explicitly unvalidated until new supporting evidence is available.
