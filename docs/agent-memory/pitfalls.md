# Known Pitfalls and Safeguards

## Funnel loss does not identify a causal mechanism

- Date: 2026-07-24
- Status: active
- Source: docs/ANALYSIS_CONTRACT.md; docs/phase4_event_dictionary_and_hypotheses.md
- Review after: 2026-08-31

A weak funnel transition identifies where observed same-session progression is
weaker. It does not establish user motivation, product dislike, checkout
friction, loyalty, or another causal mechanism.

Safeguard: describe H1 and H2 with evidence strength and stage-priority
interpretation, state alternative explanations, keep post-purchase return as a
separate future user-level analysis, and present product or instrumentation
ideas as hypotheses for a future test.

## Session and user denominators must not be mixed

- Date: 2026-07-24
- Status: active
- Source: README.md; docs/ANALYSIS_CONTRACT.md; reports/phase4/metric_preregistration.csv
- Review after: 2026-08-31

Phase 5 funnel rates are session-level measures. Recovery and post-purchase
return measures use one index per user.

Safeguard: show grain, numerator, denominator, eligibility, exclusions, and time
rules beside every metric. Never combine a user-level numerator with a
session-level denominator.

## Tied timestamps are not strict ordering evidence

- Date: 2026-07-24
- Status: active
- Source: docs/phase4_event_dictionary_and_hypotheses.md; sql/04_event_dictionary_replay.sql
- Review after: 2026-08-31

The source has one-second timestamp resolution. Events sharing a timestamp
cannot establish View-before-Cart or Cart-before-Purchase order.

Safeguard: use strict less-than comparisons for funnel qualification and label
any display ordering within a tied second as a presentation convention.

## Provider sessions are not proven customer tasks

- Date: 2026-07-24
- Status: active
- Source: reports/phase3/session_summary.csv; docs/ANALYSIS_CONTRACT.md
- Review after: 2026-08-31

A supplied `user_session` is a telemetry boundary, not proof that every event
belongs to one psychological shopping task. Extremely long or high-volume
sessions may expose sessionization or automation issues.

Safeguard: retain the provider session as the primary contract, profile duration
and event-count tails, and use preregistered sensitivities rather than silently
rewriting the session boundary.

## Percentage drop-off alone can misstate priority

- Date: 2026-07-24
- Status: active
- Source: README.md; docs/phase4_event_dictionary_and_hypotheses.md
- Review after: 2026-08-31

VtoC and CtoP rates have different denominators. The weaker percentage
transition does not necessarily create the largest number of lost sessions.

Safeguard: report stage rates, absolute stage losses, and denominator sizes
together before recommending which stage to prioritize.

## Mean transition time can be distorted by long tails

- Date: 2026-07-24
- Status: active
- Source: reports/phase3/session_summary.csv; explicit user decision on 2026-07-24
- Review after: 2026-08-31

A small number of long sessions can make average duration or average
time-to-convert unrepresentative of the typical converting session.

Safeguard: use the median and selected percentiles as the primary summaries and
show the mean only when it adds useful context.

## Segment exploration can create leakage or cherry-picking

- Date: 2026-07-24
- Status: active
- Source: README.md; reports/phase4/segment_preregistration.csv
- Review after: 2026-08-31

Segments defined by post-outcome information create selection bias. Searching
many categories and reporting only the most extreme results creates a
multiple-comparison and cherry-picking risk. Aggregate and segment patterns may
also reverse direction.

Safeguard: use entry-assigned attributes for primary segments, retain unknown
coverage, label unregistered searches exploratory, and report overall results
beside segment results.

## D1-7 observable return is not Day-7 retention

- Date: 2026-07-24
- Status: active
- Source: README.md; reports/phase4/metric_preregistration.csv
- Review after: 2026-08-31

`M-RETURN-D1-7` counts activity in a different session on any UTC calendar day
from day 1 through day 7. It is not activity specifically on day 7 or on-or-after
day 7, and it does not prove habit or loyalty.

Safeguard: use the full label “purchase-indexed D1-7 observable session return”
and state the day-0 exclusion and complete-follow-up rule.

## Missing telemetry is not a zero-percent behavior rate

- Date: 2026-07-24
- Status: active
- Source: docs/phase3_data_quality.md; reports/phase4/event_type_dictionary.csv
- Review after: 2026-08-31

October has no observed `remove_from_cart` rows. This does not establish that
customers never removed products from carts.

Safeguard: report the behavior as unavailable in the telemetry. Do not calculate
a zero-percent removal rate or use the absence as evidence for H2.

## Sensitivity analysis must not become result shopping

- Date: 2026-07-24
- Status: active
- Source: docs/ANALYSIS_CONTRACT.md; explicit user decision on 2026-07-24
- Review after: 2026-08-31

Trying several reasonable definitions and publishing only the most favorable
one would hide assumption dependence and undermine preregistration.

Safeguard: keep the primary contract fixed, change one assumption at a time,
label every sensitivity, and disclose when the stage-priority interpretation or
evidence strength changes.

## Do not publish the internal control repository as the portfolio narrative

- Date: 2026-07-24
- Status: active
- Source: README.md; explicit user decision on 2026-07-24
- Review after: 2026-08-31

The internal repository is optimized for continuity, detailed methodology, and
recoverability. A hiring reader needs a shorter path through the business
problem, findings, evidence, recommendation, and limitations.

Safeguard: create a separate curated public repository, preserve attribution,
exclude raw data and local identifiers, and link to technical depth only where
it supports the reader-facing story.
