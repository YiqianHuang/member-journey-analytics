# Member Journey Analytics

Diagnostic portfolio project using **real ecommerce event data**: locate conversion drop-offs, test **competing mechanisms** with confirm / refute / inconclusive criteria, and produce **evidence-bounded** PM recommendations (paper A/B only).

**Scope statement (Metric Center):** This project borrows the Metric Center *investigation loop* (detect → hypothesize → slice → validate). It does **not** implement a company-wide metric observability platform. The public dataset has no internal release, experiment, incident, or config logs, so event-calendar attribution is out of scope.

---

## 0. Why this project / transition from the prior portfolio

### What the Behavioral Health project already proves

Prior repo (frozen — do not edit for this work): `behavioral-health-resource-analysis`.

That case is a strong **healthcare + analytics-engineering** flagship: Fabric medallion, Direct Lake, quality gates, Dev/Test isolation, descriptive stats with explicit non-causal boundaries, and domain narrative (admissions, employment friction, state resource priority).

### What it does not yet prove well enough

Tooling and end-to-end delivery can dominate the story. What general **Data / Product / Growth Analyst** interviews often probe next is weaker there:

- several **competing mechanisms** for the same drop-off, each with support / refute / inconclusive tests;
- reconstructing **journey experience**, not only completion KPIs;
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
- **Member Journey Analytics** = cross-industry product diagnosis + mechanism thinking + decision boundaries.  

Interview talk track: same person, two proofs — “I can ship trustworthy analytics systems” and “I can diagnose user journeys and recommend the next test without overclaiming causality.”

---

## 1. Lessons from the prior project (hard rules)

| # | Lesson | Apply here |
|---|---|---|
| 1 | Tools ≠ diagnosis | Lead with problem → mechanisms → evidence → decisions; stack last |
| 2 | Every claim needs a falsifier | Each mechanism has support / refute / inconclusive criteria |
| 3 | Same outcome, different experience | Distinguish high-intent abandon vs cold browse using session proxies |
| 4 | Primary ≠ retention alone | Funnel-step metrics primary; return as secondary / guardrail |
| 5 | Correlation ≠ causation | Observational nomination only; A/B is paper design |
| 6 | Prioritize, don’t enumerate | Ship 2–3 levers; state what you sacrifice |
| 7 | Don’t jump to redesign | Diagnose before recommending UI/product changes |
| 8 | Don’t rebuild Fabric | DuckDB/SQL + Power BI unless explicitly requested |

---

## 2. Objectives and acceptance checklist

### Business question (locked)

> In the REES46 multi-category store event log (analysis window), where does conversion fail between view, cart, and purchase; which mechanisms best explain that failure for key segments; and what should we test first?

**“Multi-category” meaning (locked):** refers to the **dataset / store type** (REES46 multi-category ecommerce), i.e. the full analysis population of sessions in scope after optional user sampling — **not** the subset of sessions that touch more than one product category. Cross-category-within-session may be used later as an optional segment, not as the default denominator.

### Must ship

1. Locked business question (above).
2. Exactly **three** competing mechanisms, each with metric, eligible population, distinguishing prediction, and support / refute / inconclusive criteria.
3. Event dictionary + ability to replay deterministic illustrative user/session journeys.
4. Analyses: **ordered** funnel + return/cohort (with censoring rules) + ≥1 segmentation cut with unambiguous assignment rules.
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
- **Right censoring:** Index dates near month-end lack a full D7 window. Restrict D7 cohorts to index dates with seven complete follow-up days, or add next-month observation for those users.
- Call the metric **observable return**, not proven habit / long-term retention.

---

## 4. Competing mechanisms (preregistered in Phase 4 — not yet evaluated)

| ID | Name | Observable claim | Not automatically claiming |
|---|---|---|---|
| **M1** | Upstream intent gap | Weak progression from view to cart in the ordered funnel window | “Users don’t like the product” without segment evidence |
| **M2** | **Cart-to-purchase completion gap** | Among sessions/users with cart, purchase within the defined window is weak | **Checkout UI friction** (no checkout-start, payment, shipping, or inventory events in schema). Checkout friction is only an unverified sub-hypothesis |
| **M3** | Weak observable return | Low return among the **primary index cohort** (see §5.4) under censoring rules | “Habit failed” as a psychological certainty |

Phase 4 locks the following project decision bands. They are **not industry
benchmarks**, mechanisms may coexist, and `Inconclusive` is valid:

| Mechanism | Supported | Refuted | Inconclusive |
|---|---|---|---|
| M1 | Strict V2C <20% overall and in ≥4/5 regimes; segments covering ≥75% of eligible sessions each <25% | V2C ≥30% overall, ≥25% in ≥4/5 regimes, and ≥25% across ≥75% segment coverage | Otherwise; especially regime/segment reversals or insufficient known-category coverage |
| M2 | Strict C2P <40% overall, <50% in ≥4/5 regimes, and D1–7 later-session recovery <25% | C2P ≥60% overall with ≥4/5 regimes ≥50%, or recovery-adjusted completion ≥75% | C2P 40–60%, regime disagreement, or incomplete recovery observation |
| M3 | Purchase-indexed D7 <15% overall and <20% across segments covering ≥75% of eligible users | D7 ≥30% overall and ≥25% across segments covering ≥75% of eligible users | D7 15–30%, divergent segments, small cells, or incomplete follow-up |

Full populations, distinguishing predictions, and limitations are registered in
`reports/phase4/mechanism_preregistration.csv`. Executable formulas and segment
operations are separately locked in `reports/phase4/metric_preregistration.csv`
and `reports/phase4/segment_preregistration.csv`. Any post-result change requires
a new version and explanation; do not retrofit thresholds silently.

### Locked M2 recovery definitions

- One index per user: the user's first valid ordered-cart session, ordered by
  qualifying-cart timestamp then session ID as deterministic tie-breaker, and
  restricted to index-cart dates on or before **2019-10-24** for a complete
  October D7 window.
- An index abandoner has no qualifying purchase after the cart in the index
  session. D1–7 recovery requires a purchase in a **different** session on UTC
  calendar day 1–7; day 0 is excluded.
- Recovery rate = recovered eligible abandoners / all eligible abandoners.
- Recovery-adjusted completion = `(eligible index users completing in the index
  session + eligible index abandoners recovered on D1–7) / all eligible index
  users`. The states are mutually exclusive, and this user-level denominator is
  not the full-month session C2P denominator.

### Locked M1/M3 segment breadth rule

M1 assigns `SPLIT_PART(category_code, '.', 1)` from the eligible session's first
view. M3 applies the same transform to the first view of the session containing
the user's first-observed purchase. Missing/blank values remain `unknown` and are included.
Eligible cells require at least 1,000 denominator records and at least 1% of the
full mechanism denominator. Sort eligible cells by denominator descending and
include whole cells until cumulative coverage first reaches ≥75%; never split a
cell. Coverage below 75% is Inconclusive. If `unknown` exceeds 25%, category
breadth alone cannot decide the mechanism; first-view price-band sensitivity
must point in the same direction or the result is Inconclusive. Price is a
secondary sensitivity only (`null` = `unknown`; nonpositive =
`zero_or_invalid`). Positive prices use `quantile_cont` cut points at 25/50/75%
from the full eligible mechanism population, computed once and labeled Q1–Q4
with inclusive upper boundaries. The price-band check uses the same minimum-cell,
descending-coverage, ≥75% breadth, and mechanism-specific segment thresholds.

### M1/M2 comparative interpretation

Define `stage gap = strict C2P% − strict V2C%`. M1 is dominant only when the gap
is ≥+15 percentage points overall and positive in ≥4/5 regimes. M2 is dominant
only when the gap is ≤−15 points overall and negative in ≥4/5 regimes. If both
meet their own support bands but neither dominance rule passes, report
**coexisting / no clear dominant mechanism**. M3 may coexist independently.

---

## 5. Metric / data contract (lock before funnel SQL)

### 5.1 Ordered funnel (must approve before implementation)

| Decision | Locked default (change only with explicit note) |
|---|---|
| Primary grain | **Session** (`user_session`) for the main funnel; user-level funnel as secondary |
| Order | Strict time order: first `view` → later `cart` → later `purchase` within the same session for session funnel |
| Denominator | Step N eligible = reached step N−1 under the order rule |
| Repeated events | Presence of ≥1 qualifying event at each step (not event counts as funnel steps) |
| Later-session purchase | Not credited to an earlier session in the **session** funnel; may appear in user-level secondary funnel within analysis window |
| Multiple `purchase` rows | Treat as item lines; session “purchased” = ≥1 purchase event (order ID unknown) |
| Null / changing session IDs | Drop or isolate null `user_session`; document count |
| Window | Events within the selected file date range unless multi-month sample is registered |

Checking “session contains view and cart and purchase as a set” is **not** an ordered funnel.

### 5.2 Remove-from-cart metric

Default denominator: **sessions with ≥1 cart among which ≥1 remove_from_cart** (session-level).  
Do not mix with “removes per cart event” without renaming the metric.

### 5.3 Segmentation assignment

A session can span many products/categories/prices. Default:

- **Session category segment** = category of the **first view** in the session (top-level of `category_code` when present; else `unknown`).
- **Session price band** = quartile of the **first-view** price (nulls → `unknown` band).
- Document row counts before/after assignment; never assign segments using post-purchase-only fields for conversion denominators.

### 5.4 D7 / M3 index definition (locked)

| Role | Definition |
|---|---|
| **Primary index (M3 + metric `M-RETURN-D7`)** | **First-observed `purchase` date** for the user within the registered analysis files (UTC date of earliest purchase event). Eligible only if +7 calendar days of follow-up data exist after that index date. |
| **Secondary index (report separately, do not mix into primary)** | **First-observed `cart` date** (UTC date of earliest cart event), same +7 follow-up rule. Use to see whether return weakness appears before purchase; label clearly as cart-indexed return. |
| **Return event** | Any later `user_session` with `event_time` on calendar day 1..7 after index date (day 0 = index date). Tune only with an explicit note if switching to “session on day 7 only.” |
| **Do not** | Blend purchase-indexed and cart-indexed cohorts into one unlabeled D7 number. |

---

## 6. Metric specification table (fill during build)

Maintain one row per primary/guardrail metric (add rows as metrics are created):

| Metric ID | Name | Business meaning | Formula (num/den/exclusions) | Grain | Source | Time rules | Owner | Version | Dependencies | Limitations |
|---|---|---|---|---|---|---|---|---|---|---|
| M-FUNNEL-V2C | View→Cart rate | Upstream intent | sessions with ordered cart / sessions with view | session | fact_events | event_time UTC; analysis window | project | draft | ordered funnel | no intent survey |
| M-FUNNEL-C2P | Cart→Purchase rate | Completion gap | sessions with ordered purchase / sessions with ordered cart | session | fact_events | same | project | draft | ordered funnel | no checkout steps |
| M-RETURN-D7 | D7 session return | Short-horizon return after first purchase | users with a session on day 1..7 after **first-observed purchase** / purchase-indexed users with full +7d follow-up | user | session summary | purchase index; §5.4 | project | draft | censoring rules | not habit; cart-indexed D7 is secondary only |

---

## 7. Architecture and repo layout

```
data/raw/          # gitignored source files
data/processed/    # optional parquet (gitignored by default)
notebooks/         # EDA + diagnosis
sql/               # ordered funnel, return, segments
reports/           # screenshots / small exports
README.md          # single source of truth (this file)
```

```
Raw month CSV
  → clean / types / session QC
  → fact_events, session_summary, user helpers
  → ordered funnel + return + segments
  → mechanism scorecard (Supported / Refuted / Inconclusive)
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
6. Return/cohort with censoring rules.  
7. Segments with assignment rules; optional contribution-style comparisons if an anomaly window is studied.  
8. Mechanism scorecard → Supported / Refuted / Inconclusive.  
9. Evidence-bounded PM recommendations + paper A/B (eligibility, unit, primary, guardrails, SRM, launch/kill, mixed results).  
10. Dashboard / report pages.  
11. Portfolio polish: attribution blurb, screenshots, 90s talk track.

### Paper A/B (prospective only)

Specify after Phase 8 evidence: eligibility/exposure, control vs treatment, randomization unit (`user_id`), contamination note (none in historical data), primary formula, guardrails, rough MDE or decision sensitivity, duration assumption, SRM check, launch/iterate/kill, mixed-result interpretation.  
Frame interventions as **next tests warranted by evidence**, not proven fixes. Example directionality:

- If M2 supported → test reducing cart-to-purchase gap (primary: C2P; guardrails: AOV proxy if available, view→cart).  
- If M1 supported → test discovery/merchandising for high-view low-cart slices (primary: V2C; guardrail: C2P).

---

## 9. Investigation scorecard template

| Candidate | Predicted time/slices | Evidence checked | Result |
|---|---|---|---|
| M1 Upstream intent gap | Broad V→C deterioration | Ordered funnel + segment deltas | Supported / Refuted / Inconclusive |
| M2 Cart-to-purchase completion gap | Concentrated among cart sessions | Strict ordered C2P, delay, later-session recovery, purchase timing | Supported / Refuted / Inconclusive |
| M3 Weak observable return | Low return among eligible index users | Censored D7 return by segment | Supported / Refuted / Inconclusive |
| Mix shift (optional) | Growth in high-volume low-conversion slices | Mix vs within-segment contribution | Supported / Refuted / Inconclusive |

---

## 10. Role targeting

| Role family | Use this project for |
|---|---|
| Data Analyst | SQL funnel/cohort, segmentation, storytelling |
| Product / Growth Analyst | Journey diagnosis, mechanisms, paper experiment |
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
- October-only D7 cohorts are fully observable only for index dates through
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
- M1/M2/M3 support/refute/inconclusive decision bands are frozen in §4 before
  Phase 5 outcomes. Full artifacts: `docs/phase4_event_dictionary_and_mechanisms.md`,
  `notebooks/04_event_dictionary_replay.ipynb`, and `reports/phase4/`.

### Immediate next step

Phase 5: calculate the strict ordered session funnel using first view → first
strictly later cart → first strictly later purchase; report full-month and five-
regime sensitivity before evaluating M1/M2.
