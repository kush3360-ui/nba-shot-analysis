-- Q1. How efficient is each court zone, and how has shot selection shifted?
-- Points per shot (PPS) by zone and season, each zone's share of all attempts,
-- and the year-over-year change via LAG().
WITH zone_season AS (
    SELECT season,
           zone_group,
           count(*)                  AS fga,
           sum(shot_made)            AS fgm,
           sum(points)               AS pts
    FROM v_shots
    GROUP BY season, zone_group
),
with_rates AS (
    SELECT *,
           fgm::DOUBLE / fga                                         AS fg_pct,
           pts::DOUBLE / fga                                         AS pts_per_shot,
           fga::DOUBLE / sum(fga) OVER (PARTITION BY season)          AS share_of_fga
    FROM zone_season
)
SELECT season,
       zone_group,
       fga,
       round(fg_pct, 3)                                                       AS fg_pct,
       round(pts_per_shot, 3)                                                 AS pts_per_shot,
       round(share_of_fga, 3)                                                 AS share_of_fga,
       round(share_of_fga - lag(share_of_fga) OVER w, 3)                      AS share_change_yoy,
       round(pts_per_shot - lag(pts_per_shot) OVER w, 3)                      AS pps_change_yoy,
       rank() OVER (PARTITION BY season ORDER BY pts_per_shot DESC)           AS pps_rank_in_season
FROM with_rates
WINDOW w AS (PARTITION BY zone_group ORDER BY season)
ORDER BY season, pps_rank_in_season;
