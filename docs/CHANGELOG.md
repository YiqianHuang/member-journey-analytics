# E-commerce Journey Diagnostics — Changelog

This file records methodology and architecture decisions. It is not a results
log.

## 2026-08-12

### Analysis contract file renamed for portfolio readers

- `docs/PROJECT_HANDOFF.md` is renamed to `docs/ANALYSIS_CONTRACT.md`. The
  file remains the binding source for metric definitions, funnel grain, QA
  rules, and claim boundaries; only the public-facing name changes.
- Historical work-stage IDs (3, 4, 5, 9, 10) are kept in folder and script
  names so provenance hashes stay valid. README maps those IDs to the five
  completed stages.

### Fabric report finalized and synchronized to a three-page closeout

- The final Fabric report contains exactly three pages: Executive overview,
  Time & operations, and Segment opportunity.
- The superseded experiment/recommendation page is removed. The report ends at
  session-level loss localization, time-pattern evidence, investigation-target
  prioritization, and the explicit analytical stop boundary.
- The Page 2 consensus change-point table is sorted chronologically by boundary
  date and has no total row. The five displayed dates are October 4, 7, 14, 18,
  and 28.
- Page 3 compares `apparel | Q1` directly with all other sessions across the
  five observed blocks and states that the project does not identify a root
  cause, recoverable volume, or appropriate treatment.
- The repository retains 14 reproducible aggregate CSVs. The deployed
  three-page semantic model uses 13 tables; `fact_recommendation` remains an
  unused evidence-handoff table rather than an active report dependency.

## 2026-08-10

### Project boundary revised to stop before treatment design

- The completed evidence supports session-level funnel loss diagnosis,
  observable time-pattern analysis, and investigation-segment prioritization.
  It does not identify the root cause of the View-to-Cart loss.
- The prior paper experiment, sample-size scenarios, randomization contract,
  and treatment concept are removed from the canonical SQL, notebook, report,
  documentation, and Power BI implementation pack.
- `apparel | Q1` is now named the selected investigation target rather than a
  test target. Its historical association prioritizes discovery; it does not
  justify a specific product change.
- The next actions are product-detail qualitative review, PDP/CTA/size/
  inventory/delivery/error telemetry, and reconciliation with release,
  catalog, campaign, merchandising, inventory, and tracking logs.
- The repository Power BI pack is authoritative. The previously deployed
  Fabric experiment page is superseded and must be refreshed from the current
  14-table pack before presentation.

## 2026-08-03

### Fabric Direct Lake delivery completed

- The 16 modeled aggregate tables are registered as separate Lakehouse `dbo`
  Delta tables and feed the completed Direct Lake semantic model.
- The model retains exactly four active, single-direction relationships; all
  incompatible full-month aggregate tables remain disconnected to protect
  denominators from unsupported slicers.
- The four-page Fabric web report is complete. Displayed-number and visual QA
  reconciled the executive KPIs, daily and block metrics, positive benchmark-gap
  opportunity set, target evidence, experiment sizing, data-quality shares,
  and ordered recommendation/experiment-plan tables to the validated pack.
- The segment-priority visual applies the registered materiality and
  instrumentation filters, excludes unknown category, and displays up to the
  top eight strictly positive benchmark-gap segments. This avoids Power BI Top
  N tie behavior retaining zero-gap rows.
- The Fabric report is the completed delivery artifact. A local `.pbix`, PDF,
  and page screenshots are optional packaging outputs and have not been added
  to the repository.

## 2026-07-28

### Phase 10 Power BI implementation contract prepared

- Phase 10 reuses only validated Phase 5 and Phase 9 aggregate outputs. Its
  builder may reshape them for Power BI but must not query raw events,
  recalculate the canonical funnel independently, or select a new target.
- The Power BI model uses single-direction dimension-to-fact relationships for
  date and observed rate block. Full-month KPI, segment, adjusted-association,
  experiment, and data-quality tables remain disconnected so incompatible
  slicers cannot change their denominators.
- The locked report contains four native-visual pages: Executive overview,
  Time & operations, Segment opportunity, and Experiment & data quality.
  Full-month KPI cards remain fixed; date, block, driver, and MDE controls
  affect only compatible visuals.
- Benchmark-gap sessions, adjusted associations, rate blocks, change points,
  multiplicity results, and experiment sizing retain their Phase 9 caveats in
  page subtitles and callouts.
- The repository delivers modeled CSVs, manifests, a theme, DAX, a build guide,
  a visual specification, and an automated reconciliation check. The primary
  delivery route is Lakehouse Files → separate `dbo` Delta tables → Direct Lake
  semantic model → Fabric web report. The two manifests remain under Files and
  do not enter the model. A local `.pbix` is optional; the Fabric report, PDF,
  and screenshots require web assembly and visual QA.

### Phase 9.1 business-readiness hardening completed

- The full-month-selected `apparel | Q1` target is evaluated in each of the
  five observed rate blocks. It remains below both the block portfolio and
  all-other-session rates in every block. This is explicitly labeled
  post-selection descriptive stability, not independent holdout validation.
- User-cluster sandwich uncertainty is estimated from historical target
  sessions. The observed and planning design effect is 1.008; the planning
  value is floored at 1.0 so clustering can never reduce an
  independent-session experiment bound.
- Direct standardization compares the target with all other View sessions over
  observed rate block, 6-hour UTC band, weekday, and brand completeness. Common
  support covers 100% of View sessions, and the adjusted association remains
  -5.83 percentage points.
- Material brand and product scans now compare every segment with its
  complement and apply Benjamini-Hochberg FDR control within each family.
  Statistical significance is deliberately separated from practical priority.
- A global penalized-binomial daily change-point sensitivity uses a minimum
  three-day segment and 1x, 4x, and 10x session-BIC penalties. October 4, 7,
  14, 18, and 28 survive all policies; October 11 survives the two less
  conservative policies.
- Cluster-adjusted experiment sizing is exported for all three MDE scenarios.
  The +0.50 pp plan increases from 8,550 independent-session observations to
  8,618 historically cluster-adjusted observations, while the 14-complete-day
  minimum remains binding.
- `scripts/phase9_advanced_analysis.py` owns the reproducible advanced layer.
  The executed notebook exports the new aggregate tables, records its SHA-256,
  and passes 14 of 14 Phase 9.1 QA checks.
- The stakeholder artifact is revised as a complete report with the target
  stability comparison, consensus change-point table, adjusted association,
  multiplicity-controlled drill-down, and user-cluster-adjusted sizing.

## 2026-07-27

### Phase 9 business-driver and prospective-test contract locked

- Phase 9 reuses the canonical valid-session ordered VtoC metric. Primary
  driver attributes are assigned at the deterministic first view so segment
  definitions cannot use post-outcome behavior.
- Primary cuts are category, registered H1 price band, brand, product, date,
  UTC hour, and weekday. They are correlated observable descriptors, not
  independent causal effects.
- Material cells are selected from denominator information: category-price
  requires at least 1,000 View sessions and 1% of the denominator; brand
  requires 10,000 View sessions; product requires 5,000 View sessions.
- Benchmark-gap sessions equal eligible sessions multiplied by the positive
  gap between the monthly and segment VtoC rates. This is a prioritization
  quantity, not recoverable volume, uplift, or a forecast.
- The daily entry-mix baseline weights leave-one-day-out category-price cell
  rates by each date's observed entry mix. A full-portfolio leave-one-day-out
  rate is used only for a cell observed on one date so daily denominators
  reconcile exactly.
- Consecutive dates on the same side of the monthly VtoC rate define observed
  rate blocks. These are descriptive operating periods, not named business
  regimes.
- The first well-instrumented category-price test target is selected by the
  largest positive benchmark-gap session quantity. The selection warrants
  discovery and prospective testing, not a historical causal claim.
- The paper A/B uses sticky 50/50 `user_id` randomization, exposure before cart,
  canonical VtoC as primary, user-clustered inference, downstream funnel and
  telemetry guardrails, a predeclared MDE, and a minimum 14-complete-day run.
- Experiment sample sizes are independent-session lower bounds. Final sizing
  must adjust for user clustering, repeat sessions, ramp, exclusions, and
  weekly coverage.
- Phase 9 exports aggregate evidence only. Raw user and session identifiers
  remain inside the ignored DuckDB database.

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
