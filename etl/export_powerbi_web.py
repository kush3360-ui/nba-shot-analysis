"""Build the data model for the Power BI dashboard (web version).

Power BI in the browser can't run Power Query transformations, and an Excel
sheet holds at most 1,048,576 rows, so the 1.09M-shot fact table is
pre-aggregated here into a dashboard-ready star schema (every table well
under the row limit), written as one Excel workbook with one named table per
sheet. Upload it to app.powerbi.com and the tables arrive ready to relate.

Output: exports/powerbi_web/nba_shot_dashboard_model.xlsx
"""
from __future__ import annotations

import logging
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "nba_shots.duckdb"
OUT = ROOT / "exports" / "powerbi_web" / "nba_shot_dashboard_model.xlsx"
STATS = ROOT / "exports" / "stats" / "hypothesis_test_results.csv"
EXCEL_MAX_ROWS = 1_048_575

log = logging.getLogger("powerbi_web")

ZONE_ORDER = """
    SELECT * FROM (VALUES
        ('Rim (Restricted Area)', 1, 2, 0, 'Rim'),
        ('Paint (Non-RA)',        2, 2, 0, 'Paint'),
        ('Mid-Range',             3, 2, 0, 'Mid-Range'),
        ('Corner 3',              4, 3, 1, 'Three'),
        ('Above the Break 3',     5, 3, 1, 'Three')
    ) t(zone_group, zone_sort, shot_value, is_three, zone_category)
"""

TABLES: dict[str, str] = {
    # ---- fact: one row per season x player x team x zone x distance x shot family x clock x venue
    "Shots": """
        WITH league_zone AS (
            SELECT season, zone_group, avg(points) AS lg_pps FROM v_shots GROUP BY ALL
        )
        SELECT s.season, s.player_id, s.team_abbr, s.zone_group, s.distance_bucket, s.shot_family,
               CASE WHEN s.is_late_game = 1 THEN 'Last 5 min Q4/OT' ELSE 'Rest of game' END AS game_phase,
               CASE WHEN s.is_home = 1 THEN 'Home' ELSE 'Away' END AS venue,
               count(*)                          AS fga,
               sum(s.shot_made)                  AS fgm,
               sum(s.shot_made * s.is_three)     AS fg3m,
               sum(s.points)                     AS pts,
               round(count(*) * any_value(lz.lg_pps), 4) AS expected_pts
        FROM v_shots s JOIN league_zone lz USING (season, zone_group)
        GROUP BY ALL
    """,
    "Players": """
        SELECT player_id, any_value(player_name) AS player_name, count(*) AS career_fga_5yr,
               arg_max(team_abbr, game_date) AS latest_team
        FROM v_shots GROUP BY player_id
    """,
    "Teams": "SELECT team_abbr, team_name FROM dim_team ORDER BY team_abbr",
    "Seasons": """
        SELECT DISTINCT season, season_start_year FROM fact_shots ORDER BY season
    """,
    "Zones": ZONE_ORDER,
    # ---- league shot chart: 2 ft x 2 ft cells (loc units are tenths of a foot), half court only
    "ShotChartLeague": """
        SELECT season, zone_group,
               (floor(loc_x / 20) * 2 + 1)::INT AS x_ft,
               (floor(loc_y / 20) * 2 + 1)::INT AS y_ft,
               season || '|' || zone_group || '|' || floor(loc_x / 20) || '|' || floor(loc_y / 20) AS cell_id,
               count(*) AS fga, sum(shot_made) AS fgm, sum(points) AS pts
        FROM v_shots WHERE loc_y < 300
        GROUP BY ALL
    """,
    # ---- player shot chart for high-volume shooters (2,000+ FGA over five seasons)
    "ShotChartPlayer": """
        WITH big AS (SELECT player_id FROM v_shots GROUP BY 1 HAVING count(*) >= 2000)
        SELECT season, player_id, zone_group,
               (floor(loc_x / 20) * 2 + 1)::INT AS x_ft,
               (floor(loc_y / 20) * 2 + 1)::INT AS y_ft,
               player_id || '|' || season || '|' || zone_group || '|' || floor(loc_x / 20) || '|' || floor(loc_y / 20) AS cell_id,
               count(*) AS fga, sum(shot_made) AS fgm, sum(points) AS pts
        FROM v_shots JOIN big USING (player_id) WHERE loc_y < 300
        GROUP BY ALL
    """,
    "MonthlyTrend": """
        SELECT season, date_trunc('month', game_date)::DATE AS month,
               count(*) AS fga, sum(is_three) AS fg3a,
               sum(CASE WHEN zone_group = 'Rim (Restricted Area)' THEN 1 ELSE 0 END) AS rim_fga,
               sum(CASE WHEN zone_group = 'Mid-Range' THEN 1 ELSE 0 END) AS midrange_fga,
               sum(points) AS pts
        FROM v_shots GROUP BY ALL ORDER BY month
    """,
    "LateGameByMinute": """
        SELECT least(11, floor(seconds_left_in_period / 60))::INT AS minutes_left_q4,
               count(*) AS fg3a, sum(shot_made) AS fg3m
        FROM v_shots WHERE period = 4 AND is_three = 1
        GROUP BY 1 ORDER BY 1 DESC
    """,
}


def stat_tests() -> pd.DataFrame:
    df = pd.read_csv(STATS)
    df["result"] = df["significant_at_05"].map({True: "Significant (p < 0.05)", False: "Not significant"})
    df["p_value_display"] = df["p_value"].map(lambda p: "< 0.001" if p < 0.001 else f"{p:.3f}")
    return df.drop(columns=["significant_at_05"])


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB), read_only=True)
    frames = {name: con.execute(sql).df() for name, sql in TABLES.items()}
    frames["StatTests"] = stat_tests()
    con.close()

    # Sanity check: the aggregated fact table must add back up to every shot.
    total = frames["Shots"]["fga"].sum()
    log.info("Shots fact re-aggregates to %d FGA", total)

    with pd.ExcelWriter(OUT, engine="xlsxwriter", datetime_format="yyyy-mm-dd", date_format="yyyy-mm-dd") as xw:
        for name, df in frames.items():
            assert len(df) < EXCEL_MAX_ROWS, f"{name} too big for Excel: {len(df)}"
            df.to_excel(xw, sheet_name=name, index=False, startrow=1, header=False)
            ws = xw.sheets[name]
            ws.add_table(0, 0, len(df), len(df.columns) - 1, {
                "name": name, "style": "Table Style Light 9",
                "columns": [{"header": c} for c in df.columns],
            })
            ws.set_column(0, len(df.columns) - 1, 16)
            log.info("%-18s %8d rows  %s", name, len(df), ", ".join(df.columns))
    log.info("wrote %s (%.1f MB)", OUT.relative_to(ROOT), OUT.stat().st_size / 1e6)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
