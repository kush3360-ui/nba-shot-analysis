"""Transform: combine raw team-season files into one clean, typed shot table.

Cleaning steps (each logged with row counts so the pipeline is auditable):
  1. Combine raw files and tag each row with its season.
  2. Drop exact duplicate shot events (same GAME_ID + GAME_EVENT_ID).
  3. Validate flags and drop rows with impossible values.
  4. Parse dates, standardise text, map team ids to abbreviations.
  5. Derive analysis columns: shot value, points, zone group, distance
     bucket, game clock, late-game flag, home/away, opponent, shot family.
  6. Flag data-quality issues instead of silently deleting them
     (e.g. 3PT shots recorded inside 22 ft, end-of-quarter heaves).
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

import numpy as np
import pandas as pd
from nba_api.stats.static import teams

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed" / "shots_clean.parquet"
LEAGUE_OUT = ROOT / "data" / "processed" / "league_averages.parquet"

log = logging.getLogger("transform")

ZONE_GROUP = {
    "Restricted Area": "Rim (Restricted Area)",
    "In The Paint (Non-RA)": "Paint (Non-RA)",
    "Mid-Range": "Mid-Range",
    "Left Corner 3": "Corner 3",
    "Right Corner 3": "Corner 3",
    "Above the Break 3": "Above the Break 3",
    "Backcourt": "Backcourt",
}
DIST_BINS = [-1, 3, 9, 15, 21, 25, 29, 200]
DIST_LABELS = ["0-3 ft", "4-9 ft", "10-15 ft", "16-21 ft", "22-25 ft", "26-29 ft", "30+ ft"]


def shot_family(action: str) -> str:
    a = action.lower()
    for key, label in [("dunk", "Dunk"), ("alley oop", "Layup"), ("layup", "Layup"),
                       ("finger roll", "Layup"), ("tip", "Tip/Putback"), ("putback", "Tip/Putback"),
                       ("hook", "Hook"), ("floating", "Floater"), ("floater", "Floater"),
                       ("fadeaway", "Fadeaway"), ("step back", "Step-back Jumper"),
                       ("pullup", "Pull-up Jumper"), ("pull-up", "Pull-up Jumper"),
                       ("jump", "Jump Shot")]:
        if key in a:
            return label
    return "Other"


def load_raw() -> pd.DataFrame:
    frames = []
    for f in sorted(RAW_DIR.glob("shots_*.parquet")):
        season = re.match(r"shots_(\d{4}-\d{2})_", f.name).group(1)
        frames.append(pd.read_parquet(f).assign(SEASON=season))
    df = pd.concat(frames, ignore_index=True)
    log.info("raw rows: %d from %d files", len(df), len(frames))
    return df


def clean(df: pd.DataFrame) -> pd.DataFrame:
    n0 = len(df)
    df = df.drop_duplicates(subset=["GAME_ID", "GAME_EVENT_ID"])
    log.info("dropped %d duplicate shot events", n0 - len(df))

    valid = (df["SHOT_ATTEMPTED_FLAG"] == 1) & df["SHOT_MADE_FLAG"].isin([0, 1]) \
        & df["PERIOD"].between(1, 10) & df["SHOT_DISTANCE"].between(0, 94) \
        & df["PLAYER_ID"].gt(0)
    log.info("dropped %d rows failing validation", (~valid).sum())
    df = df[valid].copy()

    abbr = {t["id"]: t["abbreviation"] for t in teams.get_teams()}
    for c in ["PLAYER_NAME", "TEAM_NAME", "ACTION_TYPE", "SHOT_TYPE", "SHOT_ZONE_BASIC",
              "SHOT_ZONE_AREA", "SHOT_ZONE_RANGE", "HTM", "VTM"]:
        df[c] = df[c].astype(str).str.strip()

    out = pd.DataFrame({
        "shot_id": df["GAME_ID"] + "_" + df["GAME_EVENT_ID"].astype(str),
        "season": df["SEASON"],
        "season_start_year": df["SEASON"].str[:4].astype(int),
        "game_id": df["GAME_ID"],
        "game_event_id": df["GAME_EVENT_ID"],
        "game_date": pd.to_datetime(df["GAME_DATE"], format="%Y%m%d").dt.date,
        "player_id": df["PLAYER_ID"],
        "player_name": df["PLAYER_NAME"],
        "team_id": df["TEAM_ID"],
        "team_abbr": df["TEAM_ID"].map(abbr),
        "team_name": df["TEAM_NAME"],
        "home_team": df["HTM"],
        "away_team": df["VTM"],
        "period": df["PERIOD"],
        "seconds_left_in_period": df["MINUTES_REMAINING"] * 60 + df["SECONDS_REMAINING"],
        "action_type": df["ACTION_TYPE"],
        "shot_type": df["SHOT_TYPE"],
        "zone_basic": df["SHOT_ZONE_BASIC"],
        "zone_area": df["SHOT_ZONE_AREA"],
        "zone_range": df["SHOT_ZONE_RANGE"],
        "shot_distance_ft": df["SHOT_DISTANCE"],
        "loc_x": df["LOC_X"],
        "loc_y": df["LOC_Y"],
        "shot_made": df["SHOT_MADE_FLAG"].astype("int8"),
    })

    out["is_home"] = (out["team_abbr"] == out["home_team"]).astype("int8")
    out["opponent_abbr"] = np.where(out["is_home"] == 1, out["away_team"], out["home_team"])
    out["shot_value"] = np.where(out["shot_type"].str.startswith("3PT"), 3, 2).astype("int8")
    out["is_three"] = (out["shot_value"] == 3).astype("int8")
    out["points"] = (out["shot_made"] * out["shot_value"]).astype("int8")
    out["zone_group"] = out["zone_basic"].map(ZONE_GROUP).fillna("Unknown")
    out["distance_bucket"] = pd.cut(out["shot_distance_ft"], DIST_BINS, labels=DIST_LABELS).astype(str)
    out["shot_family"] = out["action_type"].map(shot_family)

    # Game clock: regulation quarters are 12 min, overtimes 5 min.
    elapsed_before = np.where(out["period"] <= 4, (out["period"] - 1) * 720,
                              2880 + (out["period"] - 5) * 300)
    period_len = np.where(out["period"] <= 4, 720, 300)
    out["game_seconds_elapsed"] = elapsed_before + (period_len - out["seconds_left_in_period"])
    # "Late game" = last 5 minutes of the 4th quarter or any overtime.
    # (True "clutch" also needs the score margin, which this endpoint lacks.)
    out["is_late_game"] = ((out["period"] >= 4) & (out["seconds_left_in_period"] <= 300)).astype("int8")

    # Data-quality flags: keep the rows, let analyses decide whether to exclude.
    out["flag_heave"] = ((out["shot_distance_ft"] >= 40) | (out["zone_basic"] == "Backcourt")).astype("int8")
    out["flag_3pt_distance_mismatch"] = ((out["shot_value"] == 3) & (out["shot_distance_ft"] < 22)).astype("int8")
    log.info("flagged %d heaves, %d short 3PT distance mismatches",
             out["flag_heave"].sum(), out["flag_3pt_distance_mismatch"].sum())

    missing = out.isna().sum()
    if missing.any():
        log.warning("nulls after cleaning:\n%s", missing[missing > 0])
    log.info("clean rows: %d", len(out))
    return out


def league_averages() -> pd.DataFrame:
    frames = []
    for f in sorted(RAW_DIR.glob("league_avg_*.parquet")):
        season = re.match(r"league_avg_(\d{4}-\d{2})", f.name).group(1)
        frames.append(pd.read_parquet(f).assign(SEASON=season))
    la = pd.concat(frames, ignore_index=True).drop(columns=["GRID_TYPE"])
    la.columns = [c.lower() for c in la.columns]
    return la.rename(columns={"shot_zone_basic": "zone_basic", "shot_zone_area": "zone_area",
                              "shot_zone_range": "zone_range"})


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    shots = clean(load_raw())
    shots.to_parquet(OUT, index=False)
    league_averages().to_parquet(LEAGUE_OUT, index=False)
    log.info("wrote %s", OUT.relative_to(ROOT))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
