# Project Playbook — Planning Contracts and Internal Notes

This file preserves the planning, scoping, and operating detail that previously
lived in the repository README. On 2026-08-12 the README was restructured as
the portfolio-facing narrative; nothing here was retired. Precedence order:

1. `docs/ANALYSIS_CONTRACT.md` — the binding analysis contract
2. `docs/CHANGELOG.md` — dated methodology decisions
3. `README.md` — portfolio narrative aligned to the contract
4. This playbook — planning detail, registries, and operating rules

## 1. Why this project / transition from the prior portfolio

### What the Behavioral Health project already proves

Prior repo (frozen — do not edit for this work): `behavioral-health-resource-analysis`.

That case is a strong **healthcare + analytics-engineering** flagship: Fabric medallion, Direct Lake, quality gates, Dev/Test isolation, descriptive stats with explicit non-causal boundaries, and domain narrative (admissions, employment friction, state resource priority).

### What it does not yet prove well enough

Tooling and end-to-end delivery can dominate the story. What general **Data / Product / Growth Analyst** interviews often probe next is weaker there:

- focused **diagnostic questions** that compare observed drop-off patterns
  without inventing unsupported scoring thresholds;
- reconstructing **observed session paths**, not only completion KPIs;
- explicit separation of observed progression metrics from unavailable
  mechanism telemetry;
- decision language for a PM about what evidence to collect next, without
  claiming a root cause or guaranteed lift.

A separate product-analytics style take-home (game / live-ops) made that gap concrete: employers want diagnostic judgment under messy telemetry, not another lakehouse demo.

### Why this project is the next step

| Choice | Reason |
|---|---|
| **Ecommerce event stream (REES46)** | Real `view → cart → purchase` journeys; covers funnel, session replay, segments, return — without inventing a second Fabric stack |
| **Not synthetic-only** | User preference for existing public data; the project stops where the source no longer supports mechanism claims |
| **Not a full Metric Center rebuild** | Borrow the investigation loop only; public data cannot support internal event calendars or company-wide metric governance |
| **Not a second BH/Fabric clone** | Avoid skill overlap; widen target roles beyond healthcare |

### How the two projects sit together in a portfolio

- **Behavioral Health** = domain depth + production-style data platform + statistical caution.
- **E-commerce Journey Diagnostics** = cross-industry product diagnosis + evidence boundaries.

Interview talk track: same person, two proofs — “I can ship trustworthy analytics systems” and “I can diagnose user journeys while stopping where the evidence cannot establish cause.”

## 2. Lessons from the prior project (hard rules)

| # | Lesson | Apply here |
|---|---|---|
| 1 | Tools ≠ diagnosis | Lead with problem → hypotheses → evidence → decisions; stack last |
| 2 | Every claim needs a falsifier | Each diagnostic question states the evidence that would strengthen, weaken, or leave the stage-priority interpretation unresolved |
| 3 | Same outcome, different observed path | Distinguish ordered-cart sessions without purchase from browse-only sessions without inferring motivation |
| 4 | Primary ≠ retention alone | Funnel-step metrics primary; return as secondary / guardrail |
| 5 | Correlation ≠ causation | Observational nomination only; do not define an intervention without mechanism evidence |
| 6 | Prioritize, don’t enumerate | Ship 2–3 levers; state what you sacrifice |
| 7 | Don’t jump to redesign | Diagnose before recommending UI/product changes |
| 8 | Don’t rebuild Fabric | DuckDB/SQL + Power BI unless explicitly requested |

## 3. Dataset operating rules

**“Multi-category” meaning (locked):** refers to the **dataset / store type** (REES46 multi-category ecommerce), i.e. the full analysis population of sessions in scope after optional user sampling — **not** the subset of sessions that touch more than one product category. Cross-category-within-session may be used later as an optional segment, not as the default denominator.

### Download and placement

1. Download **one primary month** for v1 (**locked:** `2019-Oct.csv` / `2019-Oct.csv.gz`). Direct source mirror: `https://data.rees46.com/datasets/marketplace/2019-Oct.csv.gz` (also on Kaggle).
2. Place under `data/raw/` (gitignored; do not commit raw files).
3. Before analysis, record in `data/SOURCE.md`: download date, filename, compressed size, checksum, row/user counts after load, sample rule if any.
4. Expand to a **second month** only if return windows need complete follow-up or one anomaly investigation needs more history (sampled multi-month OK).

### Sampling contract (single rule)

If sampling is required, use **one** deterministic rule only:

```text
CAST(user_id AS BIGINT) % 100 < 10
```

- Engine: document at run time (DuckDB / pandas).
- Do **not** use language-level `hash()` (unstable across engines).
- Log: source rows/users, sample rows/users, date min/max, sample fraction, source checksum.

The executed v1 analysis used the full October month with **no sampling**.

### Censoring (must state in every return analysis)

- **Left censoring:** First event in the window = *first-observed*, not proven first-ever user. Prefer the label **first-observed user**, not “new user.”
- **Right censoring:** Index dates near month-end lack a complete D1–7 window. Restrict D1–7 cohorts to index dates with seven complete follow-up days, or add next-month observation for those users.
- Call the metric **observable return**, not proven habit / long-term retention.

## 4. Additional metric and segmentation contracts

### Remove-from-cart metric

Default denominator: **sessions with ≥1 cart among which ≥1 remove_from_cart** (session-level).
Do not mix with “removes per cart event” without renaming the metric.
The registered October month contains zero `remove_from_cart` rows, so this
metric is **unavailable** for v1 and must not be reported as a 0% removal rate.

### Segmentation assignment

A session can span many products/categories/prices. Default:

- **Session category segment** = category of the **first view** in the session (top-level of `category_code` when present; else `unknown`).
- **Session price band** = quartile of the **first-view** price (nulls → `unknown` band).
- Document row counts before/after assignment; never assign segments using post-purchase-only fields for conversion denominators.

### Segment breadth operation

H1 assigns `SPLIT_PART(category_code, '.', 1)` from each View session's first
view. H2 uses the same entry-assigned category for each VtoC session.
Missing/blank values remain `unknown` and are included. A category is eligible
for the primary breadth summary only when it contains at least 1,000 denominator
records and at least 1% of the relevant full diagnostic denominator. Sort
eligible categories by denominator descending and include whole categories
until cumulative coverage first reaches at least 75%; never split a category.

Coverage below 75% is reported as incomplete evidence rather than converted
into a rate score. If `unknown` exceeds 25%, disclose the limitation and require
the first-view price-band sensitivity before describing segment evidence as
robust. Positive price bands use overall-population `quantile_cont` cut points
at 25/50/75%, computed once with inclusive upper boundaries.

The complete definitions are registered in
`reports/phase4/diagnostic_question_preregistration.csv`,
`reports/phase4/metric_preregistration.csv`, and
`reports/phase4/segment_preregistration.csv`.

### Future post-purchase D1–7 index definition

| Role | Definition |
|---|---|
| **Primary index (`M-RETURN-D1-7`)** | **First-observed `purchase` date** for the user within the registered analysis files (UTC date of earliest purchase event). Eligible only if +7 calendar days of follow-up data exist after that index date. |
| **Secondary index (report separately, do not mix into primary)** | **First-observed `cart` date** (UTC date of earliest cart event), same +7 follow-up rule. Use to see whether return weakness appears before purchase; label clearly as cart-indexed return. |
| **Return event** | Any later `user_session` with `event_time` on calendar day 1..7 after index date (day 0 = index date). Tune only with an explicit note if switching to “session on day 7 only.” |
| **Metric type** | A custom D1–7 return bracket, not exact Day-7 retention and not on-or-after Day-7 retention. |
| **Do not** | Blend purchase-indexed and cart-indexed cohorts into one unlabeled D1–7 number. |

## 5. Metric specification table

Maintain one row per primary/guardrail metric (add rows as metrics are created):

| Metric ID | Name | Business meaning | Formula (num/den/exclusions) | Grain | Source | Time rules | Owner | Version | Dependencies | Limitations |
|---|---|---|---|---|---|---|---|---|---|---|
| M-FUNNEL-VTOC | VtoC rate | View-to-cart progression | VtoC sessions / View sessions | session | fact_events | strict order within one valid session | project | amended | ordered funnel | does not measure motivation or intent |
| M-FUNNEL-CTOP | CtoP rate | Completion gap | VtoCtoP sessions / VtoC sessions | session | fact_events | strict order within one valid session | project | amended | ordered funnel | no checkout steps |
| M-FUNNEL-VTOCTOP | VtoCtoP rate | Full-funnel progression | VtoCtoP sessions / View sessions | session | fact_events | strict order within one valid session | project | amended | ordered funnel | no checkout steps or order ID |
| M-FUNNEL-VTOP | VtoP rate | Cart-optional diagnostic | VtoP sessions / View sessions | session | fact_events | strict View→Purchase order within one valid session | project | amended | separate from main funnel stages | cart not required; not journey classification |
| M-LOSS-VTOC | View-stage session loss | Absolute observed loss before qualifying Cart | View sessions − VtoC sessions | session count | ordered funnel | full October primary result | project | amended | View and VtoC stage counts | descriptive loss, not causal attribution |
| M-LOSS-CTOP | Cart-stage session loss | Absolute observed loss before qualifying Purchase | VtoC sessions − VtoCtoP sessions | session count | ordered funnel | full October primary result | project | amended | VtoC and VtoCtoP stage counts | smaller denominator than M-LOSS-VTOC |
| M-RETURN-D1-7 | Purchase-indexed D1–7 observable session return | Short-horizon observable return after first purchase | users with a later session on calendar day 1..7 after **first-observed purchase** / purchase-indexed users with complete +7d follow-up | user | session summary | purchase index; §4 | project | draft | censoring rules | custom D1–7 bracket, not exact D7 or proven retention; cart-indexed return is secondary only |

## 6. Phased plan (original roadmap)

1. Initialize Git; keep the README as the only project brief.
2. Download and register source file (checksum, counts) — do not commit raw.
3. Profile: schema, dates, nulls, duplicates, event mix, user/session relations, price validity, sequence anomalies.
4. Finalize event dictionary; replay a few sessions.
5. Implement **ordered** funnel per the metric contract.
6. Calculate absolute stage losses, transition-time distributions, and uncertainty.
7. Segments with assignment rules; optional contribution-style comparisons if an anomaly window is studied.
8. H1/H2 evidence summary → Robust / Directional / Insufficient.
9. Evidence-bounded root-cause discovery recommendations — **completed and
   hardened 2026-08-10**.
10. Dashboard / report pages.
11. Run post-purchase return/cohort analysis as a separate user-level phase.
12. Portfolio polish: attribution blurb, screenshots, 90s talk track.

The completed Phase 5 delivery consolidates roadmap steps 5–8 into one
milestone. Do not reopen separate Phase 6–8 implementations.

### Root-cause discovery boundary

The observed event fields locate the weak session transition and prioritize
where to investigate. They do not observe PDP exposure, CTA interaction, size
selection, inventory, delivery promises, product-page errors, or qualitative
customer reasoning. The project therefore stops before defining an
intervention. The next evidence-gathering step is to add or reconcile those
fields, review the selected product-detail experience, and map rate boundaries
to operational logs.

## 7. Investigation scorecard template

| Diagnostic question | Evidence checked | Evidence strength | Priority implication |
|---|---|---|---|
| H1 View-to-cart progression weakness | VtoC count/rate/interval, absolute loss, transition time, segments, sensitivities | Robust / Directional / Insufficient | Prioritize View→Cart investigation only when the ordering is supported |
| H2 Cart-to-purchase progression weakness | CtoP count/rate/interval, absolute loss, transition time, segments, sensitivities | Robust / Directional / Insufficient | Prioritize Cart→Purchase investigation only when the ordering is supported |

Post-purchase D1–7 observable return is reported later as a separate user-level
analysis and is not scored alongside the Phase 5 session funnel.

## 8. Role targeting

| Role family | Use this project for |
|---|---|
| Data Analyst | SQL funnel/cohort, segmentation, storytelling |
| Product / Growth Analyst | Journey diagnosis, diagnostic hypotheses, and evidence boundaries |
| Marketing Analyst | Conversion by category/segment |
| BI Analyst | Decision-tied dashboard |
| Healthcare DA | Secondary — keep BH project as domain proof |

## 9. Rules for future agents

1. Read the README, `docs/ANALYSIS_CONTRACT.md`, and this playbook for project
   context; the analysis contract is binding.
2. Do not invent checkout, payment, or release-log fields that are not in the schema.
3. Do not call first-observed users “new users” without the censoring caveat.
4. Do not modify the Behavioral Health repo unless the user explicitly asks.
5. Prefer clearer falsifiers over more charts.
6. Ask before multi-month full extracts or introducing Fabric.

## 10. Phase completion log

### Phase 3 profile — completed 2026-07-22

- Full-file DuckDB profile: **42,448,764 events**, **3,022,290 users**,
  **9,244,421 sessions**, 2019-10-01 through 2019-10-31 UTC; no sampling.
- Actual event types are `view`, `cart`, and `purchase` only.
  `remove_from_cart` has zero rows, so the removal-rate metric is unavailable
  for this month and must not be interpreted as a zero removal rate.
- `category_code` is missing on 31.8398% of rows and `brand` on 14.4009%; keep
  those rows in explicit `unknown` segments.
- Four large daily shifts occur in cart-session intensity (Oct 4, 7, 14, 28),
  without comparable shifts in purchase-session intensity. Treat time/regime
  sensitivity as required QA before interpreting V→C.
- 53.8997% of purchase sessions have no cart before any purchase; 55.4212% have
  no cart before the first purchase. These are pairwise diagnostics, not the
  Phase 5 funnel; Phase 5 must construct the full qualifying view → cart →
  purchase sequence.
- October-only D1–7 cohorts are fully observable only for index dates through
  **2019-10-24**. Index dates Oct 25–31 require November data or exclusion.
- 30,220 excess exact-identical rows were found (0.071192% of all events);
  28,073 are cart rows (3.02995% of cart events). Binary session-presence funnel
  metrics are preferred; event-count analyses need deduplication sensitivity.
- Full findings: `docs/phase3_data_quality.md`. Reproducible code:
  `notebooks/03_data_profile.ipynb` and `sql/03_profile.sql`.
- `fact_events` cache reuse is allowed only when its stored source path, size,
  SHA256, row count, and cache version match the current file. Phase 3 aggregate
  tables are rebuilt on every run and tagged with the profile SQL SHA256.

### Phase 4 event contract and replay — completed 2026-07-22

- Observed event contract: `view`, `cart`, and `purchase` are available;
  `remove_from_cart` is unavailable and cannot produce a removal rate.
- Timestamps resolve only to seconds; tied events cannot qualify a strict later
  step. Purchase rows are item lines, not identified orders.
- Eight deterministic illustrative replay examples cover clean conversion,
  browse-only, cart abandonment in lower/higher regimes, a purchase session with
  no cart before its first purchase, exact duplicate carts, timestamp ties, and a
  multi-user quality anomaly. The readability filter admits only 2–20 event
  sessions (3–20 for browse/converter); it is not a representative sample of
  long journeys.
- Within a tied second, exports display `view` → `cart` → `purchase` and mark the
  rows `unknown_within_second`; the displayed order is not ordered evidence.
- Replay exports use sample-local aliases and contain no raw user/session IDs.
- H1/H2 are registered as Phase 5 diagnostic questions. Unsupported fixed
  percentage bands have been retired before Phase 5 outcomes; H3 has moved to a
  later, separate post-purchase return phase. Full artifacts:
  `docs/phase4_event_dictionary_and_hypotheses.md`,
  `notebooks/04_event_dictionary_replay.ipynb`, and `reports/phase4/`.

### Phase 5 ordered session funnel — completed 2026-07-27

**Roadmap mapping:** the completed Phase 5 delivery is the consolidated
diagnostic milestone covering original roadmap steps 5–8: ordered funnel,
loss/timing/uncertainty, registered segments, and the H1/H2 evidence summary.

- Valid sessions: 9,244,073; View sessions: 9,242,305.
- VtoC sessions: 569,872; VtoCtoP sessions: 288,766; separate VtoP sessions:
  627,921.
- VtoC rate: 6.166% (95% Wilson interval 6.150%–6.181%).
- CtoP rate: 50.672% (95% Wilson interval 50.542%–50.802%).
- View-stage loss: 8,672,433 sessions; Cart-stage loss: 281,106 sessions.
- H1 category coverage is 84.00%; the 31.41% unknown share triggers the
  registered price-band sensitivity, which reaches 75.02% coverage.
- The H1 priority is Robust across four registered sensitivities and all 31
  first-view dates; all 14 funnel and replay QA checks pass.
- Full artifacts: `docs/phase5_session_funnel_diagnostics.md`,
  `notebooks/05_session_funnel_diagnostics.ipynb`,
  `sql/05_session_funnel.sql`, `reports/phase5/report_artifact.json`, and the
  aggregate CSV evidence in `reports/phase5/`. The artifact is reproducibly
  built by `scripts/build_phase5_report_artifact.py`.

### Phase 9 business-driver diagnostics — completed and hardened 2026-07-28

- The primary 6.166% VtoC rate is evaluated across first-view category, price,
  brand, product, date, UTC hour, and weekday. Driver attributes are fixed at
  first view to avoid post-outcome leakage.
- Five consecutive high/low VtoC blocks remain after leave-one-day-out
  standardization for the observed first-view category-price mix. Block
  residuals range from -2.23 to +1.62 percentage points, so entry mix does not
  explain the time shifts.
- First-view category is unknown for 31.41% of View sessions and brand is
  unknown for 12.97%. These rows form a measurement queue, not a customer
  segment.
- `apparel | Q1` is the first well-instrumented product slice selected for
  discovery: 157,036 View sessions, 1.70% denominator share, 0.44% VtoC, and
  8,999 benchmark-gap session-equivalents. The gap prioritizes investigation;
  it is not expected uplift.
- The slice remains below the all-other-session rate in all five observed
  blocks. Its user-clustered full-month 95% interval is 0.403%–0.468%, and
  direct standardization over rate block, UTC hour band, weekday, and brand
  completeness leaves a -5.83 percentage-point association.
- Formal penalized-binomial sensitivity retains October 4, 7, 14, 18, and 28
  under all three penalty policies. October 18 is an additional operating
  boundary hidden inside the descriptive October 14–27 block.
- Benjamini-Hochberg FDR control is applied to the material brand and product
  scans. Statistical significance is widespread at this sample size, so
  effect size, denominator, instrumentation, and actionability—not p-values
  alone—govern priority.
- The source does not contain the PDP, CTA, size-selection, inventory,
  delivery-promise, error, or qualitative fields needed to distinguish a
  root-cause mechanism. No specific treatment is recommended.
- All 12 Phase 9.1 QA checks pass. Full artifacts:
  `docs/phase9_business_driver_diagnostics.md`,
  `notebooks/09_business_driver_diagnostics.ipynb`,
  `sql/09_business_driver_diagnostics.sql`,
  `scripts/phase9_advanced_analysis.py`,
  `reports/phase9/report_artifact.json`, and the aggregate CSV evidence in
  `reports/phase9/`.

### Phase 10 Power BI delivery — finalized in Fabric 2026-08-12

- `scripts/build_powerbi_pack.py` reshapes only the validated Phase 5 and Phase
  9 aggregate exports into 14 model-ready aggregate tables. It does not query raw
  events or create a second funnel calculation.
- `scripts/check_powerbi_pack.py` verifies source/output hashes, forbids raw
  user and session identifiers, and reconciles daily, rate-block, funnel,
  target, change-point, recommendation, and data-quality totals.
- `powerbi/theme.json`, `powerbi/DAX_MEASURES.md`,
  `powerbi/DASHBOARD_SPEC.md`, and `powerbi/BUILD_GUIDE.md` specify the final
  three-page Fabric Direct Lake / native Power BI report: Executive overview,
  Time & operations, and Segment opportunity.
- The model keeps full-month KPI snapshots disconnected from date and block
  filters, and uses one-way dimension-to-fact relationships for the compatible
  daily and block-grain tables.
- The prepared pack contains aggregate data only. It retains 14 reproducible
  model-ready CSVs; the final three-page semantic model uses 13 tables and does
  not load the unused `fact_recommendation` handoff table.
- The Fabric report is synchronized with the repository specification. The
  superseded experiment page has been removed; there is no Page 4 and no
  treatment or A/B-test recommendation in the final report.

### Immediate next step

The Fabric report and repository specification are synchronized for project
closeout. Any future root-cause work requires new qualitative evidence,
telemetry, or external operating logs and is outside the completed project.
Keep user-level, cross-session, journey-classification, and post-purchase
return analysis in a separate later phase. The five descriptive rate blocks and
five consensus formal change points remain operating baselines, not named
business regimes until external logs establish their meaning.
