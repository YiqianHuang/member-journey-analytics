# Power BI dashboard specification

## Dashboard brief

**Primary audience:** a hiring manager, product/growth analytics lead, or PM
reviewing the project in 3–5 minutes.

**Decision question:** where is same-session progression weakest, when does the
weakness move, which observable segment should be investigated first, and
where must the analysis stop because root-cause evidence is unavailable?

**Delivery mode:** a three-page, 16:9 Power BI report using validated aggregate
snapshots in a Direct Lake semantic model. It is a bounded portfolio analysis,
not a live monitor and not an experiment plan.

**Default-view hierarchy:** outcome → time pattern → investigation priority →
analytical stop boundary. Full-month KPI cards stay fixed. Page-specific
slicers affect only visuals whose grain supports that filter.

## Visual system

- Canvas: 1280 × 720, white.
- Font: Segoe UI.
- Primary evidence: blue `#2F6BFF`.
- Comparator / expected: gold `#D6A64B`.
- Target / below-reference: dark blue or orange with explicit legend labels.
- Supporting / neutral: charcoal `#1F2937`, grey `#9CA3AF`, pale grey
  `#F3F4F6`.
- Use at most two non-neutral colors in one chart, plus neutrals.
- Do not rely on color alone: use titles, legends, ordering, and signed values.
- Standard bars start at zero. Percentage-point differences show their sign.

## Page 1 — Executive overview

**Page question:** Which observed funnel stage should be prioritized, and does
the time pattern remain after an entry-mix baseline?

**Header**

- Title: `E-commerce journey diagnostics`
- Subtitle: `Same-session View → Cart → Purchase | Oct 1–31, 2019 UTC`

**Top KPI strip**

| Card | Measure | Display |
|---|---|---|
| View Sessions | `[View Sessions]` | `9.24M` |
| VtoC Rate | `[VtoC Rate]` | `6.17%` |
| View Stage Loss | `[View Stage Loss]` | `8.67M` |
| Investigation target VtoC rate | `[Target VtoC Rate]` | `0.44%` |
| Unknown Category Share | `[Unknown Category Share]` | `31.41%` |

**Visual 1: Ordered funnel stage reach**

- Native visual: horizontal clustered bar.
- Y-axis: `fact_funnel_stage[stage_name]`.
- X-axis: `[Stage Sessions]`.
- Sort: `stage_order` ascending.
- Subtitle: `Each session counts once; stages require strict same-session event order.`
- Purpose: show that the largest absolute session loss occurs before Cart.

**Visual 2: Block actual vs entry-mix expected VtoC**

- Native visual: clustered column.
- X-axis: `dim_rate_block[block_label]`, sorted by `display_order` B1 → B5.
- Values: `[Block VtoC Rate]`, `[Block Mix Expected VtoC Rate]`.
- Colors: blue actual, gold expected.
- Y-axis: percent, starts at zero.
- Subtitle: `Five descriptive blocks; expected rate controls only for observed first-view category-price mix.`
- Purpose: show that observed time variation remains after this limited
  composition baseline.

## Page 2 — Time & operations

**Page question:** When did VtoC performance move beyond the observed entry-mix
baseline, and which dates should be reconciled with external operating logs?

**Controls**

- `dim_date[date]` between slicer; default full month.
- `dim_rate_block[block_label]` single/multi-select slicer.
- Do not sync the date slicer to other pages.

**Visual 1: Daily actual and entry-mix expected VtoC rate**

- Native visual: line chart.
- X-axis: `dim_date[date]`, continuous.
- Values: `[Daily VtoC Rate]`, `[Mix Expected VtoC Rate]`.
- Actual: blue solid line with markers.
- Expected: gold line.
- Subtitle: `31 UTC dates; expected values are leave-one-day-out category-price mix baselines.`
- Tooltip: date, block label, View sessions, VtoC sessions, both rates, and
  residual.

**Visual 2: Consensus change points**

- Native visual: table.
- Fields: boundary date, direction, median rate change `(pp)`, minimum rate
  change `(pp)`, maximum rate change `(pp)`, and `Supporting policies`.
- Filter: `supported_by_all_policies = true`.
- Sort: `boundary_date` ascending.
- Total row: off.
- Expected dates: October 4, 7, 14, 18, and 28.
- Purpose: provide the exact operating boundaries that survive all three
  penalty policies.

**Operational caveat**

> Match the five dates against release, tracking, catalog, traffic, campaign,
> merchandising, and inventory logs before naming a business cause.

## Page 3 — Segment opportunity

**Page question:** Which observable slice should be investigated first, and
does its weakness remain visible across the five observed time blocks?

**Control**

- Driver-level slicer from `fact_driver_priority[driver_level]`, default
  `Category + price`.
- For the priority visual, require `material_segment = true`,
  `well_instrumented = true`, category not `unknown`, and
  `[Benchmark Gap Sessions] > 0`.

**Visual 1: Investigation priority by benchmark gap**

- Native visual: horizontal bar.
- Y-axis: `fact_driver_priority[segment_value]`.
- X-axis: `[Benchmark Gap Sessions]`.
- Sort descending; display up to eight strictly positive gaps.
- Tooltip: eligible sessions, VtoC sessions, VtoC rate, Wilson interval,
  denominator share, and same-product VtoC rate.
- Subtitle: `Known, material category-price slices; session-equivalents prioritize investigation and are not recoverable volume.`

**Visual 2: Apparel | Q1 VtoC vs all other sessions across blocks**

- Native visual: clustered column.
- X-axis: `dim_rate_block[block_label]`, sorted by `display_order` B1 → B5.
- Values: `[All other sessions VtoC]` and `[Apparel | Q1 VtoC]`.
- Use an explicit legend; do not expose the source value `Target` to readers.
- Y-axis: percent, starts at zero.
- Subtitle: `Apparel | Q1 remains below all-other sessions across all five observed periods.`
- Purpose: show descriptive stability without adding the block-portfolio series
  already represented by Page 1's block chart.

**Visual 3: Investigation-target evidence**

- Native visual: compact table.
- Fields should communicate: target, eligible sessions, denominator share,
  ordered VtoC sessions, VtoC rate, user-clustered interval, standardized gap,
  and benchmark-gap session-equivalents.
- Total row: off.
- Reference values: `apparel | Q1`; 157,036 sessions; 1.70%; 684 ordered VtoC;
  0.44%; 0.403%–0.468%; -5.83 pp; 8,998.7 session-equivalents.

**Analytical stop boundary**

> This analysis prioritizes Apparel | Q1 for further investigation. It does
> not identify the root cause, expected recoverable volume, or an appropriate
> treatment.

The available data do not contain PDP exposure, CTA interaction, size
selection, inventory, delivery promises, product-page errors, device/channel
context, or qualitative evidence. A product remedy or A/B test is outside the
completed project's evidence boundary.

## Interaction contract

- KPI cards never respond to date, block, or segment slicers.
- Date affects only the daily trend.
- Block affects compatible block-grain visuals only.
- Driver level affects only the driver-priority visual.
- Disable cross-highlighting that produces partial totals with incompatible
  denominators.

## Final visual QA

- Exactly three report pages are present; no experiment or recommendation page
  remains.
- All titles and subtitles fit at 100% zoom.
- Block labels display B1 → B5, and consensus boundaries display
  chronologically.
- Tables have no total row where totals have no analytical meaning.
- `Apparel | Q1` and `All other sessions` appear as reader-facing series names.
- Percent axes and labels show rates, not whole-number percentages.
- Gaps show explicit percentage-point context; tooltips include denominator
  volume.
- No visual claims a root cause, expected uplift, recoverable volume, or
  treatment effect.
