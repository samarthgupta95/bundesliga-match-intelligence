"""Elo ratings with a home bonus and a goal difference multiplier."""
import numpy as np
import pandas as pd

START_RATING = 1500.0


def expected_home(home_rating, away_rating, home_adv):
    return 1 / (1 + 10 ** (-(home_rating + home_adv - away_rating) / 400))


def margin_multiplier(goal_diff):
    margin = abs(goal_diff)
    if margin <= 1:
        return 1.0
    return 1.5 if margin == 2 else (11 + margin) / 8


def run_elo(matches, k, home_adv):
    """Rate matches in kickoff order.

    rating_before only ever depends on earlier matches, so there is no leakage.
    All teams of the first season start at 1500. A team that first appears later
    (promoted from the 3. Liga) starts at the current average of the league it joins.
    Teams moving between bl1 and bl2 keep their rating.
    """
    matches = matches.sort_values(["kickoff_utc", "match_id"])
    first = matches.season_start_year.min()
    ratings, league_of, season_of, out = {}, {}, {}, []
    for m in matches.itertuples(index=False):
        pre = []
        for team in (m.home_team_id, m.away_team_id):
            if team not in ratings:
                peers = [ratings[t] for t in ratings if league_of[t] == m.league_shortcut
                         and season_of[t] >= m.season_start_year - 1]
                ratings[team] = START_RATING if m.season_start_year == first or not peers else float(np.mean(peers))
            league_of[team], season_of[team] = m.league_shortcut, m.season_start_year
            pre.append(ratings[team])
        home, away = pre
        score = 1.0 if m.home_goals_ft > m.away_goals_ft else 0.5 if m.home_goals_ft == m.away_goals_ft else 0.0
        delta = k * margin_multiplier(m.home_goals_ft - m.away_goals_ft) * (score - expected_home(home, away, home_adv))
        for team, before, change in ((m.home_team_id, home, delta), (m.away_team_id, away, -delta)):
            ratings[team] = before + change
            out.append((team, m.match_id, before, before + change, k))
    return pd.DataFrame(out, columns=["team_id", "match_id", "rating_before", "rating_after", "k_factor"])
