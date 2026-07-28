# Phase 9.1 — Business Driver Diagnostics

Phase 9 converts the completed Phase 5 View-to-Cart priority into a business
diagnostic, an evidence-bounded action sequence, and a prospective paper A/B
design.

- Source window: October 1–31, 2019 (UTC)
- Analysis unit: valid provider-defined session with at least one view
- Primary outcome: a cart event strictly later than the first view in the same
  session
- SQL: `sql/09_business_driver_diagnostics.sql`
- Advanced robustness layer: `scripts/phase9_advanced_analysis.py`
- Executed notebook: `notebooks/09_business_driver_diagnostics.ipynb`
- Aggregate evidence: `reports/phase9/`
- Stakeholder report: `reports/phase9/report_artifact.json`

## Executive summary

The monthly VtoC rate is **6.166%**: 569,872 of 9,242,305 View sessions
progress to an ordered cart, leaving 8,672,433 View-stage session losses.

Three findings determine the next action:

1. **Entry mix does not explain the major time shifts.** Five consecutive
   high/low rate blocks remain after each date is standardized to its observed
   first-view category-price mix. Block residuals range from **-2.23 to +1.62
   percentage points**. A formal change-point sensitivity retains October 4, 7,
   14, 18, and 28 under all three penalty policies.
2. **Measurement quality is the first operating priority.** First-view category
   is unknown for **31.41%** of View sessions and first-view brand is unknown
   for **12.97%**. Unknown rows are an instrumentation and catalog-mapping queue,
   not a customer segment.
3. **`apparel | Q1` is the first well-instrumented product slice to investigate
   and test.** It contains 157,036 View sessions (**1.70%** of the denominator)
   and has a **0.44%** VtoC rate. Its same-product VtoC sensitivity is also
   **0.43%**, so cross-product carts do not create the low rate. It remains
   below all-other-session rates in every observed block, and direct
   standardization retains a **-5.83 percentage-point** association.

The recommended sequence is:

1. reconcile category and brand completeness and map the five consensus formal
   boundaries—especially the newly surfaced October 18 boundary—to release,
   tracking, catalog, traffic, campaign, merchandising, and inventory logs;
2. review product-page and add-to-cart friction for `apparel | Q1`; and
3. run the predeclared user-randomized test only after telemetry QA.

Historical gaps prioritize investigation. They are not causal uplift estimates,
recoverable sessions, or forecasts.

## Locked business diagnostic contract

### Decision

Prioritize observable entry slices and operating periods for investigation,
then define the next prospective test.

### Population and outcome

The population is the same Phase 5 valid-session population:

1. `user_session` is non-null;
2. the session maps to exactly one distinct `user_id`; and
3. the session contains at least one view.

The primary outcome remains:

```text
VtoC rate = VtoC sessions / View sessions
```

The ordered cart timestamp must be strictly later than the first-view
timestamp. Same-timestamp events do not qualify.

### Observation-safe driver timing

Primary comparisons use attributes already available at the deterministic
first view:

- top-level category;
- registered H1 price band;
- brand;
- product;
- first-view date;
- UTC hour; and
- weekday.

This prevents later browsing behavior, cart behavior, or purchase behavior from
being used to define the segment whose outcome is being measured. Category,
price, brand, product, and time are correlated descriptors. Their rates are not
independent causal effects.

### Material-cell rules

The rules are selected from denominator information rather than outcome rates:

- all category, price-band, hour, and weekday rows are retained;
- a category-price cell is material when it contains at least 1,000 View
  sessions and at least 1% of all View sessions;
- a brand is material at 10,000 View sessions; and
- a product is material at 5,000 View sessions.

Brand and product outputs are operational drill-downs. The report uses
category-price cells for the product opportunity because that level is both
readable and actionable.

### Phase 9.1 robustness contract

The business-readiness layer adds five checks without changing the canonical
population or VtoC outcome:

1. evaluate the full-month-selected target in all five observed blocks, while
   labeling this as post-selection descriptive stability rather than a holdout;
2. estimate uncertainty with a user-cluster sandwich variance and floor the
   experiment-planning design effect at 1.0;
3. directly standardize the target and all-other-session rates over observed
   rate block, 6-hour UTC band, weekday, and brand completeness;
4. apply Benjamini-Hochberg false-discovery-rate control separately to material
   brand and product scans; and
5. fit global penalized-binomial daily change points with at least three days
   per segment under 1x, 4x, and 10x session-BIC penalties.

These checks strengthen prioritization and experiment planning. They do not
convert the historical file into causal evidence.

## Business findings

### The time pattern is larger than the observed entry-mix effect

For each date, the expected rate is computed as:

```text
SUM(
  daily category-price View sessions
  × leave-one-day-out monthly category-price VtoC rate
)
/ daily View sessions
```

The leave-one-day-out construction prevents the evaluated date from supplying
its own category-price benchmark. A full-portfolio leave-one-day-out rate is
used only for a cell observed on one date, preserving exact daily
reconciliation.

Consecutive dates on the same side of the monthly VtoC rate produce five
descriptive blocks:

| Block | Dates | Actual VtoC | Entry-mix expected | Residual |
|---:|---|---:|---:|---:|
| 1 | Oct 1–3 | 4.18% | 6.34% | -2.16 pp |
| 2 | Oct 4–6 | 7.86% | 6.24% | +1.62 pp |
| 3 | Oct 7–13 | 4.00% | 6.02% | -2.02 pp |
| 4 | Oct 14–27 | 7.81% | 6.20% | +1.61 pp |
| 5 | Oct 28–31 | 3.88% | 6.11% | -2.23 pp |

These are observed rate blocks, not inferred campaign, release, or inventory
regimes. The event file does not contain the external logs needed to assign a
business cause.

The formal daily sensitivity refines that readable five-block view:

| Penalty policy | Segments | Retained boundary dates |
|---|---:|---|
| 1x session-BIC | 7 | Oct 4, 7, 11, 14, 18, 28 |
| 4x session-BIC | 7 | Oct 4, 7, 11, 14, 18, 28 |
| 10x session-BIC | 6 | Oct 4, 7, 14, 18, 28 |

October 18 survives every policy and splits the broad October 14–27 high block:
VtoC moves from about 8.89% before the boundary to 7.38% after it. The boundary
is an operating-log lookup date, not proof of a release, campaign, catalog,
inventory, or tracking event.

### Missing entry attributes require operational follow-up

Unknown first-view category covers 2,902,890 View sessions and unknown
first-view brand covers 1,198,913. Missingness is both material and associated
with lower observed rates, but the source does not establish whether that
reflects event-source differences, catalog mapping, product mix, or customer
behavior.

The safe action is to reconcile:

- event producer and version;
- catalog and taxonomy mapping;
- release and tracking changes;
- traffic and campaign sources;
- merchandising and inventory changes; and
- completeness by observed rate block.

Until that reconciliation exists, `unknown` must not become a product persona
or target segment.

### The first known product opportunity is apparel Q1

Material, well-instrumented category-price cells below the monthly rate are
ranked with:

```text
benchmark gap
  = MAX(0, monthly VtoC rate - segment VtoC rate)

benchmark-gap sessions
  = eligible sessions × benchmark gap
```

`apparel | Q1` ranks first among those known cells:

| Metric | Result |
|---|---:|
| View sessions | 157,036 |
| Share of View denominator | 1.70% |
| VtoC sessions | 684 |
| VtoC rate | 0.44% |
| Same-product VtoC rate | 0.43% |
| Benchmark-gap session-equivalents | 8,999 |

Benchmark-gap session-equivalents compare the slice with the portfolio average.
They do not estimate recoverable sessions. The result justifies qualitative
discovery and a prospective test; it does not prove that apparel, the Q1 price
band, product-page design, or add-to-cart friction caused the historical gap.

### The selected target is stable across operating periods

`apparel | Q1` stays below all other View sessions in every observed block:

| Block | Target View sessions | Target VtoC | All-other VtoC | Difference |
|---:|---:|---:|---:|---:|
| Oct 1–3 | 8,900 | 0.29% | 4.23% | -3.93 pp |
| Oct 4–6 | 7,734 | 0.69% | 7.93% | -7.24 pp |
| Oct 7–13 | 33,708 | 0.26% | 4.06% | -3.80 pp |
| Oct 14–27 | 88,305 | 0.54% | 7.96% | -7.42 pp |
| Oct 28–31 | 18,389 | 0.20% | 3.94% | -3.74 pp |

The full-month user-clustered 95% interval is **0.403%–0.468%**. The observed
design effect is **1.008**, so repeat sessions add little historical variance.
The target was selected on the full month and evaluated on the same month;
this is descriptive stability, not independent confirmation.

### The adjusted association remains large

Direct standardization covers 100% of View sessions on common support:

| Comparison group | Crude VtoC | Standardized VtoC |
|---|---:|---:|
| `apparel | Q1` | 0.436% | 0.419% |
| All other View sessions | 6.265% | 6.247% |

The standardized difference is **-5.83 percentage points**, essentially the
same as the crude difference. Observed rate block, UTC hour band, weekday, and
brand completeness therefore do not explain the selected target gap. Specific
brand/product, channel, device, promotion, inventory, performance, and UI
conditions remain uncontrolled or unavailable, so this is still an adjusted
association rather than a causal product effect.

### Multiple-comparison control does not replace business prioritization

The material scans test 90 brands and 197 products against their complements.
After Benjamini-Hochberg FDR control, 82 brands and 190 products have q ≤ 0.05.
With millions of sessions, statistical significance is common and is not a
useful priority score by itself.

Operational ranking should combine:

- effect size and denominator size;
- known versus missing instrumentation;
- stability across time;
- whether the business owns a plausible product or operational lever; and
- prospective experimental validation.

## Evidence-bounded recommendations

### 1. Audit measurement and operating changes

Map the five consensus formal boundaries—October 4, 7, 14, 18, and 28—to
business and tracking logs, and retain October 11 as a secondary sensitivity
date. Reconcile category and brand completeness by event source. Do not treat
unknown rows as customer behavior until provenance is understood.

### 2. Review apparel Q1 product-page friction

Inspect the selected products and their product-page and add-to-cart experience.
The historical data identifies where to look but does not reveal the remedy.
Qualitative review should determine whether delivery, returns, sizing,
availability, CTA visibility, or another purchase-readiness element is the
best testable hypothesis.

### 3. Validate the chosen remedy prospectively

The paper test uses a clearer purchase-readiness module and primary add-to-cart
action as the initial treatment concept. The exact UI should be finalized only
after the review in step 2.

## Prospective paper A/B design

| Plan item | Locked definition |
|---|---|
| Decision | Does a clearer purchase-readiness module and primary add-to-cart action improve ordered same-session VtoC for `apparel | Q1`? |
| Eligibility | First qualifying view in `apparel | Q1`; exposure must be logged before any cart |
| Assignment | Sticky 50/50 randomization by `user_id` |
| Primary metric | Canonical VtoC rate within the eligible exposed population |
| Inference | Analyze assigned variants and cluster uncertainty at `user_id` |
| Secondary metrics | Same-product VtoC rate, CtoP rate, and VtoCtoP rate |
| Guardrails | Sample-ratio mismatch, exposure completeness, category/brand completeness, CtoP, and VtoCtoP |
| Planning MDE | +0.50 percentage point absolute VtoC change |
| Minimum duration | At least 14 complete days and until the cluster-adjusted sample target is met |
| Decision rule | Ship only when the primary analysis is positive, telemetry and sample-ratio checks pass, and downstream guardrails show no material harm |
| Launch / iterate / kill | Launch when primary and gates pass; iterate when the primary result is inconclusive without guardrail harm; kill when the primary is negative or a material guardrail harms |

A mixed result in which VtoC improves while CtoP or VtoCtoP materially declines
is not a launch. Diagnose the downstream tradeoff and revise the treatment
before another test.

At the historical 0.44% target-segment rate, the independent-session
two-proportion lower bound for the +0.50 percentage-point MDE is **4,275
sessions per arm**, or **8,550 total sessions**, at two-sided 5% alpha and 80%
power.

Historical user-cluster variance produces a **1.008 planning design effect**.
The corresponding bound is **4,309 sessions per arm**, or **8,618 total
sessions**. This is still not the final launch sample: ramp, exclusions,
allocation loss, and full-week coverage need operational allowance. The
14-day minimum remains binding even if the count is reached earlier. Do not
stop the test early on nominal significance.

## Arithmetic scale scenarios

Across all 9,242,305 View sessions:

| Illustrative absolute VtoC change | Additional VtoC session-equivalents | Downstream VtoCtoP equivalents if CtoP stays stable |
|---:|---:|---:|
| +0.25 pp | 23,106 | 11,708 |
| +0.50 pp | 46,212 | 23,416 |
| +1.00 pp | 92,423 | 46,833 |

These are arithmetic scenarios, not forecasts. The downstream column assumes
the observed 50.672% CtoP rate remains stable.

## What the source cannot answer

The source columns are `event_time`, `event_type`, `product_id`, `category_id`,
`category_code`, `brand`, `price`, `user_id`, and `user_session`.

It does not contain:

- channel or campaign attribution;
- device, geography, or customer type;
- promotion exposure, inventory, or delivery promise;
- page performance or UI errors;
- experiment assignment or exposure;
- order ID, currency metadata, refunds, cost, or margin; or
- product-page content or design variants.

The same October file selects and stress-tests `apparel | Q1`, so the
five-block stability result is not an independent holdout. Direct
standardization covers only observed time and brand-completeness fields.
FDR control limits multiplicity error but does not make a statistically
significant segment causal or practically important. Formal change points
identify dates to investigate; they do not name business regimes.

Phase 9 therefore supports business prioritization, external-log
reconciliation, and prospective test design. It does not identify a historical
causal driver, validate a remedy, estimate revenue, or support user-level
cross-session journey conclusions.

## Reproduction and validation

From the repository root:

```powershell
.\.venv\Scripts\python.exe scripts\build_phase9_notebook.py
.\.venv\Scripts\python.exe scripts\run_notebook.py notebooks\09_business_driver_diagnostics.ipynb --timeout 1800
.\.venv\Scripts\python.exe scripts\build_phase9_report_artifact.py
.\.venv\Scripts\python.exe scripts\check_phase9_results.py
.\.venv\Scripts\python.exe scripts\check_funnel_contract.py
```

The executed run:

- binds the source and Phase 3/4/5/9 SQL with SHA-256 hashes;
- binds `scripts/phase9_advanced_analysis.py` and the notebook builder with
  SHA-256 hashes;
- exports aggregates only;
- passes all 14 Phase 9.1 QA checks;
- reconciles daily, block, target-stability, driver, and overall denominators;
- validates user-clustered uncertainty, direct standardization, FDR-controlled
  scans, formal change-point sensitivity, and adjusted experiment sizing;
- contains no raw user or session identifiers in report datasets; and
- produces a bounded stakeholder report validated against the Data Analytics
  artifact contract.
