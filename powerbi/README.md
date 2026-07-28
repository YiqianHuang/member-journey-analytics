# Phase 10 Power BI delivery pack

This folder is the Power BI implementation handoff for E-commerce Journey
Diagnostics. It turns the validated Phase 5 and Phase 9 aggregate evidence into
a four-page portfolio report without creating a second metric-calculation path.

## What is ready

- `data/`: 16 modeled, aggregate CSV tables plus source and output manifests.
- `theme.json`: a restrained, color-safe report theme.
- `DAX_MEASURES.md`: copy-ready calculated table and measure definitions.
- `DASHBOARD_SPEC.md`: page layouts, chart contracts, filters, and interactions.
- `BUILD_GUIDE.md`: exact Power BI Desktop assembly and QA sequence.
- `scripts/build_powerbi_pack.py`: reproducibly rebuilds the import tables.
- `scripts/check_powerbi_pack.py`: reconciles the pack to Phase 5/9 evidence.

The data covers October 1–31, 2019 UTC. The current validated analytical run
was built at `2026-07-28T21:43:33+00:00`. Every table is aggregate; no raw user
or session identifier is exported.

## What remains in Power BI Desktop

The final `.pbix` is intentionally not fabricated outside Power BI Desktop.
The remaining work is mechanical: import the CSVs, create the documented
relationships and measures, place the specified native visuals, validate the
displayed numbers, and save/export the report.

Start with `BUILD_GUIDE.md`. Use `DASHBOARD_SPEC.md` while laying out each page.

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
