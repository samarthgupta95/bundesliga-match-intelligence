"""Vectorised Monte Carlo of the rest of a season."""
import numpy as np
import pandas as pd

from src.config import N_SIMS
from src.models.predict import goal_means


def simulate(season, ratings, params, as_of_matchday, n_sims=N_SIMS, seed=42):
    """season: all matches of one league-season. ratings: elo rows for these matches.

    Matchdays up to as_of_matchday are fixed; the rest are drawn from Poisson goals.
    Ratings are frozen at the cutoff, so nothing from later matches is used.
    Postponed games count by their matchday number, not by the date played.
    """
    rng = np.random.default_rng([seed, int(season.season_start_year.iloc[0]), as_of_matchday])
    teams = np.sort(np.unique(season[["home_team_id", "away_team_id"]].to_numpy().astype(int)))
    index = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    home = season.home_team_id.map(index).to_numpy()
    away = season.away_team_id.map(index).to_numpy()
    played = (season.matchday <= as_of_matchday).to_numpy() & season.home_goals_ft.notna().to_numpy()

    # rating after the last played game, or before the first one if none yet
    merged = ratings.merge(season[["match_id", "matchday", "kickoff_utc"]], on="match_id").sort_values("kickoff_utc")
    done = merged[merged.matchday <= as_of_matchday].groupby("team_id").rating_after.last()
    start = merged.groupby("team_id").rating_before.first()
    current = np.array([done.get(t, start.get(t, 1500.0)) for t in teams], float)

    points, diff, scored = np.zeros(n), np.zeros(n), np.zeros(n)
    hg = season.home_goals_ft.to_numpy()[played].astype(float)
    ag = season.away_goals_ft.to_numpy()[played].astype(float)
    for side, gf, ga in ((home[played], hg, ag), (away[played], ag, hg)):
        np.add.at(points, side, np.where(gf > ga, 3, np.where(gf == ga, 1, 0)))
        np.add.at(diff, side, gf - ga)
        np.add.at(scored, side, gf)

    rh, ra = home[~played], away[~played]
    lam_h, lam_a = goal_means(current[rh] + params["home_adv"] - current[ra], params)
    sim_h = rng.poisson(lam_h, (n_sims, len(rh))).astype(float)
    sim_a = rng.poisson(lam_a, (n_sims, len(ra))).astype(float)
    at_home, at_away = np.eye(n)[rh], np.eye(n)[ra]   # fixture x team
    total_pts = points + (3 * (sim_h > sim_a) + (sim_h == sim_a)) @ at_home \
        + (3 * (sim_a > sim_h) + (sim_h == sim_a)) @ at_away
    total_diff = diff + (sim_h - sim_a) @ at_home + (sim_a - sim_h) @ at_away
    total_for = scored + sim_h @ at_home + sim_a @ at_away

    # points, then goal difference, then goals scored, then a coin toss
    key = total_pts * 1e7 + total_diff * 1e4 + total_for * 10 + rng.random((n_sims, n))
    position = (-key).argsort(axis=1).argsort(axis=1) + 1
    return pd.DataFrame({
        "team_id": teams,
        "expected_points": total_pts.mean(axis=0).round(1),
        "p_title": (position == 1).mean(axis=0),
        "p_top4": (position <= 4).mean(axis=0),
        "p_relegation": (position > n - 3).mean(axis=0),
        "p_direct_down": (position > n - 2).mean(axis=0),
        "n_sims": n_sims,
    })
