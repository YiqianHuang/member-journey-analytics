# Fabric Lakehouse to Power BI build guide

This is the primary Phase 10 delivery route:

```text
Local validated aggregates
  → Lakehouse Files
  → Lakehouse dbo Delta tables
  → Direct Lake semantic model
  → Fabric web report
  → PDF and page screenshots
```

The final portfolio artifact is a four-page report saved in the Fabric
workspace. A local `.pbix` is optional and is not required for this route.

## What is already prepared

The repository already provides:

- 16 modeled aggregate CSVs in `powerbi/data/`;
- source and output manifests;
- the semantic-model relationships;
- copy-ready DAX measures;
- four page visual specifications;
- exact number and interaction QA targets.

The work below is intentionally manual so the Fabric Lakehouse, Direct Lake,
semantic-model, DAX, and report-building workflow can be practiced end to end.

## 1. Validate the local pack

From the repository root:

```powershell
python scripts/build_powerbi_pack.py
python scripts/check_powerbi_pack.py
```

Do not rebuild the metrics in Fabric. The CSVs are already the reviewed,
aggregate Phase 5/9 results; Fabric is the governed delivery layer.

## 2. Confirm the Lakehouse Files upload

In the Fabric Lakehouse, open `Files`. The upload is complete when all 18 CSVs
appear:

- 16 model tables;
- `data_manifest.csv`;
- `source_manifest.csv`.

The two manifest files document provenance and row counts. Keep them in
`Files`, but do not convert them into model tables.

## 3. Load 16 CSVs into dbo Delta tables

This step must be completed in Fabric.

For each file in the checklist below:

1. Open the file's context menu.
2. Select **Load to tables → New table**.
3. Select schema `dbo`.
4. Use the filename without `.csv` as the new table name.
5. Confirm that the file type is CSV.
6. Select **Column header** so the first row becomes the column names.
7. Use comma as the separator.
8. Select **Load**.

Do not load the entire folder into one table. The 16 files have different
schemas and must become 16 separate Delta tables.

### Table loading checklist

| Load | CSV / target table | Expected rows | Model role |
|---|---|---:|---|
| ☐ | `dim_date` | 31 | Date dimension |
| ☐ | `dim_experiment_plan` | 10 | Paper A/B plan lookup |
| ☐ | `dim_rate_block` | 5 | Observed-block dimension |
| ☐ | `fact_adjusted_association` | 2 | Target vs all-other association |
| ☐ | `fact_changepoint_consensus` | 5 | Consensus change points |
| ☐ | `fact_daily_vtoc` | 31 | Daily VtoC trend |
| ☐ | `fact_data_quality` | 2 | Instrumentation completeness |
| ☐ | `fact_driver_priority` | 304 | Segment-priority detail |
| ☐ | `fact_experiment_sizing` | 3 | MDE scenarios |
| ☐ | `fact_funnel_stage` | 3 | Ordered funnel stages |
| ☐ | `fact_rate_block` | 5 | Block-level performance |
| ☐ | `fact_recommendation` | 3 | Evidence-bounded actions |
| ☐ | `fact_target_stability` | 15 | Five blocks × three comparison groups |
| ☐ | `fact_transition_time` | 3 | Transition-time summary |
| ☐ | `kpi_snapshot` | 1 | Full-month KPI snapshot |
| ☐ | `metric_dictionary` | 9 | Metric definitions and caveats |

Do not load:

- `data_manifest.csv`
- `source_manifest.csv`

Microsoft documents this action as
[Load to Delta Lake tables](https://learn.microsoft.com/en-us/fabric/data-engineering/load-to-tables).

## 4. Verify the dbo tables

After all loads finish:

1. Refresh the Lakehouse Explorer.
2. Expand **Tables → dbo**.
3. Confirm all 16 table names and row counts match the checklist.
4. Open each table preview and check that the first CSV row was treated as
   headers, not data.

### Data-type spot checks

The Lakehouse `Load to tables` interface infers CSV data types and does not
provide a full custom-schema editor. Check at least these fields:

| Table / columns | Expected type |
|---|---|
| `dim_date[date]`, `dim_date[month_start]` | Date |
| `fact_daily_vtoc[date]` | Date |
| All `block_id`, `*_order`, `*_sessions`, `*_days` | Whole number |
| All `*_rate`, `*_share`, `*_gap`, `*_residual*`, `*_95_*` | Decimal number |
| `material_segment`, `well_instrumented`, `recommended_scenario`, `is_*` | Boolean |
| Labels, definitions, formulas, and interpretations | Text |

Keep brand and product segment labels as text even if a value looks numeric.

If a field used by DAX is incorrectly inferred as text, stop before creating
the model. The portal cannot declare a custom source schema in this load flow;
use a Fabric notebook to reload that table with explicit casts.

## 5. Create the Direct Lake semantic model

This step must be completed in Fabric.

From the Lakehouse:

1. Confirm the 16 objects appear under **Tables → dbo**.
2. Select **New semantic model** in the Lakehouse ribbon.
3. Name it `Ecommerce Journey Diagnostics Model`.
4. Save it in the same workspace as the Lakehouse.
5. Select all 16 dbo tables in the checklist.
6. Select **Confirm**.

The resulting semantic model uses Direct Lake over the Lakehouse tables. The
CSV files themselves are not selected; only registered Delta tables can be
added.

Microsoft's current walkthrough is
[Create a semantic model and build a report](https://learn.microsoft.com/en-us/fabric/data-engineering/tutorial-lakehouse-build-report).

## 6. Open the model editor

This step must be completed in Fabric.

1. Return to the workspace.
2. Open `Ecommerce Journey Diagnostics Model`.
3. Select **Open data model** or **Open**.
4. Switch the top-right mode from **Viewing** to **Editing**.
5. Confirm all 16 tables appear in the model diagram.

Model changes are saved automatically in the web editor. If a table is missing,
return to the Lakehouse, confirm it is under `Tables → dbo`, refresh the SQL
analytics endpoint, and then update or recreate the semantic model.

## 7. Create exactly four relationships

Create the relationships by dragging the many-side field to the one-side field,
or by using **Manage relationships → New relationship**.

| From: many side | To: one side | Cardinality |
|---|---|---|
| `fact_daily_vtoc[date]` | `dim_date[date]` | *:1 |
| `fact_daily_vtoc[block_id]` | `dim_rate_block[block_id]` | *:1 |
| `fact_rate_block[block_id]` | `dim_rate_block[block_id]` | *:1 |
| `fact_target_stability[block_id]` | `dim_rate_block[block_id]` | *:1 |

For every relationship:

- Cross-filter direction: **Single**
- Make this relationship active: **Selected**
- Assume referential integrity: **Selected**, if the option appears

Leave every other aggregate table disconnected. Their grains and denominators
are different; connecting them would create false cross-filtering.

Sort:

- `dim_rate_block[block_label]` by `dim_rate_block[display_order]`;
- `fact_funnel_stage[stage_name]` by
  `fact_funnel_stage[stage_order]`;
- `fact_target_stability[comparison_group]` by
  `fact_target_stability[group_order]`;
- `fact_adjusted_association[comparison_group]` by
  `fact_adjusted_association[group_order]`.

Hide technical keys, sort columns, long source formulas, and long
interpretation fields from report view after the model is working.

## 8. Create DAX measures in the web model editor

This step must be completed in Fabric.

Use `powerbi/DAX_MEASURES.md` as the source of truth:

1. Find the measure in the placement map at the top of `DAX_MEASURES.md`.
2. Select that measure's documented home table in the Data pane.
3. Select **New measure** in the ribbon.
4. Paste one measure definition.
5. Press Enter or select the check mark to save it.
6. Apply the documented format string.
7. Repeat with the next measure and its documented home table.

The measures are grouped under their source-oriented home tables:

- executive and full-month measures → `kpi_snapshot`;
- daily measures → `fact_daily_vtoc`;
- block measures → `fact_rate_block`;
- funnel and timing measures → their corresponding funnel/timing tables;
- segment, comparison, association, experiment, and quality measures → their
  corresponding fact tables.

The home table is an organizational property. A measure's filter behavior comes
from the tables referenced inside its DAX formula, not from where the measure is
stored.

Create the measures in this order:

1. Executive KPI measures
2. Daily and rate-block measures
3. Funnel and transition measures
4. Segment and adjusted-association measures
5. Experiment and data-quality measures

Microsoft documents web DAX and relationship editing under
[Edit semantic models in the Power BI service](https://learn.microsoft.com/en-us/power-bi/transform-model/service-edit-data-models).

## 9. Run semantic-model QA before building visuals

Use **New report** temporarily or the DAX query view, if available, to validate:

| Check | Expected |
|---|---:|
| View Sessions | 9,242,305 |
| VtoC Sessions | 569,872 |
| VtoC Rate | 6.1659% underlying |
| View Stage Loss | 8,672,433 |
| CtoP Rate | 50.6721% underlying |
| VtoCtoP Rate | 3.1244% underlying |
| Unknown category share | 31.4087% |
| Unknown brand share | 12.9720% |
| Target | apparel \| Q1 |
| Target VtoC Rate | 0.4356% |
| Standardized gap vs all other | -5.8286 pp |
| Recommended +0.50 pp adjusted sample | 8,618 |
| Minimum experiment duration | 14 complete days |

Also confirm:

- `fact_daily_vtoc` has 31 rows and totals to
  9,242,305 / 569,872;
- `fact_rate_block` has five rows and totals to the same counts;
- `fact_target_stability` has 15 rows;
- the target is below `All other` in all five blocks;
- no DAX measure produces a type-conversion error.

Do not begin page formatting until these values reconcile.

## 10. Create the Fabric web report

This step must be completed in Fabric.

From the semantic model:

1. Select **New report**.
2. Choose a blank report.
3. Save it as `E-commerce Journey Diagnostics`.
4. Save it in the same workspace.
5. Set each canvas to 16:9.
6. Build the pages from `powerbi/DASHBOARD_SPEC.md`.

Use these page names:

1. `Executive overview`
2. `Time & operations`
3. `Segment opportunity`
4. `Experiment & data quality`

Use native Power BI visuals only. Do not add a pie chart, decomposition tree,
custom visual, or auto-generated narrative.

Microsoft documents the web route under
[Create reports on semantic models in Microsoft Fabric](https://learn.microsoft.com/en-us/fabric/data-warehouse/create-reports).

## 11. Apply the visual system

In the report editor, first check **View → Themes**:

- If **Browse for themes** is available, select `powerbi/theme.json`.
- If custom JSON upload is unavailable in your web editor, use the current
  built-in base theme and apply the colors from `DASHBOARD_SPEC.md` manually.

Primary palette:

- Blue: `#2F6BFF`
- Gold: `#D6A64B`
- Orange: `#D97745`
- Charcoal: `#1F2937`
- Grey: `#9CA3AF`
- Pale grey: `#F3F4F6`

The visual specification—not the JSON file—is the controlling design contract
for the Fabric-only route.

## 12. Test interactions

1. The block slicer filters block visuals and target-stability visuals only.
2. The date slicer filters the daily trend and daily residual only.
3. The MDE slicer is single-select and defaults to `+0.50 pp`.
4. The driver-level slicer defaults to `Category + price`.
5. Full-month KPI cards do not change under date or block selections.
6. Clearing selections restores every value in the QA table.

Disable cross-highlighting where a selection would create a partial numerator
with an incompatible full-month denominator.

## 13. Portfolio export

When the report is complete:

1. Save it in the workspace.
2. Export all four pages to PDF if the option is available.
3. Capture one PNG screenshot per page.
4. Record the semantic-model and report links.
5. Optionally download a `.pbix` only if the tenant and license expose that
   action; it is not required for the portfolio handoff.

Present the screenshots with the business finding first and the
Lakehouse/Direct Lake/DAX implementation second.

## Fabric completion checklist

- ☒ 18 CSVs visible under Lakehouse Files
- ☒ 16 Delta tables visible under Tables → dbo
- ☒ Row counts match the checklist
- ☒ Core date, integer, decimal, Boolean, and text types verified
- ☒ Direct Lake semantic model created with 16 tables
- ☒ Exactly four active, single-direction relationships created
- ☒ Required DAX measures created and formatted
- ☒ Semantic-model QA values reconcile
- ☒ Four report pages built
- ☒ Slicer interactions tested
- ☐ PDF and four screenshots exported locally (optional packaging step)
