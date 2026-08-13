# E-commerce Journey Diagnostics

**Where do 42 million real e-commerce events say the purchase journey breaks — and how far can the evidence honestly go?**

A session-funnel diagnostic case study on the public REES46 multi-category
store event log (October 2019, full month, no sampling): SQL (DuckDB) →
validated aggregate evidence → Microsoft Fabric Direct Lake → a three-page
Power BI report. The project answers two preregistered diagnostic questions
with rates, absolute losses, uncertainty, and sensitivity checks — and stops,
explicitly, where the data can no longer support a causal claim.

`SQL / DuckDB` · `Python` · `Power BI (DAX, Direct Lake)` · `Microsoft Fabric` · `Statistical diagnostics`

---

## 1. Headline results

| Question | Answer |
|---|---|
| Where is same-session progression weakest? | **View → Cart.** Only **6.166%** of 9,242,305 View sessions reach an ordered cart (95% Wilson interval 6.150%–6.181%), losing **8,672,433 sessions** — versus 281,106 sessions lost at Cart → Purchase (CtoP 50.672%). |
| Is that priority stable? | **Yes — labeled Robust.** The ordering holds across same-product, exact-duplicate, duration-tail, and event-count-tail sensitivities, and on all 31 days. All 14 funnel QA checks pass. |
| When does performance move? | Daily VtoC swings **3.71%–9.28%** in five consecutive high/low blocks. Entry mix (category-price) explains almost none of it: block residuals stay between **−2.23 and +1.62 pp** after leave-one-day-out standardization. Five formal change points (Oct 4, 7, 14, 18, 28) survive all penalty policies. |
| What should be investigated first? | **`apparel \| Q1`** (lowest first-view price quartile): 157,036 View sessions, **0.44% VtoC** (0.43% same-product), below all other sessions in every time block, **−5.83 pp** after direct standardization — worth 8,999 benchmark-gap session-equivalents of investigation priority. |
| What blocks a deeper answer? | First-view category is unknown for **31.41%** of sessions (brand: 12.97%) — an instrumentation queue, not a customer segment. The schema has no checkout, inventory, PDP, or error telemetry. |

### What this analysis deliberately does **not** claim

- No **root cause**: the event stream cannot distinguish low intent, catalog mapping, page friction, or tracking gaps.
- No **recoverable volume or uplift**: benchmark-gap session-equivalents prioritize investigation; they are not a forecast.
- No **treatment or A/B-test plan**: the required mechanism evidence (PDP exposure, CTA interaction, sizing, inventory, delivery promise, errors) is not in the source.
- No **named business regimes**: rate blocks and change points are operating-log lookup dates until external logs explain them.
- No **user-level or cross-session journey claims**: the analytical unit is the single valid session.

Stopping at the evidence boundary is a design goal of this project, not a gap.

## 2. Final dashboard (Microsoft Fabric, Direct Lake)

Three 16:9 pages built from 13 validated aggregate Delta tables — full spec in
[`powerbi/DASHBOARD_SPEC.md`](powerbi/DASHBOARD_SPEC.md), measures in
[`powerbi/DAX_MEASURES.md`](powerbi/DAX_MEASURES.md), build route in
[`powerbi/BUILD_GUIDE.md`](powerbi/BUILD_GUIDE.md).

| Page | Question it answers |
|---|---|
| Executive overview | Which funnel stage should be prioritized, and does the time pattern survive an entry-mix baseline? |
| Time & operations | When did VtoC move beyond the entry-mix baseline, and which dates need reconciliation with operating logs? |
| Segment opportunity | Which observable slice should be investigated first — and where does the analysis stop? |

![Executive overview page](reports/screenshots/01_executive_overview.png)

![Time and operations page](reports/screenshots/02_time_operations.png)

![Segment opportunity page](reports/screenshots/03_segment_opportunity.png)

KPI cards stay pinned to the validated full-month snapshot: incompatible
slicers cannot silently change denominators, because tables whose grain does
not support daily or block filtering are left disconnected in the model.

## 3. Business question and diagnostic questions

> In the REES46 multi-category ecommerce event log, where is observed
> same-session progression weakest between view, cart, and purchase; how stable
> is that stage-priority interpretation across uncertainty, segments, and
> sensitivity checks; and what additional evidence is required to diagnose the
> root cause?

Two diagnostic questions were preregistered in `reports/phase4/` before any
outcome was computed:

- **H1** — does View→Cart account for the larger observed session loss
  (`View sessions − VtoC sessions`), with rate evidence stable across
  registered checks?
- **H2** — does Cart→Purchase account for the larger observed session loss
  (`VtoC sessions − VtoCtoP sessions`), with rate evidence stable across
  registered checks?

Because VtoC and CtoP use different denominators, their rate difference is
descriptive context; **absolute session loss is the primary stage-priority
quantity**. Each verdict carries one of three preregistered evidence-strength
labels — Robust, Directional, or Insufficient.

**Executed verdict: H1, Robust.**

## 4. Data

| Field | Value |
|---|---|
| Source | [eCommerce behavior data from multi category store](https://www.kaggle.com/datasets/mkechinov/ecommerce-behavior-data-from-multi-category-store) — REES46 / Open CDP ([datasets page](https://rees46.com/en/datasets)) |
| Window | 2019-10-01 through 2019-10-31 UTC — full month, **no sampling** |
| Volume | 42,448,764 event rows · 3,022,290 users · 9,244,421 non-null session IDs |
| Grain | One row = one event (`view`, `cart`, `purchase`) |
| Columns | `event_time`, `event_type`, `product_id`, `category_id`, `category_code`, `brand`, `price`, `user_id`, `user_session` |
| Registration | Source SHA-256, sizes, and counts pinned in `data/SOURCE.md` and every run's `run_metadata.csv` |

Raw data is **never committed** (gitignored); the repository carries only
aggregate evidence with no user or session identifiers, enforced by automated
checks. Notable data facts handled explicitly: `remove_from_cart` has zero rows
(reported as unavailable, not a 0% removal rate); purchase rows are item lines
with no order ID; timestamps have one-second resolution, so tied events are
never treated as ordered evidence.

## 5. Metric / data contract

The binding contract is [`docs/ANALYSIS_CONTRACT.md`](docs/ANALYSIS_CONTRACT.md);
dated amendments live in [`docs/CHANGELOG.md`](docs/CHANGELOG.md).

The numbered folders (`phase3`, `sql/05`, `phase9`, …) keep the original
project IDs so hashes, notebooks, and QA scripts stay reproducible. Read them
as five completed stages, not as a skipped-number roadmap:

| Work stage | Historical ID | What it produced |
|---|---|---|
| Data quality | 3 | Schema, nulls, duplicates, session validity |
| Event dictionary and preregistration | 4 | Locked event meanings, metrics, H1/H2 questions |
| Ordered session funnel | 5 | Stage rates, absolute losses, sensitivities, QA |
| Business-driver diagnostics | 9 | Time blocks, instrumentation queue, investigation target |
| Power BI delivery | 10 | Three-page Fabric report from validated aggregates |

### 5.1 Ordered session funnel (locked)

| Decision | Locked default |
|---|---|
| Primary grain | **Valid session**: non-null `user_session` mapped to exactly one distinct `user_id` |
| Main stages | `View sessions → VtoC sessions → VtoCtoP sessions` |
| Order | At least one strict-time `View → Cart → Purchase` subsequence exists within the same session |
| Intermediate events | Allowed; funnel steps do not need to be adjacent |
| Repeated events | Allowed; each session contributes at most once to each stage |
| Timestamp ties | Equal timestamps are not ordered evidence |
| Later-session purchase | Never credited to an earlier session |
| Conversion window | Entire valid session; events from different sessions are never combined |
| Product matching | Any-product main sequence; same-product only as a labeled sensitivity |

Checking “session contains view and cart and purchase as a set” is **not** an
ordered funnel — the strict-time subsequence requirement is what makes the
6.166% honest.

```text
View sessions   = valid sessions with at least one view
VtoC sessions   = valid sessions with at least one view_time < cart_time
VtoCtoP sessions = valid sessions with at least one
                   view_time < cart_time < purchase_time

VtoC rate    = VtoC sessions / View sessions
CtoP rate    = VtoCtoP sessions / VtoC sessions
VtoCtoP rate = VtoCtoP sessions / View sessions
```

`VtoP sessions` contain at least one strict-time `View → Purchase` subsequence
without requiring cart — a separate diagnostic, displayed apart from the main
funnel and never relabeled as a journey category:

```text
VtoP rate = VtoP sessions / View sessions
```

### 5.2 Registered sensitivities and QA

Four registered sensitivity scenarios (same-product, exact-duplicate removal,
duration > P99, event count > P99 — tail thresholds locked **before**
inspecting outcomes) all preserve the View-to-Cart priority, with VtoC between
6.096% and 6.166% and CtoP between 49.822% and 50.839%. 14 QA checks gate the
result — funnel hierarchy inequalities, one row per valid session, strict
positive transition times, identifier-free exports, and more — and an
independent source-path spot check recomputed every numerator and denominator
exactly.

## 6. Executed funnel results (Phase 5)

| Metric | Numerator | Denominator | Rate | 95% Wilson interval |
|---|---:|---:|---:|---:|
| VtoC rate | 569,872 | 9,242,305 | 6.166% | 6.150%–6.181% |
| CtoP rate | 288,766 | 569,872 | 50.672% | 50.542%–50.802% |
| VtoCtoP rate | 288,766 | 9,242,305 | 3.124% | 3.113%–3.136% |
| VtoP rate | 627,921 | 9,242,305 | 6.794% | 6.778%–6.810% |

Transitions are fast when they happen — median View→Cart 63 s, Cart→Purchase
92 s, View→Purchase 178 s — so the View-stage loss is not explained by users
running out of session time. Full analysis, including segment coverage and the
price-band sensitivity:
[`docs/phase5_session_funnel_diagnostics.md`](docs/phase5_session_funnel_diagnostics.md).

## 7. From stage priority to an investigation target (Phase 9)

Phase 9 translates the Robust H1 verdict into business-driver diagnostics with
observation-safe timing: every driver attribute (category, price band, brand,
product, date, hour, weekday) is fixed at the session's **first view**, so
later behavior can never define the segment whose outcome is measured.

1. **Time pattern first.** Five consecutive high/low rate blocks reconcile
   exactly to the month; a leave-one-day-out entry-mix baseline shows
   composition explains almost none of the movement (residuals −2.23 to
   +1.62 pp), and five change points survive every penalty policy — they are
   operating-log lookup dates, not named regimes.
2. **Measurement queue second.** 31.41% unknown category / 12.97% unknown
   brand at first view is materially associated with lower rates but has no
   established provenance — reconcile instrumentation before interpreting it
   as customer behavior.
3. **Target third.** Among material, well-instrumented category-price cells,
   `apparel | Q1` ranks first by benchmark-gap session-equivalents (8,999); its
   0.44% VtoC survives same-product, per-block, user-clustered-uncertainty,
   and direct-standardization stress tests.
4. **Multiplicity honesty.** Under Benjamini-Hochberg FDR control, most
   material brands and products test significant — so significance alone ranks
   nothing; effect size, volume, instrumentation, and actionability govern
   priority.

All 12 Phase 9.1 QA checks pass. Full analysis:
[`docs/phase9_business_driver_diagnostics.md`](docs/phase9_business_driver_diagnostics.md).

## 8. Reproducibility

Every executed run pins the source file and all SQL/script inputs by SHA-256
in `run_metadata.csv`, and exports aggregate-only evidence. The committed
evidence can be re-validated **without downloading anything**:

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# Validate committed evidence and contracts (no raw data required)
python scripts\check_funnel_contract.py
python scripts\check_phase5_results.py
python scripts\check_phase9_results.py
python scripts\check_powerbi_pack.py
```

A full rerun additionally requires the October source file (see
`data/SOURCE.md` for registration steps):

```powershell
python scripts\run_notebook.py notebooks\05_session_funnel_diagnostics.ipynb --timeout 1800
python scripts\run_notebook.py notebooks\09_business_driver_diagnostics.ipynb --timeout 1800
python scripts\build_powerbi_pack.py
```

## 9. Evidence governance

The part of this project most worth inspecting is how it stays honest:

- **Preregistration before outcomes** — diagnostic questions, metrics, and
  segment rules registered in `reports/phase4/*.csv` before the funnel ran;
  unsupported fixed percentage bands were retired *before* results existed.
- **One contract, one calculation path** — `docs/ANALYSIS_CONTRACT.md` binds the
  definitions; the Power BI pack reshapes validated exports and is forbidden
  from recomputing metrics; automated checks reconcile every displayed number
  back to the executed evidence.
- **Dated decision log** — `docs/CHANGELOG.md` records every methodology
  change, including the 2026-08-10 decision to remove a drafted experiment
  plan because the evidence could not justify treatment design.
- **Terminology discipline** — reader-facing stage names and formulas are
  enforced by `scripts/check_funnel_contract.py` across docs, SQL, notebooks,
  and exports.

## 10. Limitations and the next analytical step

- No checkout-start, payment, shipping, inventory, release, campaign, or order
  identifier exists in the source; purchase rows are item lines.
- Provider sessions are telemetry boundaries, not proven customer tasks.
- One month of data: no seasonality or long-term behavior claims.
- The target was selected and stress-tested on the same month; its block
  stability is descriptive, not an independent holdout.
- The analysis locates *where* sessions stop progressing, not *why*.

The next step is evidence collection, not product change: reconcile the five
boundary dates against release/tracking/catalog/traffic/campaign logs, review
the `apparel | Q1/Q2` product-detail experience qualitatively, and add PDP
exposure, CTA, sizing, inventory, delivery-promise, and error telemetry before
any remedy is defined.

## 11. Repository map

```text
├── data/          # SOURCE.md registration; raw files are gitignored, never committed
├── docs/          # binding contract, changelog, phase 3/4/5/9 reports
├── notebooks/     # executed DuckDB notebooks (profile, dictionary/replay, funnel, drivers)
├── powerbi/       # dashboard spec, DAX measures, build guide, 14-table data pack
├── reports/       # aggregate CSV evidence + bounded report artifacts per phase
│   └── screenshots/   # final Fabric report pages
├── scripts/       # notebook builders, Power BI pack builder, validation checkers
└── sql/           # 03 profile · 04 event dictionary & replay · 05 funnel · 09 drivers
```

| Document | Role |
|---|---|
| [`docs/ANALYSIS_CONTRACT.md`](docs/ANALYSIS_CONTRACT.md) | Binding analysis contract: definitions, QA rules, boundaries |
| [`docs/CHANGELOG.md`](docs/CHANGELOG.md) | Dated methodology decisions |
| [`docs/phase5_session_funnel_diagnostics.md`](docs/phase5_session_funnel_diagnostics.md) | Funnel methodology, results, sensitivities, QA |
| [`docs/phase9_business_driver_diagnostics.md`](docs/phase9_business_driver_diagnostics.md) | Driver diagnostics, target selection, robustness layer |
| [`powerbi/README.md`](powerbi/README.md) | Power BI delivery pack overview |

## 12. Portfolio context and attribution

This case study pairs with a healthcare analytics-engineering project
(`behavioral-health-resource-analysis`: Fabric medallion architecture, Direct
Lake, quality gates). Together they are two proofs from the same person: *“I
can ship trustworthy analytics systems”* and *“I can diagnose user journeys
while stopping where the evidence cannot establish cause.”*

Dataset: [eCommerce behavior data from multi category store](https://www.kaggle.com/datasets/mkechinov/ecommerce-behavior-data-from-multi-category-store)
by REES46 / Open CDP, via Kaggle. The dataset is publicly available; this
repository redistributes only aggregate, identifier-free derived tables.

Code and documentation are released under the [MIT License](LICENSE). The
license does not cover the upstream Kaggle dataset, which retains its own
terms.
