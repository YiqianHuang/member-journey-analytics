# Phase 4 — Event dictionary, session replay, and diagnostic hypothesis preregistration

## Completion status

Phase 4 is complete with the methodology amendment below. The deliverables lock
what each event can support, provide deterministic pseudonymized illustrative
session replays, and preregister exactly three diagnostic hypothesis decision
bands before Phase 5 calculates funnel outcomes.

## 2026-07-23 methodology amendment

The canonical contract is `docs/PROJECT_HANDOFF.md`; the dated decision record
is `docs/CHANGELOG.md`. This amendment changes terminology and explicitly
defines the Phase 5 analysis architecture. The later terminology correction
renames M1/M2/M3 as H1/H2/H3 and Support/Refute/Inconclusive as
Consistent/Inconsistent/Indeterminate without changing the numerical bands.

The analytical unit and conversion window are both the valid session. A valid
session has a non-null `user_session` associated with exactly one distinct
`user_id`. Events from different sessions are never combined in Phase 5.

The main ordered, count-once funnel is:

```text
View sessions → VtoC sessions → VtoCtoP sessions
```

At least one strict-time subsequence must exist:

```text
VtoC:    view_time < cart_time
VtoCtoP: view_time < cart_time < purchase_time
```

Intermediate and repeated events are allowed. Tied timestamps are not ordered
evidence. Each session contributes at most once to each stage.

The locked rates are:

```text
VtoC rate    = VtoC sessions / View sessions
CtoP rate    = VtoCtoP sessions / VtoC sessions
VtoCtoP rate = VtoCtoP sessions / View sessions
```

`VtoP sessions` contain at least one strict-time `View → Purchase` subsequence
without requiring cart:

```text
VtoP rate = VtoP sessions / View sessions
```

VtoP is separate from the main funnel stages. Session composition is also a
separate layer. Phase 5 does not include a user-level funnel, cross-session
matching, or journey classification.

The existing `phase4.ordered_steps` first-later timestamps are an implementation
for detecting whether the required subsequence exists. They do not define a
first-event journey. The main implementation uses an any-product sequence;
same-product results may appear only as a labeled sensitivity. Regime reporting
waits until one assignment anchor is explicitly locked.

## Observed event contract

| Event | October rows | Operational use | Do not infer |
|---|---:|---|---|
| `view` | 40,779,399 | Observed exposure and first eligible ordered-funnel step | Attention, preference, or unique discovery |
| `cart` | 926,516 | Observed add-to-cart progression event when strictly after a qualifying view | User motivation, cart state, checkout start, inventory, shipping, or payment |
| `purchase` | 742,849 | Session purchased = at least one qualifying purchase row | Orders; rows are item lines and no order ID exists |
| `remove_from_cart` | 0 | Unavailable for October | A 0% removal rate |

Timestamps have one-second resolution. Events sharing a timestamp do not provide
strict within-second order. For readability, exports display a tied second as
`view` → `cart` → `purchase`, but every tied row is marked
`unknown_within_second`; this display convention is not ordered evidence.
The full field dictionary is in `reports/phase4/field_dictionary.csv`.

## Deterministic session-replay design

One session per replay type is selected by the lowest MD5 sort key within a
fully specified candidate population. For readable examples, candidates are
limited to 2–20 events (3–20 for browse/converter types). This is an
**illustration filter**, not a random sample: the examples do not estimate the
frequency or distribution of long sessions. Candidate selection uses raw IDs
only inside the ignored DuckDB cache. Exports use sample-local `S-001` / `U-001`
aliases and contain no raw `user_id` or `user_session` values.

| Replay type | Candidate sessions | Illustrative example | Observed session and interpretation |
|---|---:|---|---|
| Exact duplicate cart | 9,479 | S-001 | Three views, six cart rows, then purchase. Three identical carts occur at one timestamp; event counts inflate, while binary step presence remains stable. |
| Multi-user session anomaly | 347 | S-002 | Two view rows from two users share one session UUID within eight seconds. Treat as quality evidence and exclude from normal funnel examples. |
| Multi-view browse only | 3,403,305 | S-003 | Six product views across cameras and smartphones over 293 seconds, with no cart or purchase. Represents observed browsing, not proven low intent. |
| Ordered cart, no purchase — higher regime | 193,779 | S-004 | View→cart in two seconds, continued comparison, three cart rows, no purchase. This is an observed ordered-cart session without purchase during a higher cart-intensity regime; it does not establish motivation. |
| Ordered cart, no purchase — lower regime | 66,446 | S-005 | Three views, one qualifying cart after 133 seconds, no purchase. Comparable abandonment example from a lower cart-intensity regime. |
| Ordered converter | 272,810 | S-006 | Clean view→cart→purchase chain over 36 seconds for one product. |
| Purchase session without cart before first purchase | 329,343 | S-007 | Eight views and three purchase item lines, with no cart event. Candidate membership requires `first_cart_time` to be null or not strictly earlier than `first_purchase_time`; a cart between two purchases does not exclude the session. This may reflect sessionization or telemetry coverage; it is not proof that checkout was bypassed. |
| Tied first view/cart timestamp | 1,601 | S-008 | View and cart share the same second. Strict ordering is unknowable, so the cart is not a qualifying later step. |

## Diagnostic hypothesis preregistration

These are project decision bands chosen before Phase 5 results. They are not
industry benchmarks or causal tests, and diagnostic patterns may coexist. Final
reporting must pair the bands with point estimates, practical differences,
uncertainty, and sensitivity results.

### Locked metric operations

- **H2 D1–7 recovery:** one index per user, using the user's first valid
  ordered-cart session (earliest qualifying-cart timestamp, then session ID as
  deterministic tie-breaker) with an index-cart date on or before 2019-10-24. An
  abandoner has no qualifying purchase after that cart in the index session.
  Recovery is a purchase in a **different** session on UTC calendar day 1–7;
  day 0 is excluded. The rate is recovered eligible abandoners / all eligible
  abandoners.
- **H2 recovery-adjusted completion:**
  `(eligible index users completing in the index session + eligible index
  abandoners recovered on D1–7) / all eligible index users`. Same-session
  completion and recovery are mutually exclusive user states. This user-level
  denominator must not be mixed with the full-month session CtoP denominator.
  These user-level metrics are reserved for future Phase 6/8 work and are not
  part of Phase 5.
- **H1/H2 stage comparison:** `stage gap = CtoP rate − VtoC rate`,
  in percentage points.
  At ≥+15 percentage points overall with a positive gap in at least 4/5
  regimes, View→Cart is the weaker observed conditional transition. At ≤−15
  points overall with a negative gap in at least 4/5 regimes, Cart→Purchase is
  the weaker observed conditional transition. Otherwise report **no clear
  conditional-rate priority**. Because the rates have different denominators,
  final prioritization must also report absolute session losses.

### Locked segment breadth operation

H1 uses `SPLIT_PART(category_code, '.', 1)` from each eligible session's first
view. H3 applies the same transform to the first view of the session containing
each user's first-observed purchase. Missing/blank assignment is `unknown`, and
`unknown` is included. A category is eligible only when it contains at least 1,000
denominator records and at least 1% of the full hypothesis denominator. Sort
eligible categories by denominator descending and include whole categories
until cumulative coverage first reaches at least 75%; never split a category.

If eligible categories cover less than 75%, the result is Indeterminate. If
`unknown` exceeds 25%, category breadth alone cannot classify the hypothesis: the
corresponding first-view price-band sensitivity must point in the same direction,
otherwise the result is Indeterminate. Price bands are secondary only: null price
is `unknown`, nonpositive price is `zero_or_invalid`, and positive prices use
the overall eligible population's `quantile_cont` 25/50/75% cut points (computed
once, not per category/regime), labeled Q1–Q4 using inclusive upper boundaries.
The price-band check repeats the same minimum cell, descending coverage, ≥75%
breadth, and hypothesis-specific per-segment threshold rules.

### H1 — View-to-cart progression weakness

- Metric: strict session VtoC rate among valid sessions with a view.
- Consistent: full-month VtoC rate <20%, at least 4/5 regimes <20%, and segments covering
  at least 75% of eligible sessions each <25%.
- Inconsistent: full-month VtoC rate ≥30%, at least 4/5 regimes ≥25%, and segments covering
  at least 75% of eligible sessions each ≥25%.
- Otherwise: Indeterminate, including material regime/segment reversals or
  insufficient known-category coverage.
- Boundary: this pattern does not establish motivation or intent.

### H2 — Cart-to-purchase progression weakness

- Metric: strict session CtoP rate after a VtoC sequence.
- Consistent: full-month CtoP rate <40%, at least 4/5 regimes <50%, and D1–7 later-session
  purchase recovery among fully observable cart abandoners <25%.
- Inconsistent: full-month CtoP rate ≥60% with at least 4/5 regimes ≥50%, or recovery-adjusted
  completion ≥75%.
- Otherwise: Indeterminate, including 40–60% CtoP rate, regime disagreement, or
  incomplete recovery observation.
- Boundary: a consistent pattern does not establish checkout UI friction.

### H3 — Post-purchase D1–7 observable return weakness

- Metric: purchase-indexed D1–7 observable session return for first-observed purchase dates
  on or before 2019-10-24.
- Consistent: overall D1–7 return <15% and segments covering at least 75% of eligible users
  each <20%.
- Inconsistent: overall D1–7 return ≥30% and segments covering at least 75% of eligible users
  each ≥25%.
- Otherwise: Indeterminate, including 15–30% overall, divergent segments, small
  cells, or incomplete follow-up.
- Boundary: this is a custom D1–7 return bracket, not exact Day-7 or on-or-after
  Day-7 retention, and it does not establish habit or loyalty.

The machine-readable registries are
`reports/phase4/metric_preregistration.csv`,
`reports/phase4/segment_preregistration.csv`, and
`reports/phase4/diagnostic_hypothesis_preregistration.csv`. Any change after Phase 5 outcomes
are observed must be versioned and explained; thresholds must not be silently
retrofitted to the results.

## Phase 5 handoff

Use `phase4.ordered_steps` as the existing first-later implementation of the
strict subsequence rule. Report the full-month main funnel using
`View sessions → VtoC sessions → VtoCtoP sessions`, plus the separate VtoP
diagnostic. Do not add user-level, cross-session, or journey-classification
analysis. Regime reporting waits until one regime assignment anchor is
explicitly locked. Keep raw versus exact-duplicate sensitivity where event
counts appear and preserve first-view segment coverage.
