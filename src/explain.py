"""Q18: time query 14 with and without indexes. Run: python -m src.explain
Indexes are dropped inside a transaction that is rolled back, so nothing is lost."""
from sqlalchemy import text

from src.config import ROOT, get_engine

FORM = ("SELECT team_id, kickoff_utc, SUM(points) OVER (PARTITION BY team_id ORDER BY kickoff_utc "
        "ROWS BETWEEN 4 PRECEDING AND CURRENT ROW) FROM v_team_match")
QUERIES = {"All teams": FORM, "One team (what the app runs)": FORM + " WHERE team_id = 40"}


def plan(conn, sql):
    for _ in range(3):   # warm the cache so both sides are compared fairly
        conn.execute(text(sql)).fetchall()
    return "\n".join(r[0] for r in conn.execute(text("EXPLAIN ANALYZE " + sql)))


def main():
    engine = get_engine()
    out = ["# Query 14 performance", ""]
    for label, sql in QUERIES.items():
        with engine.connect() as conn:
            conn.execute(text("DROP INDEX IF EXISTS ix_match_home, ix_match_away"))
            before = plan(conn, sql)
            conn.rollback()
            after = plan(conn, sql)
        out += [f"## {label}", "", "Before (no team indexes)", "```", before, "```",
                "After (ix_match_home, ix_match_away)", "```", after, "```", ""]
    out.append("Note: a query over all teams has to read every match, so an index is not expected to help it.")
    (ROOT / "docs" / "performance.md").write_text("\n".join(out), encoding="utf-8")


if __name__ == "__main__":
    main()
