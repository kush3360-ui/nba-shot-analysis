# NBA Shot Efficiency Analysis

Where do NBA shots come from, which ones are worth the most, and who makes
them better than expected? This project pulls every regular-season field-goal
attempt from the last five seasons (**1.09 million shots, 2021-22 to 2025-26**),
cleans it with a Python/pandas ETL pipeline, loads it into a SQL star schema
in DuckDB, and answers the questions with SQL (CTEs and window functions).
Hypothesis tests in R and a Power BI dashboard build on the exported tables.

**Stack:** Python · pandas · nba_api · DuckDB (SQL) · R · Power BI

## Pipeline

```
stats.nba.com ──extract.py──▶ data/raw/*.parquet        150 team-season pulls, cached + resumable
              ──transform.py▶ data/processed/*.parquet   dedupe, validate, type, derive features, flag issues
              ──load.py─────▶ data/nba_shots.duckdb      star schema (fact_shots + 4 dimensions)
              ──export.py───▶ exports/analysis|powerbi|r CSVs for the SQL results, Power BI and R
```

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python run_pipeline.py                  # full run (~7 min, mostly API calls)
.venv/bin/python run_pipeline.py --skip-extract   # rebuild from cached raw data (~30 s)
```

### Data cleaning (etl/transform.py)
- Combine 150 team-season files and tag each shot with its season.
- Drop duplicate shot events on `(game_id, game_event_id)`; validate made/attempted
  flags, period and distance ranges. Every step logs its row counts.
- Parse dates, standardise text, map team IDs to abbreviations, derive home/away
  and opponent.
- Engineer analysis features: shot value and points, zone group (Rim, Paint,
  Mid-Range, Corner 3, Above the Break 3), distance bucket, shot family
  (dunk, layup, pull-up, step-back…), game clock, and a late-game flag
  (last 5 minutes of the 4th quarter or overtime).
- **Flag rather than delete** data-quality issues: 2,182 end-of-quarter heaves
  (excluded from analysis by the `v_shots` view) and 157 three-pointers logged
  under 22 ft.

### Database schema (sql/schema.sql)
| Table | Rows | Grain |
|---|---|---|
| `fact_shots` | 1,091,329 | one field-goal attempt |
| `dim_player` | 1,017 | player |
| `dim_team` | 30 | team |
| `dim_game` | 6,150 | game (5 × 1,230) |
| `dim_zone` | 20 | court zone × area × range |
| `league_averages` | 100 | NBA's own zone averages, for validation |
| `v_shots` (view) | 1,089,147 | denormalised, heaves excluded |

## Analysis queries (sql/analysis/)

| # | Question | SQL techniques |
|---|---|---|
| 01 | Points per shot by zone and season, share of attempts, year-over-year change | CTEs, `LAG`, `RANK`, windowed `SUM` for shares |
| 02 | Most efficient high-volume shooters (eFG%, points above league average) | CTEs, `RANK`, `PERCENT_RANK`, `QUALIFY` |
| 03 | Shot-making over expected: points vs. a league-average shooter taking the same shots | multi-CTE expected-value model, `DENSE_RANK` |
| 04 | Monthly 3PT / rim / mid-range rates with 3-month rolling and season-to-date averages | `ROWS BETWEEN` frames, named `WINDOW`s |
| 05 | Team shot diet vs. efficiency | `RANK`, windowed `AVG` and `CORR` |
| 06 | Player hot/cold streaks: 10-game rolling eFG% vs. season average | rolling frames, `ROW_NUMBER` |
| 07 | Late game vs. rest of game FG% by zone (set-up for the R A/B test) | `FILTER` pivots, z-score |

Results are in `exports/analysis/`.

## First findings

- **Shot value hierarchy is stable:** rim attempts return ~1.33 points per shot,
  corner 3s ~1.16, above-the-break 3s ~1.06, while paint floaters (~0.89) and
  mid-range jumpers (~0.83) trail every season.
- **Mid-range keeps shrinking:** from 12.8% of attempts in 2021-22 to ~10% in
  2025-26, while threes climbed to ~41.5% of all shots.
- **Shot diet alone doesn't explain team efficiency:** across teams, the share
  of rim + 3PT attempts correlates only weakly with points per shot in 2025-26
  (r ≈ 0.10). Shot-making matters as much as shot selection.
- **Shot-making over expected (2025-26):** Kevin Durant led the league at
  +282 points above what an average shooter would score on his exact shot
  mix, ahead of Shai Gilgeous-Alexander (+206) and Nikola Jokić (+203).
- **Late-game shooting drops:** in the last 5 minutes of the 4th quarter and
  overtime, above-the-break 3PT accuracy falls from 35.7% to 32.0% and corner
  3s from 39.0% to 35.6%, while rim finishing slightly *improves*. That is the
  hypothesis the R A/B test will test properly.

## Next steps

1. **Statistics / A/B testing in R** — `analysis_r/01_ab_test_late_game.R`
   is a ready starter script: two-proportion z-test (late game vs. rest),
   per-zone tests with Holm correction, and a logistic regression controlling
   for zone, distance and home court. Reads `exports/r/shots_for_testing.csv`.
   Needs R installed (`brew install --cask r` or cran.r-project.org).
2. **Power BI dashboard** — Power BI Desktop is Windows-only, so the model is
   exported as CSVs in `exports/powerbi/` (fact table + dimensions + two
   pre-aggregated tables). Import them on a Windows machine or VM, relate
   `fact_shots` to each `dim_*` on its id column, and build the dashboard.

## Repository layout

```
etl/            extract.py, transform.py, load.py, export.py
sql/            schema.sql, analysis/01-07 *.sql
analysis_r/     R hypothesis tests
exports/        analysis/ (committed), powerbi/ and r/ (generated, git-ignored)
data/           raw, processed and the DuckDB file (generated, git-ignored)
run_pipeline.py one command to rebuild everything
```

Data: NBA Stats API via the open-source [`nba_api`](https://github.com/swar/nba_api) package.
