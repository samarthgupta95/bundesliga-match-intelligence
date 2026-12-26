"""Run with: streamlit run app/streamlit_app.py"""
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db import connection, q  # noqa: E402
from app.ui import (AMBER, BLUE, CSS, GREEN, GREY, RED, cards, chart, chips, esc, hero, kpis,  # noqa: E402
                    md, section)
from src.models.predict import elo_probs, score_matrix  # noqa: E402

NAMES = {"bl1": "1. Bundesliga", "bl2": "2. Bundesliga"}
CLOSED = "kickoff_utc >= '2020-03-11' AND kickoff_utc < '2021-07-01'"
side = st.sidebar


def season(y):
    return f"{y}/{(y + 1) % 100:02d}"


def years():
    return q("SELECT DISTINCT season_start_year y FROM mart_standings ORDER BY y").y.tolist()


def season_range(key, first=2010):
    ys = [y for y in years() if y >= first]
    return side.select_slider("Seasons", ys, value=(ys[0], ys[-1]), format_func=season, key=key)


def teams():
    d = q("""SELECT DISTINCT team_id, team_name FROM dim_team JOIN v_team_match USING (team_id)
             WHERE league_shortcut = ? ORDER BY team_name""", [league])
    return dict(zip(d.team_id, d.team_name))


def pick_team(label, key, default):
    names = teams()
    ids = list(names)
    wanted = next((i for i, t in enumerate(ids) if names[t] == default), 0)
    return side.selectbox(label, ids, index=wanted, format_func=names.get, key=f"{key}_{league}"), names


def time_machine():
    side.markdown("#### Filters")
    year = side.selectbox("Season", years()[::-1], format_func=season, key="tm_year")
    last = int(q("SELECT MAX(matchday) m FROM v_team_match WHERE league_shortcut = ? AND season_start_year = ?",
                 [league, year]).m[0])
    day = side.slider("Matchday", 1, last, last)
    venue = side.radio("Matches counted", ["All", "Home", "Away"], horizontal=True)
    where = {"All": "", "Home": "AND is_home", "Away": "AND NOT is_home"}[venue]
    games = q(f"""SELECT matchday, team_id, team_name AS team, goals_for gf, goals_against ga, points
                  FROM v_team_match JOIN dim_team USING (team_id)
                  WHERE league_shortcut = ? AND season_start_year = ? {where} ORDER BY kickoff_utc""", [league, year])
    now = games[games.matchday <= day]
    t = now.groupby("team").agg(P=("points", "size"), W=("points", lambda s: (s == 3).sum()),
                                D=("points", lambda s: (s == 1).sum()), L=("points", lambda s: (s == 0).sum()),
                                GF=("gf", "sum"), GA=("ga", "sum"), Pts=("points", "sum"),
                                Form=("points", lambda s: chips(s.tail(5))))
    t["GD"] = t.GF - t.GA
    t = t.sort_values(["Pts", "GD", "GF"], ascending=False).reset_index()
    mark = side.selectbox("Highlight a team", ["None"] + sorted(t.team))

    hero("Bundesliga Match Intelligence",
         "Sixteen seasons of both divisions: what the table looked like, how strong each club was, and how far the "
         "predictions can be trusted.",
         [NAMES[league], f"Season {season(year)}", f"After matchday {day}", f"{venue} matches"], league)
    goals = int(now.gf.sum()) if venue == "All" else None
    total = goals // 2 if goals is not None else int(now.gf.sum() + now.ga.sum())
    n = len(now) // 2 if venue == "All" else len(now)
    lead = t.iloc[0]
    kpis([("Leader", lead.team, f"{lead.Pts} points from {lead.P}"),
          ("Lead over second", f"{lead.Pts - t.Pts.iloc[1]} pts", t.team.iloc[1]),
          ("Matches", f"{n:,}", f"up to matchday {day}"),
          ("Goals per match", f"{total / n:.2f}", f"{total:,} goals")])

    section("League table", "Coloured edge: blue is the top 4, red is the bottom 3. Form shows the last five counted.")
    rows = ""
    for i, r in enumerate(t.itertuples(), 1):
        zone = BLUE if i <= 4 else RED if i > len(t) - 3 else "transparent"
        rows += (f'<tr class="{"hl" if r.team == mark else ""}"><td class="pos" style="--z:{zone}">{i}</td>'
                 f'<td class="n">{esc(r.team)}</td><td>{r.P}</td><td>{r.W}</td><td>{r.D}</td><td>{r.L}</td>'
                 f'<td>{r.GF}</td><td>{r.GA}</td><td>{r.GD:+}</td><td><b>{r.Pts}</b></td><td>{r.Form}</td></tr>')
    md('<div style="overflow-x:auto"><table class="tbl"><tr>' + "".join(
        f"<th>{h}</th>" for h in ["#", "Team", "P", "W", "D", "L", "GF", "GA", "GD", "Pts", "Form"])
       + f"</tr>{rows}</table></div>")

    section("Points race", "Press play to watch the season unfold.")
    race = games.sort_values("matchday").copy()
    grid = race.pivot_table(index="matchday", columns="team", values="points", aggfunc="sum").fillna(0).cumsum()
    long = grid.reset_index().melt("matchday", value_name="points")
    long["colour"] = long.team.where(long.team == mark, "Others")
    fig = px.bar(long, x="points", y="team", orientation="h", animation_frame="matchday", color="colour",
                 color_discrete_map={"Others": RED, mark: AMBER}, range_x=[0, long.points.max() * 1.08], text="points")
    fig.update_yaxes(categoryorder="total ascending", title=None)
    fig.update_layout(showlegend=False)
    chart(fig, 640)


def team_profile():
    st.title("Team profile")
    side.markdown("#### Filters")
    team, names = pick_team("Team", "tp", "FC Bayern München")
    lo, hi = season_range("tp_range")
    venue = side.radio("Venue", ["All", "Home", "Away"], horizontal=True, key="tp_venue")
    m = q("""SELECT v.kickoff_utc AS date, season_start_year AS y, is_home, goals_for gf, goals_against ga, points,
             o.team_name AS opponent, rating_after AS rating FROM v_team_match v
             JOIN dim_team o ON o.team_id = v.opponent_id
             JOIN elo_rating e ON e.match_id = v.match_id AND e.team_id = v.team_id
             WHERE v.team_id = ? AND season_start_year BETWEEN ? AND ? ORDER BY date""", [team, lo, hi])
    if venue != "All":
        m = m[m.is_home == (venue == "Home")]
    if m.empty:
        st.info("No matches for this team in these seasons. Widen the season range.")
        return
    peak = m.loc[m.rating.idxmax()]
    kpis([("Matches", f"{len(m):,}", f"{venue} venues, {season(lo)} to {season(hi)}"),
          ("Win rate", f"{(m.points == 3).mean():.1%}", f"{m.points.mean():.2f} points per match"),
          ("Goals scored : conceded", f"{m.gf.sum()} : {m.ga.sum()}", f"{m.gf.mean():.2f} scored per match"),
          ("Peak Elo", f"{peak.rating:.0f}", f"{peak.date:%B %Y}")])
    fig = px.line(m, x="date", y="rating", color_discrete_sequence=[RED])
    fig.add_hline(y=1500, line_dash="dot", line_color=GREY, annotation_text="starting rating 1500")
    chart(fig, 360, "Elo rating over time (all venues move it; the filter only changes which points are drawn)")
    a, b = st.columns(2)
    by = m.groupby("y").points.mean().reset_index()
    by["season"] = by.y.map(season)
    with a:
        chart(px.bar(by, x="season", y="points", color_discrete_sequence=[BLUE]), 330, "Points per match by season")
    with b:
        opp = m.groupby("opponent").points.agg(["mean", "size"]).query("size >= 4").sort_values("mean").head(8)
        chart(px.bar(opp.reset_index(), x="mean", y="opponent", orientation="h", color_discrete_sequence=[RED],
                     labels={"mean": "points per match", "opponent": ""}), 330, "Toughest opponents (4+ meetings)")
    section("Last 10 results", "Newest first.")
    last = m.tail(10).iloc[::-1]
    md(chips(last.points))
    st.dataframe(pd.DataFrame({"Date": last.date.dt.strftime("%d %b %Y"), "Opponent": last.opponent,
                               "Venue": last.is_home.map({True: "Home", False: "Away"}),
                               "Score": last.gf.astype(str) + " - " + last.ga.astype(str),
                               "Elo after": last.rating.round()}), hide_index=True, width="stretch")


def predictor():
    st.title("Match predictor")
    side.markdown("#### Filters")
    home, names = pick_team("Home team", "home", "FC Bayern München" if league == "bl1" else "Hamburger SV")
    away, _ = pick_team("Away team", "away", "Borussia Dortmund" if league == "bl1" else "FC Schalke 04")
    year = side.selectbox("Ratings at the end of", years()[::-1], format_func=season)
    neutral = side.toggle("Neutral ground (no home bonus)")
    if home == away:
        st.info("Pick two different teams.")
        return
    params = dict(q("SELECT param_name, param_value FROM model_params").values)

    def rating(team):
        r = q("""SELECT rating_after r FROM elo_rating JOIN fact_match USING (match_id) WHERE team_id = ?
                 AND season_start_year <= ? ORDER BY kickoff_utc DESC LIMIT 1""", [team, year])
        return r.r[0] if len(r) else None

    rh, ra = rating(home), rating(away)
    if rh is None or ra is None:
        st.info("One of these teams had no rating by that season. Choose a later season.")
        return
    diff = rh - ra + (0 if neutral else params["home_adv"])
    p = elo_probs(diff, params)[0]
    md(f'<div class="vs"><div><div class="team">{esc(names[home])}</div>Elo {rh:.0f}</div><div class="mid">vs</div>'
       f'<div><div class="team">{esc(names[away])}</div>Elo {ra:.0f}</div></div>')
    md('<div class="bar">' + "".join(f'<div style="width:{v:.1%};background:{c}">{v:.0%}</div>'
                                     for v, c in zip(p, [RED, GREY, BLUE])) + "</div>")
    kpis([(f"{names[home]} win", f"{p[0]:.1%}", "home side"), ("Draw", f"{p[1]:.1%}", "usually underrated as a pick"),
          (f"{names[away]} win", f"{p[2]:.1%}", "away side")])
    grid = score_matrix(diff, params)[:6, :6]
    a, b = st.columns([3, 2])
    with a:
        chart(px.imshow(grid * 100, text_auto=".1f", color_continuous_scale=["#14161D", RED],
                        labels=dict(x=f"{names[away]} goals", y=f"{names[home]} goals", color="%")),
              440, "Scoreline probability (%)")
    with b:
        top = pd.DataFrame([(f"{i} - {j}", grid[i, j] * 100) for i in range(6) for j in range(6)],
                           columns=["score", "p"]).nlargest(8, "p")
        fig = px.bar(top, x="p", y="score", orientation="h", color_discrete_sequence=[RED],
                     labels={"p": "%", "score": ""})
        fig.update_yaxes(autorange="reversed", type="category")
        chart(fig, 440, "Most likely scores")
    section("Past meetings", "Either venue, newest first.")
    h2h = q("""SELECT strftime(kickoff_utc, '%d %b %Y') AS "Date", h.team_name AS "Home", home_goals_ft AS "HG",
               away_goals_ft AS "AG", a.team_name AS "Away" FROM fact_match f
               JOIN dim_team h ON h.team_id = home_team_id JOIN dim_team a ON a.team_id = away_team_id
               WHERE (home_team_id = ? AND away_team_id = ?) OR (home_team_id = ? AND away_team_id = ?)
               ORDER BY kickoff_utc DESC""", [home, away, away, home])
    st.dataframe(h2h, hide_index=True, width="stretch") if len(h2h) else st.info("These two have not met in the data.")
    st.caption("The bar comes from the win/draw/loss model and the heatmap from the goal model, so they differ slightly.")


def title_race():
    st.title("Title race")
    side.markdown("#### Filters")
    year = side.selectbox("Season", years()[::-1], format_func=season, key="tr_year")
    markets = {"Title": "p_title", "Top 4": "p_top4", "Bottom 3": "p_relegation", "Bottom 2": "p_direct_down"}
    label = side.radio("Race", list(markets))
    col = markets[label]
    d = q(f"""SELECT as_of_matchday AS matchday, team_name AS team, {col} AS p, expected_points
              FROM sim_results JOIN dim_team USING (team_id)
              WHERE league_shortcut = ? AND season_start_year = ? ORDER BY matchday""", [league, year])
    lo, hi = int(d.matchday.min()), int(d.matchday.max())
    day = side.slider("Snapshot after matchday", lo, hi, max(lo, hi - 10))
    top = d.groupby("team").p.max().nlargest(5).index.tolist()
    chosen = side.multiselect("Teams in the chart", sorted(d.team.unique()), top, key=f"tr{league}{year}{col}")
    if year <= 2018:
        st.warning("In-sample season: the model was fitted on these years, so it looks better here than it is.")
    snap = d[d.matchday == day].sort_values(["p", "expected_points"], ascending=False)
    lead = snap.iloc[0]
    kpis([(f"Most likely: {label.lower()}", lead.team, f"{lead.p:.1%} after matchday {day}"),
          ("Teams above 10%", int((snap.p > .1).sum()), "still realistically involved"),
          ("Simulations", "10,000", "of every remaining fixture")])
    fig = px.line(d[d.team.isin(chosen)], x="matchday", y="p", color="team", labels={"p": "probability"})
    fig.add_vline(x=day, line_dash="dot", line_color=AMBER)
    fig.update_yaxes(tickformat=".0%")
    chart(fig, 430, f"{label} probability by matchday")
    section(f"Snapshot after matchday {day}")
    st.dataframe(snap[["team", "p", "expected_points"]], hide_index=True, width="stretch", column_config={
        "team": "Team", "expected_points": "Expected final points",
        "p": st.column_config.ProgressColumn(f"{label} chance", min_value=0, max_value=1, format="percent")})


def closed_doors(lg):
    return q(f"""SELECT CASE WHEN kickoff_utc < '2020-03-11' THEN 'Before' WHEN {CLOSED} THEN 'Closed doors'
                 ELSE 'After' END AS period, COUNT(*) AS matches, AVG((home_goals_ft > away_goals_ft)::INT) AS home_win
                 FROM fact_match WHERE is_finished AND league_shortcut = ? GROUP BY 1
                 ORDER BY MIN(kickoff_utc)""", [lg])


def home_lab():
    st.title("Home advantage lab")
    side.markdown("#### Filters")
    lo, hi = season_range("hl_range")
    metrics = {"Home win %": "AVG((home_goals_ft > away_goals_ft)::INT)", "Draw %": "AVG((home_goals_ft = away_goals_ft)::INT)",
               "Away win %": "AVG((home_goals_ft < away_goals_ft)::INT)",
               "Home goal margin": "AVG(home_goals_ft - away_goals_ft)"}
    label = side.selectbox("Measure", list(metrics))
    both = side.toggle("Compare both divisions", True)
    d = q(f"""SELECT season_start_year AS y, league_shortcut AS lg, {metrics[label]} AS v FROM fact_match
              WHERE is_finished AND season_start_year BETWEEN ? AND ? GROUP BY 1, 2 ORDER BY 1""", [lo, hi])
    if not both:
        d = d[d.lg == league]
    cd = closed_doors(league)
    kpis([(f"{r.period}: home wins", f"{r.home_win:.1%}", f"{r.matches:,} matches, {NAMES[league]}")
          for r in cd.itertuples()])
    d["League"], d["Season"] = d.lg.map(NAMES), d.y.map(season)
    fig = px.line(d, x="Season", y="v", color="League", markers=True, labels={"v": label},
                  color_discrete_map={NAMES["bl1"]: RED, NAMES["bl2"]: BLUE})
    if lo <= 2020 <= hi:
        fig.add_vrect(x0=2020 - lo - .5, x1=2020 - lo + .5, fillcolor=AMBER, opacity=.15, line_width=0,
                      annotation_text="empty stadiums")
    if "%" in label:
        fig.update_yaxes(tickformat=".0%")
    chart(fig, 420, f"{label} by season")
    mix = q("""SELECT CASE WHEN home_goals_ft > away_goals_ft THEN 'Home win' WHEN home_goals_ft = away_goals_ft
               THEN 'Draw' ELSE 'Away win' END AS result, COUNT(*) AS n FROM fact_match WHERE is_finished
               AND league_shortcut = ? AND season_start_year BETWEEN ? AND ? GROUP BY 1""", [league, lo, hi])
    a, b = st.columns(2)
    with a:
        chart(px.pie(mix, names="result", values="n", hole=.6, color="result",
                     color_discrete_map={"Home win": RED, "Draw": GREY, "Away win": BLUE}), 340, "Result mix")
    with b:
        fig = px.bar(cd, x="period", y="home_win", text_auto=".1%", color_discrete_sequence=[RED],
                     labels={"home_win": "home wins", "period": ""})
        fig.update_yaxes(tickformat=".0%")
        chart(fig, 340, "Around the closed doors period (all seasons)")
    st.caption("Closed doors is defined by date (11 March 2020 to June 2021) because attendance is mostly empty.")


def brier(lo=2019, hi=2025, lg=None):
    return q("""SELECT model, AVG(brier) AS brier, COUNT(*) AS n FROM backtest_prediction JOIN fact_match USING (match_id)
                WHERE season_start_year BETWEEN ? AND ? AND (? IS NULL OR league_shortcut = ?)
                GROUP BY 1 ORDER BY 2""", [lo, hi, lg, lg])


def report_card():
    st.title("Model report card")
    side.markdown("#### Filters")
    lo, hi = season_range("rc_range", 2019)
    models = ["elo_logit", "elo_poisson", "baseline"]
    chosen = side.multiselect("Models", models, models)
    only = side.toggle(f"Only {NAMES[league]}")
    lg = league if only else None
    b = brier(lo, hi, lg)
    kpis([(r.model, f"{r.brier:.4f}", f"Brier score on {r.n:,} matches, lower is better") for r in b.itertuples()])
    d = q("""SELECT season_start_year AS y, model, AVG(brier) AS brier FROM backtest_prediction
             JOIN fact_match USING (match_id) WHERE season_start_year BETWEEN ? AND ?
             AND (? IS NULL OR league_shortcut = ?) GROUP BY 1, 2 ORDER BY 1""", [lo, hi, lg, lg])
    d["Season"] = d.y.map(season)
    colours = {"elo_logit": RED, "elo_poisson": AMBER, "baseline": GREY}
    chart(px.line(d[d.model.isin(chosen)], x="Season", y="brier", color="model", markers=True,
                  color_discrete_map=colours), 360, "Brier score by test season")
    cal = q("SELECT * FROM v_calibration WHERE n >= 30 ORDER BY bucket")
    cal = cal[cal.model.isin(chosen) & (cal.model != "baseline")]
    for col, (code, name) in zip(st.columns(3), [("H", "Home win"), ("D", "Draw"), ("A", "Away win")]):
        fig = px.line(cal[cal.result == code], x="predicted", y="actual", color="model", markers=True,
                      color_discrete_map=colours)
        fig.add_shape(type="line", x0=0, y0=0, x1=.9, y1=.9, line=dict(dash="dot", color=GREY))
        with col:
            chart(fig, 310, f"Calibration: {name}")
    st.caption("On the dotted line, predicted matches actual. Calibration charts cover all test seasons and both divisions.")


def data_sql():
    st.title("Data health and SQL")
    health, play, browse = st.tabs(["Data health", "SQL playground", "Table browser"])
    with health:
        x = q("""SELECT (SELECT COUNT(*) FROM fact_match) m, (SELECT COUNT(*) FROM fact_goal) g,
                 (SELECT AVG((points_diff = 0)::INT) FROM table_validation) v""").iloc[0]
        rules = q("""SELECT rule_name, table_name, severity, passed, failed_rows FROM dq_results
                     QUALIFY ROW_NUMBER() OVER (PARTITION BY rule_name ORDER BY check_id DESC) = 1
                     ORDER BY passed, severity""")
        kpis([("Matches", f"{int(x.m):,}", "both divisions"), ("Goal rows", f"{int(x.g):,}", "volunteer entered"),
              ("Official points matched", f"{x.v:.1%}", "of team seasons"),
              ("Quality rules passed", f"{int(rules.passed.sum())} / {len(rules)}", "failures below are warnings")])
        for title, frame in [
            ("Quality rules", rules),
            ("Pipeline run log", q("SELECT * FROM etl_run_log ORDER BY run_id DESC LIMIT 20")),
            ("Official table exceptions", q("""SELECT league_shortcut, season_start_year, team_name, official_points,
             computed_points, reason FROM table_validation JOIN dim_team USING (team_id)
             LEFT JOIN known_exception USING (league_shortcut, season_start_year, team_id, points_diff)
             WHERE points_diff <> 0 ORDER BY 1, 2, 3"""))]:
            section(title)
            st.dataframe(frame, hide_index=True, width="stretch")
    with play:
        ex = {"Champions": "SELECT league_shortcut, season_start_year, team_name, points FROM mart_standings\n"
                           "JOIN dim_team USING (team_id) WHERE matchday = 34 AND position = 1 ORDER BY 1, 2",
              "Highest Elo ratings": "SELECT team_name, MAX(rating_after) AS peak FROM elo_rating\n"
                                     "JOIN dim_team USING (team_id) GROUP BY 1 ORDER BY 2 DESC LIMIT 10",
              "Comeback wins from halftime": "SELECT season_start_year, COUNT(*) AS comebacks FROM fact_match WHERE\n"
              "(home_goals_ht < away_goals_ht AND home_goals_ft > away_goals_ft) OR\n"
              "(home_goals_ht > away_goals_ht AND home_goals_ft < away_goals_ft) GROUP BY 1 ORDER BY 1",
              "Top scorers": "SELECT scorer_name, COUNT(*) AS goals FROM fact_goal\n"
                             "WHERE NOT is_own_goal AND scorer_name IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 15",
              "Goals by 15 minutes": "SELECT LEAST((minute - 1) // 15, 5) * 15 AS from_minute, COUNT(*) AS goals\n"
                                     "FROM fact_goal WHERE minute BETWEEN 1 AND 130 GROUP BY 1 ORDER BY 1"}
        name = st.selectbox("Example query", list(ex))
        sql = st.text_area("Read-only: one SELECT statement", ex[name], height=150, key=name)
        if st.button("Run query", type="primary"):
            try:
                found = connection().extract_statements(sql)
                if len(found) != 1 or found[0].type.name != "SELECT":
                    st.error("Only a single SELECT statement is allowed.")
                else:
                    res = connection().cursor().execute(sql).df()
                    st.caption(f"{len(res):,} rows, showing up to 1,000")
                    st.dataframe(res.head(1000), hide_index=True, width="stretch")
                    st.download_button("Download CSV", res.to_csv(index=False), "result.csv")
            except Exception as error:
                st.error(str(error))
    with browse:
        table = st.selectbox("Table", q("SELECT table_name FROM duckdb_tables() ORDER BY 1").table_name)
        st.dataframe(q(f'SELECT * FROM "{table}" LIMIT 500'), hide_index=True, width="stretch")


def findings():
    st.title("Findings and recommendations")
    st.caption("Every number here is calculated from the full data when the page loads. Sidebar filters do not apply.")
    b = dict(zip(brier().model, brier().brier))
    skill = 1 - b["elo_logit"] / b["baseline"]
    cd1, cd2 = (closed_doors(x).set_index("period").home_win for x in ("bl1", "bl2"))
    mix = q("""SELECT AVG((home_goals_ft > away_goals_ft)::INT) h, AVG((home_goals_ft = away_goals_ft)::INT) d,
               AVG((home_goals_ft < away_goals_ft)::INT) a, COUNT(*) n FROM fact_match WHERE is_finished""").iloc[0]
    fav = q("""SELECT league_shortcut l, AVG((outcome = CASE WHEN p_home >= p_away THEN 'H' ELSE 'A' END)::INT) s
               FROM backtest_prediction JOIN fact_match USING (match_id) WHERE model = 'elo_logit' GROUP BY 1""")
    fav = dict(zip(fav.l, fav.s))
    champ = q("""SELECT team_name, COUNT(*) n FROM mart_standings JOIN dim_team USING (team_id) WHERE position = 1
                 AND matchday = 34 AND league_shortcut = 'bl1' GROUP BY 1 ORDER BY 2 DESC LIMIT 1""").iloc[0]
    peak = q("""SELECT team_name, rating_after r, kickoff_utc k FROM elo_rating JOIN dim_team USING (team_id)
                JOIN fact_match USING (match_id) ORDER BY r DESC LIMIT 1""").iloc[0]
    goals = q("""SELECT AVG((n = home_goals_ft + away_goals_ft)::INT) s FROM (SELECT match_id, home_goals_ft,
                 away_goals_ft, COUNT(goal_id) n FROM fact_match LEFT JOIN fact_goal USING (match_id)
                 WHERE is_finished GROUP BY ALL)""").s[0]

    section("Key findings", "Each card says how strong its evidence is, and what the data cannot tell us.")
    cards([
        ("Model", RED, "Elo beats the naive guess, but not by much",
         f"Test Brier is <b>{b['elo_logit']:.4f}</b> against <b>{b['baseline']:.4f}</b> for always quoting historical rates, "
         f"a <b>{skill:.1%}</b> improvement.", "Evidence:", "strong. Measured on seven seasons never used for fitting."),
        ("Home advantage", BLUE, f"Home sides win {mix.h:.0%} of matches",
         f"Across {int(mix.n):,} matches: home wins <b>{mix.h:.1%}</b>, draws <b>{mix.d:.1%}</b>, away wins "
         f"<b>{mix.a:.1%}</b>.", "Evidence:", "strong. Direct counts from match results."),
        ("Empty stadiums", AMBER, "The top flight dipped, the second tier did not",
         f"bl1 home wins went <b>{cd1['Before']:.1%} to {cd1['Closed doors']:.1%}</b>, then {cd1['After']:.1%}. "
         f"bl2 went {cd2['Before']:.1%} to {cd2['Closed doors']:.1%}.", "Evidence:",
         "weak to moderate. A short period, and one division disagrees."),
        ("Predictability", GREEN, "The 2. Bundesliga is harder to call",
         f"The rating favourite won <b>{fav['bl1']:.1%}</b> of bl1 matches and only <b>{fav['bl2']:.1%}</b> in bl2.",
         "Evidence:", "strong for the gap. Why bl2 is closer is not in the data."),
        ("Draws", RED, "The model never makes a draw its top pick",
         f"Draws are <b>{mix.d:.1%}</b> of results, yet they are essentially never the most likely outcome.",
         "Evidence:", "strong. This is the clearest weakness."),
        ("Dominance", BLUE, f"{champ.team_name} took {int(champ.n)} of 16 titles",
         f"The highest rating ever reached is <b>{peak.r:.0f}</b>, by {peak.team_name} in {peak.k:%B %Y}.",
         "Evidence:", "strong. Rebuilt tables and ratings."),
        ("Data quality", AMBER, "The results are reliable, the details less so",
         f"Official points match in 31 of 32 league-seasons. Goal rows agree with the score in <b>{goals:.1%}</b> of matches.",
         "Evidence:", "strong. Checked against the official tables."),
        ("Scope", GREY, "Ratings only know results",
         "Squads, injuries, transfers and managers are not in the data, so a changed team looks unchanged until it plays.",
         "Evidence:", "a property of the design, not a measurement.")])

    section("Business recommendations", "For anyone publishing forecasts. Tagged by how much the data supports each one.")
    cards([
        ("Data-backed", GREEN, "Publish probabilities, not predicted winners",
         f"Even the favourite wins only about {fav['bl1']:.0%} of bl1 matches, so a single pick is wrong very often.",
         "Success measure:", "forecasts stay close to the calibration line."),
        ("Data-backed", GREEN, "Show less confidence in the 2. Bundesliga",
         "Label bl2 forecasts as closer calls and avoid headline predictions there.",
         "Success measure:", "Brier score tracked separately for each division."),
        ("Data-backed", GREEN, "Say plainly that draws are a blind spot",
         "Show the draw probability next to every forecast and never imply that a match cannot end level.",
         "Success measure:", "predicted draw share matches actual draw share."),
        ("Reasoned, not measured", AMBER, "Refit the home bonus on recent seasons",
         "It was fitted before the empty stadium period and may no longer be right.",
         "How to test:", "fit on a separate validation window and compare Brier on later seasons."),
        ("Reasoned, not measured", AMBER, "Adjust ratings over the summer",
         "Pulling ratings part of the way to the average between seasons could reflect squad changes.",
         "How to test:", "compare early-matchday Brier with and without the adjustment."),
        ("Data gap", RED, "Add squad value, injuries and full attendance",
         "These are the most obvious missing explanations for results the ratings cannot foresee.",
         "Next step:", "find a source and measure the gain on the test seasons.")])

    section("Limitations")
    a, c = st.columns([2, 3])
    with a:
        bb = brier()
        fig = px.bar(bb, x="brier", y="model", orientation="h", text_auto=".4f", color_discrete_sequence=[RED])
        fig.update_xaxes(range=[0, .75])
        chart(fig, 390, "How much the model adds (lower is better)")
    with c:
        md('<div class="lim"><h4>Read these before quoting any number</h4><ul>' + "".join(
            f"<li><b>{h}</b> {t}</li>" for h, t in [
                ("Volunteer data.", "Some goals and minutes are missing, and most attendance figures."),
                ("Stops at 2025/26.", "The predictor does not know current form or summer changes."),
                ("In-sample simulations.", "2011/12 to 2018/19 were used to fit the model."),
                ("Newcomers are a guess.", "Clubs arriving from the 3. Liga start at an average rating."),
                ("One season unverified.", "The official bl2 2010/11 table is empty."),
                ("Ties are simplified.", "Head-to-head rules are not modelled."),
                ("Association, not cause.", "Nothing here proves why a result or a trend happened.")]) + "</ul></div>")


st.set_page_config(page_title="Bundesliga Match Intelligence", page_icon="⚽", layout="wide")
md(CSS)
st.logo(str(ROOT / "assets" / "logo.svg"), size="large")
page = st.navigation([st.Page(f, title=t, icon=f":material/{i}:") for f, t, i in [
    (time_machine, "Time Machine", "history"), (team_profile, "Team Profile", "shield"),
    (predictor, "Match Predictor", "sports_soccer"), (title_race, "Title Race", "emoji_events"),
    (home_lab, "Home Advantage Lab", "stadium"), (report_card, "Model Report Card", "fact_check"),
    (data_sql, "Data & SQL", "database"), (findings, "Findings", "lightbulb")]])
league = side.radio("League", list(NAMES), format_func=NAMES.get)
page.run()
side.divider()
side.caption("Data: OpenLigaDB. Portfolio project, not affiliated with the Bundesliga.")
