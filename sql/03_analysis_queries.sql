-- Q1. Rebuild every final table from matches and list each champion
WITH t AS (
  SELECT league_shortcut, season_start_year, team_id, SUM(points) AS points,
         SUM(goals_for - goals_against) AS goal_diff, SUM(goals_for) AS goals_for
  FROM v_team_match GROUP BY 1,2,3),
r AS (SELECT *, RANK() OVER (PARTITION BY league_shortcut, season_start_year
                             ORDER BY points DESC, goal_diff DESC, goals_for DESC) AS position FROM t)
SELECT r.league_shortcut, r.season_start_year, d.team_name AS champion, points, goal_diff, goals_for
FROM r JOIN dim_team d USING (team_id) WHERE position = 1 ORDER BY 1,2;

-- Q2. Home, draw and away percentage per season (lowest home rate has home_rank = 1)
WITH s AS (
  SELECT league_shortcut, season_start_year,
         ROUND(100.0 * AVG((home_goals_ft > away_goals_ft)::int), 1) AS home_pct,
         ROUND(100.0 * AVG((home_goals_ft = away_goals_ft)::int), 1) AS draw_pct,
         ROUND(100.0 * AVG((home_goals_ft < away_goals_ft)::int), 1) AS away_pct
  FROM fact_match WHERE is_finished GROUP BY 1,2)
SELECT *, RANK() OVER (PARTITION BY league_shortcut ORDER BY home_pct) AS home_rank FROM s ORDER BY 1,2;

-- Q3. Home advantage behind closed doors. Defined by date (11 Mar 2020 to 30 Jun 2021)
-- because attendance is mostly not entered. A few autumn 2020 games had limited crowds.
SELECT league_shortcut,
       CASE WHEN kickoff_utc < '2020-03-11' THEN '1 before'
            WHEN kickoff_utc < '2021-07-01' THEN '2 closed doors' ELSE '3 after' END AS period,
       COUNT(*) AS matches,
       ROUND(100.0 * AVG((home_goals_ft > away_goals_ft)::int), 1) AS home_win_pct,
       ROUND(AVG(home_goals_ft - away_goals_ft), 2) AS home_goal_margin,
       COUNT(attendance) AS matches_with_attendance_entered
FROM fact_match WHERE is_finished GROUP BY 1,2 ORDER BY 1,2;

-- Q4a. Goals per match per season
SELECT league_shortcut, season_start_year, ROUND(AVG(home_goals_ft + away_goals_ft), 2) AS goals_per_match
FROM fact_match WHERE is_finished GROUP BY 1,2 ORDER BY 1,2;

-- Q4b. Goals by 15 minute bucket (about 11% of goals have no minute)
SELECT CASE WHEN minute IS NULL THEN 'unknown' WHEN minute <= 15 THEN '01-15' WHEN minute <= 30 THEN '16-30'
            WHEN minute <= 45 THEN '31-45' WHEN minute <= 60 THEN '46-60' WHEN minute <= 75 THEN '61-75'
            ELSE '76+' END AS bucket,
       COUNT(*) AS goals, ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM fact_goal GROUP BY 1 ORDER BY 1;

-- Q5. Probability of winning when leading at halftime, and how often the trailing side won
SELECT league_shortcut, COUNT(*) AS matches_with_halftime_leader,
       SUM((SIGN(home_goals_ft - away_goals_ft) = SIGN(home_goals_ht - away_goals_ht))::int) AS leader_won,
       SUM((SIGN(home_goals_ft - away_goals_ft) = -SIGN(home_goals_ht - away_goals_ht))::int) AS trailer_won,
       ROUND(AVG((SIGN(home_goals_ft - away_goals_ft) = SIGN(home_goals_ht - away_goals_ht))::int), 3) AS p_leader_wins
FROM fact_match WHERE is_finished AND home_goals_ht <> away_goals_ht GROUP BY 1;

-- Q6. Biggest comebacks: trailed by 2 or more and won
WITH d AS (
  SELECT match_id, MAX(score_away_after - score_home_after) AS home_deficit,
         MAX(score_home_after - score_away_after) AS away_deficit
  FROM fact_goal GROUP BY 1),
c AS (
  SELECT m.*, CASE WHEN home_goals_ft > away_goals_ft THEN home_deficit
                   WHEN away_goals_ft > home_goals_ft THEN away_deficit END AS deficit
  FROM fact_match m JOIN d USING (match_id))
SELECT c.kickoff_utc::date, c.league_shortcut, h.team_name AS home, a.team_name AS away,
       home_goals_ft, away_goals_ft, deficit
FROM c JOIN dim_team h ON h.team_id = c.home_team_id JOIN dim_team a ON a.team_id = c.away_team_id
WHERE deficit >= 2 ORDER BY deficit DESC, kickoff_utc LIMIT 20;

-- Q7. Goals after minute 85 that changed the result (only matches with a complete goal list)
WITH complete AS (
  SELECT m.match_id FROM fact_match m JOIN fact_goal g USING (match_id)
  GROUP BY m.match_id, m.home_goals_ft, m.away_goals_ft HAVING COUNT(*) = m.home_goals_ft + m.away_goals_ft),
s AS (
  SELECT g.*, COALESCE(LAG(score_home_after - score_away_after)
           OVER (PARTITION BY match_id ORDER BY score_home_after + score_away_after), 0) AS margin_before
  FROM fact_goal g JOIN complete USING (match_id))
SELECT m.league_shortcut, m.season_start_year, COUNT(*) AS late_result_changing_goals,
       COUNT(DISTINCT s.match_id) AS matches_affected
FROM s JOIN fact_match m USING (match_id)
WHERE minute > 85 AND SIGN(score_home_after - score_away_after) <> SIGN(margin_before)
GROUP BY 1,2 ORDER BY 1,2;

-- Q8. Top 10 scorers per season with penalty share (own goals excluded)
WITH s AS (
  SELECT m.league_shortcut, m.season_start_year, g.scorer_id, MAX(g.scorer_name) AS scorer,
         COUNT(*) AS goals, ROUND(100.0 * AVG(g.is_penalty::int), 1) AS penalty_pct
  FROM fact_goal g JOIN fact_match m USING (match_id)
  WHERE g.scorer_id IS NOT NULL AND NOT g.is_own_goal GROUP BY 1,2,3),
r AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY league_shortcut, season_start_year
                                   ORDER BY goals DESC, scorer) AS rn FROM s)
SELECT league_shortcut, season_start_year, rn, scorer, goals, penalty_pct FROM r WHERE rn <= 10 ORDER BY 1,2,3;

-- Q9a. Average attendance per stadium (closed door period and impossible values removed)
SELECT TRIM(v.stadium) AS stadium, COUNT(*) AS matches, ROUND(AVG(m.attendance)) AS avg_attendance
FROM fact_match m JOIN dim_venue v USING (venue_id)
WHERE m.attendance BETWEEN 1000 AND 100000
  AND NOT (m.kickoff_utc >= '2020-03-11' AND m.kickoff_utc < '2021-07-01')
GROUP BY 1 HAVING COUNT(*) >= 10 ORDER BY 3 DESC;

-- Q9b. Correlation between a team's average home crowd and its home points per game, by team season
WITH t AS (
  SELECT league_shortcut, season_start_year, home_team_id,
         AVG(attendance) AS crowd,
         AVG(CASE WHEN home_goals_ft > away_goals_ft THEN 3 WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END) AS ppg
  FROM fact_match
  WHERE attendance BETWEEN 1000 AND 100000 AND season_start_year <> 2020
  GROUP BY 1,2,3 HAVING COUNT(*) >= 10)
SELECT league_shortcut, COUNT(*) AS team_seasons, ROUND(CORR(crowd, ppg)::numeric, 3) AS correlation
FROM t GROUP BY 1;

-- Q10. Matchdays with the most goals in history
SELECT league_shortcut, season_start_year, matchday, SUM(home_goals_ft + away_goals_ft) AS goals
FROM fact_match WHERE is_finished GROUP BY 1,2,3 ORDER BY goals DESC LIMIT 5;

-- Q11. Every points exception with its documented reason
SELECT v.league_shortcut, v.season_start_year, d.team_name, v.official_points, v.computed_points,
       v.points_diff, k.reason
FROM table_validation v JOIN dim_team d USING (team_id)
LEFT JOIN known_exception k USING (league_shortcut, season_start_year, team_id)
WHERE v.points_diff <> 0 ORDER BY 1,2,3;

-- Q12. Matches whose goal rows do not add up to the final score, split by cause
WITH g AS (
  SELECT m.match_id, m.home_goals_ft + m.away_goals_ft AS expected, COUNT(f.goal_id) AS found
  FROM fact_match m LEFT JOIN fact_goal f USING (match_id) WHERE m.is_finished GROUP BY 1,2)
SELECT CASE WHEN found = expected THEN 'matches' WHEN found = 0 THEN 'no goals entered'
            WHEN found < expected THEN 'some goals missing' ELSE 'extra goal rows' END AS status,
       COUNT(*) AS matches, ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
FROM g GROUP BY 1 ORDER BY 2 DESC;

-- Q13. Longest unbeaten run per team, within one league (gaps and islands)
WITH s AS (
  SELECT team_id, league_shortcut, kickoff_utc, points,
         ROW_NUMBER() OVER (PARTITION BY team_id, league_shortcut ORDER BY kickoff_utc)
       - ROW_NUMBER() OVER (PARTITION BY team_id, league_shortcut, points > 0 ORDER BY kickoff_utc) AS island
  FROM v_team_match),
r AS (SELECT team_id, league_shortcut, COUNT(*) AS unbeaten, MIN(kickoff_utc)::date AS from_date,
             MAX(kickoff_utc)::date AS to_date
      FROM s WHERE points > 0 GROUP BY team_id, league_shortcut, island),
best AS (SELECT DISTINCT ON (team_id, league_shortcut) * FROM r ORDER BY team_id, league_shortcut, unbeaten DESC)
SELECT d.team_name, league_shortcut, unbeaten, from_date, to_date
FROM best JOIN dim_team d USING (team_id) ORDER BY unbeaten DESC;

-- Q14. Rolling points over the last 5 matches per team
SELECT team_id, kickoff_utc, points,
       SUM(points) OVER (PARTITION BY team_id ORDER BY kickoff_utc
                         ROWS BETWEEN 4 PRECEDING AND CURRENT ROW) AS form_5
FROM v_team_match ORDER BY team_id, kickoff_utc;

-- Q15. Promoted teams: Elo before promotion against first season bl1 points
WITH season_team AS (SELECT DISTINCT league_shortcut, season_start_year, team_id FROM v_team_match),
promoted AS (
  SELECT u.season_start_year, u.team_id FROM season_team u JOIN season_team l
    ON l.team_id = u.team_id AND l.season_start_year = u.season_start_year - 1
  WHERE u.league_shortcut = 'bl1' AND l.league_shortcut = 'bl2')
SELECT p.season_start_year, d.team_name, e.rating_after AS elo_before_promotion,
       (SELECT SUM(points) FROM v_team_match t WHERE t.team_id = p.team_id
          AND t.season_start_year = p.season_start_year AND t.league_shortcut = 'bl1') AS first_season_points
FROM promoted p JOIN dim_team d USING (team_id)
CROSS JOIN LATERAL (
  SELECT r.rating_after FROM elo_rating r JOIN fact_match m USING (match_id)
  WHERE r.team_id = p.team_id AND m.season_start_year = p.season_start_year - 1
  ORDER BY m.kickoff_utc DESC LIMIT 1) e
ORDER BY 1,3 DESC;

-- Q16. Top 10 peak Elo ratings (each team's best), with date
WITH peak AS (
  SELECT DISTINCT ON (e.team_id) e.team_id, e.rating_after, m.kickoff_utc::date AS reached_on
  FROM elo_rating e JOIN fact_match m USING (match_id) ORDER BY e.team_id, e.rating_after DESC, m.kickoff_utc)
SELECT d.team_name, rating_after AS peak_elo, reached_on
FROM peak JOIN dim_team d USING (team_id) ORDER BY rating_after DESC LIMIT 10;

-- Q17. Test seasons: how often the model's favourite (home bonus included) won
SELECT m.league_shortcut, COUNT(*) AS matches,
       ROUND(100.0 * AVG((b.outcome = CASE WHEN b.p_home >= b.p_away THEN 'H' ELSE 'A' END)::int), 1) AS favourite_won_pct,
       ROUND(100.0 * AVG((b.outcome = 'D')::int), 1) AS draw_pct
FROM backtest_prediction b JOIN fact_match m USING (match_id)
WHERE b.model = 'elo_logit' GROUP BY 1;

-- Q18. EXPLAIN ANALYZE of query 14 before and after indexing: see src/explain.py and docs/performance.md
