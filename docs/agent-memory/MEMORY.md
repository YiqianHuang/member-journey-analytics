# E-commerce Journey Diagnostics — Project Handoff Memory

This file is a durable handoff for future Codex windows.
`docs/PROJECT_HANDOFF.md` and `docs/CHANGELOG.md` control project methodology.
Current source, executed notebooks, reports, and tests take precedence over
memory if they conflict.

## Current project and Git baseline

- Date: 2026-07-27
- Status: active
- Source: README.md; git commit 65ca27b; merged GitHub PR #3; explicit user decision
- Review after: 2026-08-31

The repository is `C:\Users\10619\member-journey-analytics`, with private remote
`YiqianHuang/member-journey-analytics`. The default branch is `main`. Commit
`65ca27b` (`Simplify Phase 5 diagnostic framework`) was merged through PR #3;
`origin/main` points to merge commit `6df0f24`.

Phase 3 and Phase 4 are complete. Phase 5 has not been formally implemented.
Before new implementation, sync from `origin/main` and verify the branch and
worktree state. Do not commit, push, or merge future changes unless the user
explicitly asks.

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
