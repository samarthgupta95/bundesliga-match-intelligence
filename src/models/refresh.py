"""Write ratings, parameters, backtest and simulations to the database."""
from datetime import datetime, timezone

import pandas as pd
from sqlalchemy import text

from src.load.upsert import upsert
from src.models.backtest import backtest, fit_parameters
from src.models.elo import run_elo
from src.models.simulate import simulate


def read_matches(engine):
    return pd.read_sql(
        "SELECT match_id, league_shortcut, season_start_year, matchday, kickoff_utc, home_team_id, "
        "away_team_id, home_goals_ft, away_goals_ft FROM fact_match", engine)


def update_elo(engine):
    finished = read_matches(engine).dropna(subset=["home_goals_ft", "away_goals_ft"])
    params = fit_parameters(finished)
    ratings = run_elo(finished, params["k"], params["home_adv"])
    scores = backtest(finished, ratings, params)
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE elo_rating, model_params, backtest_prediction"))
        upsert(conn, ratings.round(2), "elo_rating", ["team_id", "match_id"])
        upsert(conn, pd.DataFrame(params.items(), columns=["param_name", "param_value"]),
               "model_params", ["param_name"])
        upsert(conn, scores, "backtest_prediction", ["match_id", "model"])
    return len(ratings)


def run_simulations(engine, keys=None):
    """keys=None simulates every season at every matchday, otherwise only the latest one of each key."""
    matches = read_matches(engine)
    ratings = pd.read_sql("SELECT team_id, match_id, rating_before::float, rating_after::float FROM elo_rating", engine)
    params = dict(pd.read_sql("SELECT * FROM model_params", engine).to_numpy())
    rows = 0
    for (league, season), group in matches.groupby(["league_shortcut", "season_start_year"]):
        if keys is not None and (league, season) not in keys:
            continue
        played = group.dropna(subset=["home_goals_ft"])
        if played.empty:
            continue
        season_ratings = ratings[ratings.match_id.isin(group.match_id)]
        last = int(played.matchday.max())
        frames = []
        for day in range(1, last + 1) if keys is None else [last]:
            result = simulate(group, season_ratings, params, day)
            result.insert(0, "as_of_matchday", day)
            frames.append(result)
        out = pd.concat(frames, ignore_index=True)
        out.insert(0, "season_start_year", season)
        out.insert(0, "league_shortcut", league)
        out["run_at"] = datetime.now(timezone.utc)
        with engine.begin() as conn:
            rows += upsert(conn, out, "sim_results",
                           ["league_shortcut", "season_start_year", "as_of_matchday", "team_id"])
    return rows
