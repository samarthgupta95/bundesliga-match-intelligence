# Data dictionary
Column types and constraints are in `sql/01_schema.sql`.

| Table | One row per | Columns and meaning |
|---|---|---|
| dim_league | league | league_shortcut (bl1, bl2), league_name, tier |
| dim_team | team | team_id (API teamId), team_name (latest), short_name, icon_url |
| dim_venue | API location | venue_id, city, stadium. The same stadium can appear under several ids |
| fact_match | match | match_id, league, season_start_year (2024 = 2024/25), matchday, kickoff_utc, home/away team ids, halftime (ht) and full time (ft) goals, is_finished, attendance (NULL = not entered, raw value kept), venue_id, last_update_utc |
| fact_goal | goal | goal_id, match_id, minute (may be NULL), scorer_id, scorer_name, score after the goal, penalty / own goal / added time flags |
| table_validation | team season | official_points, computed_points, points_diff (computed minus official) |
| known_exception | documented difference | points_diff and reason, loaded from docs/known_exceptions.csv |
| elo_rating | team per match | rating_before (used to predict), rating_after, k_factor |
| model_params | parameter | k, home_adv, logit_b, logit_c (win/draw/loss), pois_a, pois_b (goals) |
| backtest_prediction | test match per model | p_home, p_draw, p_away, outcome (H/D/A), brier. Models: baseline, elo_logit, elo_poisson |
| sim_results | team, season, matchday | expected_points, p_title, p_top4, p_relegation (bottom 3), p_direct_down (bottom 2), n_sims, run_at |
| etl_run_log | pipeline step run | start, end, status, row counts, watermark (latest source update), error |
| dq_results | rule per run | rule_name, table_name, severity, passed, failed_rows |
| v_team_match (view) | team per finished match | opponent, is_home, goals for/against, points |
| v_calibration (view) | model, result, 10% bucket | n, average predicted, actual frequency |
| mart_standings (materialized view) | team per matchday | played, won, drawn, lost, goals, goal_diff, points, position |
