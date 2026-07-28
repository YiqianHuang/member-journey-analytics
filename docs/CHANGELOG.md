# E-commerce Journey Diagnostics — Changelog

This file records methodology and architecture decisions. It is not a results
log.

## 2026-07-27

### Phase 5 execution implementation locked

- The primary full-month funnel reuses the verified
  `phase4.ordered_steps` existential first-later implementation and adds the
  separate strict-time VtoP diagnostic.
- First-view category and price attributes use a deterministic event-time and
  attribute tie-break for reproducible segment assignment. The tie-break does
  not establish within-second event order.
- Registered sensitivity rows include same-product matching, exact-identical
  row removal, and exclusion above the pre-outcome valid-session P99 thresholds
  for duration and event count. None replaces the full-session primary result.
- Daily stability uses first-view date as QA only. It is not regime reporting;
  the regime anchor remains unlocked.
- Phase 5 exports aggregate evidence only. Raw session and user identifiers
  remain inside the ignored DuckDB database.
- The stakeholder report is a reproducible, bounded manifest/snapshot artifact
  generated from the reviewed aggregate CSV outputs. It contains no raw
  session or user identifiers and does not introduce a separate analytical
  calculation path.

### Phase 5 diagnostic framework simplified

- H1 and H2 remain as historical identifiers, but they are now diagnostic
  questions about which same-session funnel stage should be investigated first.
- The preregistered `Consistent`, `Inconsistent`, and `Indeterminate`
  percentage bands are retired before Phase 5 outcomes are calculated. They
  lacked a historical baseline, business target, cost-based decision anchor, or
  comparable external benchmark.
- Phase 5 will report rate numerators and denominators, point estimates, 95%
  Wilson intervals where useful, absolute session losses, transition-time
  distributions, segment coverage, and registered sensitivity results.
- Evidence is summarized as `Robust`, `Directional`, or `Insufficient` based on
  whether the stage-priority ordering survives uncertainty and sensitivity
  checks. These are evidence-quality labels, not numeric scores.
- Absolute loss is primary for prioritization because VtoC and CtoP rates have
  different denominators. The percentage-point stage gap remains descriptive
  context only.
- `M-LOSS-VTOC` and `M-LOSS-CTOP` are added for the two absolute stage-loss
  counts.
- Post-purchase D1–7 observable session return is moved to a later, separate
  user-level phase. H3 and its segment classification are removed from the
  active Phase 5 diagnostic framework.
- D1–7 cart recovery, recovery-adjusted completion, and
  `M-RETURN-D1-7` remain documented as future metrics, not Phase 5 evidence for
  H1 or H2.

## 2026-07-23

### Analysis unit locked to valid session

- The analytical unit is the session.
- A valid session has a non-null `user_session` and exactly one distinct
  `user_id`.
- A user may contribute multiple sessions, but Phase 5 does not aggregate or
  interpret them at user level.

### Cross-session matching removed from Phase 5

- Funnel paths must be completed within one session.
- Events from different sessions are never joined into a Phase 5 conversion
  path.
- The conversion window is the entire session.

### Main funnel locked to ordered, same-session, count-once logic

The main session funnel is:

```text
View sessions → VtoC sessions → VtoCtoP sessions
```

A session reaches a stage when at least one required strict-time subsequence
exists. Intermediate and repeated events are allowed. Each session contributes
at most once to each stage. Events tied at one timestamp are not ordered
evidence.

### Phase 5 funnel terminology finalized

The canonical formulas are:

```text
VtoC rate    = VtoC sessions / View sessions
CtoP rate    = VtoCtoP sessions / VtoC sessions
VtoCtoP rate = VtoCtoP sessions / View sessions
VtoP rate    = VtoP sessions / View sessions
```

Legacy `V2C`, `C2P`, and `V2C2P` notation is retired from active project files.
Do not add a `qualified` suffix or reader-facing aliases for these populations.

### VtoP kept separate from the main funnel

VtoP sessions require a strict-time `View → Purchase` subsequence without
requiring cart. VtoP is a Phase 5 diagnostic but is not a stage in the main
`View → Cart → Purchase` funnel.

### Funnel and journey classification separated

Funnel analysis measures whether a specified ordered subsequence exists.
Journey classification later explains observed purchase-path structure.
Journey matching, first-purchase anchors, event reuse, path categories, and
journey diagrams are deferred and must not be embedded in Phase 5.

### Main product-matching rule confirmed

The existing Phase 4 implementation uses an any-product sequence within the
session. Same-product analysis may be reported only as a sensitivity and must
not silently replace the main funnel.

### Observation-safe language retained

`Purchase Without Observed Cart` is reserved for a later, separately specified
journey analysis. It must not be treated as equivalent to `Direct Purchase`,
`Buy Now`, `Instant Purchase`, or `Cart Skipping`.

### Phase 4 amendment required

Phase 4 documentation and machine-readable registries must reflect:

- session-level analytical scope;
- entire-session conversion window;
- no cross-session matching;
- any qualifying ordered subsequence with intermediate events allowed;
- count once per session;
- the finalized funnel names and formulas;
- separation of VtoP from the main funnel;
- separation of funnel methodology from journey classification; and
- any-product main analysis versus same-product sensitivity.

Existing H1/H2/H3 thresholds must not be changed based on Phase 5 preflight
figures or outcomes.

### Regime anchor remains open

No Phase 5 regime assignment anchor is locked. Full-month funnel work may
proceed. Any later regime result must select and justify one anchor and pass
exact reconciliation.

### Diagnostic terminology and return metric corrected

- The reader-facing project title is `E-commerce Journey Diagnostics`.
  The local directory and remote repository slug remain unchanged.
- The former M1/M2/M3 "mechanisms" are now H1/H2/H3 preregistered diagnostic
  hypotheses. They describe observable patterns and investigation priorities;
  they are not causal mechanisms.
- The classification labels are `Consistent`, `Inconsistent`, and
  `Indeterminate`.
- The numerical decision bands remain unchanged. They are case-study decision
  rules, not industry benchmarks, business targets, or causal tests.
- `M-RETURN-D7` is replaced by `M-RETURN-D1-7`, named
  `Purchase-indexed D1-7 observable session return`. Its numerator is return on
  any UTC calendar day 1 through 7, so it is a custom D1-7 bracket rather than
  exact Day-7 or on-or-after Day-7 retention.
- `M-STAGE-GAP-PP` remains a conditional-rate diagnostic. It may identify the
  weaker observed transition, but it must not be labeled a dominant mechanism;
  final prioritization must also report absolute session losses because the
  transition rates have different denominators.
