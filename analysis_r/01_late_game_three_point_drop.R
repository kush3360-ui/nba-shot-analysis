# Test 1 (A/B): Do players shoot worse from three late in games?
#
#   Group A: 3PT attempts in the last 5 minutes of the 4th quarter or overtime
#   Group B: all other 3PT attempts
#   H0: 3P% (A) = 3P% (B)      H1: 3P% (A) != 3P% (B)
#
# A naive A/B comparison can be fooled in two ways, so the test is run three ways:
#   1a. Pooled two-proportion z-test (the classic A/B test).
#   1b. Game-clustered bootstrap CI: shots in the same game are not independent,
#       so we resample whole games instead of individual shots.
#   1c. Within-player paired test: maybe different (worse) shooters take late
#       threes. Comparing each player to himself removes that selection effect.
#   1d. Logistic regression controlling for distance, corner vs. above the break,
#       home court and season.

threes <- shots[is_three == 1]
A <- threes[is_late_game == 1]; B <- threes[is_late_game == 0]

# ---- 1a. Two-proportion z-test --------------------------------------------
t1a <- two_prop("1a", "Is 3P% lower in the last 5 min of Q4/OT?",
                sum(A$shot_made), nrow(A), sum(B$shot_made), nrow(B),
                "Late game", "Rest of game", "3P%")
cat("\n== 1a. Late game vs rest, 3P% ==\n"); print(t1a)

# Power: with groups this size, what is the smallest difference we could detect?
mde <- power.prop.test(n = nrow(A), p1 = mean(B$shot_made), power = 0.8, sig.level = 0.05)
cat(sprintf("Minimum detectable difference at 80%% power with n_A = %d: %.2f points\n",
            nrow(A), 100 * (mde$p2 - mde$p1)))

# ---- 1b. Game-clustered bootstrap -----------------------------------------
by_game <- threes[, .(made_a = sum(shot_made[is_late_game == 1]), att_a = sum(is_late_game == 1),
                      made_b = sum(shot_made[is_late_game == 0]), att_b = sum(is_late_game == 0)),
                  by = game_id]
boot_diff <- replicate(2000, {
  g <- by_game[sample.int(.N, .N, replace = TRUE)]
  sum(g$made_a) / sum(g$att_a) - sum(g$made_b) / sum(g$att_b)
})
obs_diff <- mean(A$shot_made) - mean(B$shot_made)
ci <- quantile(boot_diff, c(0.025, 0.975))
p_boot <- 2 * min(mean(boot_diff >= 0), mean(boot_diff <= 0))
add_result("1b", "Is 3P% lower late in games? (shots clustered by game)",
           "Game-clustered bootstrap (2,000 resamples)", "Late game", "Rest of game", "3P%",
           mean(A$shot_made), mean(B$shot_made), nrow(A), nrow(B),
           obs_diff, ci[1], ci[2], max(p_boot, 1 / 2000))
cat(sprintf("\n== 1b. Clustered bootstrap: diff = %.4f, 95%% CI [%.4f, %.4f] ==\n", obs_diff, ci[1], ci[2]))

# ---- 1c. Within-player paired test ----------------------------------------
per_player <- threes[, .(att_late = sum(is_late_game == 1), pct_late = mean(shot_made[is_late_game == 1]),
                         att_rest = sum(is_late_game == 0), pct_rest = mean(shot_made[is_late_game == 0])),
                     by = .(player_id, player_name)][att_late >= 50 & att_rest >= 300]
per_player[, diff := pct_late - pct_rest]
t1c <- t.test(per_player$pct_late, per_player$pct_rest, paired = TRUE)
w1c <- wilcox.test(per_player$pct_late, per_player$pct_rest, paired = TRUE, exact = FALSE)
add_result("1c", "Do the SAME players shoot worse from three late in games?",
           "Paired t-test across players (>=50 late 3PA)", "Late game", "Rest of game", "3P% (player avg)",
           mean(per_player$pct_late), mean(per_player$pct_rest), nrow(per_player), nrow(per_player),
           unname(t1c$estimate), t1c$conf.int[1], t1c$conf.int[2], t1c$p.value,
           mean(per_player$diff) / sd(per_player$diff), "Cohen's d (paired)")
cat(sprintf("\n== 1c. Within-player: %d players, mean diff %.4f, t-test p = %.2g, Wilcoxon p = %.2g, %.0f%% of players shot worse late ==\n",
            nrow(per_player), mean(per_player$diff), t1c$p.value, w1c$p.value, 100 * mean(per_player$diff < 0)))
fwrite(per_player[order(diff)], "exports/stats/late_game_3pt_by_player.csv")

# ---- 1d. Logistic regression -----------------------------------------------
threes[, corner := as.integer(zone_group == "Corner 3")]
m1 <- glm(shot_made ~ is_late_game + shot_distance_ft + corner + is_home + season,
          data = threes, family = binomial())
coefs <- as.data.table(tidy(m1, conf.int = TRUE, conf.method = "Wald", exponentiate = TRUE))
fwrite(coefs, "exports/stats/late_game_3pt_logit.csv")
late <- coefs[term == "is_late_game"]
add_result("1d", "Is late-game 3P% lower after controlling for distance, corner, home and season?",
           "Logistic regression (odds ratio)", "Late game", "Rest of game", "Odds ratio of a make",
           NA, NA, nrow(A), nrow(B), late$estimate, late$conf.low, late$conf.high, late$p.value)
cat("\n== 1d. Logistic regression (odds ratios) ==\n"); print(coefs[, .(term, OR = round(estimate, 3), low = round(conf.low, 3), high = round(conf.high, 3), p.value)])

# ---- 1e. Sensitivity: drop the final 24 seconds -----------------------------
# The last possession of a period is full of rushed, contested shots. If the
# effect were only end-of-clock desperation, it would vanish without them.
A2 <- A[seconds_left_in_period > 24]
t1e <- two_prop("1e", "Is late-game 3P% still lower without the final 24 seconds?",
                sum(A2$shot_made), nrow(A2), sum(B$shot_made), nrow(B),
                "Late game (excl. final 24s)", "Rest of game", "3P%")
cat(sprintf("\n== 1e. Excluding final 24s: %.1f%% vs %.1f%%, p = %.2g ==\n",
            100 * mean(A2$shot_made), 100 * mean(B$shot_made), t1e$p.value))

# ---- Chart: 3P% by minute of the 4th quarter --------------------------------
q4 <- threes[period == 4, .(pct = mean(shot_made), n = .N),
             by = .(minute_left = pmin(11, floor(seconds_left_in_period / 60)))]
q4[, se := sqrt(pct * (1 - pct) / n)]
p <- ggplot(q4, aes(minute_left, pct)) +
  annotate("rect", xmin = -0.5, xmax = 4.5, ymin = -Inf, ymax = Inf, alpha = 0.08, fill = "#c0392b") +
  geom_hline(yintercept = mean(B$shot_made), linetype = "dashed", colour = "grey50") +
  geom_pointrange(aes(ymin = pct - 1.96 * se, ymax = pct + 1.96 * se), colour = "#1f4e79") +
  geom_line(colour = "#1f4e79") +
  scale_x_reverse(breaks = 0:11) +
  scale_y_continuous(labels = scales::percent_format(accuracy = 0.1)) +
  labs(title = "Three-point accuracy falls in the final minutes",
       subtitle = "4th-quarter 3P% by minutes remaining, 2021-22 to 2025-26, with 95% CIs.\nDashed line = 3P% outside the late-game window.",
       x = "Minutes left in the 4th quarter", y = "3P%")
save_plot(p, "01_late_game_3pt_by_minute.png")
