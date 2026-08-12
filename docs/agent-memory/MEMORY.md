# E-commerce Journey Diagnostics — Project Handoff Memory

This file is a durable handoff for future Codex windows.
`docs/PROJECT_HANDOFF.md` and `docs/CHANGELOG.md` control project methodology.
Current source, executed notebooks, reports, and tests take precedence over
memory if they conflict.

## Current project and Git baseline

- Date: 2026-08-12
- Status: completed
- Source: README.md; docs/PROJECT_HANDOFF.md; reports/phase5/run_metadata.csv; explicit user decision
- Review after: 2026-08-31

The repository is `C:\Users\10619\member-journey-analytics`, with private remote
`YiqianHuang/member-journey-analytics`. The default branch is `main`. Always
fetch and start future work from the latest `origin/main`; do not rely on a
memorized commit hash.

Phases 3, 4, 5, 9/9.1, and Phase 10 are complete, including the final Fabric
report. Verify the branch and worktree state before any future task. Do not
commit, push, or merge future changes unless the user explicitly asks. The
completed project stops before root-cause identification or treatment design;
do not recreate removed experiment artifacts.

The completed Phase 5 delivery consolidates original roadmap steps 5–8:
ordered funnel, loss/timing/uncertainty, registered segments, and the H1/H2
evidence summary. Do not start duplicate Phase 6–8 implementations.

## Verified Phase 3 and Phase 4 foundation

- Date: 2026-07-27
- Status: active
- Source: sql/03_profile.sql; notebooks/03_data_profile.ipynb; docs/phase3_data_quality.md; sql/04_event_dictionary_replay.sql; notebooks/04_event_dictionary_replay.ipynb; docs/phase4_event_dictionary_and_hypotheses.md
- Review after: 2026-08-15

The registered October source has 42,448,764 event rows, 3,022,290 users, and
9,244,421 non-null session IDs, covering 2019-10-01 through 2019-10-31 UTC.
Source SHA256 is
`8EBCA1AD741295297368F2CF0315E3F36853A1A11768FB16BABF8C9B83838147`.
The Phase 3 SQL SHA256 recorded by the final Phase 4 run is
`9ECFA2C47589B5A06BDE4DCB197DA60353547E1A4A0DB75D0D7A809327C873D1`;
the Phase 4 SQL SHA256 is
`D380D53CEC98D9DDE168AA4CFFE902ECD28A0D177ED37BB6D1B33C0997575729`.
Re-verify hashes from current files and `phase3.run_metadata` /
`phase4.run_metadata` before building Phase 5.

Only `view`, `cart`, and `purchase` are observed. `remove_from_cart` has zero
rows and must be described as unavailable, not as a 0% removal rate. Purchase
rows are item lines because no order ID exists. Event timestamps have
one-second resolution: strict sequence uses `<`, and events tied within the same
second are not ordered evidence. Exact duplicate rows do not add extra funnel
steps because session funnel reach is binary.

The ignored local DuckDB cache may be reused only when its manifest matches the
current source path, size, SHA256, row count, and cache schema version. Phase 3
and Phase 4 schemas are rebuilt on every formal run. Phase 4 exports contain
sample-local aliases and no raw user/session identifiers.

`phase4.ordered_steps` uses first-later timestamps as a deterministic
implementation of the existential ordered-subsequence rule; it does not define
journey matching. H1 and H2 are diagnostic questions about which same-session
funnel stage should be investigated first, not causal mechanisms. Phase 5
evaluates them with stage rates, absolute losses, uncertainty, transition-time
distributions, segment coverage, and registered sensitivities, then summarizes
evidence as Robust, Directional, or Insufficient. Post-purchase D1–7 observable
return is deferred to a future user-level phase and is not H3 in the active
Phase 5 framework.

## Canonical Phase 5 session-funnel contract

- Date: 2026-07-23
- Status: active
- Source: docs/PROJECT_HANDOFF.md; docs/CHANGELOG.md; explicit user decisions on 2026-07-23
- Review after: 2026-08-15

Phase 5 uses valid sessions as the only analytical unit. A valid session has a
non-null `user_session` associated with exactly one distinct `user_id`. All
funnel events must occur within the same session. User-level funnels,
cross-session matching, and journey classification are outside Phase 5.

The main ordered session funnel has three stages: View sessions, VtoC sessions,
and VtoCtoP sessions. Ordered means that at least one strict-time subsequence
exists: `view_time < cart_time` for VtoC, and
`view_time < cart_time < purchase_time` for VtoCtoP. Intermediate and repeated
events are allowed, tied timestamps are not ordered evidence, and each session
counts at most once per stage.

`VtoC rate = VtoC sessions / View sessions`.
`CtoP rate = VtoCtoP sessions / VtoC sessions`.
`VtoCtoP rate = VtoCtoP sessions / View sessions`.

VtoP sessions require `view_time < purchase_time` without requiring cart.
`VtoP rate = VtoP sessions / View sessions`. VtoP is a separate Phase 5 funnel
diagnostic, not a stage in the `View → Cart → Purchase` funnel and not a
journey classification.

Session composition remains separate from the ordered funnel. The main funnel
uses the existing any-product session sequence; any same-product result must be
labeled as sensitivity. Regime reporting is deferred until one regime anchor
is explicitly locked.

Phase 5 stage metrics locate observed progression loss; they do not establish
causal mechanisms or user intent.

## Executed Phase 5 result

- Date: 2026-07-27
- Status: active
- Source: sql/05_session_funnel.sql; notebooks/05_session_funnel_diagnostics.ipynb; reports/phase5/; docs/phase5_session_funnel_diagnostics.md
- Review after: 2026-08-31

The executed full-month analysis includes 9,244,073 valid sessions and
9,242,305 View sessions. There are 569,872 ordered VtoC sessions, 288,766
ordered VtoCtoP sessions, and 627,921 separate ordered VtoP sessions. VtoC is
6.166% (95% Wilson interval 6.150%–6.181%); CtoP is 50.672% (50.542%–50.802%).
The View-stage loss is 8,672,433 sessions versus 281,106 at the Cart stage.

The result supports H1, View-to-Cart as the diagnostic priority, with Robust
evidence. The priority and lower-rate direction are stable across the four
registered sensitivities and all 31 first-view dates; all 14 Phase 5 QA checks
pass. H1 category coverage is 84.00%; its 31.41% unknown-category share
triggered the registered price-band sensitivity, which reached 75.02% coverage.

The Phase 5 SQL SHA256 is
`11966D4F468F836EB1BC5F3742F218BD7BA6DE05DC45A963B9985BD57B85BC26`.
The bounded stakeholder artifact is
`reports/phase5/report_artifact.json`, generated from reviewed aggregate CSVs
by `scripts/build_phase5_report_artifact.py`. No raw user or session identifiers
are exported.

Any future root-cause extension requires new instrumentation, qualitative
review, or operational logs and is outside the completed project. The Phase 5
result does not prove a causal defect or specific fix.

## Phase 9 diagnostic boundary and current repository conclusion

- Date: 2026-08-10
- Status: active
- Source: docs/PROJECT_HANDOFF.md; docs/CHANGELOG.md; docs/phase9_business_driver_diagnostics.md; reports/phase9/; explicit user decision on 2026-08-10
- Review after: 2026-09-10

Phase 9/9.1 is complete. The project conclusion stops at session-level
funnel-loss diagnosis, observed time-pattern analysis, and observable segment
prioritization. View-to-Cart remains the Robust stage priority. `apparel | Q1`
is the selected investigation target because its low VtoC association is
material and stable, but neither that association nor the available event
fields identify a root cause.

The canonical repository contains no specific treatment, experiment plan,
sample-size scenario, or launch rule. The next valid actions are product-detail
qualitative review; PDP exposure, CTA interaction, size-selection, inventory,
delivery-promise, and error telemetry; and reconciliation with release,
catalog, traffic, campaign, merchandising, inventory, and tracking logs.

Phase 10 was finalized in Fabric on 2026-08-12. The report contains exactly
three pages: `Executive overview`, `Time & operations`, and
`Segment opportunity`. The repository retains 14 reproducible aggregate CSVs;
the deployed semantic model uses 13 tables and does not load the unused
`fact_recommendation` evidence-handoff table. There is no fourth page,
experiment page, treatment recommendation, or A/B-test plan in the active
delivery.
