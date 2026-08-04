# Power BI dashboard specification

## Dashboard brief

**Primary audience:** a hiring manager, product/growth analytics lead, or PM
reviewing the project in 3–5 minutes.

**Decision question:** where is same-session progression weakest, what evidence
supports the priority, which observable segment should be investigated, and
what should the team test next?

**Delivery mode:** a four-page, 16:9 Power BI report using imported aggregate
CSV snapshots. It is a portfolio analysis, not a live operational monitor.

**Default-view hierarchy:** outcome → movement → diagnosis → action. The
full-month KPI cards stay fixed. Page-specific slicers affect only visuals whose
grain supports that filter.

## Visual system

- Canvas: 1280 × 720, white.
- Font: Segoe UI.
- Primary evidence: blue `#2F6BFF`.
- Comparator / expected: gold `#D6A64B`.
- Negative or below-reference difference: orange `#D97745`.
- Supporting / neutral: charcoal `#1F2937`, grey `#9CA3AF`, pale grey
  `#F3F4F6`.
- Use at most two non-neutral colors in one chart, plus neutrals.
- Do not rely on color alone: use direct labels, line style, ordering, and
  signed values.
- Chart titles are neutral and descriptive. Put the interpretation in a short
  subtitle or adjacent callout.
- Standard bars start at zero. Residual charts show a visible zero line.

## Page 1 — Executive overview

**Page question:** What is the diagnostic priority and the recommended next
decision?

**Header**

- Title: `E-commerce journey diagnostics`
- Subtitle: `Same-session View → Cart → Purchase | Oct 1–31, 2019 UTC`
- Right-side badge: `Validated snapshot · 14/14 Phase 5 QA · 14/14 Phase 9 QA`

**Top KPI strip**

| Card | Measure | Display |
|---|---|---|
| View Sessions | `[View Sessions]` | `9.24M` |
| VtoC Rate | `[VtoC Rate]` | `6.17%` |
| View Stage Loss | `[View Stage Loss]` | `8.67M` |
| Target VtoC Rate | `[Target VtoC Rate]` | `0.44%` |
| Unknown Category Share | `[Unknown Category Share]` | `31.41%` |

**Visual 1: Ordered funnel stage reach**

- Native visual: horizontal clustered bar.
- Y-axis: `fact_funnel_stage[stage_name]`.
- X-axis: `[Stage Sessions]`.
- Sort: `stage_order` ascending.
- Color: primary blue; direct-label all counts.
- Subtitle: `Each session counts once; stages require strict same-session event order.`
- Purpose: show that the largest absolute loss occurs before Cart without
  distortion from funnel geometry.

**Visual 2: Actual vs entry-mix expected VtoC by observed block**

- Native visual: clustered column.
- X-axis: `dim_rate_block[block_label]`.
- Values: `[Block VtoC Rate]`, `[Block Mix Expected VtoC Rate]`.
- Colors: blue actual, gold expected.
- Y-axis: percent, starts at zero.
- Subtitle: `Five descriptive blocks; expected rate controls only for observed first-view category-price mix.`
- Purpose: show that time variation remains after the observed entry-mix
  baseline.

**Decision callout**

Use a text box, not a KPI:

> Prioritize View-to-Cart diagnosis. Investigate instrumentation and external
> operating changes first, then run a targeted apparel | Q1 PDP-to-cart test.
> The historical gap prioritizes investigation; it is not expected uplift.

Add a small source line:
`Source: validated Phase 5 and Phase 9 aggregate outputs.`

## Page 2 — Time & operations

**Page question:** When did VtoC performance move beyond the observed entry-mix
baseline, and what external evidence is still needed?

**Controls**

- `dim_date[date]` between slicer; default full month.
- `dim_rate_block[block_label]` single/multi-select slicer.
- Do not sync the date slicer to other pages.

**Visual 1: Daily actual and entry-mix expected VtoC rate**

- Native visual: line chart.
- X-axis: `dim_date[date]`, continuous.
- Values: `[Daily VtoC Rate]`, `[Mix Expected VtoC Rate]`.
- Actual: blue solid line with markers.
- Expected: charcoal or gold dashed line.
- Subtitle: `31 complete UTC dates; expected values are leave-one-day-out category-price mix baselines.`
- Tooltip: date, block label, View sessions, VtoC sessions, both rates,
  residual.

**Visual 2: Daily residual vs entry mix**

- Native visual: column chart.
- X-axis: `dim_date[date]`.
- Y-axis: `[Residual vs Entry Mix]`.
- Conditional color: blue for non-negative, orange for negative.
- Show zero reference line and signed percentage-point labels in tooltip.
- Subtitle: `Actual minus expected; direction is descriptive, not causal.`

**Visual 3: Consensus change points**

- Native visual: table.
- Fields: boundary date, direction, median rate change, minimum rate change,
  maximum rate change, policy count.
- Filter: `supported_by_all_policies = true`.
- Sort: `boundary_order`.
- Purpose: exact lookup of the five dates that survive all three policies.

**Visual 4: Block operating baseline**

- Native visual: matrix or table.
- Rows: block label, rate state.
- Values: View sessions, VtoC sessions, Block VtoC rate, Block expected rate,
  Block residual.

**Operational caveat**

> Match Oct 4, 7, 14, 18, and 28 against release, tracking, catalog, traffic,
> campaign, merchandising, and inventory logs before naming a business cause.

## Page 3 — Segment opportunity

**Page question:** Which observable slice is actionable enough to investigate,
and does the selected target remain weak under descriptive robustness checks?

**Controls**

- Driver-level slicer from `fact_driver_priority[driver_level]`, default
  `Category + price`.
- For the default opportunity visual, lock visual filters to
  `material_segment = true`, `well_instrumented = true`, and exclude category
  `unknown`. Also require `[Benchmark Gap Sessions] > 0` so Power BI Top N tie
  behavior cannot retain zero-gap rows.
- Optional block slicer from `dim_rate_block[block_label]`.

**Visual 1: Category-price benchmark-gap priority**

- Native visual: horizontal bar.
- Y-axis: `fact_driver_priority[segment_value]`.
- X-axis: `[Benchmark Gap Sessions]`.
- Sort descending; show up to the top 8 strictly positive gaps.
- Blue bars; highlight `is_selected_target = true` with orange.
- Tooltip: eligible sessions, VtoC sessions, VtoC rate, Wilson interval,
  denominator share, same-product VtoC rate.
- Subtitle: `Known, material category-price slices; session-equivalents are a descriptive priority quantity.`

**Visual 2: Target, all-other, and block VtoC rate**

- Native visual: clustered column.
- X-axis: `dim_rate_block[block_label]`.
- Legend: `fact_target_stability[comparison_group]`.
- Value: `[Comparison VtoC Rate]`.
- Colors: target orange, all-other blue, block portfolio grey.
- Subtitle: `The full-month-selected target is evaluated descriptively in all five blocks; this is not a holdout.`
- Use a visible legend and direct labels where they fit.

**Visual 3: Crude vs standardized association**

- Native visual: clustered column.
- X-axis: `fact_adjusted_association[comparison_group]`.
- Values: `[Crude Association Rate]`,
  `[Standardized Association Rate]`.
- Colors: light/open blue for crude, blue for standardized.
- Subtitle: `Standardized over block, 6-hour UTC band, weekday, and brand completeness; common support = 100%.`

**Target evidence card**

Use a multi-row card or compact table:

- Target: `apparel | Q1`
- Eligible sessions: `157,036` (`1.70%` of View sessions)
- Ordered VtoC: `684`
- VtoC rate: `0.44%`
- User-clustered 95% interval: `0.40%–0.47%`
- Standardized gap vs all other: `-5.83 pp`
- Benchmark-gap session-equivalents: `8,998.7`

Add:

> Statistical significance in brand/product scans is not a priority score.
> Product, channel, device, promotion, inventory, performance, and UI context
> are unavailable or uncontrolled.

## Page 4 — Experiment & data quality

**Page question:** What should be tested, what is the decision rule, and what
must be fixed or monitored first?

**Controls**

- Single-select MDE slicer:
  `fact_experiment_sizing[mde_label]`.
- Default: `+0.50 pp`.

**Visual 1: Experiment sizing**

- Native visual: two-card comparison plus compact table.
- Cards: `[Independent Total Sessions]`,
  `[Cluster Adjusted Total Sessions]`.
- Table: MDE, baseline rate, treatment rate, adjusted sessions per arm, adjusted
  total sessions, minimum run days.
- Subtitle: `The +0.50 pp plan requires 8,618 historical-cluster-adjusted sessions and at least 14 complete days.`
- Do not imply the historical benchmark gap is the experiment effect.

**Visual 2: First-view instrumentation completeness**

- Native visual: horizontal bar.
- Y-axis: `fact_data_quality[quality_dimension]`.
- X-axis: `[Data Quality Affected Share]`.
- Direct labels: 31.41% category, 12.97% brand.
- Color: orange; start at zero.
- Tooltip: affected sessions, eligible sessions, business implication.

**Visual 3: Locked paper A/B plan**

- Native visual: table.
- Rows: `plan_order`, `plan_item`, `locked_definition`.
- Sort by plan order.
- Wrap text; alternate row shading.
- Emphasize rows 4 Primary metric, 6 Guardrails, 8 Minimum run rule, and 9
  Decision rule through bold text or a subtle background.

**Visual 4: Evidence-bounded recommendations**

- Native visual: table.
- Fields: priority, recommendation, evidence type, next action, decision gate.
- Sort by priority.

**Footer boundary**

> No revenue field, checkout-step event, live experiment result, internal event
> calendar, or operational log is present. This report recommends the next
> evidence-gathering action; it does not claim historical causality.

## Interaction contract

- KPI cards never respond to date, block, segment, or MDE slicers.
- Date affects only daily visuals.
- Block affects rate-block and target-stability visuals.
- Driver level affects only the driver-priority visual.
- MDE affects only experiment sizing.
- Selecting a segment bar may filter its tooltip/detail card, but must not
  rewrite the locked `apparel | Q1` target evidence card.
- Disable cross-highlighting that produces partial totals with an incompatible
  denominator.

## Final visual QA

- All titles and subtitles fit at 100% zoom.
- Long segment and recommendation labels do not clip.
- The target/comparator distinction remains understandable in grayscale.
- Percent axes and labels show rates, not whole-number percentages.
- Residuals and gaps show an explicit sign and percentage-point context.
- Tooltips include volume or denominator context.
- The PDF and screenshots match the `.pbix` and display the source period.
