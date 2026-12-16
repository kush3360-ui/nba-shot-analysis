-- Q2. Who are the most efficient high-volume shooters each season?
-- eFG% = (FGM + 0.5 * 3PM) / FGA. Minimum 500 attempts in the season.
-- Ranks and percentiles are computed within each season with window functions.
WITH player_season AS (
    SELECT season, player_id, player_name,
           count(*)                        AS fga,
           sum(shot_made)                  AS fgm,
           sum(shot_made * is_three)       AS fg3m,
           sum(is_three)                   AS fg3a,
           sum(points)                     AS pts
    FROM v_shots
    GROUP BY season, player_id, player_name
),
qualified AS (
    SELECT *,
           (fgm + 0.5 * fg3m) / fga        AS efg_pct,
           pts::DOUBLE / fga               AS pts_per_shot,
           fg3a::DOUBLE / fga              AS three_rate
    FROM player_season
    WHERE fga >= 500
),
league AS (
    SELECT season, sum(points)::DOUBLE / count(*) AS league_pps
    FROM v_shots GROUP BY season
)
SELECT q.season,
       q.player_name,
       q.fga,
       round(q.efg_pct, 3)                                                   AS efg_pct,
       round(q.pts_per_shot, 3)                                              AS pts_per_shot,
       round(q.three_rate, 3)                                                AS three_rate,
       -- extra points scored vs. an average shooter taking the same number of shots
       round((q.pts_per_shot - l.league_pps) * q.fga, 1)                     AS pts_above_league_avg,
       rank()         OVER (PARTITION BY q.season ORDER BY q.efg_pct DESC)  AS efg_rank,
       round(percent_rank() OVER (PARTITION BY q.season ORDER BY q.efg_pct), 3) AS efg_percentile
FROM qualified q
JOIN league l USING (season)
QUALIFY efg_rank <= 15
ORDER BY q.season, efg_rank;
