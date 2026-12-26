CREATE INDEX IF NOT EXISTS ix_match_season ON fact_match (league_shortcut, season_start_year, matchday);
CREATE INDEX IF NOT EXISTS ix_match_home ON fact_match (home_team_id, kickoff_utc);
CREATE INDEX IF NOT EXISTS ix_match_away ON fact_match (away_team_id, kickoff_utc);
CREATE INDEX IF NOT EXISTS ix_goal_match ON fact_goal (match_id);
CREATE INDEX IF NOT EXISTS ix_elo_match ON elo_rating (match_id);
CREATE UNIQUE INDEX IF NOT EXISTS ux_standings ON mart_standings (league_shortcut, season_start_year, matchday, team_id);
