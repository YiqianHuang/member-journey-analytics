# Project Decisions

## Internal control repository and separate public portfolio

- Date: 2026-07-24
- Status: active
- Source: README.md; explicit user decision on 2026-07-24
- Review after: 2026-08-31

This repository is the detailed internal project control repository. Its README,
roadmap, methodology notes, registries, generated evidence, and handoff
documentation are intentionally comprehensive so the project can be resumed
from Git without depending on scattered local notes.

A separate reader-facing repository will be created for the published
portfolio. That repository will lead with the business problem, findings,
visual evidence, recommendations, and limitations rather than copying the
internal control README. It must attribute REES46 and the original dataset
author, must not redistribute raw data, and must distinguish code licensing
from dataset rights.

## Primary funnel remains provider-session based

- Date: 2026-07-24
- Status: active
- Source: docs/ANALYSIS_CONTRACT.md; README.md; explicit user decision on 2026-07-24
- Review after: 2026-08-31

The primary Phase 5 analysis remains a closed, same-session funnel beginning
with View sessions. Its conversion window is the complete valid
provider-defined `user_session`, and its main sequence permits different
products across steps.

Same-product matching, fixed-duration windows, duplicate removal, and exclusion
of extreme sessions are sensitivity analyses only. They must not silently
replace the primary definition or be selected after comparing which result is
more favorable.

## Phase 5 includes duration and transition-time diagnostics

- Date: 2026-07-24
- Status: active
- Source: reports/phase3/session_summary.csv; explicit user decision on 2026-07-24
- Review after: 2026-08-31

Phase 5 will report the distribution of valid-session duration and the median,
75th percentile, and 90th percentile time from View to qualifying Cart and from
qualifying Cart to Purchase. Means are optional supporting statistics rather
than the primary time summary because duration distributions may be long-tailed.

No arbitrary duration cutoff will be applied to the primary funnel. If a
long-session sensitivity cutoff is needed, it must be selected from the
duration profile and locked before inspecting funnel outcomes.

## Uncertainty supports practical decision bands

- Date: 2026-07-24
- Status: deprecated
- Source: README.md; docs/phase4_event_dictionary_and_hypotheses.md; explicit user decision on 2026-07-24
- Review after: 2026-08-31

Superseded by `Phase 5 uses evidence strength without fixed rate bands`.

Every reported rate will include its numerator, denominator, and point estimate.
Individual conversion proportions will use 95% Wilson intervals when an
interval is useful. Important derived comparisons, such as stage gaps or
segment differences, may use bootstrap intervals clustered by `user_id` so
repeated sessions from the same user are not treated as fully independent.

H1, H2, and H3 classifications remain governed by the preregistered practical
decision bands. Statistical significance alone must not determine a
Consistent, Inconsistent, or Indeterminate classification.

## Phase 5 uses evidence strength without fixed rate bands

- Date: 2026-07-27
- Status: active
- Source: docs/ANALYSIS_CONTRACT.md; docs/CHANGELOG.md; explicit user decision on 2026-07-27
- Review after: 2026-08-31

Phase 5 retains H1 and H2 as diagnostic questions but does not classify them
with fixed conversion-rate thresholds. Each question must be evaluated with
stage numerators and denominators, point estimates, uncertainty, absolute
session losses, transition-time distributions, segment coverage, and registered
sensitivities.

Evidence is summarized as Robust, Directional, or Insufficient according to
whether the stage-priority ordering survives uncertainty and sensitivity
checks. Absolute loss is primary because VtoC and CtoP rates use different
denominators. Post-purchase D1-7 observable return is deferred to a separate
user-level phase and is not H3 in the active Phase 5 framework.

## Segment analysis separates preregistered and exploratory findings

- Date: 2026-07-24
- Status: active
- Source: README.md; reports/phase4/segment_preregistration.csv; explicit user decision on 2026-07-24
- Review after: 2026-08-31

Primary funnel segments use attributes assigned at funnel entry, including the
registered first-view category and price operations. Missing values remain in
an explicit `unknown` segment, and segment coverage must be reported.

Additional segment searches must be labeled exploratory. Overall and segment
results must be shown together so aggregate-versus-segment reversals are
visible. Attributes produced after conversion must not be used to define
conversion segments.

## Anomalous sessions require evidence before exclusion

- Date: 2026-07-24
- Status: active
- Source: docs/phase3_data_quality.md; docs/ANALYSIS_CONTRACT.md; explicit user decision on 2026-07-24
- Review after: 2026-08-31

Sessions associated with multiple distinct users remain invalid under the
canonical session contract. High-event-count, long-duration, duplicate-heavy,
or automation-like sessions are not removed from the primary population solely
because they appear unusual.

Their frequency and population coverage must be profiled first. Any exclusion
must be justified as a data-quality rule or reported as a sensitivity analysis.
If excluding such sessions materially changes the stage-priority interpretation
or H1/H2 evidence strength, the result must be described as
assumption-sensitive and must not be labeled Robust.
