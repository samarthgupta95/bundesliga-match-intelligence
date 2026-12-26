import pandas as pd

from src.load.upsert import to_rows
from src.transform.parse import clean_text, extract_scores, parse_goals


def result(name, home, away):
    return {"resultName": name, "pointsTeam1": home, "pointsTeam2": away}


def test_scores_normal_names():
    assert extract_scores([result("Halbzeitergebnis", 0, 2), result("Endergebnis", 2, 3)]) == (0, 2, 2, 3)


def test_scores_bl2_2010_names_in_any_order():
    assert extract_scores([result("Endergebnis", 1, 0), result("Halbzeit", 0, 0)]) == (0, 0, 1, 0)


def test_scores_missing_halftime():
    assert extract_scores([result("Endergebnis", 1, 1)]) == (None, None, 1, 1)


def test_clean_text():
    assert clean_text("  Arena ") == "Arena"
    assert clean_text("   ") is None


def test_goal_parser_handles_missing_values():
    match = {"matchID": 5, "goals": [{"goalID": 1, "scoreTeam1": 1, "scoreTeam2": 0, "goalGetterID": 0,
                                      "matchMinute": None, "goalGetterName": "", "isPenalty": None}]}
    goal = parse_goals(match)[0]
    assert goal["scorer_id"] is None and goal["scorer_name"] is None
    assert goal["is_penalty"] is False and goal["minute"] is None


def test_upsert_rows_turn_nan_into_none():
    assert to_rows(pd.DataFrame({"a": [1.0, float("nan")]})) == [(1.0,), (None,)]


def test_duplicate_club_ids_are_merged():
    from src.transform.parse import team_id
    assert (team_id(123), team_id(1067), team_id(4437), team_id(40)) == (175, 66, 398, 40)
