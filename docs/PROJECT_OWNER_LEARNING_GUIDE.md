# Project owner learning guide

## Purpose

This document preserves the project-understanding and interview-preparation
context from a temporary side conversation. It is intended to be the starting
point for future study sessions after the implementation work is complete.

Repository:

```text
member-journey-analytics (local clone of YiqianHuang/member-journey-analytics)
```

Current learning goal:

> Be able to independently validate the files, trace every important dashboard
> number to its source and calculation, explain the technical decisions, and
> present the project in original language during an interview.

Understanding the project does **not** mean memorizing every generated CSV or
every line of SQL. The completion standard is being able to explain a result's
business meaning, numerator and denominator, analytical grain, implementation,
QA evidence, Power BI presentation, and limitations.

---

## Current project status

The major analytical and delivery stages are substantially complete:

- Phase 3: data-quality assessment;
- Phase 4: event dictionary, deterministic session replay, and preregistration;
- Phase 5: ordered same-session funnel diagnostics;
- Phase 9/9.1: time, segment, robustness, and the root-cause evidence boundary;
- Phase 10: Lakehouse, Direct Lake semantic model, DAX, and three-page Fabric
  Power BI report.

The repository Power BI pack reconciles the core metrics, block calculations,
segment filters, and table sorting to the validated project outputs. The final
three-page Fabric report is synchronized with the repository and contains no
experiment page or treatment recommendation.

---

## Current learning progress

Last study checkpoint: 2026-08-10.

| Learning unit | Status | Demonstrated understanding / remaining work |
|---|---|---|
| 1. Business question and data contract | Completed | Can explain session grain, valid-session rules, ordered funnel definitions, rate, loss, and the causal boundary. |
| 2. Data quality and event definitions | Approximately 80% complete | Understands missing values, duplicate events, zero price, short sessions, sessions without observed Cart before Purchase, and preregistration. Reinforce upstream-versus-current-step exclusions while tracing SQL. |
| 3. Phase 5 funnel SQL | In progress | Can distinguish event grain from session grain, explain count-once ordered flags, identify the `session_funnel` grain and multi-user exclusion, and calculate the main stage rates and losses. Next: finish event-count versus session-count reconciliation, then trace `funnel_counts`, `funnel_metrics`, and `stage_losses` in SQL. |
| 4. Phase 5 results and QA | Partially introduced | Has encountered sensitivity checks; still needs Wilson intervals, transition-time populations, segment coverage, the 14 QA checks, and the Robust evidence rule. |
| 5. Phase 9 business diagnosis | Partially introduced | Understands benchmark-gap priority, target segmentation, and standardized association at a high level; still needs systematic work on time baselines, entry-mix residuals, driver evidence, and multiple-comparison limits. |
| 6. Root-cause discovery boundary | Not formally started | Needs to separate supported observations from missing mechanisms, identify the telemetry and external logs required, and explain why the current evidence does not yet justify a treatment. |
| 7. Power BI ownership and interview delivery | Build completed; ownership practice pending | The Fabric report has been assembled, but each visual still needs to be traced through DAX, model table, CSV, and SQL, followed by 30-second, 2-minute, and 10-minute presentation practice. |

### Concepts demonstrated in Session 3 so far

- Raw data is one row per event; `phase5.session_funnel` is one row per valid
  session.
- A VtoC numerator session must contain an ordered same-session
  `view_time < cart_time` sequence; an arbitrary Cart event is insufficient.
- Repeated events do not multiply funnel contribution because each session has
  count-once Boolean stage flags.
- `WHERE distinct_users = 1` excludes session identifiers mapped to multiple
  users; null-session handling occurs upstream.
- `CtoP rate = VtoCtoP sessions / VtoC sessions` is the conditional second-stage
  rate, whereas `VtoCtoP rate = VtoCtoP sessions / View sessions` is the
  end-to-end completion rate.
- View-to-Cart is prioritized because its absolute observed session loss is
  8,672,433 versus 281,106 for Cart-to-Purchase, not merely because its
  progression rate is lower.
- The two stage rates cannot determine priority by direct percentage comparison
  because they use different denominators.

### Resume checkpoint

Continue Session 3 with this two-session example:

```text
Session A: 100 View events and 1 ordered Cart event
Session B: 1 View event and no Cart event
```

Answer before reading the SQL:

1. What does `COUNT(*) FILTER (WHERE is_view_session)` return?
2. What does `COUNT(*) FILTER (WHERE is_vtoc_session)` return?
3. What is the correct session-level VtoC rate?
4. What incorrect rate results from `Cart events / View events`?

Then trace lines 176 onward in `sql/05_session_funnel.sql` from
`funnel_counts` to `funnel_metrics` and `stage_losses`.

---

## 1. Numerical spine of the project

Learn this section before studying the implementation.

### Dataset and analytical unit

- Source period: October 2019.
- Source type: public multi-category e-commerce event log.
- Source grain: one row per event.
- Primary analytical unit: a **valid session**, not an event, user, or order.
- A valid session has a non-null `user_session` and maps to exactly one
  distinct `user_id`.
- Events from different sessions are never combined into a Phase 5 funnel.

### Ordered funnel

The main funnel is:

```text
View sessions -> VtoC sessions -> VtoCtoP sessions
```

The order rules are strict:

```text
VtoC:    view_time < cart_time
VtoCtoP: view_time < cart_time < purchase_time
```

Intermediate and repeated events are allowed. Tied timestamps do not provide
ordered evidence. Each session counts at most once per stage.

### Core results

| Metric | Result |
|---|---:|
| View sessions | 9,242,305 |
| VtoC sessions | 569,872 |
| VtoC rate | 6.1659% (6.17% displayed) |
| VtoCtoP sessions | 288,766 |
| CtoP rate | 50.6721% (50.67% displayed) |
| View-stage session loss | 8,672,433 |
| Cart-stage session loss | 281,106 |
| Unknown first-view category share | 31.41% |

The primary stage-priority conclusion is that View-to-Cart contains the larger
**observed absolute session loss**. This identifies where observed progression
is weakest; it does not identify the causal mechanism.

### Selected observable opportunity

The selected target is `apparel | Q1`.

Important definitions:

- The segment is assigned using the session's first-view category and
  first-view price.
- Q1 is the lowest price quartile in the **overall positive first-view price
  population**. It is not an apparel-specific quartile and not a product
  category.
- Q4 is the highest of the four first-view price quartiles.

| Target metric | Result |
|---|---:|
| Eligible View sessions | 157,036 |
| Ordered VtoC sessions | 684 |
| VtoC rate | 0.4356% (0.44% displayed) |
| Share of all View sessions | 1.70% |
| User-clustered 95% interval | 0.40%-0.47% |
| Benchmark-gap session-equivalents | approximately 8,998.7 |
| Standardized gap versus all other | -5.83 percentage points |

Correct arithmetic:

```text
684 / 157,036 = 0.0043557 = 0.4356% = 0.44% displayed
```

The segment was not selected because it contains the largest share of all
sessions. It was selected as the highest-priority **known, material, and
sufficiently instrumented** category-price opportunity under the registered
benchmark-gap quantity.

The standardized comparison is approximately:

```text
Standardized target rate:     0.419%
Standardized all-other rate:  6.247%
Standardized rate gap:       -5.83 percentage points
```

This is a standardized historical association. It is not a standard deviation,
causal effect, or predicted uplift.

### Root-cause discovery boundary

The source can locate session non-progression and prioritize an investigation
slice. It cannot observe delivery and return information, size selection,
inventory, CTA interaction, PDP exposure, page errors, or qualitative customer
reasoning. The project therefore stops before defining a treatment. The next
step is to collect those signals, review the product-detail experience, and
reconcile the rate boundaries with operational logs.

---

## 2. File-reading priority

### Tier 1: understand completely

Read in this order:

1. `README.md`
   - business question, project narrative, major findings, and boundaries;
2. `docs/ANALYSIS_CONTRACT.md`
   - highest-priority analytical contract;
3. `docs/phase3_data_quality.md`
   - whether the event data is safe to use and how weaknesses are handled;
4. `docs/phase4_event_dictionary_and_hypotheses.md`
   - event meanings, replay design, diagnostic questions, and preregistration;
5. `docs/phase5_session_funnel_diagnostics.md`
   - funnel results, losses, uncertainty, segments, and sensitivities;
6. `docs/phase9_business_driver_diagnostics.md`
   - time variation, entry-mix baseline, selected segment, standardization,
     recommendations and the root-cause boundary;
7. `powerbi/DAX_MEASURES.md`
   - calculations and home-table placement;
8. `powerbi/DASHBOARD_SPEC.md`
   - why each visual, filter, and interaction exists;
9. `powerbi/BUILD_GUIDE.md`
   - Lakehouse to Delta tables to Direct Lake semantic model to web report.

### Tier 2: understand structure and important logic

The four main SQL files are:

- `sql/03_profile.sql`;
- `sql/04_event_dictionary_replay.sql`;
- `sql/05_session_funnel.sql`;
- `sql/09_business_driver_diagnostics.sql`.

Do not read a long SQL file linearly on the first pass. Start from its final
output tables and trace dependencies backward. For every important CTE answer:

1. What is the input?
2. What does one row represent?
3. What is filtered or excluded?
4. What new field or population is created?
5. Which visible metric would be wrong if this CTE were wrong?

The primary QA scripts are:

- `scripts/check_funnel_contract.py`;
- `scripts/check_phase5_results.py`;
- `scripts/check_phase9_results.py`;
- `scripts/check_powerbi_pack.py`.

Understand the claims they protect; memorizing their implementation is not
required.

### Tier 3: evidence lookup, not cover-to-cover reading

The project contains many report CSVs. Prioritize these:

#### Phase 5

- `reports/phase5/funnel_metrics.csv`;
- `reports/phase5/stage_losses.csv`;
- `reports/phase5/transition_times.csv`;
- `reports/phase5/sensitivity_summary.csv`;
- `reports/phase5/qa_checks.csv`.

#### Phase 9

- `reports/phase9/observed_rate_blocks.csv`;
- `reports/phase9/daily_mix_baseline.csv`;
- `reports/phase9/category_price_priority.csv`;
- `reports/phase9/selected_investigation_target.csv`;
- `reports/phase9/target_stability_by_block.csv`;
- `reports/phase9/adjusted_target_association.csv`;
- `reports/phase9/recommendation_register.csv`;
- `reports/phase9/qa_checks.csv`.

Open other report files only when tracing a specific claim.

### Tier 4: know the purpose; line-by-line mastery is unnecessary

- `notebooks/*.ipynb`: executable presentation and audit trail;
- `scripts/build_*`: generation and packaging plumbing;
- `reports/*/report_artifact.json`: machine-readable report artifact;
- `powerbi/theme.json`: visual palette;
- manifests: source hashes, row counts, and provenance checks;
- `docs/agent-memory/*`: AI handoff memory, not the analytical logic that must
  be defended in an interview.

---

## 3. Four result-tracing exercises

### Trace 1: Why is VtoC 6.17%?

```text
ANALYSIS_CONTRACT definition
-> sql/05_session_funnel.sql
-> reports/phase5/funnel_metrics.csv
-> DAX [VtoC Rate]
-> Executive Overview KPI
```

Required explanation:

```text
VtoC sessions = valid sessions containing at least one view_time < cart_time
VtoC rate = 569,872 / 9,242,305 = 6.1659%
```

Also explain why checking whether View and Cart merely coexist in a session is
not an ordered funnel.

### Trace 2: Why prioritize View-to-Cart?

```text
funnel_metrics.csv
-> stage_losses.csv
-> sensitivity_summary.csv
-> Phase 5 report
-> Executive Overview
```

Required explanation:

- VtoC and CtoP use different denominators;
- absolute stage loss is the primary stage-priority quantity;
- the direction remains stable under registered sensitivity checks;
- `Robust` describes evidence stability, not causal certainty.

### Trace 3: Why select apparel | Q1?

```text
category_price_priority.csv
-> selected_investigation_target.csv
-> target_stability_by_block.csv
-> adjusted_target_association.csv
-> Segment opportunity page
```

Required explanation:

- first-view assignment avoids using post-outcome information;
- material and instrumentation rules protect interpretability;
- benchmark-gap sessions is a prioritization quantity, not expected uplift;
- block stability is descriptive because selection and validation use the same
  month;
- direct standardization reduces observed imbalance but does not create a
  randomized causal comparison.

### Trace 4: Why does the project stop before assigning a root cause?

```text
source field contract
-> Phase 9 limitations
-> recommendation_register.csv
-> Segment opportunity analytical stop boundary
```

Required explanation:

- the source observes events, products, category, brand, price, user, and session;
- it does not observe the proposed PDP or operational mechanisms;
- segment stability and standardization strengthen prioritization, not causality;
- the next valid action is additional evidence collection, not a specific remedy.

---

## 4. File comprehension worksheet

For every important file, fill this out in original language:

```text
File:
Question it solves:
Input:
Analytical grain:
Core transformation:
Output:
Business conclusion supported:
Most important limitation:
Dashboard number that would be wrong if this file were wrong:
```

After writing the answers, close the file and explain it aloud for 60 seconds.
Reopen it only where the explanation becomes uncertain.

---

## 5. Technical interview checklist

Be able to answer these without reading the documentation:

1. Why is the analytical grain a session rather than an event or user?
2. What makes a session valid?
3. Why does event ordering use `<` rather than `<=`?
4. Why do repeated events not multiply a session's funnel contribution?
5. What is the difference between the any-product primary funnel and the
   same-product sensitivity?
6. Why should VtoC and CtoP rates not be treated as directly comparable
   same-denominator scores?
7. Why is absolute session loss used for stage prioritization?
8. What does a Wilson interval contribute?
9. Which registered sensitivity analyses were used and why?
10. How does first-view segment assignment avoid post-outcome leakage?
11. Why can unknown-category performance not be interpreted directly as
    customer behavior?
12. Why are the observed time blocks not named business regimes?
13. What is the entry-mix expected rate?
14. What does the residual versus entry mix mean?
15. Why does a residual not establish a business cause?
16. Which observable dimensions are included in direct standardization?
17. Why does widespread statistical significance not determine business
    priority?
18. Which mechanism fields are missing from the source?
19. Why does same-product VtoC not establish a product-page cause?
20. Why are only four semantic-model relationships created?
21. Why do several aggregate tables remain disconnected?
22. Why must the full-month KPI cards ignore incompatible date, block, and
    driver slicers?

---

## 6. Seven-session learning sequence

### Session 1: business question and data contract

Read `README.md` and `ANALYSIS_CONTRACT.md`. Draw:

```text
event -> valid session -> ordered funnel -> observed loss
```

### Session 2: Phase 3 and Phase 4

Explain data readiness, event meanings, session replay, preregistration, H1,
and H2.

### Session 3: Phase 5 SQL

Trace valid sessions, ordered flags, stage populations, rates, and losses.

### Session 4: Phase 5 evidence and QA

Reconcile the funnel, uncertainty, transition time, segment coverage,
sensitivities, and evidence-strength conclusion.

### Session 5: Phase 9 diagnosis

Explain daily variation, observed blocks, entry-mix expectation, residuals,
target selection, stability, standardization, and multiple-comparison limits.

### Session 6: root-cause discovery boundary

Explain which explanations remain plausible, which fields are unavailable,
which telemetry or logs should be added, and why no treatment is yet justified.

### Session 7: Power BI ownership

For each visual, identify its source table, fields, DAX measure, filter,
relationship behavior, expected value, and decision purpose.

---

## 7. Corrections to the first English explanation

The first spoken explanation had a correct narrative order but contained these
technical errors:

1. View sessions must be written as `9,242,305`.
2. CtoP is approximately `50.67%`.
3. Unknown category is a `31.41% share`.
4. Q1 is the overall lowest first-view price quartile, not the cheapest apparel
   category.
5. Apparel Q1 is 1.70% of all View sessions, not the largest overall segment.
6. `684 / 157,036 = 0.44%`, not 1.44%.
7. `-5.83 pp` is the standardized rate gap versus all other, not a distance
   from a standard deviation.
8. The target was selected using materiality, instrumentation, and
   benchmark-gap priority, not simply raw volume or the lowest conversion rate.

Useful language replacements:

| Avoid | Prefer |
|---|---|
| session convert from view to cart | sessions that progressed from View to Cart |
| the most lost stage | the stage with the largest absolute observed loss |
| four different stages | four price quartiles / price bands |
| cheapest category of apparel | apparel sessions in the lowest first-view price quartile |
| dominates the largest part | has sufficient volume and the largest benchmark-gap quantity |
| away from the standard deviation | below the standardized all-other comparator |
| important margin | important limitation / analytical boundary |

---

## 8. Corrected English talk track

> This project analyzes an e-commerce event dataset from October 2019. I used
> a valid session as the primary analytical unit, rather than an individual
> event, user, or order. A valid session must have a non-null session ID and
> map to exactly one user.
>
> The dataset contains approximately 9.24 million View sessions. Among them,
> 569,872 sessions contained an ordered View-to-Cart progression, producing a
> VtoC rate of 6.17%.
>
> A total of 288,766 sessions completed the ordered
> View-to-Cart-to-Purchase sequence. Among sessions that reached Cart, the
> Cart-to-Purchase rate was 50.67%.
>
> In absolute terms, approximately 8.67 million sessions were lost between
> View and Cart, compared with approximately 281,000 between Cart and
> Purchase. Therefore, View-to-Cart was the larger observed progression-loss
> stage and became the primary diagnostic priority. This identifies where the
> loss occurred, but it does not explain why it occurred.
>
> I also found that 31.41% of View sessions had an unknown first-view
> category. This is a substantial instrumentation limitation, so category
> mapping and upstream event quality should be investigated before
> interpreting unknown-category behavior.
>
> For the known segments, I assigned each session using its first-view
> category and first-view price quartile. Q1 represents the lowest price
> quartile in the overall positive-price population, while Q4 represents the
> highest.
>
> The first selected business opportunity was apparel in Q1. This segment
> contained 157,036 eligible View sessions, of which only 684 progressed to
> Cart, giving it a VtoC rate of 0.44%.
>
> I did not select this segment simply because it had the largest volume or
> the lowest raw conversion rate. It was the highest-priority known, material,
> and sufficiently instrumented category-price segment based on approximately
> 8,999 benchmark-gap session-equivalents.
>
> After standardizing over observed time block, time of day, weekday, and brand
> completeness, the target rate remained approximately 5.83 percentage points
> below the all-other comparator. However, this is still a historical
> association. It is not a causal effect and should not be interpreted as a
> diagnosed product-page mechanism or expected improvement.

---

## 9. Completion standard

The project is genuinely understood when the owner can:

- draw the complete analytical pipeline without notes;
- reproduce the main rates and losses with a calculator;
- trace a randomly selected dashboard metric to its result file and DAX;
- explain the most important design decisions and alternatives;
- identify at least five data limitations without prompting;
- explain why historical associations are not causal conclusions;
- describe what would change if session validity, ordering, product matching,
  or segment assignment changed;
- present the project in 30-second, 2-minute, and 10-minute versions.

---

## 10. Prompt for the next chat

Paste this into a new window:

```text
Project path: the local clone of YiqianHuang/member-journey-analytics

Please read docs/PROJECT_OWNER_LEARNING_GUIDE.md first. This file preserves my
project-understanding and interview-preparation context from a temporary side
conversation.

Continue with Learning Session 3 from the "Resume checkpoint." Start with the
two-session event-count versus session-count exercise, then trace
`funnel_counts`, `funnel_metrics`, and `stage_losses` in
`sql/05_session_funnel.sql`. Ask me to explain each step in my own words,
challenge inaccuracies, and do not simply give me another summary.
```
