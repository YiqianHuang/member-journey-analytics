# Phase 10 Power BI delivery pack

This folder is the Fabric Lakehouse and Power BI implementation handoff for
E-commerce Journey Diagnostics. It turns the validated Phase 5 and Phase 9
aggregate evidence into a four-page Direct Lake portfolio report without
creating a second metric-calculation path.

## What is ready

- `data/`: 16 modeled, aggregate CSV tables plus source and output manifests.
- `theme.json`: an optional custom report theme; the same palette is documented
  for Fabric web editors that do not expose JSON theme upload.
- `DAX_MEASURES.md`: copy-ready measures, home-table placement, and formats.
- `DASHBOARD_SPEC.md`: page layouts, chart contracts, filters, and interactions.
- `BUILD_GUIDE.md`: exact Lakehouse Files → Delta tables → Direct Lake semantic
  model → Fabric web report sequence.
- `scripts/build_powerbi_pack.py`: reproducibly rebuilds the import tables.
- `scripts/check_powerbi_pack.py`: reconciles the pack to Phase 5/9 evidence.
- Completed Fabric implementation: 16 Lakehouse `dbo` Delta tables, Direct Lake
  semantic model, documented DAX measures, and four-page web report.

The data covers October 1–31, 2019 UTC. The current validated analytical run
was built at `2026-07-28T21:43:33+00:00`. Every table is aggregate; no raw user
or session identifier is exported.

## Fabric completion status

The Lakehouse tables, Direct Lake semantic model, documented relationships and
measures, native visuals, slicers, and displayed-number QA are complete in the
Fabric workspace. The report contains Executive overview, Time & operations,
Segment opportunity, and Experiment & data quality pages. A local `.pbix` is
optional and not required. PDF and PNG exports have not been saved locally.
Optional Executive overview decoration was omitted where the Fabric canvas did
not have space; the validated charts, measures, filters, and tables are the
completed analytical delivery.

Use `BUILD_GUIDE.md` to reproduce the Fabric implementation and
`DASHBOARD_SPEC.md` to audit each page.

## Rebuild and validate

From the repository root:

```powershell
python scripts/build_powerbi_pack.py
python scripts/check_powerbi_pack.py
```

The builder reshapes reviewed exports only. It does not query raw events,
re-estimate the funnel, select a new target, or recalculate a new statistical
analysis.

## Interpretation boundary

- `benchmark-gap sessions` is a descriptive priority quantity, not recoverable
  volume or expected uplift.
- The `apparel | Q1` gap is an adjusted historical association, not a causal
  product effect.
- Rate blocks and formal change points require external operational logs before
  a business cause can be assigned.
- Brand/product significance is not a practical-priority score.
- The experiment remains a prospective paper design; no live test result exists.
