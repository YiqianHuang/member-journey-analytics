# Phase 4 — Event dictionary, session replay, and diagnostic hypothesis preregistration

## Completion status

Phase 4 is complete with the methodology amendment below. The deliverables lock
what each event can support, provide deterministic pseudonymized illustrative
session replays, and preregister exactly three diagnostic hypothesis decision
bands before Phase 5 calculates funnel outcomes.

## 2026-07-23 methodology amendment

The canonical contract is `docs/ANALYSIS_CONTRACT.md`; the dated decision record
is `docs/CHANGELOG.md`. This amendment changes terminology and explicitly
defines the Phase 5 analysis architecture. The 2026-07-27 amendment retains H1
and H2 as diagnostic-question identifiers, retires the unsupported numerical
score bands before outcome calculation, and moves post-purchase return to a
later user-level phase.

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

## Diagnostic question preregistration

Phase 5 uses two diagnostic questions. Their historical H1/H2 identifiers are
retained for continuity, but no fixed conversion-rate threshold determines the
answer.

### Required evidence

For both questions, report:

- stage numerator, denominator, point estimate, and a 95% Wilson interval where
  useful;
- the absolute session loss at the relevant stage;
- median, 75th-percentile, and 90th-percentile transition time;
- segment coverage, including the `unknown` share; and
- the registered sensitivity results.

The absolute loss metrics are:

```text
M-LOSS-VTOC = View sessions - VtoC sessions
M-LOSS-CTOP = VtoC sessions - VtoCtoP sessions
```

The stage-rate difference, `CtoP rate - VtoC rate`, remains descriptive
percentage-point context. It cannot determine priority by itself because the
rates have different denominators. Absolute loss is the primary priority
quantity.

### Evidence strength

- **Robust:** the overall absolute-loss priority and supporting rate direction
  remain stable across registered sensitivity checks, and uncertainty is
  narrow enough to support the ordering.
- **Directional:** the overall result points toward one stage, but uncertainty,
  segment coverage, or sensitivity results weaken the ordering.
- **Insufficient:** no stable ordering is supported or required coverage/quality
  checks are incomplete.

These are evidence-quality descriptions, not rate score bands, industry
benchmarks, or business targets. Both stages may have material observed losses.

### Segment breadth operation

H1 uses `SPLIT_PART(category_code, '.', 1)` from each View session's first view.
H2 uses the same entry-assigned category for each VtoC session. Missing/blank
assignment is `unknown`, and `unknown` remains included. A category is eligible
for the primary breadth summary only when it contains at least 1,000
denominator records and at least 1% of the relevant full diagnostic
denominator. Sort eligible categories by denominator descending and include
whole categories until cumulative coverage first reaches at least 75%; never
split a category.

Coverage below 75% is reported as incomplete evidence. If `unknown` exceeds
25%, disclose the limitation and require the first-view price-band sensitivity
before describing segment evidence as robust. Price bands are secondary only:
null price is `unknown`, nonpositive price is `zero_or_invalid`, and positive
prices use the overall eligible population's `quantile_cont` 25/50/75% cut
points, computed once with inclusive upper boundaries.

### H1 — View-to-cart progression weakness

- Question: Does View→Cart account for the larger observed session loss, with
  supporting rate evidence stable across registered checks?
- Primary metric: VtoC rate.
- Companion evidence: `M-LOSS-VTOC`, `M-STAGE-GAP-PP`, transition time,
  first-view segments, and registered sensitivities.
- Boundary: the evidence does not establish motivation, product dislike, or
  intent.

### H2 — Cart-to-purchase progression weakness

- Question: Does Cart→Purchase account for the larger observed session loss,
  with supporting rate evidence stable across registered checks?
- Primary metric: CtoP rate.
- Companion evidence: `M-LOSS-CTOP`, `M-STAGE-GAP-PP`, transition time,
  first-view segments, and registered sensitivities.
- Boundary: the evidence does not establish checkout UI friction; checkout,
  payment, shipping, and inventory events are unavailable.

Post-purchase D1–7 observable session return and the existing user-level cart
recovery definitions remain available for a future Phase 6/8 analysis. They are
not part of H1 or H2 and are not scored alongside the Phase 5 session funnel.

The machine-readable registries are
`reports/phase4/metric_preregistration.csv`,
`reports/phase4/segment_preregistration.csv`, and
`reports/phase4/diagnostic_question_preregistration.csv`. Any change after
Phase 5 outcomes are observed must be versioned and explained.

## Phase 5 handoff

Use `phase4.ordered_steps` as the existing first-later implementation of the
strict subsequence rule. Report the full-month main funnel using
`View sessions → VtoC sessions → VtoCtoP sessions`, plus the separate VtoP
diagnostic. Do not add user-level, cross-session, or journey-classification
analysis. Regime reporting waits until one regime assignment anchor is
explicitly locked. Keep raw versus exact-duplicate sensitivity where event
counts appear, preserve first-view segment coverage, and end with an H1/H2
evidence-strength summary rather than a fixed-threshold score.
