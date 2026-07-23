# Source registration — v1 primary month

| Field | Value |
|---|---|
| Download date | 2026-07-22 |
| Filename | `2019-Oct.csv.gz` |
| Path | `data/raw/2019-Oct.csv.gz` |
| URL | https://data.rees46.com/datasets/marketplace/2019-Oct.csv.gz |
| Also listed on | https://www.kaggle.com/datasets/mkechinov/ecommerce-behavior-data-from-multi-category-store |
| Compressed size | 1,741,928,540 bytes (~1.62 GiB) |
| SHA256 | `8EBCA1AD741295297368F2CF0315E3F36853A1A11768FB16BABF8C9B83838147` |
| Engine | DuckDB 1.3.2 |
| Sample rule | None — full file profiled |
| Rows | 42,448,764 events |
| Users | 3,022,290 distinct `user_id` values |
| Sessions | 9,244,421 distinct non-null `user_session` values |
| Products | 166,794 distinct `product_id` values |
| Date coverage | 2019-10-01 00:00:00 through 2019-10-31 23:59:59 UTC (31 days) |
| Cache contract | `fact_events_cache_manifest` must match source path, size, SHA256, row count, and cache schema version before reuse |
| Profile refresh | Complete `phase3` schema rebuilt on every run; `run_metadata` records profile SQL SHA256 |
| Profile artifacts | `notebooks/03_data_profile.ipynb`; `reports/phase3/` |
| Event/replay artifacts | `notebooks/04_event_dictionary_replay.ipynb`; `reports/phase4/` |

Raw file is gitignored; do not commit.
