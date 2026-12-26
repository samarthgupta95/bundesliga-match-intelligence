"""Flatten raw OpenLigaDB JSON into table-shaped DataFrames."""
import json

import pandas as pd
import pandera.pandas as pa

from src.config import LEAGUES, RAW_DIR

MATCH_SCHEMA = pa.DataFrameSchema({
    "match_id": pa.Column(int, unique=True),
    "league_shortcut": pa.Column(str, pa.Check.isin(list(LEAGUES))),
    "matchday": pa.Column(int, pa.Check.in_range(1, 34)),
    "home_team_id": pa.Column(int),
    "away_team_id": pa.Column(int),
})


# OpenLigaDB lists three clubs under two ids each: duplicate id -> id we keep
TEAM_ALIASES = {123: 175, 1067: 66, 4437: 398}


def team_id(raw_id):
    """Return the single id used for a club."""
    return TEAM_ALIASES.get(raw_id, raw_id)


def clean_text(value):
    """Strip text; empty strings become None."""
    value = (value or "").strip()
    return value or None


def extract_scores(results):
    """Return (ht_home, ht_away, ft_home, ft_away).
    Matched on resultName, not resultTypeID: bl2 2010 uses type 0 for both results."""
    half = full = (None, None)
    for r in results or []:
        name = (r.get("resultName") or "").lower()
        score = (r.get("pointsTeam1"), r.get("pointsTeam2"))
        if name.startswith("halbzeit"):
            half = score
        elif name.startswith("endergebnis"):
            full = score
    return (*half, *full)


def parse_match(m):
    ht_h, ht_a, ft_h, ft_a = extract_scores(m.get("matchResults"))
    location = m.get("location") or {}
    return {
        "match_id": m["matchID"],
        "league_shortcut": m["leagueShortcut"].lower(),
        "season_start_year": int(m["leagueSeason"]),
        "matchday": m["group"]["groupOrderID"],
        "kickoff_utc": m["matchDateTimeUTC"],
        "home_team_id": team_id(m["team1"]["teamId"]),
        "away_team_id": team_id(m["team2"]["teamId"]),
        "home_goals_ht": ht_h, "away_goals_ht": ht_a,
        "home_goals_ft": ft_h, "away_goals_ft": ft_a,
        "is_finished": bool(m["matchIsFinished"]),
        "attendance": m.get("numberOfViewers"),   # None stays None: it means "not entered"
        "venue_id": location.get("locationID"),
        "last_update_utc": _to_utc(m.get("lastUpdateDateTime")),
    }


def _to_utc(local):
    """lastUpdateDateTime has no zone and is German local time."""
    if not local:
        return None
    stamp = pd.Timestamp(local).tz_localize("Europe/Berlin", ambiguous=True, nonexistent="shift_forward")
    return stamp.tz_convert("UTC").isoformat()


def parse_goals(m):
    return [{
        "goal_id": g["goalID"],
        "match_id": m["matchID"],
        "minute": g.get("matchMinute"),
        "scorer_id": g.get("goalGetterID") or None,
        "scorer_name": clean_text(g.get("goalGetterName")),
        "score_home_after": g.get("scoreTeam1"),
        "score_away_after": g.get("scoreTeam2"),
        "is_penalty": bool(g.get("isPenalty")),
        "is_own_goal": bool(g.get("isOwnGoal")),
        "is_overtime": bool(g.get("isOvertime")),
    } for g in m.get("goals") or [] if g.get("scoreTeam1") is not None and g.get("scoreTeam2") is not None]


def _read(folder, keys=None):
    for file in sorted((RAW_DIR / folder).glob("*.json")):
        league, season = file.stem.split("_")
        if keys is None or (league, int(season)) in keys:
            yield league, int(season), json.loads(file.read_text(encoding="utf-8"))


def _frame(rows, columns=None):
    return pd.DataFrame(rows, columns=columns, dtype=object)


def transform(keys=None):
    """Build all DataFrames from raw files. keys limits it to some (league, season) pairs."""
    matches, goals, teams, venues, official = [], [], {}, {}, []
    for _, _, data in _read("matches", keys):
        for m in data:
            matches.append(parse_match(m))
            goals.extend(parse_goals(m))
            for t in (m["team1"], m["team2"]):   # files are read oldest first, latest name wins
                teams[team_id(t["teamId"])] = {
                    "team_id": team_id(t["teamId"]), "team_name": clean_text(t["teamName"]),
                    "short_name": clean_text(t.get("shortName")), "icon_url": clean_text(t.get("teamIconUrl"))}
            loc = m.get("location")
            if loc:
                venues[loc["locationID"]] = {
                    "venue_id": loc["locationID"], "city": clean_text(loc.get("locationCity")),
                    "stadium": clean_text(loc.get("locationStadium"))}
    for league, season, data in _read("tables", keys):
        official += [{"league_shortcut": league, "season_start_year": season,
                      "team_id": team_id(row["teamInfoId"]), "official_points": row["points"]} for row in data]
    match_df = _frame(matches)
    if not match_df.empty:
        ints = ["match_id", "matchday", "home_team_id", "away_team_id"]
        MATCH_SCHEMA.validate(match_df.astype({c: int for c in ints}))
    return {
        "dim_league": _frame([{"league_shortcut": k, "league_name": v[0], "tier": v[1]} for k, v in LEAGUES.items()]),
        "dim_team": _frame(list(teams.values())),
        "dim_venue": _frame(list(venues.values())),
        "fact_match": match_df,
        "fact_goal": _frame(goals),
        "official": _frame(official),
    }
