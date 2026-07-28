# Power BI Desktop build guide

This guide produces the final portfolio artifact:

- `Ecommerce_Journey_Diagnostics.pbix`
- four 16:9 report pages
- one PDF export
- four page screenshots at native report resolution

## 1. Rebuild and check the import pack

From the repository root:

```powershell
python scripts/build_powerbi_pack.py
python scripts/check_powerbi_pack.py
```

Do not proceed if either command fails.

## 2. Create the report and import the theme

1. Open Power BI Desktop and create a blank report.
2. Choose **View → Themes → Browse for themes**.
3. Select `powerbi/theme.json`.
4. Set the canvas to **16:9** and the page background to white.
5. In **Options → Data Load**, turn off automatic date/time for this file.

Microsoft documents custom theme import under
[Use report themes in Power BI](https://learn.microsoft.com/en-us/power-bi/create-reports/desktop-report-themes).

## 3. Import the model tables

Use **Home → Get data → Text/CSV** for the 16 tables listed in
`powerbi/data/data_manifest.csv`. Use the filename without `.csv` as the table
name. Do not load `data_manifest.csv` or `source_manifest.csv`.

The CSV connector workflow is documented in
[Power Query Text/CSV connector](https://learn.microsoft.com/en-us/power-query/connectors/text-csv).

Set data types before loading:

| Pattern | Type |
|---|---|
| `date`, `*_date`, `source_period_start`, `source_period_end` | Date |
| `built_at_utc` | Date/time/timezone |
| `*_sessions`, `*_users`, `*_count`, `*_order`, `*_days`, `block_id` | Whole number |
| `*_rate`, `*_share`, `*_gap`, `*_mde`, `*_effect`, `*_residual*`, `*_95_*` | Decimal number |
| `passed`, `material_segment`, `well_instrumented`, `recommended_scenario`, `is_*`, `supported_*` | True/False |
| Labels, definitions, interpretations, and formulas | Text |

Keep `product` and `brand` segment labels as text even when they look numeric.

## 4. Build the semantic model

Create only these one-to-many, single-direction relationships:

| One side | Many side | Cardinality / direction |
|---|---|---|
| `dim_date[date]` | `fact_daily_vtoc[date]` | 1:* / single |
| `dim_rate_block[block_id]` | `fact_daily_vtoc[block_id]` | 1:* / single |
| `dim_rate_block[block_id]` | `fact_rate_block[block_id]` | 1:* / single |
| `dim_rate_block[block_id]` | `fact_target_stability[block_id]` | 1:* / single |

Leave the other aggregate tables disconnected. They represent different grains
and full-month snapshots; connecting them would create ambiguous filtering or
false reconciliation.

Sort:

- `dim_rate_block[block_label]` by `dim_rate_block[display_order]`.
- `fact_funnel_stage[stage_name]` by `fact_funnel_stage[stage_order]`.
- `fact_target_stability[comparison_group]` by
  `fact_target_stability[group_order]`.
- `fact_adjusted_association[comparison_group]` by
  `fact_adjusted_association[group_order]`.

Hide surrogate keys, sort columns, source formulas, and long interpretation
columns from report view. Keep them in the model for auditability.

The model follows Microsoft's
[star schema guidance for Power BI](https://learn.microsoft.com/en-us/power-bi/guidance/star-schema):
dimensions filter and group; facts summarize at a declared grain.

## 5. Add measures

Create the `_Measures` calculated table and paste every measure from
`DAX_MEASURES.md`. Organize measures into display folders:

- `01 Executive`
- `02 Time`
- `03 Funnel`
- `04 Segments`
- `05 Experiment and quality`

Use the documented format strings. `DIVIDE` is used because it safely handles
zero or blank denominators; see Microsoft's
[DAX DIVIDE guidance](https://learn.microsoft.com/en-us/dax/best-practices/dax-divide-function-operator).

## 6. Build the four pages

Follow `DASHBOARD_SPEC.md` exactly for titles, visual types, fields, filters,
and interactions. Use only native Power BI visuals. Do not add a pie chart,
decomposition tree, custom visual, or auto-generated narrative.

Use these page names:

1. `Executive overview`
2. `Time & operations`
3. `Segment opportunity`
4. `Experiment & data quality`

## 7. Required displayed-number QA

Validate these exact values after all page filters are cleared:

| Check | Expected |
|---|---:|
| View Sessions | 9,242,305 |
| VtoC Sessions | 569,872 |
| VtoC Rate | 6.17% displayed; 6.1659% underlying |
| View Stage Loss | 8,672,433 |
| CtoP Rate | 50.67% |
| VtoCtoP Rate | 3.12% |
| Unknown category share | 31.41% |
| Unknown brand share | 12.97% |
| Target | apparel \| Q1 |
| Target VtoC Rate | 0.44% displayed; 0.4356% underlying |
| Standardized target vs all-other gap | -5.83 pp |
| Observed rate blocks | 5 |
| Consensus change points | Oct 4, 7, 14, 18, 28 |
| Recommended +0.50 pp adjusted sample | 8,618 total sessions |
| Minimum experiment duration | 14 complete days |

Then confirm:

- the daily chart has 31 dates and totals to 9,242,305 / 569,872;
- the five blocks total to the same counts;
- the target is below `All other` in every block;
- the source-period label says `Oct 1, 2019 – Oct 31, 2019 UTC`;
- no page implies the historical target gap is expected experiment uplift.

## 8. Interaction QA

1. The block slicer filters block visuals and target-stability visuals only.
2. The date slicer filters the daily trend and daily residual only.
3. The MDE slicer is single-select and defaults to `+0.50 pp`.
4. The driver-level slicer defaults to `Category + price`.
5. KPI cards remain full-month values; date or block selections must not change
   them.
6. Clear selections and verify every number returns to the required QA values.

## 9. Portfolio export

Save the `.pbix`, export all four pages to PDF, and capture one PNG screenshot
per page. In the README or application portfolio, present the screenshots with
the business finding first and the model/SQL second.

The `.pbix` and screenshots are the only remaining manual artifacts. The
analysis, model inputs, formulas, visual contracts, and validation targets are
already in this repository.
