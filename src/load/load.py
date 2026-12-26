"""Schema creation, data load and the table validation."""
import csv

from sqlalchemy import text

from src.config import ROOT, SQL_DIR
from src.load.upsert import upsert


def run_sql_file(engine, name):
    raw = engine.raw_connection()
    try:
        with raw.cursor() as cursor:
            cursor.execute((SQL_DIR / name).read_text(encoding="utf-8"))
        raw.commit()
    finally:
        raw.close()


def create_schema(engine):
    run_sql_file(engine, "01_schema.sql")
    run_sql_file(engine, "02_indexes.sql")


def load(engine, frames):
    """Load dimensions and facts in one transaction. Goals are replaced per match."""
    rows = 0
    with engine.begin() as conn:
        for table, key in [("dim_league", ["league_shortcut"]), ("dim_team", ["team_id"]),
                           ("dim_venue", ["venue_id"]), ("fact_match", ["match_id"])]:
            rows += upsert(conn, frames[table], table, key)
        ids = [int(i) for i in frames["fact_match"].get("match_id", [])]
        conn.execute(text("DELETE FROM fact_goal WHERE match_id = ANY(:ids)"), {"ids": ids})
        rows += upsert(conn, frames["fact_goal"], "fact_goal", ["goal_id"])
    return rows


def validate_tables(engine, official):
    """Compare official points with points rebuilt from fact_match."""
    if official.empty:
        return 0
    with engine.begin() as conn:
        computed = {(r.league_shortcut, r.season_start_year, r.team_id): r.points for r in conn.execute(text(
            "SELECT league_shortcut, season_start_year, team_id, SUM(points)::int AS points "
            "FROM v_team_match GROUP BY 1,2,3"))}
        df = official.copy()
        keys = zip(df.league_shortcut, df.season_start_year, df.team_id)
        df["computed_points"] = [computed.get(k, 0) for k in keys]
        df["points_diff"] = df.computed_points - df.official_points
        upsert(conn, df, "table_validation", ["league_shortcut", "season_start_year", "team_id"])
        conn.execute(text("TRUNCATE known_exception"))
        path = ROOT / "docs" / "known_exceptions.csv"
        with path.open(encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                conn.execute(text("INSERT INTO known_exception VALUES "
                                  "(:league_shortcut,:season_start_year,:team_id,:points_diff,:reason)"), row)
    return len(df)
