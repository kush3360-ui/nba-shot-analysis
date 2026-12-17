# Test 3: two more questions the shot data can answer.
#
# 3a (A/B) Home court: do teams shoot a higher FG% at home?
#     H0: FG%(home) = FG%(away). Logistic regression adds zone and distance
#     controls, because home teams may also get better looks.
# 3b  Shot selection: has the league's shot mix changed across seasons?
#     Chi-square test of independence (zone x season) with Cramér's V,
#     because with a million shots even tiny changes are "significant".
# 3c  Three-point trend: is the share of shots that are threes rising?
#     Chi-square test for trend in proportions (Cochran-Armitage).

# ---- 3a. Home vs away ------------------------------------------------------
H <- shots[is_home == 1]; Aw <- shots[is_home == 0]
t3a <- two_prop("3a", "Do teams shoot a higher FG% at home?",
                sum(H$shot_made), nrow(H), sum(Aw$shot_made), nrow(Aw), "Home", "Away", "FG%")
cat("\n== 3a. Home vs away FG% ==\n"); print(t3a)
m3 <- glm(shot_made ~ is_home + zone_group + shot_distance_ft + season, data = shots, family = binomial())
home <- as.data.table(tidy(m3, conf.int = TRUE, conf.method = "Wald", exponentiate = TRUE))[term == "is_home"]
add_result("3a-adj", "Home FG% advantage after controlling for zone, distance and season",
           "Logistic regression (odds ratio)", "Home", "Away", "Odds ratio of a make",
           NA, NA, nrow(H), nrow(Aw), home$estimate, home$conf.low, home$conf.high, home$p.value)
cat(sprintf("Adjusted odds ratio for home: %.3f [%.3f, %.3f]\n", home$estimate, home$conf.low, home$conf.high))

# ---- 3b. Shot mix by season ------------------------------------------------
tab <- table(shots$season, shots$zone_group)
chi <- chisq.test(tab)
cramers_v <- sqrt(unname(chi$statistic) / (sum(tab) * (min(dim(tab)) - 1)))
add_result("3b", "Has the league's shot mix changed across seasons?",
           "Chi-square test of independence (season x zone)", "-", "-", "Zone share",
           NA, NA, sum(tab), NA, NA, NA, NA, chi$p.value, cramers_v, "Cramer's V")
cat(sprintf("\n== 3b. Shot mix by season: X2 = %.0f, df = %d, p = %.2g, Cramer's V = %.3f ==\n",
            chi$statistic, chi$parameter, chi$p.value, cramers_v))
print(round(prop.table(tab, 1), 3))

# ---- 3c. Three-point share trend --------------------------------------------
by_season <- shots[, .(threes = sum(is_three), fga = .N), by = season][order(season)]
trend <- prop.trend.test(by_season$threes, by_season$fga)
first <- by_season[1]; last <- by_season[.N]
add_result("3c", "Is the share of shots that are threes rising season over season?",
           "Chi-square test for trend (Cochran-Armitage)", as.character(last$season), as.character(first$season),
           "3PA share of FGA", last$threes / last$fga, first$threes / first$fga, last$fga, first$fga,
           last$threes / last$fga - first$threes / first$fga, NA, NA, trend$p.value)
cat("\n== 3c. 3PA share by season ==\n"); print(by_season[, .(season, three_share = round(threes / fga, 3))]); print(trend)

mix <- as.data.table(prop.table(tab, 1))
setnames(mix, c("season", "zone", "share"))
mix[, zone := factor(zone, levels = c("Rim (Restricted Area)", "Paint (Non-RA)", "Mid-Range", "Corner 3", "Above the Break 3"))]
p <- ggplot(mix, aes(season, share, colour = zone, group = zone)) +
  geom_line(linewidth = 1) + geom_point(size = 2) +
  scale_y_continuous(labels = scales::percent_format(accuracy = 1)) +
  scale_colour_manual(values = c("#1f4e79", "#5b8db8", "#c0392b", "#e08e0b", "#2e8b57"), name = NULL) +
  labs(title = "The mid-range keeps disappearing",
       subtitle = "Share of all field-goal attempts by zone (heaves excluded)", x = NULL, y = "Share of FGA") +
  theme(legend.position = "right")
save_plot(p, "03_shot_mix_by_season.png", w = 9, h = 5)
