# E-commerce Journey Diagnostics

Diagnostic portfolio project using **real ecommerce event data**: locate observed
conversion drop-offs, answer two **preregistered diagnostic questions** with
rates, absolute losses, uncertainty, and sensitivity checks, and produce
**evidence-bounded** PM recommendations (paper A/B only).

**Scope statement (Metric Center):** This project borrows the Metric Center *investigation loop* (detect → hypothesize → slice → validate). It does **not** implement a company-wide metric observability platform. The public dataset has no internal release, experiment, incident, or config logs, so event-calendar attribution is out of scope.

---

## 0. Why this project / transition from the prior portfolio

### What the Behavioral Health project already proves

Prior repo (frozen — do not edit for this work): `behavioral-health-resource-analysis`.

That case is a strong **healthcare + analytics-engineering** flagship: Fabric medallion, Direct Lake, quality gates, Dev/Test isolation, descriptive stats with explicit non-causal boundaries, and domain narrative (admissions, employment friction, state resource priority).

### What it does not yet prove well enough

Tooling and end-to-end delivery can dominate the story. What general **Data / Product / Growth Analyst** interviews often probe next is weaker there:

- focused **diagnostic questions** that compare observed drop-off patterns
  without inventing unsupported scoring thresholds;
- reconstructing **observed session paths**, not only completion KPIs;
- **primary vs guardrail** metrics and paper experimentation literacy;
- decision language for a PM (“what to test next”), without claiming guaranteed lift.

A separate product-analytics style take-home (game / live-ops) made that gap concrete: employers want diagnostic judgment under messy telemetry, not another lakehouse demo.

### Why this project is the next step

| Choice | Reason |
|---|---|
| **Ecommerce event stream (REES46)** | Real `view → cart → purchase` journeys; covers funnel, session replay, segments, return — without inventing a second Fabric stack |
| **Not synthetic-only** | User preference for existing public data; paper A/B is enough (no live experiment required) |
| **Not a full Metric Center rebuild** | Borrow the investigation loop only; public data cannot support internal event calendars or company-wide metric governance |
| **Not a second BH/Fabric clone** | Avoid skill overlap; widen target roles beyond healthcare |

### How the two projects sit together in a portfolio

- **Behavioral Health** = domain depth + production-style data platform + statistical caution.
- **E-commerce Journey Diagnostics** = cross-industry product diagnosis + hypothesis testing + decision boundaries.

Interview talk track: same person, two proofs — “I can ship trustworthy analytics systems” and “I can diagnose user journeys and recommend the next test without overclaiming causality.”

---

## 1. Lessons from the prior project (hard rules)

| # | Lesson | Apply here |
|---|---|---|
| 1 | Tools ≠ diagnosis | Lead with problem → hypotheses → evidence → decisions; stack last |
| 2 | Every claim needs a falsifier | Each diagnostic question states the evidence that would strengthen, weaken, or leave the stage-priority interpretation unresolved |
| 3 | Same outcome, different observed path | Distinguish ordered-cart sessions without purchase from browse-only sessions without inferring motivation |
| 4 | Primary ≠ retention alone | Funnel-step metrics primary; return as secondary / guardrail |
| 5 | Correlation ≠ causation | Observational nomination only; A/B is paper design |
| 6 | Prioritize, don’t enumerate | Ship 2–3 levers; state what you sacrifice |
| 7 | Don’t jump to redesign | Diagnose before recommending UI/product changes |
| 8 | Don’t rebuild Fabric | DuckDB/SQL + Power BI unless explicitly requested |

---

## 2. Objectives and acceptance checklist

### Business question (locked)

> In the REES46 multi-category ecommerce event log, where is observed
> same-session progression weakest between view, cart, and purchase; how stable
> is that stage-priority interpretation across uncertainty, segments, and
> sensitivity checks; and which product or instrumentation hypothesis should be
> tested next?

**“Multi-category” meaning (locked):** refers to the **dataset / store type** (REES46 multi-category ecommerce), i.e. the full analysis population of sessions in scope after optional user sampling — **not** the subset of sessions that touch more than one product category. Cross-category-within-session may be used later as an optional segment, not as the default denominator.

### Must ship

1. Locked business question (above).
2. Exactly **two** preregistered Phase 5 diagnostic questions, each with a
   primary rate, absolute session-loss metric, eligible population, required
   evidence, limitations, and evidence-strength interpretation.
3. Event dictionary + ability to replay deterministic illustrative user/session journeys.
4. Analyses: **ordered** session funnel + absolute stage losses + transition
   time + ≥1 segmentation cut with unambiguous assignment rules. Post-purchase
   return/cohort analysis is a later, separate user-level phase.
5. PM decision section: what to test, primary metric, guardrails, launch / iterate / kill criteria (paper A/B).
6. Boundary statement: observational limits, censoring, schema gaps (no checkout-step events).
7. README narrative ~60% diagnosis/decisions, ~40% methods/tools.
8. Decision-supporting dashboard or report pages (after claims are stable).
9. **Metric specification table** for every primary and guardrail metric (see §6).

### Non-goals

- Full Metric Center (governance platform, automated alerts fleet, internal event calendar)
- Gaming / AdMob / Meta incrementality depth
- Claiming “change X and retention will rise”
- Loading all ~285M events without sampling
- ML churn model as the centerpiece
- Revising the Behavioral Health repo

---

## 3. Dataset

| Field | Value |
|---|---|
| Name | eCommerce behavior data from multi category store |
| URL | https://www.kaggle.com/datasets/mkechinov/ecommerce-behavior-data-from-multi-category-store |
| Provider | REES46 / Open CDP ([datasets page](https://rees46.com/en/datasets)) |
| Grain | One row = one event |
| Columns | `event_time`, `event_type`, `product_id`, `category_id`, `category_code`, `brand`, `price`, `user_id`, `user_session` |
| Event types | `view`, `cart`, `remove_from_cart`, `purchase` |

### Download and placement

1. Download **one primary month** for v1 (**locked:** `2019-Oct.csv` / `2019-Oct.csv.gz`). Direct source mirror: `https://data.rees46.com/datasets/marketplace/2019-Oct.csv.gz` (also on Kaggle).
2. Place under `data/raw/` (gitignored; do not commit raw files).
3. Before analysis, record in this README or `data/SOURCE.md` (create when downloaded): download date, filename, compressed size, checksum, row/user counts after load, sample rule if any.
4. Expand to a **second month** only if return windows need complete follow-up or one anomaly investigation needs more history (sampled multi-month OK).

### Sampling contract (single rule)

If sampling is required, use **one** deterministic rule only:

```text
CAST(user_id AS BIGINT) % 100 < 10
```

- Engine: document at run time (DuckDB / pandas).
- Do **not** use language-level `hash()` (unstable across engines).
- Log: source rows/users, sample rows/users, date min/max, sample fraction, source checksum.

### Censoring (must state in every return analysis)

- **Left censoring:** First event in the window = *first-observed*, not proven first-ever user. Prefer the label **first-observed user**, not “new user.”
- **Right censoring:** Index dates near month-end lack a complete D1–7 window. Restrict D1–7 cohorts to index dates with seven complete follow-up days, or add next-month observation for those users.
- Call the metric **observable return**, not proven habit / long-term retention.

---

## 4. Phase 5 diagnostic questions (preregistered and evaluated)

The H1/H2 identifiers are retained for continuity, but they now represent
diagnostic questions rather than threshold-scored hypotheses.

| ID | Diagnostic question | Primary evidence | Not automatically claiming |
|---|---|---|---|
| **H1** | Does View→Cart account for the larger observed session loss, with supporting rate evidence stable across registered checks? | VtoC numerator, denominator, rate, 95% Wilson interval, `View sessions − VtoC sessions`, transition time, segments, and sensitivities | User motivation, product dislike, or low intent |
| **H2** | Does Cart→Purchase account for the larger observed session loss, with supporting rate evidence stable across registered checks? | CtoP numerator, denominator, rate, 95% Wilson interval, `VtoC sessions − VtoCtoP sessions`, transition time, segments, and sensitivities | Checkout UI friction; the schema has no checkout-start, payment, shipping, or inventory events |

No fixed conversion-rate threshold determines either answer. The full-month
result must report:

- the numerator, denominator, point estimate, and 95% Wilson interval for each rate;
- the absolute session loss at each stage;
- median, 75th-percentile, and 90th-percentile transition time;
- segment coverage, including `unknown`; and
- registered sensitivity results, including same-product matching and relevant
  duplicate/session-tail checks. Regime results remain optional until one
  assignment anchor is locked.

Because VtoC and CtoP use different denominators, their rate difference is
descriptive context rather than a standalone priority score. Absolute loss is
the primary stage-priority quantity.

### Evidence-strength interpretation

| Evidence strength | Interpretation |
|---|---|
| **Robust** | The overall absolute-loss priority and supporting rate direction remain stable across the registered sensitivity checks, and uncertainty is narrow enough to support the ordering. |
| **Directional** | The overall result points toward one stage, but uncertainty, segment coverage, or sensitivity results weaken the ordering. |
| **Insufficient** | The evidence does not support a stable stage ordering or required coverage/quality checks are incomplete. |

These labels summarize evidence quality; they are not percentage score bands,
industry benchmarks, or business targets. H1 and H2 may both show material
losses even when one stage is prioritized for investigation.

**Executed result:** Phase 5 supports **H1** with **Robust** evidence. The
View-to-Cart stage loses 8,672,433 observed sessions versus 281,106 at
Cart-to-Purchase. VtoC is 6.166% and CtoP is 50.672%. The priority remains
View-to-Cart across same-product, exact-duplicate, duration-tail, and
event-count-tail checks. This locates observed loss; it does not identify a
causal mechanism.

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

---

## 5. Metric / data contract (lock before funnel SQL)

### 5.1 Ordered session funnel

The canonical contract is `docs/PROJECT_HANDOFF.md`; dated amendments are in
`docs/CHANGELOG.md`.

| Decision | Locked default (change only with explicit note) |
|---|---|
| Primary grain | **Valid session**: non-null `user_session` mapped to exactly one distinct `user_id` |
| Main stages | `View sessions → VtoC sessions → VtoCtoP sessions` |
| Order | At least one strict-time `View → Cart → Purchase` subsequence exists within the same session |
| Intermediate events | Allowed; funnel steps do not need to be adjacent |
| Repeated events | Allowed; each session contributes at most once to each stage |
| Timestamp ties | Equal timestamps are not ordered evidence |
| Later-session purchase | Never credited to an earlier session in Phase 5 |
| Multiple `purchase` rows | Treat as item lines; session “purchased” = ≥1 purchase event (order ID unknown) |
| Null / changing session IDs | Drop or isolate null `user_session`; document count |
| Conversion window | Entire valid session |
| Product matching | Any-product main sequence; same-product may appear only as a labeled sensitivity |

Checking “session contains view and cart and purchase as a set” is **not** an ordered funnel.

Stage counts and rates:

```text
View sessions   = valid sessions with at least one view
VtoC sessions   = valid sessions with at least one view_time < cart_time
VtoCtoP sessions = valid sessions with at least one
                   view_time < cart_time < purchase_time

VtoC rate    = VtoC sessions / View sessions
CtoP rate    = VtoCtoP sessions / VtoC sessions
VtoCtoP rate = VtoCtoP sessions / View sessions
```

`VtoP sessions` contain at least one strict-time `View → Purchase` subsequence,
without requiring cart:

```text
VtoP rate = VtoP sessions / View sessions
```

VtoP is displayed separately. It is not a stage in the main three-stage funnel
and does not introduce journey classification into Phase 5.

These are scoped stage-progression measures, not causal mechanisms or a
complete customer-journey model.

### 5.2 Remove-from-cart metric

Default denominator: **sessions with ≥1 cart among which ≥1 remove_from_cart** (session-level).  
Do not mix with “removes per cart event” without renaming the metric.

### 5.3 Segmentation assignment

A session can span many products/categories/prices. Default:

- **Session category segment** = category of the **first view** in the session (top-level of `category_code` when present; else `unknown`).
- **Session price band** = quartile of the **first-view** price (nulls → `unknown` band).
- Document row counts before/after assignment; never assign segments using post-purchase-only fields for conversion denominators.

### 5.4 Future post-purchase D1–7 index definition

| Role | Definition |
|---|---|
| **Primary index (`M-RETURN-D1-7`)** | **First-observed `purchase` date** for the user within the registered analysis files (UTC date of earliest purchase event). Eligible only if +7 calendar days of follow-up data exist after that index date. |
| **Secondary index (report separately, do not mix into primary)** | **First-observed `cart` date** (UTC date of earliest cart event), same +7 follow-up rule. Use to see whether return weakness appears before purchase; label clearly as cart-indexed return. |
| **Return event** | Any later `user_session` with `event_time` on calendar day 1..7 after index date (day 0 = index date). Tune only with an explicit note if switching to “session on day 7 only.” |
| **Metric type** | A custom D1–7 return bracket, not exact Day-7 retention and not on-or-after Day-7 retention. |
| **Do not** | Blend purchase-indexed and cart-indexed cohorts into one unlabeled D1–7 number. |

---

## 6. Metric specification table (fill during build)

Maintain one row per primary/guardrail metric (add rows as metrics are created):

| Metric ID | Name | Business meaning | Formula (num/den/exclusions) | Grain | Source | Time rules | Owner | Version | Dependencies | Limitations |
|---|---|---|---|---|---|---|---|---|---|---|
| M-FUNNEL-VTOC | VtoC rate | View-to-cart progression | VtoC sessions / View sessions | session | fact_events | strict order within one valid session | project | amended | ordered funnel | does not measure motivation or intent |
| M-FUNNEL-CTOP | CtoP rate | Completion gap | VtoCtoP sessions / VtoC sessions | session | fact_events | strict order within one valid session | project | amended | ordered funnel | no checkout steps |
| M-FUNNEL-VTOCTOP | VtoCtoP rate | Full-funnel progression | VtoCtoP sessions / View sessions | session | fact_events | strict order within one valid session | project | amended | ordered funnel | no checkout steps or order ID |
| M-FUNNEL-VTOP | VtoP rate | Cart-optional diagnostic | VtoP sessions / View sessions | session | fact_events | strict View→Purchase order within one valid session | project | amended | separate from main funnel stages | cart not required; not journey classification |
| M-LOSS-VTOC | View-stage session loss | Absolute observed loss before qualifying Cart | View sessions − VtoC sessions | session count | ordered funnel | full October primary result | project | amended | View and VtoC stage counts | descriptive loss, not causal attribution |
| M-LOSS-CTOP | Cart-stage session loss | Absolute observed loss before qualifying Purchase | VtoC sessions − VtoCtoP sessions | session count | ordered funnel | full October primary result | project | amended | VtoC and VtoCtoP stage counts | smaller denominator than M-LOSS-VTOC |
| M-RETURN-D1-7 | Purchase-indexed D1–7 observable session return | Short-horizon observable return after first purchase | users with a later session on calendar day 1..7 after **first-observed purchase** / purchase-indexed users with complete +7d follow-up | user | session summary | purchase index; §5.4 | project | draft | censoring rules | custom D1–7 bracket, not exact D7 or proven retention; cart-indexed return is secondary only |

---

## 7. Architecture and repo layout

```
data/raw/          # gitignored source files
data/processed/    # optional parquet (gitignored by default)
notebooks/         # EDA + diagnosis
sql/               # ordered funnel, return, segments
reports/           # screenshots / small exports
docs/PROJECT_HANDOFF.md  # highest-priority project contract
docs/CHANGELOG.md        # dated methodology decisions
README.md                # project narrative aligned to the contract
```

```
Raw month CSV
  → clean / types / session QC
  → fact_events, session_summary, user helpers
  → ordered funnel + absolute losses + transition time + segments
  → H1/H2 evidence summary (Robust / Directional / Insufficient)
  → PM recommendations + paper A/B
  → dashboard last
```

### Git / reproducibility

- Initialize Git before implementation; commit docs and code, never raw dumps.
- Add a small dependency file when coding starts (`requirements.txt` or equivalent).
- Prefer repo-relative paths in commands.

### What may be committed (data artifacts)

| Allowed in git | Not allowed |
|---|---|
| This README; tiny QA fixtures (&lt;1MB) if needed | `data/raw/*` |
| Aggregate result tables / chart extracts (small CSV) | Full month extracts, DuckDB WAL dumps of raw |
| Schema snapshots | Secrets |

---

## 8. Phased plan

1. Initialize Git; keep this README as the only project brief.  
2. Download and register source file (checksum, counts) — do not commit raw.  
3. Profile: schema, dates, nulls, duplicates, event mix, user/session relations, price validity, sequence anomalies.  
4. Finalize event dictionary; replay a few sessions.  
5. Implement **ordered** funnel per §5.  
6. Calculate absolute stage losses, transition-time distributions, and uncertainty.
7. Segments with assignment rules; optional contribution-style comparisons if an anomaly window is studied.  
8. H1/H2 evidence summary → Robust / Directional / Insufficient.
9. Evidence-bounded PM recommendations + paper A/B (eligibility, unit, primary, guardrails, SRM, launch/kill, mixed results) — **completed and hardened 2026-07-28**.
10. Dashboard / report pages.  
11. Run post-purchase return/cohort analysis as a separate user-level phase.
12. Portfolio polish: attribution blurb, screenshots, 90s talk track.

### Paper A/B (prospective only)

Specify after Phase 8 evidence: eligibility/exposure, control vs treatment, randomization unit (`user_id`), contamination note (none in historical data), primary formula, guardrails, rough MDE or decision sensitivity, duration assumption, SRM check, launch/iterate/kill, mixed-result interpretation.  
Frame interventions as **next tests warranted by evidence**, not proven fixes. Example directionality:

- If evidence robustly or directionally prioritizes H2 → test a specific
  cart-to-purchase or instrumentation hypothesis (primary: CtoP rate;
  guardrails: AOV proxy if available, VtoC rate).
- If evidence robustly or directionally prioritizes H1 → test a specific
  discovery/merchandising hypothesis for high-view low-cart slices (primary:
  VtoC rate; guardrail: CtoP rate).

---

## 9. Investigation scorecard template

| Diagnostic question | Evidence checked | Evidence strength | Priority implication |
|---|---|---|---|
| H1 View-to-cart progression weakness | VtoC count/rate/interval, absolute loss, transition time, segments, sensitivities | Robust / Directional / Insufficient | Prioritize View→Cart investigation only when the ordering is supported |
| H2 Cart-to-purchase progression weakness | CtoP count/rate/interval, absolute loss, transition time, segments, sensitivities | Robust / Directional / Insufficient | Prioritize Cart→Purchase investigation only when the ordering is supported |

Post-purchase D1–7 observable return is reported later as a separate user-level
analysis and is not scored alongside the Phase 5 session funnel.

---

## 10. Role targeting

| Role family | Use this project for |
|---|---|
| Data Analyst | SQL funnel/cohort, segmentation, storytelling |
| Product / Growth Analyst | Journey diagnosis, diagnostic hypotheses, paper experiment |
| Marketing Analyst | Conversion by category/segment |
| BI Analyst | Decision-tied dashboard |
| Healthcare DA | Secondary — keep BH project as domain proof |

---

## 11. Rules for future agents

1. Read **only this README** for project context (no parallel brief files).  
2. Do not invent checkout, payment, or release-log fields that are not in the schema.  
3. Do not call first-observed users “new users” without the censoring caveat.  
4. Do not modify the Behavioral Health repo unless the user explicitly asks.  
5. Prefer clearer falsifiers over more charts.  
6. Ask before multi-month full extracts or introducing Fabric.

### Phase 3 profile — completed 2026-07-22

- Full-file DuckDB profile: **42,448,764 events**, **3,022,290 users**,
  **9,244,421 sessions**, 2019-10-01 through 2019-10-31 UTC; no sampling.
- Actual event types are `view`, `cart`, and `purchase` only.
  `remove_from_cart` has zero rows, so §5.2 is unavailable for this month and
  must not be interpreted as a zero removal rate.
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
Phase 9 is also complete. Phase 10 is complete in Fabric: the modeled aggregate
tables were loaded into the Lakehouse, the Direct Lake semantic model and DAX
layer were assembled, and the four-page web report passed displayed-number and
visual QA. Local PDF and PNG exports are optional follow-up artifacts and are
not present in the repository.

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
- The paper A/B uses sticky 50/50 `user_id` randomization, canonical VtoC as
  primary, downstream funnel and telemetry guardrails, a +0.50 percentage-point
  planning MDE, and a 14-complete-day minimum. Historical user clustering gives
  a 1.008 planning design effect, raising the +0.50 pp bound from 8,550 to
  8,618 sessions.
- All 14 Phase 9.1 QA checks pass. Full artifacts:
  `docs/phase9_business_driver_diagnostics.md`,
  `notebooks/09_business_driver_diagnostics.ipynb`,
  `sql/09_business_driver_diagnostics.sql`,
  `scripts/phase9_advanced_analysis.py`,
  `reports/phase9/report_artifact.json`, and the aggregate CSV evidence in
  `reports/phase9/`.

### Phase 10 Power BI delivery — completed in Fabric 2026-08-03

- `scripts/build_powerbi_pack.py` reshapes only the validated Phase 5 and Phase
  9 aggregate exports into 16 Power BI model tables. It does not query raw
  events or create a second funnel calculation.
- `scripts/check_powerbi_pack.py` verifies source/output hashes, forbids raw
  user and session identifiers, and reconciles daily, rate-block, funnel,
  target, change-point, and experiment totals.
- `powerbi/theme.json`, `powerbi/DAX_MEASURES.md`,
  `powerbi/DASHBOARD_SPEC.md`, and `powerbi/BUILD_GUIDE.md` specify a four-page
  Fabric Direct Lake / native Power BI report: Executive overview, Time &
  operations, Segment opportunity, and Experiment & data quality.
- The model keeps full-month KPI snapshots disconnected from date and block
  filters, and uses one-way dimension-to-fact relationships for the compatible
  daily and block-grain tables.
- The prepared pack contains aggregate data only. The primary delivery route is
  Lakehouse Files → 16 `dbo` Delta tables → Direct Lake semantic model →
  Fabric web report. A local `.pbix` is optional.
- The Fabric implementation now contains all 16 Delta tables, the four active
  single-direction relationships, the documented measures, and the four report
  pages. Final QA reconciled the KPI cards, daily and block views, positive-gap
  segment priority, target evidence, experiment sizing, data-quality values,
  and table ordering to the validated Phase 5/9 outputs.
- The report is complete in the Fabric workspace. No PDF or page screenshots
  have been exported to the local repository.

### Immediate next step

Use the completed Fabric report for portfolio presentation and export PDF/PNG
copies only when a local presentation artifact is needed. Continue owner-led
study from `docs/PROJECT_OWNER_LEARNING_GUIDE.md`. Keep user-level,
cross-session, journey-classification, and post-purchase return analysis in the
separate later phase. The five descriptive rate blocks and five consensus
formal change points remain operating baselines, not named business regimes
until external logs establish their meaning.
