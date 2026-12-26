"""Turn a rating gap into probabilities. diff = home rating + home bonus - away rating."""
import numpy as np
from scipy.optimize import minimize
from scipy.stats import poisson

MAX_GOALS = 10


def elo_probs(diff, params):
    """Ordered logit: columns are P(home), P(draw), P(away)."""
    z = params["logit_b"] * np.asarray(diff, float) / 400
    home = 1 / (1 + np.exp(-(z - params["logit_c"])))
    away = 1 / (1 + np.exp(-(-z - params["logit_c"])))
    return np.column_stack([home, 1 - home - away, away])


def goal_means(diff, params):
    """Expected goals for home and away side."""
    z = params["pois_b"] * np.asarray(diff, float) / 400
    return np.exp(params["pois_a"] + z), np.exp(params["pois_a"] - z)


def score_matrix(diff, params):
    """P(home goals = row, away goals = column), used by the match predictor."""
    lam_h, lam_a = goal_means(diff, params)
    goals = np.arange(MAX_GOALS + 1)
    matrix = np.outer(poisson.pmf(goals, lam_h), poisson.pmf(goals, lam_a))
    return matrix / matrix.sum()


def poisson_probs(diff, params):
    rows = []
    for d in np.atleast_1d(diff):
        m = score_matrix(d, params)
        rows.append((np.tril(m, -1).sum(), np.trace(m), np.triu(m, 1).sum()))
    return np.array(rows)


def fit_logit(diff, outcome_index):
    """outcome_index: 0 home, 1 draw, 2 away. Returns (params, log loss)."""
    def loss(x):
        p = elo_probs(diff, {"logit_b": x[0], "logit_c": x[1]})
        return -np.mean(np.log(np.clip(p[np.arange(len(diff)), outcome_index], 1e-12, 1)))
    best = minimize(loss, [1.5, 0.6], bounds=[(0.01, 10), (0.01, 5)])
    return {"logit_b": best.x[0], "logit_c": best.x[1]}, best.fun


def fit_poisson(diff, home_goals, away_goals):
    z = np.asarray(diff, float) / 400

    def loss(x):
        lh, la = x[0] + x[1] * z, x[0] - x[1] * z
        return np.mean(np.exp(lh) - home_goals * lh + np.exp(la) - away_goals * la)
    best = minimize(loss, [0.3, 0.5], bounds=[(-2, 2), (0, 5)])
    return {"pois_a": best.x[0], "pois_b": best.x[1]}
