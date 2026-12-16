-- Q5. Team shot diet vs. efficiency: does taking more rim + 3PT shots
-- ("Moreyball") line up with better points per shot? Ranks each team
-- within the season on both.
WITH team_season AS (
    SELECT season, team_abbr,
           count(*)                                                               AS fga,
           avg(points)                                                            AS pts_per_shot,
           avg(CASE WHEN zone_group IN ('Rim (Restricted Area)', 'Corner 3', 'Above the Break 3')
                    THEN 1 ELSE 0 END)                                            AS rim_and_three_rate,
           avg(CASE WHEN zone_group = 'Mid-Range' THEN 1 ELSE 0 END)              AS midrange_rate
    FROM v_shots
    GROUP BY ALL
)
SELECT season,
       team_abbr,
       fga,
       round(pts_per_shot, 3)                                                       AS pts_per_shot,
       round(rim_and_three_rate, 3)                                                 AS rim_and_three_rate,
       round(midrange_rate, 3)                                                      AS midrange_rate,
       rank() OVER (PARTITION BY season ORDER BY pts_per_shot DESC)                 AS pps_rank,
       rank() OVER (PARTITION BY season ORDER BY rim_and_three_rate DESC)           AS diet_rank,
       round(pts_per_shot - avg(pts_per_shot) OVER (PARTITION BY season), 3)        AS pps_vs_league,
       -- correlation across teams within the season (same value on every row)
       round(corr(rim_and_three_rate, pts_per_shot) OVER (PARTITION BY season), 3)  AS season_corr_diet_vs_pps
FROM team_season
ORDER BY season, pps_rank;
