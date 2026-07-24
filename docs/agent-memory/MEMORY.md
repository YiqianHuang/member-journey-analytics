# E-commerce Journey Diagnostics — Project Handoff Memory

This file is a durable handoff for future Codex windows.
`docs/PROJECT_HANDOFF.md` and `docs/CHANGELOG.md` control project methodology.
Current source, executed notebooks, reports, and tests take precedence over
memory if they conflict.

## Current project and Git baseline

- Date: 2026-07-23
- Status: active
- Source: README.md; git commit a427aa0; explicit user request
- Review after: 2026-08-15

The repository is `C:\Users\10619\member-journey-analytics`, with private remote
`YiqianHuang/member-journey-analytics`. The default branch is `main`. At handoff,
`HEAD`, `origin/main`, and `origin/HEAD` all point to commit `a427aa0`
(`Complete Phase 4 event replay and mechanism preregistration`), and the
worktree was clean before this memory file was created. Phase 3 and Phase 4 are
complete and pushed. Phase 5 has not been formally implemented. Do not commit
or push future changes unless the user explicitly asks.

The roadmap remains:

- Phase 5: session composition, the ordered session funnel, and the separate
  cart-optional VtoP diagnostic. No user-level, cross-session, or journey
  classification work belongs in Phase 5.
- Phase 6: purchase-indexed primary D1–7 observable session return
  (`M-RETURN-D1-7`); cart-indexed D1–7 return reported separately; enforce
  right-censoring through 2019-10-24.
- Phase 7: first-view category and price-band segmentation.
- Phase 8: H1/H2/H3 Consistent / Inconsistent / Indeterminate diagnostic
  scorecard. The bands are case-study decision rules, not industry benchmarks
  or causal tests.
- Phase 9 onward: PM experiment proposal, dashboard/report, portfolio polish.

## Verified Phase 3 and Phase 4 foundation

- Date: 2026-07-23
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
`90617FEA15C415E71846792B649B3E5CD4FF270A8429C7032E02B3408656E466`.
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
journey matching. H1 is view-to-cart progression weakness, H2 is
cart-to-purchase progression weakness, and H3 is post-purchase D1–7 observable
session-return weakness. These are preregistered diagnostic hypotheses, not
causal mechanisms. Segments are evidence for H1/H3, while H3's primary metric
remains `M-RETURN-D1-7`.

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

## User-approved Phase 5 scope

- Date: 2026-07-23
- Status: deprecated
- Source: docs/PROJECT_HANDOFF.md; docs/CHANGELOG.md; explicit user decisions on 2026-07-23
- Review after: 2026-07-23

Superseded by “Canonical Phase 5 session-funnel contract.” Do not use this
entry for implementation or metric interpretation.

## Recommended Phase 5 operational definitions pending final lock

- Date: 2026-07-23
- Status: deprecated
- Source: docs/PROJECT_HANDOFF.md; docs/CHANGELOG.md; explicit user decisions on 2026-07-23
- Review after: 2026-07-23

Superseded by “Canonical Phase 5 session-funnel contract.” Do not use this
entry for implementation or metric interpretation.

## Phase 5 preflight evidence — not formal results

- Date: 2026-07-23
- Status: deprecated
- Source: docs/PROJECT_HANDOFF.md; docs/CHANGELOG.md; explicit user decisions on 2026-07-23
- Review after: 2026-07-23

Superseded by “Canonical Phase 5 session-funnel contract.” Historical spot
checks are not formal Phase 5 results and must not control implementation.

## Phase 5 implementation and validation handoff

- Date: 2026-07-23
- Status: deprecated
- Source: docs/PROJECT_HANDOFF.md; docs/CHANGELOG.md; explicit user decisions on 2026-07-23
- Review after: 2026-07-23

Superseded by “Canonical Phase 5 session-funnel contract.” Do not use this
entry for implementation or metric interpretation.
