# NBA Shot Efficiency Analysis

Where do NBA shots come from, which ones are worth the most, and who makes
them better than expected? This project pulls every regular-season field-goal
attempt from the last five seasons (**1.09 million shots, 2021-22 to 2025-26**),
cleans it with a Python/pandas ETL pipeline, loads it into a SQL star schema
in DuckDB, and answers the questions with SQL (CTEs and window functions).
Hypothesis and A/B tests run in R, and an interactive Tableau Public dashboard presents the results.

**Stack:** Python · pandas · nba_api · DuckDB (SQL) · R (data.table, ggplot2) · Tableau

## Pipeline

```
stats.nba.com ──extract.py──▶ data/raw/*.parquet        150 team-season pulls, cached + resumable
              ──transform.py▶ data/processed/*.parquet   dedupe, validate, type, derive features, flag issues
              ──load.py─────▶ data/nba_shots.duckdb      star schema (fact_shots + 4 dimensions)
              ──export.py───▶ exports/analysis|tableau|r CSVs for the SQL results, Tableau and R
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
  hypothesis the R A/B test confirms below.

## Hypothesis tests and A/B tests (R)

```bash
brew install r
Rscript -e 'install.packages(c("data.table","ggplot2","broom"), repos="https://cloud.r-project.org")'
Rscript analysis_r/run_all.R     # ~75 s; writes exports/stats/ and figures/
```

With a million shots almost any difference is "statistically significant", so
every test reports an **effect size and confidence interval**, and each headline
result is checked against the two ways a naive A/B test goes wrong: shots in the
same game aren't independent (**game-clustered bootstrap**), and the two groups
may contain different players (**within-player paired test**). All results are
collected in `exports/stats/hypothesis_test_results.csv`.

### Test 1 (A/B): Do players shoot worse from three late in games?
Group A = 3PA in the last 5 min of the 4th quarter or OT (47,924 shots); Group B = all other 3PA.

| Check | Result |
|---|---|
| Two-proportion z-test | 32.8% vs 36.6%, diff −3.7 pts, 95% CI [−4.2, −3.3], p < 1e-50 |
| Game-clustered bootstrap | 95% CI [−4.1, −3.3] pts: holds when shots are resampled by game |
| Within-player paired t-test | Same 294 players shoot 3.3 pts worse late (p ≈ 1e-20); 79% of them drop |
| Logistic regression (distance, corner, home, season) | Odds of a make 14.5% lower late (OR 0.855, [0.838, 0.873]) |
| Sensitivity: drop final 24 s of the clock | Still 33.7% vs 36.6% (p ≈ 1e-31), so it isn't just end-of-clock heaves |

Power check: the test could detect a gap as small as 0.9 pts at 80% power, so this is well beyond noise.
**Conclusion: reject H0.** Late-game threes go in about 3.5 points less often, and it isn't explained by who takes them or how far out they are.

![3P% by minute](figures/01_late_game_3pt_by_minute.png)

### Test 2: Is a corner three worth more than a mid-range jumper?
| Check | Result |
|---|---|
| FG% (two-proportion z-test) | Mid-range goes in *more* often: 41.6% vs 38.7% |
| Points per shot (Welch t-test) | Corner 3 = 1.16 vs mid-range 0.83, +0.33 PPS, 95% CI [0.32, 0.34] |
| Game-clustered bootstrap | 95% CI [0.32, 0.34] |
| Within-player paired t-test | Corner 3 is the better shot for **189 of 190** players (only Luka Dončić is the exception) |
| Break-even | A mid-range jumper would need to go in 58% of the time to match a corner 3 |

**Conclusion: reject H0.** The make rate favours the mid-range, but the value of the shot strongly favours the corner three. That's why the mid-range keeps shrinking.

![Corner 3 vs mid-range](figures/02_corner3_vs_midrange_by_player.png)

### Test 3: Home court and shot selection
- **Home vs away (A/B):** home teams shoot 47.4% vs 46.7% (+0.7 pts, p ≈ 1e-12), and the edge
  holds after controlling for zone, distance and season (OR 1.02). It's real, but small (Cohen's h = 0.014).
- **Shot mix by season (chi-square, 5 seasons × 5 zones):** p ≈ 0, but Cramér's V = 0.023, so a
  steady shift rather than a revolution: mid-range fell from 12.8% to 10.1% of attempts.
- **Three-point share trend (Cochran-Armitage):** rising overall (39.8% → 41.5%, p ≈ 1e-92),
  though not every year (it dipped in 2022-23).

![Shot mix](figures/03_shot_mix_by_season.png)

**Limitations:** the shot data has no score margin, so "late game" is time-based, not true clutch
time; it has no defender distance, so shot quality is approximated by zone and distance.

## Tableau dashboard

**Live dashboard:** [NBA Shot Efficiency on Tableau Public](https://public.tableau.com/shared/47X7Z57CB)

![League Overview](figures/dark_league_overview_preview.jpg)
![Team Shot Diet](figures/dark_team_shot_diet_preview.jpg)
![Hypothesis Tests](figures/dark_hypothesis_tests_preview.jpg)

`exports/tableau/nba_shots.csv` is one wide row per shot (1,089,147 rows), with
the league-average `expected_points` attached for "points over expected".
`tableau/court_halfcourt.png` is a to-scale half court drawn in R in the shot
data's own coordinates, so shot charts sit exactly on the court lines.
`tableau/NBA_Shot_Efficiency.twb` is a ready-to-open workbook generated as Tableau XML by
`tableau/build_workbook.py`, and **[docs/tableau_build_guide.md](docs/tableau_build_guide.md)** walks through the
data connection, ~25 calculated fields (eFG%, LOD expressions for league
baselines and qualification, hexbin shot charts), and 5 dashboards: League
Overview, Shot Charts, Player Efficiency, Team Shot Diet and Hypothesis Tests.

## Résumé bullets

- Built a Python/pandas ETL pipeline that pulls, cleans and validates 1.09M NBA
  shot attempts from the NBA Stats API and loads them into a DuckDB star schema.
- Wrote SQL analyses with CTEs and window functions (LAG, RANK, PERCENT_RANK,
  rolling frames) to measure efficiency by zone, player and season, including a
  "points over expected" shot-making model.
- Ran A/B and hypothesis tests in R (two-proportion z-tests, game-clustered
  bootstrap, paired t-tests, logistic regression). Showed late-game 3P% falls
  3.7 points (95% CI −4.2 to −3.3) even when each player is compared with himself.
- Published a 5-dashboard interactive Tableau Public report with hexbin shot charts
  on a to-scale court, LOD-based player rankings and the R test results.

## Repository layout

```
etl/            extract.py, transform.py, load.py, export.py
docs/           Tableau build guide
tableau/        workbook generator, generated .twb, court background image
sql/            schema.sql, analysis/01-07 *.sql
analysis_r/     R hypothesis / A/B tests (run_all.R), court image (make_court_image.R)
figures/        charts from the R tests
exports/        analysis/ and stats/ (committed), tableau/ and r/ (generated, git-ignored)
data/           raw, processed and the DuckDB file (generated, git-ignored)
run_pipeline.py one command to rebuild everything
```

Data: NBA Stats API via the open-source [`nba_api`](https://github.com/swar/nba_api) package.
