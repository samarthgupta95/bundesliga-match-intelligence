"""Fit on the training seasons only, then score the untouched test seasons."""
import numpy as np
import pandas as pd

from src.config import TEST_SEASONS, TRAIN_SEASONS
from src.models.elo import run_elo
from src.models.predict import elo_probs, fit_logit, fit_poisson, poisson_probs

K_GRID = range(8, 41, 4)
HOME_GRID = range(20, 141, 10)


def with_diff(matches, ratings, home_adv):
    """Add the pre-match rating gap and the actual outcome to each match."""
    before = ratings.set_index(["match_id", "team_id"]).rating_before
    df = matches.copy()
    home = before.loc[list(zip(df.match_id, df.home_team_id))].to_numpy()
    away = before.loc[list(zip(df.match_id, df.away_team_id))].to_numpy()
    df["diff"] = home + home_adv - away
    df["outcome"] = np.select([df.home_goals_ft > df.away_goals_ft, df.home_goals_ft == df.away_goals_ft], [0, 1], 2)
    return df


def fit_parameters(matches):
    """Grid search K and home bonus by log loss. Test seasons are never passed in."""
    train = matches[matches.season_start_year <= max(TRAIN_SEASONS)]
    best = None
    for k in K_GRID:
        for home_adv in HOME_GRID:
            df = with_diff(train, run_elo(train, k, home_adv), home_adv)
            df = df[df.season_start_year.isin(TRAIN_SEASONS)]
            logit, loss = fit_logit(df["diff"].to_numpy(), df.outcome.to_numpy())
            if best is None or loss < best[0]:
                best = (loss, k, home_adv, logit, df)
    _, k, home_adv, logit, df = best
    goals = fit_poisson(df["diff"].to_numpy(), df.home_goals_ft.to_numpy(float), df.away_goals_ft.to_numpy(float))
    return {"k": k, "home_adv": home_adv, **logit, **goals}


def brier(probs, outcome):
    """Multi-class Brier score per match (0 is perfect, 2 is worst)."""
    return ((probs - np.eye(3)[outcome]) ** 2).sum(axis=1)


def backtest(matches, ratings, params):
    df = with_diff(matches, ratings, params["home_adv"])
    train = df[df.season_start_year.isin(TRAIN_SEASONS)]
    test = df[df.season_start_year.isin(TEST_SEASONS)].reset_index(drop=True)
    rates = {lg: np.bincount(g.outcome, minlength=3) / len(g) for lg, g in train.groupby("league_shortcut")}
    models = {
        "baseline": np.array([rates[lg] for lg in test.league_shortcut]),
        "elo_logit": elo_probs(test["diff"], params),
        "elo_poisson": poisson_probs(test["diff"].to_numpy(), params),
    }
    frames = []
    for name, probs in models.items():
        frames.append(pd.DataFrame({
            "match_id": test.match_id, "model": name,
            "p_home": probs[:, 0], "p_draw": probs[:, 1], "p_away": probs[:, 2],
            "outcome": np.array(list("HDA"))[test.outcome], "brier": brier(probs, test.outcome.to_numpy())}))
    return pd.concat(frames, ignore_index=True)
