# Power BI dashboard build guide (Power BI in the browser)

This guide builds a 5-page NBA shot efficiency report at **app.powerbi.com** on
a Mac, with no Power BI Desktop. It takes about 2–3 hours the first time.

**What the web version can and can't do.** In the browser you can import an
Excel workbook, create relationships, write DAX measures and build every
visual used here. You can't use custom (marketplace) visuals, and this guide
avoids Power Query. All the shaping already happened in the Python
pipeline, so the data arrives dashboard-ready.

---

## 0. The file you upload

`exports/powerbi_web/nba_shot_dashboard_model.xlsx` (15 MB) is rebuilt by
`python etl/export_powerbi_web.py`. Each sheet holds one named Excel table:

| Table | Rows | What it is |
|---|---|---|
| **Shots** (fact) | 165,070 | Shot totals by season × player × team × zone × distance × shot family × game phase × home/away. `fga, fgm, fg3m, pts, expected_pts` |
| **Players** | 1,017 | `player_id, player_name, career_fga_5yr, latest_team` |
| **Teams** | 30 | `team_abbr, team_name` |
| **Seasons** | 5 | `season, season_start_year` |
| **Zones** | 5 | `zone_group, zone_sort, shot_value, is_three, zone_category` |
| **ShotChartLeague** | 2,455 | League shots in 2 ft × 2 ft court cells (`x_ft`, `y_ft` = feet from the basket) |
| **ShotChartPlayer** | 167,721 | Same, per player, for the 193 players with 2,000+ attempts |
| **MonthlyTrend** | 35 | Monthly attempts by type |
| **LateGameByMinute** | 12 | 4th-quarter 3PA/3PM by minutes left |
| **StatTests** | 13 | Every R hypothesis test result (effect, CI, p-value) |

Why pre-aggregated: an Excel sheet holds at most 1,048,576 rows, and the raw
fact table has 1.09M shots. Summed back up, the Shots table matches the
database exactly (1,089,147 attempts after excluding heaves). `expected_pts` is
what a league-average shooter would score on the same shots (same season and
zone). It powers the "points over expected" measures.

---

## 1. Load the data

1. Sign in at **app.powerbi.com** with your school account.
2. Optional but recommended: put the workbook in your school **OneDrive** first,
   so the model stays connected to the file.
3. Go to **My workspace → New item → Semantic model → Excel**, then pick the
   file from OneDrive, or use **Browse this device** to choose it from your Mac.
4. Power BI creates a **semantic model** named after the file. Open it, then
   choose **Open data model** and switch the top-right toggle from *Viewing*
   to **Editing**. Edits save automatically and can't be undone, so work
   carefully. Version history is available if you need to roll back.

> If the Excel option is blocked for your account, your school's admin has
> restricted uploads. Fall back to building in Excel/Google Sheets or ask IT.

## 2. Build the model (Model view)

Power BI may auto-detect some relationships. Open **Manage relationships**,
delete any that differ from this list, and create the missing ones. All are
**many-to-one (*:1), single cross-filter direction**, from the left table to
the right table:

| From (many) | To (one) |
|---|---|
| Shots[player_id] | Players[player_id] |
| Shots[team_abbr] | Teams[team_abbr] |
| Shots[season] | Seasons[season] |
| Shots[zone_group] | Zones[zone_group] |
| ShotChartLeague[season] | Seasons[season] |
| ShotChartLeague[zone_group] | Zones[zone_group] |
| ShotChartPlayer[player_id] | Players[player_id] |
| ShotChartPlayer[season] | Seasons[season] |
| ShotChartPlayer[zone_group] | Zones[zone_group] |
| MonthlyTrend[season] | Seasons[season] |

`LateGameByMinute` and `StatTests` stand alone.

Then, in the **Properties** pane:
- Set **Summarization = Don't summarize** on every ID and coordinate column:
  `player_id`, `season_start_year`, `zone_sort`, `x_ft`, `y_ft`, `minutes_left_q4`.
- Select `Zones[zone_group]` and set **Sort by column = zone_sort**, so zones
  appear Rim → Paint → Mid-Range → Corner 3 → Above the Break 3. If that
  option doesn't appear in the web editor, sort each zone visual by the
  measure instead.
- Hide the raw numeric columns on the fact tables (`fga`, `fgm`, `fg3m`, `pts`,
  `expected_pts`) so you only ever drag measures. Do this once the measures exist.

## 3. Measures

Select the **Shots** table → **New measure**, and paste each line one at a time.
Set the format in the Properties pane: % ones as **Percentage, 1 decimal**, and
points per shot as **Decimal, 3 places**.

```DAX
FGA = SUM ( Shots[fga] )
FGM = SUM ( Shots[fgm] )
3PM = SUM ( Shots[fg3m] )
3PA = CALCULATE ( [FGA], Zones[is_three] = 1 )
Points = SUM ( Shots[pts] )

FG% = DIVIDE ( [FGM], [FGA] )
3P% = DIVIDE ( [3PM], [3PA] )
eFG% = DIVIDE ( [FGM] + 0.5 * [3PM], [FGA] )
Points per Shot = DIVIDE ( [Points], [FGA] )
3PA Rate = DIVIDE ( [3PA], [FGA] )
Rim + 3 Rate = DIVIDE ( CALCULATE ( [FGA], Zones[zone_category] IN { "Rim", "Three" } ), [FGA] )
Share of FGA = DIVIDE ( [FGA], CALCULATE ( [FGA], REMOVEFILTERS ( Zones ) ) )

Expected Points = SUM ( Shots[expected_pts] )
Points Over Expected = [Points] - [Expected Points]
POE per 100 Shots = DIVIDE ( [Points Over Expected], [FGA] ) * 100
League Points per Shot = CALCULATE ( [Points per Shot], REMOVEFILTERS ( Players ), REMOVEFILTERS ( Teams ) )
PPS vs League = [Points per Shot] - [League Points per Shot]

Late-Game 3P% = CALCULATE ( [3P%], Shots[game_phase] = "Last 5 min Q4/OT" )
Rest-of-Game 3P% = CALCULATE ( [3P%], Shots[game_phase] = "Rest of game" )
Late-Game 3P% Change = [Late-Game 3P%] - [Rest-of-Game 3P%]
Home FG% = CALCULATE ( [FG%], Shots[venue] = "Home" )
Away FG% = CALCULATE ( [FG%], Shots[venue] = "Away" )

POE Rank =
IF (
    HASONEVALUE ( Players[player_name] ) && [FGA] >= 500,
    RANKX (
        FILTER ( ALLSELECTED ( Players[player_name] ), [FGA] >= 500 ),
        [Points Over Expected], , DESC
    )
)
```

On **ShotChartLeague**:
```DAX
Chart FGA = SUM ( ShotChartLeague[fga] )
Chart PPS = DIVIDE ( SUM ( ShotChartLeague[pts] ), SUM ( ShotChartLeague[fga] ) )
Chart FG% = DIVIDE ( SUM ( ShotChartLeague[fgm] ), SUM ( ShotChartLeague[fga] ) )
```
On **ShotChartPlayer**:
```DAX
Player Chart FGA = SUM ( ShotChartPlayer[fga] )
Player Chart PPS = DIVIDE ( SUM ( ShotChartPlayer[pts] ), SUM ( ShotChartPlayer[fga] ) )
```
On **MonthlyTrend**:
```DAX
Monthly 3PA Rate = DIVIDE ( SUM ( MonthlyTrend[fg3a] ), SUM ( MonthlyTrend[fga] ) )
Monthly Rim Rate = DIVIDE ( SUM ( MonthlyTrend[rim_fga] ), SUM ( MonthlyTrend[fga] ) )
Monthly Mid-Range Rate = DIVIDE ( SUM ( MonthlyTrend[midrange_fga] ), SUM ( MonthlyTrend[fga] ) )
```
On **LateGameByMinute**:
```DAX
Q4 3P% by Minute = DIVIDE ( SUM ( LateGameByMinute[fg3m] ), SUM ( LateGameByMinute[fg3a] ) )
```

**Check your numbers** with a card or table and no filters. If these match, the
model is right:

| Check | Expected |
|---|---|
| FGA | 1,089,147 |
| FG% / eFG% | 47.1% / 54.3% |
| Points per Shot | 1.087 |
| 3P% | 36.2% |
| Late-Game 3P% vs Rest-of-Game 3P% | 32.8% vs 36.6% |
| Points per Shot, Zones = Rim, Seasons = 2025-26 | 1.342 |
| Points Over Expected, Kevin Durant, 2025-26 | ≈ +282 |

## 4. Create the report

From the semantic model choose **Create report → Start from scratch**.
Set **View → Page view → Fit to page** and use a 16:9 canvas. Use a consistent
look: navy `#1F4E79` for primary, red `#C0392B` for "worse/late", grey
`#7F7F7F` for league reference lines. Put a text-box title and a one-line
takeaway at the top of every page; recruiters read the headline first.

### Page 1: League Overview: "Where the points come from"
- **Slicers** (top row): `Seasons[season]` (dropdown) and `Teams[team_abbr]` (dropdown).
- **5 cards**: `FGA`, `FG%`, `eFG%`, `Points per Shot`, `3PA Rate`.
- **Clustered bar**: Y = `Zones[zone_group]`, X = `Points per Shot`. Turn on data
  labels. Add a constant line at 1.087 (league average) in the Analytics pane if available.
- **Line chart**: X = `Seasons[season]`, Y = `Share of FGA`, Legend = `Zones[zone_group]`.
  It shows the mid-range shrinking from 12.8% to ~10%.
- **Line chart**: X = `MonthlyTrend[month]`, Y = `Monthly 3PA Rate`,
  `Monthly Rim Rate` and `Monthly Mid-Range Rate`.
- Takeaway text: *"Rim shots and corner 3s return 1.16–1.34 points per shot; mid-range returns 0.83."*

### Page 2: Shot Charts
- **League shot chart (scatter chart)**:
  - Values = `ShotChartLeague[cell_id]` (one dot per court cell)
  - X axis = `ShotChartLeague[x_ft]` (set aggregation to **Average**)
  - Y axis = `ShotChartLeague[y_ft]` (**Average**)
  - Size = `Chart FGA`
  - Format → Markers → Color → **fx** → Gradient on `Chart PPS`: min 0.6 = red,
    center 1.0 = light grey, max 1.4 = navy.
  - Format the X axis range −25 to 25 and the Y axis range −5 to 30, and hide the
    gridlines. Size the visual roughly 5:3.5 wide:tall so the court isn't stretched.
  - Tooltips: add `Chart FG%`, `Chart FGA`, `ShotChartLeague[zone_group]`.
- **Slicers**: `Seasons[season]`, `Zones[zone_group]`.
- **Player shot chart**: copy the scatter and swap in the `ShotChartPlayer` fields and
  the `Player Chart FGA` / `Player Chart PPS` measures. Add a `Players[player_name]` slicer
  set to **Single select** with search on. Filter that slicer to
  `career_fga_5yr ≥ 2000` (Filters pane → this visual).
- Takeaway: *"Blue = efficient. The rim and the corners glow; the mid-range is red."*

### Page 3: Player Efficiency
- **Slicer**: `Seasons[season]` (default to 2025-26).
- **Table**: `Players[player_name]`, `Players[latest_team]`, `FGA`, `eFG%`, `Points per Shot`,
  `Points Over Expected`, `POE per 100 Shots`, `POE Rank`.
  - Filter pane → this visual → `FGA` **is greater than or equal to 500**.
  - Conditional formatting → background color on `Points Over Expected` (red → white → navy)
    and data bars on `FGA`.
  - Sort by `Points Over Expected`, descending.
- **Bar chart**: "Top 10 shot-makers": Y = `Players[player_name]`, X = `Points Over Expected`,
  with a Filters pane **Top N = 10 by Points Over Expected** on player_name.
- **Scatter**: Values = `Players[player_name]`, X = `3PA Rate`, Y = `eFG%`, Size = `FGA`
  (same ≥ 500 FGA filter). It shows that volume three-point shooters and rim finishers
  both reach high eFG%.
- Takeaway: *"Points over expected credits shot-making, not just shot selection."*

### Page 4: Team Shot Diet
- **Slicer**: `Seasons[season]`.
- **Scatter**: Values = `Teams[team_abbr]`, X = `Rim + 3 Rate`, Y = `Points per Shot`.
  Turn on category labels and add a trend line from the Analytics pane if available.
- **100% stacked bar**: Y = `Teams[team_abbr]`, X = `FGA`, Legend = `Zones[zone_group]`.
- **Table**: team, `Points per Shot`, `PPS vs League`, `Rim + 3 Rate`.
- Takeaway: *"Shot diet alone barely predicts team efficiency (r ≈ 0.10 in 2025-26). Making shots matters."*

### Page 5: Hypothesis Tests (A/B results from R)
- **Cards**: `Late-Game 3P%`, `Rest-of-Game 3P%`, `Late-Game 3P% Change`.
- **Line chart**: X = `LateGameByMinute[minutes_left_q4]`, Y = `Q4 3P% by Minute`.
  Set the X axis **type = Categorical**, then sort by minutes_left_q4 **descending**
  (the "…" menu → Sort axis) so time runs left to right toward the buzzer.
- **Clustered column**: X = `Zones[zone_group]` filtered to Corner 3 and Mid-Range,
  Y = `FG%` and `Points per Shot`. It shows mid-range makes more often but is worth less.
- **Table** from `StatTests`: `question`, `method`, `group_a`, `group_b`, `value_a`,
  `value_b`, `diff`, `ci_low`, `ci_high`, `p_value_display`, `effect_size`, `result`.
  Turn off totals and set word wrap on.
- Text box explaining the method: *"Two-proportion z-tests, game-clustered bootstrap
  CIs, within-player paired t-tests and logistic regression (R). Every test reports
  an effect size, because with 1M shots nearly everything is 'significant'."*

## 5. Finish and share

- **Save** the report (File → Save) as "NBA Shot Efficiency 2021-26".
- A free license can't share from My workspace, so for your portfolio:
  - **File → Export → PDF** (or PowerPoint) for a static copy.
  - Take a screenshot of each page (⌘⇧4), save them to `docs/dashboard/`, and add them to the
    README. Screenshots are what most reviewers will actually look at.
- If you update the data later, rerun `python run_pipeline.py --skip-extract` and
  `python etl/export_powerbi_web.py`. If the workbook lives in OneDrive, replace the
  file there and the model syncs within about an hour.

## Résumé bullet suggestion

> Built a 5-page Power BI dashboard on a star-schema model (10 tables, 30+ DAX
> measures incl. points-over-expected and RANKX) over 1.09M NBA shots, with
> interactive shot charts and A/B test results from R.
