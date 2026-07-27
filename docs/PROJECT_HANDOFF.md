# E-commerce Journey Diagnostics — Project Handoff

- Status: Active project contract
- Last updated: 2026-07-27
- Current focus: Phase 5 session composition and ordered session funnel

This file is the highest-priority project contract. `docs/CHANGELOG.md` records
dated decisions. README, Phase documents, registries, notebooks, and project
memory must use the same definitions.

## Analysis contract

The analytical unit is the valid session.

A valid session:

1. has a non-null `user_session`; and
2. maps to exactly one distinct `user_id`.

One user may contribute multiple sessions, but every session remains a separate
observation. Phase 5 does not use a user-level funnel, user-lifetime
conversion, cross-session event matching, cross-session journey construction,
or user-level aggregation and claims.

The conversion window is the entire session. Events from different sessions
must never be combined into one funnel path.

## Main ordered session funnel

The main funnel is ordered, same-session, and count-once:

```text
View sessions → VtoC sessions → VtoCtoP sessions
```

Ordered means that at least one strict-time subsequence exists:

```text
VtoC:    view_time < cart_time
VtoCtoP: view_time < cart_time < purchase_time
```

Intermediate and repeated events are allowed. Events tied at the same timestamp
are not ordered evidence. Each session contributes at most once to each stage.

Stage definitions:

- **View sessions:** valid sessions containing at least one view event.
- **VtoC sessions:** valid sessions containing at least one strict-time
  `View → Cart` subsequence.
- **VtoCtoP sessions:** valid sessions containing at least one strict-time
  `View → Cart → Purchase` subsequence.

Rates:

```text
VtoC rate    = VtoC sessions / View sessions
CtoP rate    = VtoCtoP sessions / VtoC sessions
VtoCtoP rate = VtoCtoP sessions / View sessions
```

The main sequence is any-product within the session. Its View, Cart, and
Purchase events do not need the same `product_id`. A same-product result may be
reported only as a clearly labeled sensitivity analysis.

## Separate VtoP diagnostic

**VtoP sessions** are valid sessions containing at least one strict-time
`View → Purchase` subsequence. Cart is not required.

```text
VtoP rate = VtoP sessions / View sessions
```

VtoP is part of Phase 5 funnel analysis, but it is not a stage in the main
`View → Cart → Purchase` funnel. It must be displayed separately and must not
be expanded into journey categories during Phase 5.

## Session composition

Session composition is separate from the ordered funnel. It may report:

- All valid sessions
- View sessions
- Any-cart sessions
- Any-purchase sessions

Each composition count is session-level and count-once. Event presence in
session composition does not imply ordered funnel progression.

## Funnel and journey separation

The funnel asks whether a session contains a specified ordered subsequence.
Journey classification asks how an observed purchase path was structured.

Funnel stage progression identifies where observed loss occurs. It does not
identify user motivation, checkout friction, or another causal mechanism.

Journey classification is not part of Phase 5. First-purchase anchors,
earliest-match rules, cart or purchase reuse, mutually exclusive path
categories, journey trees, and terms such as `Purchase Without Observed Cart`,
`Later CtoP`, and `No CtoP` remain deferred.

## Phase 5 diagnostic questions

Phase 5 retains two historical identifiers as diagnostic questions:

- **H1:** Does View→Cart account for the larger observed session loss, with
  supporting rate evidence stable across registered checks?
- **H2:** Does Cart→Purchase account for the larger observed session loss, with
  supporting rate evidence stable across registered checks?

H1 and H2 are not scored with fixed conversion-rate thresholds. Every answer
must report the underlying stage counts, numerator, denominator, point
estimate, 95% Wilson interval where useful, absolute session loss, transition
time distribution, segment coverage, and registered sensitivity results.

The absolute loss metrics are:

```text
View-stage session loss = View sessions - VtoC sessions
Cart-stage session loss = VtoC sessions - VtoCtoP sessions
```

`CtoP rate - VtoC rate` may be reported as descriptive percentage-point
context, but it must not determine priority by itself because the rates use
different denominators.

Evidence strength is summarized as:

- **Robust:** the overall absolute-loss priority and supporting rate direction
  remain stable across registered sensitivity checks, and uncertainty is
  narrow enough to support the ordering;
- **Directional:** the overall result points toward one stage, but uncertainty,
  segment coverage, or sensitivity results weaken the ordering; or
- **Insufficient:** the evidence does not support a stable ordering or required
  coverage/quality checks are incomplete.

These labels describe evidence quality, not business targets or industry
benchmarks. Both stages may have material losses even when one is prioritized
for investigation.

Post-purchase D1–7 observable session return is deferred to a later, separate
user-level phase. It is not H3 in the active Phase 5 framework and must not be
scored alongside the session funnel.

## Terminology contract

Use exactly these reader-facing names:

```text
View sessions
VtoC sessions
VtoCtoP sessions
VtoP sessions
VtoC rate
CtoP rate
VtoCtoP rate
VtoP rate
```

Do not add a `qualified` suffix or alternate transition notation. Do not
introduce aliases such as ordered purchase, standard purchase, Cart-stage
sessions, or Purchase-stage sessions for these populations.

Use `Purchase Without Observed Cart` only in a later, separately specified
journey analysis. Do not use `Direct Purchase`, `Buy Now`, `Instant Purchase`,
or `Cart Skipping` as equivalent analytical labels.

## QA contract

At minimum verify:

```text
All valid sessions ≥ View sessions
View sessions ≥ VtoC sessions
VtoC sessions ≥ VtoCtoP sessions
View sessions ≥ VtoP sessions
VtoP sessions ≥ VtoCtoP sessions
```

Also verify Boolean/count-once stage flags, strict handling of tied timestamps,
multi-user and null-session exclusions, exact numerator/denominator
reconstruction, no join multiplication, and clear separation of any-product
main results from same-product sensitivity.

## Regime reporting

The regime assignment anchor is not locked. Full-month Phase 5 funnel work may
proceed without regime results. If regime reporting is later included, one
anchor must be explicitly chosen, justified, applied consistently, and tested
for exact reconciliation.

## Phase 5 execution boundary

Phase 5 should:

1. validate the session population and exclusions;
2. produce session-composition counts;
3. implement the main ordered session funnel;
4. calculate VtoC, CtoP, VtoCtoP, and the separate VtoP diagnostic;
5. report both absolute stage losses, transition-time distributions,
   uncertainty, segment coverage, and registered sensitivities;
6. summarize H1/H2 evidence strength without fixed percentage thresholds;
7. run funnel QA and sample-path validation; and
8. document methodology and results.

Phase 5 must not produce user-level or cross-session analysis, journey
classification, post-purchase return analysis, fixed-threshold diagnostic
scores, causal claims, or validated PM recommendations.
