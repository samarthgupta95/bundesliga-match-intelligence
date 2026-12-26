"""Runs the real view in a throwaway schema and checks it against hand-calculated values."""
import pytest
from sqlalchemy import text

from src.config import SQL_DIR, get_engine


def test_points_view_matches_hand_calculation():
    sql = (SQL_DIR / "01_schema.sql").read_text(encoding="utf-8")
    view = sql[sql.index("CREATE OR REPLACE VIEW v_team_match"):sql.index("-- league table as of")]
    try:
        conn = get_engine().connect()
    except Exception as error:
        pytest.skip(f"no database: {error}")
    with conn:
        conn.execute(text("CREATE SCHEMA test_tmp"))
        conn.execute(text("SET search_path TO test_tmp"))
        conn.execute(text("CREATE TABLE fact_match (match_id int, league_shortcut text, season_start_year int, "
                          "matchday int, kickoff_utc timestamptz, home_team_id int, away_team_id int, "
                          "home_goals_ft int, away_goals_ft int, is_finished boolean)"))
        conn.exec_driver_sql(view)
        conn.execute(text("INSERT INTO fact_match VALUES "
                          "(1,'bl1',2010,1,now(),1,2,2,0,true), (2,'bl1',2010,2,now(),2,1,1,1,true), "
                          "(3,'bl1',2010,3,now(),1,2,0,3,true), (4,'bl1',2010,4,now(),1,2,NULL,NULL,false)"))
        rows = conn.execute(text("SELECT team_id, SUM(points), SUM(goals_for - goals_against) "
                                 "FROM v_team_match GROUP BY 1 ORDER BY 1")).fetchall()
        conn.rollback()   # removes the throwaway schema
    # team 1: win 3 + draw 1 + loss 0 = 4, goal diff +2 +0 -3 = -1
    assert [tuple(r) for r in rows] == [(1, 4, -1), (2, 4, 1)]
