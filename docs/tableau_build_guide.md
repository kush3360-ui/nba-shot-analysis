# Tableau Public dashboard build guide (Mac)

This guide builds a 5-dashboard NBA shot efficiency workbook in **Tableau Desktop
Public Edition**, which is free and runs on macOS. It takes about 2–3 hours the
first time. When you finish, you get a public link to put on your résumé and
LinkedIn.

---

## 0. Install and sign in

1. Download **Tableau Desktop Public Edition** from
   <https://www.tableau.com/products/public/download> and install it like any Mac app.
2. Create a free **Tableau Public** profile. A personal email works. You need it to publish.

Public Edition limits: 15 million rows per data source (we use 1.09M), text/CSV
and Excel connectors only, extracts instead of live connections, and anything
you publish is **public**. That's fine here, since it's public NBA data, and a
public link is exactly what a portfolio needs.

## 1. Files

| File | What it is |
|---|---|
| `exports/tableau/nba_shots.csv` | **One row per shot**, 1,089,147 rows × 28 columns (heaves excluded). Created by `python run_pipeline.py --skip-extract`. |
| `exports/stats/hypothesis_test_results.csv` | Every R hypothesis test result (effect, CI, p-value). Created by `Rscript analysis_r/run_all.R`. |
| `tableau/court_halfcourt.png` | To-scale half-court drawing in the shot data's own coordinates, used as the shot-chart background. |

Key columns in `nba_shots.csv`:
- **`loc_x`, `loc_y`**: shot location in tenths of a foot, with the basket at (0, 0).
- **`expected_points`**: the league-average points per shot for that season and
  zone. It's what an average shooter would score on the same shot.
- **`game_phase`**: `Last 5 min Q4/OT` or `Rest of game`.
- **`minutes_left_in_period`**: 0–11.
- **`zone_sort`**: 1–5, used to put zones in court order.

## 2. Connect the data

1. Open Tableau Public → **Connect → To a File → Text file** → `exports/tableau/nba_shots.csv`.
2. In the data grid, fix the types by clicking the icon above each column header:
   - `shot_id`, `game_id`, `player_id` → **String**. These are IDs, not numbers, and
     `game_id` has leading zeros.
   - `game_date` → **Date**.
   - Leave everything else as detected.
3. Rename the data source (top left) to **NBA Shots**.
4. Add a second connection: **Data → New Data Source → Text file** →
   `exports/stats/hypothesis_test_results.csv`, and name it **Stat Tests**.
   No relationship is needed, because it's only used on one table.
5. Go to Sheet 1. In the Data pane, right-click `Player Id`, `Period`,
   `Minutes Left In Period` and `Zone Sort` → **Convert to Dimension**.

## 3. Calculated fields

Right-click in the Data pane → **Create Calculated Field**, and paste each one.
Format percentages as **Percentage, 1 decimal** (right-click the field →
Default Properties → Number Format) and Points per Shot as **Number, 3 decimals**.

```
// --- volume and accuracy
FGA                  COUNT([Shot Id])
FGM                  SUM([Shot Made])
3PA                  SUM([Is Three])
3PM                  SUM([Shot Made] * [Is Three])
FG%                  [FGM] / [FGA]
3P%                  [3PM] / [3PA]
eFG%                 ([FGM] + 0.5 * [3PM]) / [FGA]
Points per Shot      SUM([Points]) / [FGA]
3PA Rate             [3PA] / [FGA]
Rim + 3 Rate         SUM(IF [Zone Group] = "Rim (Restricted Area)" OR [Is Three] = 1 THEN 1 ELSE 0 END) / [FGA]

// --- shot-making over expected
Points Over Expected SUM([Points]) - SUM([Expected Points])
POE per 100 Shots    [Points Over Expected] / [FGA] * 100

// --- league reference (ignores team/player filters)
League PPS (Season)  { FIXED [Season] : SUM([Points]) / COUNT([Shot Id]) }
PPS vs League        [Points per Shot] - MIN([League PPS (Season)])

// --- qualification filters (level-of-detail expressions)
Player Season FGA    { FIXED [Season], [Player Id] : COUNT([Shot Id]) }
Qualified 500+ FGA   [Player Season FGA] >= 500
Player Career FGA    { FIXED [Player Id] : COUNT([Shot Id]) }

// --- A/B test views
Late-Game 3P%        SUM(IF [Game Phase] = "Last 5 min Q4/OT" AND [Is Three] = 1 THEN [Shot Made] END)
                     / SUM(IF [Game Phase] = "Last 5 min Q4/OT" AND [Is Three] = 1 THEN 1 END)
Rest-of-Game 3P%     SUM(IF [Game Phase] = "Rest of game" AND [Is Three] = 1 THEN [Shot Made] END)
                     / SUM(IF [Game Phase] = "Rest of game" AND [Is Three] = 1 THEN 1 END)
Late-Game 3P% Change [Late-Game 3P%] - [Rest-of-Game 3P%]

// --- shot charts
Result               IF [Shot Made] = 1 THEN "Made" ELSE "Missed" END
Hex X                HEXBINX([Loc X] / 15, [Loc Y] / 15) * 15
Hex Y                HEXBINY([Loc X] / 15, [Loc Y] / 15) * 15
```

The text before the formula on each line is the field **name**; paste only the
formula into the editor. `Hex X` and `Hex Y` group shots into hexagonal cells
about 1.5 ft across. After creating them, right-click each → **Convert to Dimension**.

**Sort zones in court order:** right-click `Zone Group` → Default Properties →
**Sort** → Sort By: **Field**, `Zone Sort`, Minimum, Ascending.

**Check your numbers** on a scratch sheet. If these match, the setup is right:

| Check | Expected |
|---|---|
| FGA (no filters) | 1,089,147 |
| FG% / eFG% | 47.1% / 54.3% |
| Points per Shot | 1.087 |
| 3P% | 36.2% |
| Late-Game 3P% vs Rest-of-Game 3P% | 32.8% vs 36.6% |
| Points per Shot, Rim, 2025-26 | 1.342 |
| Points Over Expected, Kevin Durant, 2025-26 | ≈ +282 |

## 4. Worksheets

Make one worksheet per item below and name each tab with the bold name.
Colors: navy `#1F4E79` = efficient or primary, red `#C0392B` = inefficient or late,
grey `#7F7F7F` = league reference.

**Overview**
- **KPI Tiles**: put `FGA`, `FG%`, `eFG%`, `Points per Shot` and `3PA Rate` on Text
  with Measure Names on Columns. This shows each KPI as a big number.
- **PPS by Zone**: `Zone Group` on Rows, `Points per Shot` on Columns, labels on.
  Add a reference line (Analytics pane → Reference Line → Table, Average) for the league average.
- **Shot Mix Trend**: `Season` on Columns, `FGA` on Rows → right-click → Quick Table
  Calculation → **Percent of Total** → Compute Using **Zone Group**. Put `Zone Group` on
  Color and use mark type Line.
- **Three-Point Rate by Month**: `Game Date` (continuous **Month**) on Columns and
  `3PA Rate` on Rows.

**Shot charts**
- **League Shot Chart**: `Hex X` on Columns and `Hex Y` on Rows (both continuous
  dimensions). Use mark type **Circle**, `FGA` on Size and `Points per Shot` on Color
  (diverging red → navy, centered at 1.0). Put `FG%` and `Zone Group` on Tooltip.
  - Background image: **Map → Background Images → NBA Shots → Add Image** →
    `tableau/court_halfcourt.png`. Set X Field = `Hex X` with Left **-250** and Right
    **250**, and Y Field = `Hex Y` with Bottom **-47.5** and Top **422.5**.
  - Fix both axes to the same ranges (right-click axis → Edit Axis → Fixed), hide the
    axes, and remove the gridlines (Format → Lines → None).
- **Player Shot Chart**: `Loc X` on Columns and `Loc Y` on Rows (SUM). Put `Shot Id` on
  **Detail** so every shot is its own mark, and `Result` on Color (Made = navy,
  Missed = light grey, opacity 60%). Add the same background image and axis setup,
  using `Loc X` and `Loc Y` as the fields.
  - Filter `Player Name` → right-click → **Show Filter** → single value (dropdown) with search.
  - Add `Player Career FGA` ≥ 2000 to the Filters shelf and set the player filter to
    **Only Relevant Values**, so the dropdown lists the 193 high-volume shooters.

**Players**
- **Player Leaderboard**: `Player Name` and `Team Abbr` on Rows; `FGA`, `eFG%`,
  `Points per Shot`, `Points Over Expected` and `POE per 100 Shots` as a text table
  (Measure Names/Values).
  - Filter `Qualified 500+ FGA` = True.
  - Sort by `Points Over Expected`, descending.
  - Add a rank column: drag `Points Over Expected` → Quick Table Calculation → **Rank**.
- **Top 10 Shot-Makers**: `Player Name` on Rows and `Points Over Expected` on Columns.
  Filter `Player Name` → Top → **By field: Top 10 by Points Over Expected**, plus the
  Qualified filter.
- **Volume vs Efficiency**: `3PA Rate` on Columns and `eFG%` on Rows. Put `Player Name`
  on Detail and `FGA` on Size, with the Qualified filter.

**Teams**
- **Team Diet vs Efficiency**: `Rim + 3 Rate` on Columns, `Points per Shot` on Rows,
  and `Team Abbr` on Label. Add a Trend Line from the Analytics pane; hover it to see
  R² and the p-value.
- **Team Shot Mix**: `Team Abbr` on Rows and `FGA` on Columns → Percent of Total
  (compute using Zone Group), with `Zone Group` on Color. That gives a 100% stacked bar.

**Hypothesis tests**
- **Late-Game KPI**: `Late-Game 3P%`, `Rest-of-Game 3P%` and `Late-Game 3P% Change` as text.
- **3P% by Minute**: filter `Period` = 4 and `Is Three` = 1. Put `Minutes Left In Period`
  (discrete) on Columns, then right-click → Sort → **Descending**, so time runs toward
  the buzzer. Put `FG%` on Rows (it's 3P% here, because of the filter) and use mark type
  Line. Color it red and add a reference line at 36.6%.
- **Corner 3 vs Mid-Range**: filter `Zone Group` to Corner 3 and Mid-Range. Put
  `Zone Group` on Columns and `FG%` and `Points per Shot` on Rows (dual bars). It shows
  mid-range goes in more often, but corner 3s are worth more.
- **Test Results Table** (Stat Tests source): put `Question`, `Method`, `Group A` and
  `Group B` on Rows, and `Value A`, `Value B`, `Diff`, `Ci Low`, `Ci High`, `P Value` and
  `Effect Size` as text. Format p-values in scientific notation.

## 5. Dashboards

Use **Dashboard → New Dashboard**, size **Fixed 1200 × 800**. Add a title text box
and a one-line takeaway to each, because recruiters read the headline first.
Use **Use as Filter** (the funnel icon on a sheet) or global filters for interactivity:
right-click a filter → **Apply to Worksheets → All Using This Data Source**.

1. **League Overview**: "Where the points come from"
   - Contents: KPI Tiles, PPS by Zone, Shot Mix Trend and Three-Point Rate by Month.
     Filters: Season and Team.
   - Takeaway: *Rim shots and corner 3s return 1.16–1.34 points per shot; mid-range returns 0.83.*
2. **Shot Charts**
   - Contents: League Shot Chart and Player Shot Chart side by side. Filters: Season, Zone
     Group and Player.
   - Takeaway: *Navy = efficient. The rim and the corners glow; the mid-range is red.*
3. **Player Efficiency**
   - Contents: Player Leaderboard, Top 10 Shot-Makers and Volume vs Efficiency.
     Filter: Season (default 2025-26).
   - Takeaway: *Points over expected credits shot-making, not just shot selection.*
   - Add a **dashboard action** (Dashboard → Actions → Filter) so clicking a player on
     Top 10 filters the leaderboard.
4. **Team Shot Diet**
   - Contents: Team Diet vs Efficiency and Team Shot Mix. Filter: Season.
   - Takeaway: *Shot diet alone barely predicts team efficiency (r ≈ 0.10 in 2025-26). Making shots matters.*
5. **Hypothesis Tests (R)**
   - Contents: Late-Game KPI, 3P% by Minute, Corner 3 vs Mid-Range and the Test Results Table.
   - Text box: *Two-proportion z-tests, game-clustered bootstrap CIs, within-player
     paired t-tests and logistic regression in R. Every test reports an effect size,
     because with 1M shots nearly everything is "significant".*

Optional: a **Story** (Story → New Story) that steps through the five dashboards as
"points" makes a nice guided walkthrough for interviews.

## 6. Publish and add to the portfolio

1. **File → Save to Tableau Public As…** and name it "NBA Shot Efficiency 2021-26".
   Tableau creates the extract and uploads it. Large uploads can take a few minutes.
2. On your Tableau Public profile, open the viz → **Settings**. Add a description and
   the GitHub link, and decide whether to allow downloads.
3. Copy the public URL into the README (under "Dashboard") and onto your résumé or LinkedIn.
4. Take a screenshot of each dashboard (⌘⇧4), save it to `docs/dashboard/`, and send
   them over to be added to the README.

You can also save a local copy (**File → Save As**) as a `.twbx` backup.

## Résumé bullet suggestion

> Built a 5-dashboard interactive Tableau Public report over 1.09M NBA shots,
> with hexbin shot charts on a to-scale court, LOD-based "points over expected"
> player rankings, and A/B test results from R.
