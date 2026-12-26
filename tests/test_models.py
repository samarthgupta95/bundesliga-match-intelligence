import numpy as np
import pandas as pd

from src.models.backtest import brier, fit_parameters
from src.models.elo import expected_home, margin_multiplier, run_elo
from src.models.predict import elo_probs, score_matrix
from src.models.simulate import simulate

PARAMS = {"k": 20, "home_adv": 80, "logit_b": 1.7, "logit_c": 0.6, "pois_a": 0.3, "pois_b": 0.6}


def test_elo_formulas():
    assert expected_home(1500, 1500, 0) == 0.5
    assert [margin_multiplier(d) for d in (0, 1, -2, 3)] == [1.0, 1.0, 1.5, 1.75]


def test_elo_is_zero_sum(matches):
    ratings = run_elo(matches, 20, 80)
    change = ratings.rating_after - ratings.rating_before
    assert np.allclose(change.groupby(ratings.match_id).sum(), 0)


def test_no_leakage(matches):
    """Changing a match and everything after it must not move any earlier pre-match rating."""
    base = run_elo(matches, 20, 80).set_index(["match_id", "team_id"]).rating_before
    for cutoff in sorted(matches.kickoff_utc.unique()):
        altered = matches.copy()
        later = altered.kickoff_utc >= cutoff
        altered.loc[later, "home_goals_ft"] = 9
        changed = run_elo(altered, 20, 80).set_index(["match_id", "team_id"]).rating_before
        upto = matches[matches.kickoff_utc <= cutoff].match_id
        pd.testing.assert_series_equal(base.loc[upto], changed.loc[upto])


def test_fit_ignores_test_seasons(matches):
    train = matches.assign(season_start_year=2011)
    test = matches.assign(season_start_year=2019, match_id=matches.match_id + 1000,
                          kickoff_utc=matches.kickoff_utc + pd.Timedelta(days=3000), home_goals_ft=9)
    assert fit_parameters(train) == fit_parameters(pd.concat([train, test]))


def test_probabilities_sum_to_one():
    probs = elo_probs([-300, 0, 300], PARAMS)
    assert np.allclose(probs.sum(axis=1), 1) and (probs > 0).all()
    assert probs[2, 0] > probs[0, 0]
    assert np.isclose(score_matrix(50, PARAMS).sum(), 1)


def test_brier_hand_value():
    # (0.5-1)^2 + 0.3^2 + 0.2^2 = 0.38
    assert np.isclose(brier(np.array([[0.5, 0.3, 0.2]]), np.array([0]))[0], 0.38)


def test_simulation_totals(matches):
    result = simulate(matches, run_elo(matches, 20, 80), PARAMS, 3, n_sims=500)
    assert np.isclose(result.p_title.sum(), 1)
    assert np.isclose(result.p_relegation.sum(), 3)


def test_finished_season_points_are_fixed(matches):
    result = simulate(matches, run_elo(matches, 20, 80), PARAMS, 6, n_sims=200)
    played = simulate(matches, run_elo(matches, 20, 80), PARAMS, 6, n_sims=200, seed=1)
    assert np.allclose(result.expected_points, played.expected_points)
