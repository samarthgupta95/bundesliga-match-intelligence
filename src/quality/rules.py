"""Data quality rules. Each SQL returns the number of failing rows (0 = passed)."""
from sqlalchemy import text

# a season counts as over once July after it has passed
OVER = "make_date(season_start_year + 1, 7, 15) < now()"

# (rule name, table, severity, stage, sql)
RULES = [
    ("completed season has 306 matches", "fact_match", "ERROR", "load",
     f"SELECT COUNT(*) FROM (SELECT league_shortcut, season_start_year FROM fact_match WHERE {OVER} "
     "GROUP BY 1,2 HAVING COUNT(*) FILTER (WHERE is_finished) <> 306) x"),
    ("every team plays 34 matches in a completed season", "fact_match", "ERROR", "load",
     f"SELECT COUNT(*) FROM (SELECT league_shortcut, season_start_year, team_id FROM v_team_match WHERE {OVER} "
     "GROUP BY 1,2,3 HAVING COUNT(*) <> 34) x"),
    ("home and away team differ", "fact_match", "ERROR", "load",
     "SELECT COUNT(*) FROM fact_match WHERE home_team_id = away_team_id"),
    ("no negative scores", "fact_match", "ERROR", "load",
     "SELECT COUNT(*) FROM fact_match WHERE LEAST(home_goals_ft, away_goals_ft, home_goals_ht, away_goals_ht) < 0"),
    ("finished match has a full time score", "fact_match", "ERROR", "load",
     "SELECT COUNT(*) FROM fact_match WHERE is_finished AND (home_goals_ft IS NULL OR away_goals_ft IS NULL)"),
    ("kickoff inside season window", "fact_match", "ERROR", "load",
     "SELECT COUNT(*) FROM fact_match WHERE kickoff_utc < make_date(season_start_year, 7, 1) "
     "OR kickoff_utc > make_date(season_start_year + 1, 8, 31)"),
    ("every goal belongs to a match", "fact_goal", "ERROR", "load",
     "SELECT COUNT(*) FROM fact_goal g LEFT JOIN fact_match m USING (match_id) WHERE m.match_id IS NULL"),
    ("points differences are documented", "table_validation", "ERROR", "load",
     "SELECT COUNT(*) FROM table_validation v LEFT JOIN known_exception k USING "
     "(league_shortcut, season_start_year, team_id) WHERE v.points_diff <> 0 "
     "AND v.points_diff IS DISTINCT FROM k.points_diff"),
    ("halftime score not above full time", "fact_match", "WARN", "load",
     "SELECT COUNT(*) FROM fact_match WHERE home_goals_ht > home_goals_ft OR away_goals_ht > away_goals_ft"),
    ("goal rows match the final score", "fact_goal", "WARN", "load",
     "SELECT COUNT(*) FROM fact_match m LEFT JOIN (SELECT match_id, COUNT(*) n FROM fact_goal GROUP BY 1) g "
     "USING (match_id) WHERE is_finished AND COALESCE(n, 0) <> home_goals_ft + away_goals_ft"),
    ("goal minute filled and between 1 and 130", "fact_goal", "WARN", "load",
     "SELECT COUNT(*) FROM fact_goal WHERE minute IS NULL OR minute NOT BETWEEN 1 AND 130"),
    ("attendance is plausible", "fact_match", "WARN", "load",
     "SELECT COUNT(*) FROM fact_match WHERE attendance > 100000"),
    ("attendance is filled", "fact_match", "WARN", "load",
     "SELECT COUNT(*) FROM fact_match WHERE attendance IS NULL"),
    ("Elo never null and between 1000 and 2200", "elo_rating", "ERROR", "model",
     "SELECT COUNT(*) FROM elo_rating WHERE rating_after IS NULL OR rating_after NOT BETWEEN 1000 AND 2200"),
    # values are rounded to 4 decimals for 18 teams, so the sum can drift by at most 0.0009
    ("title probabilities sum to 1", "sim_results", "ERROR", "model",
     "SELECT COUNT(*) FROM (SELECT 1 FROM sim_results GROUP BY league_shortcut, season_start_year, "
     "as_of_matchday HAVING ABS(SUM(p_title) - 1) > 0.001) x"),
]


def run_checks(engine, run_id, stage):
    """Store every result and raise if an ERROR rule failed."""
    errors = []
    with engine.begin() as conn:
        for name, table, severity, rule_stage, sql in RULES:
            if rule_stage != stage:
                continue
            failed = conn.execute(text(sql)).scalar()
            conn.execute(text(
                "INSERT INTO dq_results (run_id, rule_name, table_name, severity, passed, failed_rows) "
                "VALUES (:r, :n, :t, :s, :p, :f)"),
                {"r": run_id, "n": name, "t": table, "s": severity, "p": failed == 0, "f": failed})
            if failed and severity == "ERROR":
                errors.append(f"{name} ({failed})")
    if errors:
        raise ValueError("Data quality failed: " + "; ".join(errors))
