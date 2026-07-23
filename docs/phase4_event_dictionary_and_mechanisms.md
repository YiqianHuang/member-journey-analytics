# Phase 4 — Event dictionary, journey replay, and mechanism preregistration

## Completion status

Phase 4 is complete. The deliverables lock what each event can support, provide
deterministic pseudonymized illustrative journeys, and preregister exactly three
mechanism decision bands before Phase 5 calculates funnel outcomes.

## Observed event contract

| Event | October rows | Operational use | Do not infer |
|---|---:|---|---|
| `view` | 40,779,399 | Observed exposure and first eligible ordered-funnel step | Attention, preference, or unique discovery |
| `cart` | 926,516 | Intent proxy only when strictly after a qualifying view | Cart state, checkout start, inventory, shipping, or payment |
| `purchase` | 742,849 | Session purchased = at least one qualifying purchase row | Orders; rows are item lines and no order ID exists |
| `remove_from_cart` | 0 | Unavailable for October | A 0% removal rate |

Timestamps have one-second resolution. Events sharing a timestamp do not provide
strict within-second order. For readability, exports display a tied second as
`view` → `cart` → `purchase`, but every tied row is marked
`unknown_within_second`; this display convention is not ordered evidence.
The full field dictionary is in `reports/phase4/field_dictionary.csv`.

## Deterministic replay design

One session per replay type is selected by the lowest MD5 sort key within a
fully specified candidate population. For readable examples, candidates are
limited to 2–20 events (3–20 for browse/converter types). This is an
**illustration filter**, not a random sample: the examples do not estimate the
frequency or distribution of long journeys. Candidate selection uses raw IDs
only inside the ignored DuckDB cache. Exports use sample-local `S-001` / `U-001`
aliases and contain no raw `user_id` or `user_session` values.

| Replay type | Candidate sessions | Illustrative example | Observed journey and interpretation |
|---|---:|---|---|
| Exact duplicate cart | 9,479 | S-001 | Three views, six cart rows, then purchase. Three identical carts occur at one timestamp; event counts inflate, while binary step presence remains stable. |
| Multi-user session anomaly | 347 | S-002 | Two view rows from two users share one session UUID within eight seconds. Treat as quality evidence and exclude from normal funnel examples. |
| Multi-view browse only | 3,403,305 | S-003 | Six product views across cameras and smartphones over 293 seconds, with no cart or purchase. Represents observed browsing, not proven low intent. |
| Ordered cart, no purchase — higher regime | 193,779 | S-004 | View→cart in two seconds, continued comparison, three cart rows, no purchase. High-intent abandonment example during a higher cart-intensity regime. |
| Ordered cart, no purchase — lower regime | 66,446 | S-005 | Three views, one qualifying cart after 133 seconds, no purchase. Comparable abandonment example from a lower cart-intensity regime. |
| Ordered converter | 272,810 | S-006 | Clean view→cart→purchase chain over 36 seconds for one product. |
| Purchase session without cart before first purchase | 329,343 | S-007 | Eight views and three purchase item lines, with no cart event. Candidate membership requires `first_cart_time` to be null or not strictly earlier than `first_purchase_time`; a cart between two purchases does not exclude the session. This may reflect sessionization or telemetry coverage; it is not proof that checkout was bypassed. |
| Tied first view/cart timestamp | 1,601 | S-008 | View and cart share the same second. Strict ordering is unknowable, so the cart is not a qualifying later step. |

## Mechanism preregistration

These are project decision bands chosen before Phase 5 results. They are not
industry benchmarks, and mechanisms may coexist.

### Locked metric operations

- **M2 D1–7 recovery:** one index per user, using the user's first valid
  ordered-cart session (earliest qualifying-cart timestamp, then session ID as
  deterministic tie-breaker) with an index-cart date on or before 2019-10-24. An
  abandoner has no qualifying purchase after that cart in the index session.
  Recovery is a purchase in a **different** session on UTC calendar day 1–7;
  day 0 is excluded. The rate is recovered eligible abandoners / all eligible
  abandoners.
- **M2 recovery-adjusted completion:**
  `(eligible index users completing in the index session + eligible index
  abandoners recovered on D1–7) / all eligible index users`. Same-session
  completion and recovery are mutually exclusive user states. This user-level
  denominator must not be mixed with the full-month session C2P denominator.
- **M1/M2 stage comparison:** `stage gap = strict C2P% − strict V2C%`.
  M1 is dominant only at ≥+15 percentage points overall with a positive gap in
  at least 4/5 regimes; M2 is dominant only at ≤−15 points overall with a
  negative gap in at least 4/5 regimes. If both mechanisms meet their own
  support bands but neither dominance rule passes, report **coexisting / no
  clear dominant mechanism**.

### Locked segment breadth operation

M1 uses `SPLIT_PART(category_code, '.', 1)` from each eligible session's first
view. M3 applies the same transform to the first view of the session containing
each user's first-observed purchase. Missing/blank assignment is `unknown`, and
`unknown` is included. A category is eligible only when it contains at least 1,000
denominator records and at least 1% of the full mechanism denominator. Sort
eligible categories by denominator descending and include whole categories
until cumulative coverage first reaches at least 75%; never split a category.

If eligible categories cover less than 75%, the result is Inconclusive. If
`unknown` exceeds 25%, category breadth alone cannot support/refute: the
corresponding first-view price-band sensitivity must point in the same direction,
otherwise the result is Inconclusive. Price bands are secondary only: null price
is `unknown`, nonpositive price is `zero_or_invalid`, and positive prices use
the overall eligible population's `quantile_cont` 25/50/75% cut points (computed
once, not per category/regime), labeled Q1–Q4 using inclusive upper boundaries.
The price-band check repeats the same minimum cell, descending coverage, ≥75%
breadth, and mechanism-specific per-segment threshold rules.

### M1 — Upstream intent gap

- Metric: strict session V2C among valid single-user sessions with a view.
- Support: full-month V2C <20%, at least 4/5 regimes <20%, and segments covering
  at least 75% of eligible sessions each <25%.
- Refute: full-month V2C ≥30%, at least 4/5 regimes ≥25%, and segments covering
  at least 75% of eligible sessions each ≥25%.
- Otherwise: Inconclusive, including material regime/segment reversals or
  insufficient known-category coverage.

### M2 — Cart-to-purchase completion gap

- Metric: strict session C2P after a qualifying view→cart chain.
- Support: full-month C2P <40%, at least 4/5 regimes <50%, and D1–7 later-session
  purchase recovery among fully observable cart abandoners <25%.
- Refute: full-month C2P ≥60% with at least 4/5 regimes ≥50%, or recovery-adjusted
  completion ≥75%.
- Otherwise: Inconclusive, including 40–60% C2P, regime disagreement, or
  incomplete recovery observation.
- Boundary: support does not establish checkout UI friction.

### M3 — Weak observable return

- Metric: purchase-indexed D7 observable return for first-observed purchase dates
  on or before 2019-10-24.
- Support: overall D7 <15% and segments covering at least 75% of eligible users
  each <20%.
- Refute: overall D7 ≥30% and segments covering at least 75% of eligible users
  each ≥25%.
- Otherwise: Inconclusive, including 15–30% overall, divergent segments, small
  cells, or incomplete follow-up.

The machine-readable registries are
`reports/phase4/metric_preregistration.csv`,
`reports/phase4/segment_preregistration.csv`, and
`reports/phase4/mechanism_preregistration.csv`. Any change after Phase 5 outcomes
are observed must be versioned and explained; thresholds must not be silently
retrofitted to the results.

## Phase 5 handoff

Use the full qualifying sequence already constructed in `phase4.ordered_steps`:
first view → first strictly later cart → first strictly later purchase. Report
the full-month funnel, all five Phase 3 cart-intensity regimes, raw versus exact-
duplicate sensitivity where event counts appear, and first-view segment coverage.
