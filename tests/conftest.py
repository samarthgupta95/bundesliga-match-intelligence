import pandas as pd
import pytest


@pytest.fixture
def matches():
    """Four teams, double round robin over six matchdays."""
    rows = []
    fixtures = [[(1, 2), (3, 4)], [(1, 3), (2, 4)], [(4, 1), (2, 3)],
                [(2, 1), (4, 3)], [(3, 1), (4, 2)], [(1, 4), (3, 2)]]
    for day, games in enumerate(fixtures, 1):
        for i, (h, a) in enumerate(games):
            rows.append((day * 10 + i, "bl1", 2010, day, pd.Timestamp("2010-08-01") + pd.Timedelta(weeks=day),
                         h, a, (day + i) % 4, i))
    return pd.DataFrame(rows, columns=["match_id", "league_shortcut", "season_start_year", "matchday",
                                       "kickoff_utc", "home_team_id", "away_team_id",
                                       "home_goals_ft", "away_goals_ft"])
