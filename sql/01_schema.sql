CREATE TABLE IF NOT EXISTS dim_league (
  league_shortcut VARCHAR(10) PRIMARY KEY,
  league_name VARCHAR(100) NOT NULL,
  tier SMALLINT NOT NULL CHECK (tier IN (1,2))
);
CREATE TABLE IF NOT EXISTS dim_team (
  team_id INT PRIMARY KEY,
  team_name VARCHAR(100) NOT NULL,
  short_name VARCHAR(50),
  icon_url VARCHAR(300)
);
CREATE TABLE IF NOT EXISTS dim_venue (
  venue_id INT PRIMARY KEY,
  city VARCHAR(100),
  stadium VARCHAR(150)
);
CREATE TABLE IF NOT EXISTS fact_match (
  match_id INT PRIMARY KEY,
  league_shortcut VARCHAR(10) NOT NULL REFERENCES dim_league,
  season_start_year SMALLINT NOT NULL,
  matchday SMALLINT NOT NULL CHECK (matchday BETWEEN 1 AND 34),
  kickoff_utc TIMESTAMPTZ NOT NULL,
  home_team_id INT NOT NULL REFERENCES dim_team,
  away_team_id INT NOT NULL REFERENCES dim_team,
  home_goals_ht SMALLINT CHECK (home_goals_ht >= 0),
  away_goals_ht SMALLINT CHECK (away_goals_ht >= 0),
  home_goals_ft SMALLINT CHECK (home_goals_ft >= 0),
  away_goals_ft SMALLINT CHECK (away_goals_ft >= 0),
  is_finished BOOLEAN NOT NULL,
  attendance INT CHECK (attendance >= 0),
  venue_id INT REFERENCES dim_venue,
  last_update_utc TIMESTAMPTZ,
  CHECK (home_team_id <> away_team_id),
  UNIQUE (league_shortcut, season_start_year, home_team_id, away_team_id)
);
CREATE TABLE IF NOT EXISTS fact_goal (
  goal_id INT PRIMARY KEY,
  match_id INT NOT NULL REFERENCES fact_match ON DELETE CASCADE,
  minute SMALLINT,
  scorer_id INT,
  scorer_name VARCHAR(100),
  score_home_after SMALLINT NOT NULL,
  score_away_after SMALLINT NOT NULL,
  is_penalty BOOLEAN NOT NULL,
  is_own_goal BOOLEAN NOT NULL,
  is_overtime BOOLEAN NOT NULL
);
CREATE TABLE IF NOT EXISTS table_validation (
  league_shortcut VARCHAR(10) REFERENCES dim_league,
  season_start_year SMALLINT,
  team_id INT REFERENCES dim_team,
  official_points INT NOT NULL,
  computed_points INT NOT NULL,
  points_diff INT NOT NULL,
  PRIMARY KEY (league_shortcut, season_start_year, team_id)
);
CREATE TABLE IF NOT EXISTS known_exception (
  league_shortcut VARCHAR(10), season_start_year SMALLINT, team_id INT,
  points_diff INT NOT NULL, reason TEXT NOT NULL,
  PRIMARY KEY (league_shortcut, season_start_year, team_id)
);
CREATE TABLE IF NOT EXISTS elo_rating (
  team_id INT REFERENCES dim_team,
  match_id INT REFERENCES fact_match ON DELETE CASCADE,
  rating_before NUMERIC(7,2) NOT NULL,
  rating_after NUMERIC(7,2) NOT NULL,
  k_factor NUMERIC(5,1) NOT NULL,
  PRIMARY KEY (team_id, match_id)
);
CREATE TABLE IF NOT EXISTS model_params (
  param_name VARCHAR(30) PRIMARY KEY,
  param_value DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS backtest_prediction (
  match_id INT REFERENCES fact_match ON DELETE CASCADE,
  model VARCHAR(20),
  p_home DOUBLE PRECISION NOT NULL,
  p_draw DOUBLE PRECISION NOT NULL,
  p_away DOUBLE PRECISION NOT NULL,
  outcome CHAR(1) NOT NULL CHECK (outcome IN ('H','D','A')),
  brier DOUBLE PRECISION NOT NULL,
  PRIMARY KEY (match_id, model)
);
CREATE TABLE IF NOT EXISTS sim_results (
  league_shortcut VARCHAR(10) REFERENCES dim_league,
  season_start_year SMALLINT,
  as_of_matchday SMALLINT,
  team_id INT REFERENCES dim_team,
  expected_points NUMERIC(5,1) NOT NULL,
  p_title NUMERIC(5,4) NOT NULL,
  p_top4 NUMERIC(5,4) NOT NULL,
  p_relegation NUMERIC(5,4) NOT NULL,   -- bottom 3, includes the playoff place
  p_direct_down NUMERIC(5,4) NOT NULL,  -- bottom 2
  n_sims INT NOT NULL,
  run_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (league_shortcut, season_start_year, as_of_matchday, team_id)
);
CREATE TABLE IF NOT EXISTS etl_run_log (
  run_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  pipeline_step VARCHAR(100) NOT NULL,
  started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at TIMESTAMPTZ,
  status VARCHAR(20) NOT NULL CHECK (status IN ('RUNNING','SUCCESS','FAILED')),
  rows_extracted INT,
  rows_loaded INT,
  watermark TEXT,
  error_message TEXT
);
CREATE TABLE IF NOT EXISTS dq_results (
  check_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  run_id BIGINT REFERENCES etl_run_log(run_id),
  rule_name VARCHAR(150) NOT NULL,
  table_name VARCHAR(100) NOT NULL,
  severity VARCHAR(10) NOT NULL CHECK (severity IN ('ERROR','WARN')),
  passed BOOLEAN NOT NULL,
  failed_rows INT NOT NULL DEFAULT 0,
  checked_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- two rows per finished match, one from each team's side
CREATE OR REPLACE VIEW v_team_match AS
SELECT t.*, CASE WHEN goals_for > goals_against THEN 3
                 WHEN goals_for = goals_against THEN 1 ELSE 0 END AS points
FROM (
  -- UNION ALL (not a lateral join) so a team filter can use the home and away indexes
  SELECT match_id, league_shortcut, season_start_year, matchday, kickoff_utc, home_team_id AS team_id,
         away_team_id AS opponent_id, TRUE AS is_home, home_goals_ft AS goals_for, away_goals_ft AS goals_against
  FROM fact_match WHERE is_finished AND home_goals_ft IS NOT NULL
  UNION ALL
  SELECT match_id, league_shortcut, season_start_year, matchday, kickoff_utc, away_team_id,
         home_team_id, FALSE, away_goals_ft, home_goals_ft
  FROM fact_match WHERE is_finished AND home_goals_ft IS NOT NULL
) t;

-- league table as of every matchday (Time Machine page)
CREATE MATERIALIZED VIEW IF NOT EXISTS mart_standings AS
WITH days AS (SELECT DISTINCT league_shortcut, season_start_year, matchday FROM v_team_match),
totals AS (
  SELECT d.league_shortcut, d.season_start_year, d.matchday, t.team_id,
         COUNT(*) AS played,
         COUNT(*) FILTER (WHERE t.points = 3) AS won,
         COUNT(*) FILTER (WHERE t.points = 1) AS drawn,
         COUNT(*) FILTER (WHERE t.points = 0) AS lost,
         SUM(t.goals_for) AS goals_for, SUM(t.goals_against) AS goals_against,
         SUM(t.goals_for - t.goals_against) AS goal_diff, SUM(t.points) AS points
  FROM days d
  JOIN v_team_match t ON t.league_shortcut = d.league_shortcut
   AND t.season_start_year = d.season_start_year AND t.matchday <= d.matchday
  GROUP BY 1,2,3,4
)
SELECT *, RANK() OVER (PARTITION BY league_shortcut, season_start_year, matchday
                       ORDER BY points DESC, goal_diff DESC, goals_for DESC) AS position
FROM totals;

-- predicted against actual frequency on the test seasons, in 10% buckets (Model Report Card)
CREATE OR REPLACE VIEW v_calibration AS
SELECT b.model, v.result, FLOOR(LEAST(v.p, 0.999) * 10) / 10 AS bucket, COUNT(*) AS n,
       AVG(v.p) AS predicted, AVG((b.outcome = v.result)::int) AS actual
FROM backtest_prediction b
CROSS JOIN LATERAL (VALUES ('H', b.p_home), ('D', b.p_draw), ('A', b.p_away)) AS v(result, p)
GROUP BY 1, 2, 3;
