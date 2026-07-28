# DAX measures

Create a dedicated calculated table from **Modeling → New table**:

```DAX
_Measures =
DATATABLE (
    "Placeholder", STRING,
    { { "Measures" } }
)
```

Hide `_Measures[Placeholder]`, then create the following measures under
`_Measures`. Use `DIVIDE` for rates so zero or blank denominators return blank.

## Executive KPI measures

```DAX
View Sessions =
SUM ( kpi_snapshot[view_sessions] )

VtoC Sessions =
SUM ( kpi_snapshot[vtoc_sessions] )

VtoC Rate =
DIVIDE ( [VtoC Sessions], [View Sessions] )

View Stage Loss =
[View Sessions] - [VtoC Sessions]

VtoCtoP Sessions =
SUM ( kpi_snapshot[vtoctop_sessions] )

CtoP Rate =
MAX ( kpi_snapshot[ctop_rate] )

VtoCtoP Rate =
DIVIDE ( [VtoCtoP Sessions], [View Sessions] )

Unknown Category Share =
DIVIDE (
    SUM ( kpi_snapshot[unknown_category_sessions] ),
    [View Sessions]
)

Unknown Brand Share =
DIVIDE (
    SUM ( kpi_snapshot[unknown_brand_sessions] ),
    [View Sessions]
)

Target Eligible Sessions =
SUM ( kpi_snapshot[target_eligible_sessions] )

Target VtoC Sessions =
SUM ( kpi_snapshot[target_vtoc_sessions] )

Target VtoC Rate =
DIVIDE ( [Target VtoC Sessions], [Target Eligible Sessions] )

Target Denominator Share =
DIVIDE ( [Target Eligible Sessions], [View Sessions] )

Target Benchmark Gap Sessions =
SUM ( kpi_snapshot[target_benchmark_gap_sessions] )

Standardized Target Rate =
MAX ( kpi_snapshot[standardized_target_rate] )

Standardized Comparator Rate =
MAX ( kpi_snapshot[standardized_comparator_rate] )

Standardized Rate Gap =
[Standardized Target Rate] - [Standardized Comparator Rate]

Source Period =
FORMAT ( MIN ( kpi_snapshot[source_period_start] ), "MMM d, yyyy" )
    & " – "
    & FORMAT ( MAX ( kpi_snapshot[source_period_end] ), "MMM d, yyyy" )
    & " UTC"
```

## Daily and rate-block measures

```DAX
Daily View Sessions =
SUM ( fact_daily_vtoc[view_sessions] )

Daily VtoC Sessions =
SUM ( fact_daily_vtoc[vtoc_sessions] )

Daily VtoC Rate =
DIVIDE ( [Daily VtoC Sessions], [Daily View Sessions] )

Mix Expected VtoC Rate =
DIVIDE (
    SUMX (
        fact_daily_vtoc,
        fact_daily_vtoc[view_sessions]
            * fact_daily_vtoc[entry_mix_expected_vtoc_rate]
    ),
    [Daily View Sessions]
)

Residual vs Entry Mix =
[Daily VtoC Rate] - [Mix Expected VtoC Rate]

Block View Sessions =
SUM ( fact_rate_block[view_sessions] )

Block VtoC Sessions =
SUM ( fact_rate_block[vtoc_sessions] )

Block VtoC Rate =
DIVIDE ( [Block VtoC Sessions], [Block View Sessions] )

Block Mix Expected VtoC Rate =
DIVIDE (
    SUMX (
        fact_rate_block,
        fact_rate_block[view_sessions]
            * fact_rate_block[entry_mix_expected_vtoc_rate]
    ),
    [Block View Sessions]
)

Block Residual vs Entry Mix =
[Block VtoC Rate] - [Block Mix Expected VtoC Rate]
```

## Funnel and transition measures

```DAX
Stage Sessions =
SUM ( fact_funnel_stage[reached_sessions] )

Stage Lost Sessions =
SUM ( fact_funnel_stage[lost_from_prior_stage] )

Stage Conversion from Prior =
DIVIDE (
    SUM ( fact_funnel_stage[reached_sessions] ),
    SUM ( fact_funnel_stage[eligible_sessions] )
)

Median Transition Seconds =
MAX ( fact_transition_time[median_seconds] )

P90 Transition Seconds =
MAX ( fact_transition_time[p90_seconds] )
```

## Segment and adjusted-association measures

```DAX
Segment Eligible Sessions =
SUM ( fact_driver_priority[eligible_sessions] )

Segment VtoC Sessions =
SUM ( fact_driver_priority[progressed_sessions] )

Segment VtoC Rate =
DIVIDE ( [Segment VtoC Sessions], [Segment Eligible Sessions] )

Benchmark Gap Sessions =
SUM ( fact_driver_priority[benchmark_gap_sessions] )

Segment Denominator Share =
DIVIDE ( [Segment Eligible Sessions], [View Sessions] )

Comparison Eligible Sessions =
SUM ( fact_target_stability[eligible_sessions] )

Comparison VtoC Sessions =
SUM ( fact_target_stability[progressed_sessions] )

Comparison VtoC Rate =
DIVIDE ( [Comparison VtoC Sessions], [Comparison Eligible Sessions] )

Crude Association Rate =
MAX ( fact_adjusted_association[crude_vtoc_rate] )

Standardized Association Rate =
MAX ( fact_adjusted_association[standardized_vtoc_rate] )
```

## Experiment and data-quality measures

```DAX
Selected Absolute MDE =
SELECTEDVALUE ( fact_experiment_sizing[absolute_mde] )

Independent Total Sessions =
SELECTEDVALUE ( fact_experiment_sizing[independent_total_sessions] )

Cluster Adjusted Total Sessions =
SELECTEDVALUE ( fact_experiment_sizing[cluster_adjusted_total_sessions] )

Minimum Run Days =
SELECTEDVALUE ( fact_experiment_sizing[planning_minimum_calendar_days] )

Data Quality Affected Sessions =
SUM ( fact_data_quality[affected_sessions] )

Data Quality Eligible Sessions =
SUM ( fact_data_quality[eligible_sessions] )

Data Quality Affected Share =
DIVIDE ( [Data Quality Affected Sessions], [Data Quality Eligible Sessions] )
```

## Format strings

Apply these formats in Model view:

| Measures | Format |
|---|---|
| Session/count measures | `#,0` |
| Rate/share measures | `0.00%` |
| Residuals and rate gaps | `+0.00%;-0.00%;0.00%` |
| Benchmark-gap sessions | `#,0.0` |
| Transition seconds | `#,0 "sec"` |
| Minimum run days | `0 "days"` |

Do not sum source rate columns directly in visuals. Use the measures above, or
use `MAX` only for one-row-per-group values such as standardized rates.
