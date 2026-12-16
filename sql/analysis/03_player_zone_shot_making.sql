-- Q3. Shot-making over expected: which players beat the league average in
-- each zone they shoot from? Expected points use the league FG% for the same
-- season and zone, so a player isn't rewarded just for taking easy shots.
WITH league_zone AS (
    SELECT season, zone_group,
           avg(shot_made)  AS lg_fg_pct,
           avg(points)     AS lg_pps
    FROM v_shots
    GROUP BY season, zone_group
),
player_zone AS (
    SELECT s.season, s.player_id, s.player_name, s.zone_group,
           count(*)                 AS fga,
           sum(s.points)            AS pts,
           sum(lz.lg_pps)           AS expected_pts
    FROM v_shots s
    JOIN league_zone lz USING (season, zone_group)
    GROUP BY ALL
),
player_total AS (
    SELECT season, player_id, player_name,
           sum(fga)                          AS fga,
           sum(pts)                          AS pts,
           sum(expected_pts)                 AS expected_pts,
           sum(pts) - sum(expected_pts)      AS pts_over_expected
    FROM player_zone
    GROUP BY ALL
    HAVING sum(fga) >= 500
)
SELECT season,
       player_name,
       fga,
       pts,
       round(expected_pts, 1)                                                 AS expected_pts,
       round(pts_over_expected, 1)                                            AS pts_over_expected,
       round(pts_over_expected / fga * 100, 2)                                AS poe_per_100_shots,
       dense_rank() OVER (PARTITION BY season ORDER BY pts_over_expected DESC) AS rank_in_season
FROM player_total
QUALIFY rank_in_season <= 10
ORDER BY season, rank_in_season;
