# Test 2: Is a corner three worth more than a mid-range jumper?
#
#   Group A: Corner 3 attempts       Group B: Mid-Range attempts
#   Metric: points per shot (PPS), the value of the shot, not just its make rate.
#   H0: PPS(A) = PPS(B)              H1: PPS(A) != PPS(B)
#
# Mid-range shots go in MORE often, so FG% and PPS can point in opposite
# directions. Run on both, plus a within-player version so the result isn't
# just "good shooters take corner threes".

A <- shots[zone_group == "Corner 3"]; B <- shots[zone_group == "Mid-Range"]

# ---- 2a. FG%: two-proportion z-test ----------------------------------------
t2a <- two_prop("2a", "Do mid-range shots go in more often than corner 3s?",
                sum(A$shot_made), nrow(A), sum(B$shot_made), nrow(B),
                "Corner 3", "Mid-Range", "FG%")
cat("\n== 2a. FG%: corner 3 vs mid-range ==\n"); print(t2a)

# ---- 2b. Points per shot: Welch t-test + game-clustered bootstrap ----------
t2b <- t.test(A$points, B$points)                       # Welch (unequal variances)
pooled_sd <- sqrt((var(A$points) + var(B$points)) / 2)
add_result("2b", "Is a corner 3 worth more points per shot than a mid-range jumper?",
           "Welch two-sample t-test", "Corner 3", "Mid-Range", "Points per shot",
           mean(A$points), mean(B$points), nrow(A), nrow(B),
           mean(A$points) - mean(B$points), t2b$conf.int[1], t2b$conf.int[2], t2b$p.value,
           (mean(A$points) - mean(B$points)) / pooled_sd, "Cohen's d")
cat("\n== 2b. Points per shot (Welch t-test) ==\n"); print(t2b)

by_game <- shots[zone_group %in% c("Corner 3", "Mid-Range"),
                 .(pts_a = sum(points[zone_group == "Corner 3"]),  n_a = sum(zone_group == "Corner 3"),
                   pts_b = sum(points[zone_group == "Mid-Range"]), n_b = sum(zone_group == "Mid-Range")),
                 by = game_id]
boot <- replicate(2000, {
  g <- by_game[sample.int(.N, .N, replace = TRUE)]
  sum(g$pts_a) / sum(g$n_a) - sum(g$pts_b) / sum(g$n_b)
})
ci <- quantile(boot, c(0.025, 0.975))
add_result("2c", "Corner 3 vs mid-range PPS (shots clustered by game)",
           "Game-clustered bootstrap (2,000 resamples)", "Corner 3", "Mid-Range", "Points per shot",
           mean(A$points), mean(B$points), nrow(A), nrow(B),
           mean(A$points) - mean(B$points), ci[1], ci[2],
           max(2 * min(mean(boot >= 0), mean(boot <= 0)), 1 / 2000))
cat(sprintf("Bootstrap 95%% CI for PPS difference: [%.3f, %.3f]\n", ci[1], ci[2]))
cat(sprintf("Break-even: a mid-range jumper must go in %.1f%% of the time to match a corner 3 (league mid-range FG%% is %.1f%%)\n",
            100 * mean(A$points) / 2, 100 * mean(B$shot_made)))

# ---- 2d. Within-player paired test ------------------------------------------
pp <- shots[zone_group %in% c("Corner 3", "Mid-Range"),
            .(n_corner = sum(zone_group == "Corner 3"),  pps_corner = mean(points[zone_group == "Corner 3"]),
              n_mid    = sum(zone_group == "Mid-Range"), pps_mid    = mean(points[zone_group == "Mid-Range"])),
            by = .(player_id, player_name)][n_corner >= 75 & n_mid >= 150]
pp[, diff := pps_corner - pps_mid]
t2d <- t.test(pp$pps_corner, pp$pps_mid, paired = TRUE)
add_result("2d", "For the SAME player, is a corner 3 worth more than a mid-range shot?",
           "Paired t-test across players (>=75 corner 3s, >=150 mid-range)", "Corner 3", "Mid-Range",
           "Points per shot (player avg)", mean(pp$pps_corner), mean(pp$pps_mid), nrow(pp), nrow(pp),
           unname(t2d$estimate), t2d$conf.int[1], t2d$conf.int[2], t2d$p.value,
           mean(pp$diff) / sd(pp$diff), "Cohen's d (paired)")
cat(sprintf("\n== 2d. Within-player: %d players, corner 3 better for %.0f%% of them ==\n",
            nrow(pp), 100 * mean(pp$diff > 0)))
cat("Players whose mid-range is worth MORE than their corner 3:\n")
print(pp[diff < 0][order(diff), .(player_name, n_mid, pps_mid = round(pps_mid, 3), n_corner, pps_corner = round(pps_corner, 3))])
fwrite(pp[order(-diff)], "exports/stats/corner3_vs_midrange_by_player.csv")

p <- ggplot(pp, aes(pps_mid, pps_corner)) +
  geom_abline(slope = 1, intercept = 0, linetype = "dashed", colour = "grey50") +
  geom_point(aes(colour = diff > 0), alpha = 0.7, size = 2) +
  scale_colour_manual(values = c(`TRUE` = "#1f4e79", `FALSE` = "#c0392b"),
                      labels = c(`TRUE` = "Corner 3 worth more", `FALSE` = "Mid-range worth more"), name = NULL) +
  coord_equal(xlim = c(0.5, 1.6), ylim = c(0.5, 1.6)) +
  labs(title = "Almost every player gets more from a corner three",
       subtitle = sprintf("Points per shot by player, %d players, 2021-22 to 2025-26.\nAbove the line = corner 3 is the better shot.", nrow(pp)),
       x = "Mid-range points per shot", y = "Corner 3 points per shot") +
  theme(legend.position = "top")
save_plot(p, "02_corner3_vs_midrange_by_player.png", w = 7, h = 7)
