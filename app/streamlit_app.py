"""Run with: streamlit run app/streamlit_app.py"""
import sys
from pathlib import Path

import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db import connection, q  # noqa: E402
from app.ui import CSS, card, chart  # noqa: E402
from src.models.predict import elo_probs, score_matrix  # noqa: E402

RED, GREY = "#D20515", "#8B8F98"
CLOSED = "kickoff_utc >= '2020-03-11' AND kickoff_utc < '2021-07-01'"
NAMES = {"bl1": "1. Bundesliga", "bl2": "2. Bundesliga"}


def season_label(y):
    return f"{y}/{(y + 1) % 100:02d}"


def pick_season(key):
    years = q("SELECT DISTINCT season_start_year y FROM mart_standings ORDER BY y DESC").y.tolist()
    return st.selectbox("Season", years, format_func=season_label, key=key)


def pick_team(label, key, index=0):
    teams = q("""SELECT DISTINCT t.team_id, team_name FROM dim_team t JOIN v_team_match v USING (team_id)
                 WHERE league_shortcut = ? ORDER BY team_name""", [league])
    names = dict(zip(teams.team_id, teams.team_name))
    return st.selectbox(label, list(names), index=index, format_func=names.get, key=f"{key}_{league}"), names


def time_machine():
    a, b = st.columns([1, 5])
    a.image(str(ROOT / "assets" / f"{league}.png"))
    b.title("Time Machine table")
    b.write("The league table as it stood after any matchday, 2010/11 to 2025/26.")
    year = pick_season("tm")
    df = q("""SELECT matchday, position, team_name AS team, played, won, drawn, lost, goals_for, goals_against,
              goal_diff, points FROM mart_standings JOIN dim_team USING (team_id)
              WHERE league_shortcut = ? AND season_start_year = ? ORDER BY matchday, position""", [league, year])
    day = st.slider("Matchday", 1, int(df.matchday.max()), int(df.matchday.max()))
    st.dataframe(df[df.matchday == day].drop(columns="matchday"), hide_index=True, width="stretch", height=668)
    st.subheader("Points race")
    fig = px.bar(df, x="points", y="team", animation_frame="matchday", orientation="h",
                 range_x=[0, df.points.max() + 5], color_discrete_sequence=[RED])
    fig.update_yaxes(categoryorder="total ascending", title=None)
    chart(fig, 620)


def team_profile():
    st.title("Team profile")
    team, names = pick_team("Team", "tp")
    elo = q("""SELECT kickoff_utc AS date, rating_after AS rating FROM elo_rating JOIN fact_match USING (match_id)
               WHERE team_id = ? ORDER BY date""", [team])
    a, b, c = st.columns(3)
    with a:
        card("Latest rating", f"{elo.rating.iloc[-1]:.0f}", f"after {elo.date.iloc[-1]:%d %b %Y}")
    with b:
        peak = elo.loc[elo.rating.idxmax()]
        card("Peak rating", f"{peak.rating:.0f}", f"{peak.date:%b %Y}")
    with c:
        card("Matches rated", len(elo), "both divisions")
    chart(px.line(elo, x="date", y="rating", title="Elo rating", color_discrete_sequence=[RED]))
    split = q("""SELECT CASE WHEN is_home THEN 'Home' ELSE 'Away' END venue, AVG(points) AS points_per_game
                 FROM v_team_match WHERE team_id = ? GROUP BY 1 ORDER BY 1 DESC""", [team])
    chart(px.bar(split, x="venue", y="points_per_game", title="Points per game, all seasons",
                 color_discrete_sequence=[RED]), 300)
    last = q("""SELECT kickoff_utc AS date, o.team_name AS opponent, CASE WHEN is_home THEN 'Home' ELSE 'Away' END
                AS venue, goals_for, goals_against, points FROM v_team_match v
                JOIN dim_team o ON o.team_id = v.opponent_id WHERE v.team_id = ? ORDER BY date DESC LIMIT 10""", [team])
    st.subheader("Last 10 results (newest first)")
    style = {3: ("W", "#1F8A4C"), 1: ("D", "#5F636B"), 0: ("L", RED)}
    st.markdown("".join(f'<span class="chip" style="background:{style[p][1]}">{style[p][0]}</span>'
                        for p in last.points), unsafe_allow_html=True)
    st.dataframe(last.drop(columns="points"), hide_index=True, width="stretch")


def predictor():
    st.title("Match predictor")
    a, b = st.columns(2)
    with a:
        home, names = pick_team("Home team", "home", 0)
    with b:
        away, _ = pick_team("Away team", "away", 1)
    if home == away:
        st.info("Pick two different teams.")
        return
    params = dict(q("SELECT param_name, param_value FROM model_params").values)
    rating = """SELECT rating_after r FROM elo_rating JOIN fact_match USING (match_id)
                WHERE team_id = ? ORDER BY kickoff_utc DESC LIMIT 1"""
    diff = q(rating, [home]).r[0] + params["home_adv"] - q(rating, [away]).r[0]
    probs = elo_probs(diff, params)[0]
    parts = [(f"{names[home]} win", RED), ("Draw", "#5F636B"), (f"{names[away]} win", "#2F5DA8")]
    for col, (label, _), p in zip(st.columns(3), parts, probs):
        with col:
            card(label, f"{p:.0%}")
    st.markdown('<div class="bar">' + "".join(f'<div style="width:{p:.1%};background:{c}">{p:.0%}</div>'
                for (_, c), p in zip(parts, probs)) + "</div>", unsafe_allow_html=True)
    grid = score_matrix(diff, params)[:6, :6]
    chart(px.imshow(grid * 100, text_auto=".1f", color_continuous_scale=["#191C22", RED],
                    labels=dict(x=f"{names[away]} goals", y=f"{names[home]} goals", color="%"),
                    title="Scoreline probability (%)"), 460)
    top = sorted(((grid[i, j], f"{i}-{j}") for i in range(6) for j in range(6)), reverse=True)[:3]
    st.write("Most likely scores: " + ", ".join(f"**{s}** ({p:.1%})" for p, s in top))
    st.caption("Uses ratings at the end of 2025/26, not current form. The heatmap comes from a separate goal "
               "model, so it can differ slightly from the bar.")


def title_race():
    st.title("Title race")
    year = pick_season("tr")
    df = q("""SELECT as_of_matchday AS matchday, team_name AS team, p_title, p_top4, p_relegation, expected_points
              FROM sim_results JOIN dim_team USING (team_id)
              WHERE league_shortcut = ? AND season_start_year = ? ORDER BY matchday""", [league, year])
    if year <= 2018:
        st.warning("In-sample season: the model's parameters were fitted on these years.")
    options = {"Title": "p_title", "Top 4": "p_top4", "Relegation zone (bottom 3)": "p_relegation"}
    col = options[st.radio("Probability of", list(options), horizontal=True)]
    final = df.groupby("team")[col].max().nlargest(6).index
    teams = st.multiselect("Teams", sorted(df.team.unique()), default=list(final), key=f"tr{league}{year}{col}")
    fig = px.line(df[df.team.isin(teams)], x="matchday", y=col, color="team")
    fig.update_yaxes(tickformat=".0%", title=None)
    chart(fig, 480)
    if league == "bl2":
        st.caption("Top 4 has little meaning in the 2. Bundesliga.")


def home_lab():
    st.title("Home advantage lab")
    df = q("""SELECT season_start_year AS season, league_shortcut AS league,
              AVG((home_goals_ft > away_goals_ft)::INT) AS home_win FROM fact_match
              WHERE is_finished GROUP BY 1, 2 ORDER BY 1""")
    df["league"] = df.league.map(NAMES)
    fig = px.line(df, x="season", y="home_win", color="league", markers=True,
                  color_discrete_sequence=[RED, GREY], title="Home win rate by season")
    fig.add_vrect(x0=2019.5, x1=2020.5, fillcolor="#F6AD37", opacity=.15, line_width=0,
                  annotation_text="2020/21")
    fig.update_yaxes(tickformat=".0%", title=None)
    chart(fig)
    st.subheader(f"Before, during and after closed doors: {NAMES[league]}")
    for col, (_, r) in zip(st.columns(3), closed_doors(league).iterrows()):
        with col:
            card(r.period, f"{r.home_win:.1%}", f"home wins in {r.matches:,} matches")
    st.caption("Closed doors is defined by date (11 March 2020 to June 2021) because attendance is mostly empty.")


def closed_doors(lg):
    return q(f"""SELECT CASE WHEN kickoff_utc < '2020-03-11' THEN 'Before' WHEN {CLOSED} THEN 'Closed doors'
                 ELSE 'After' END AS period, COUNT(*) AS matches,
                 AVG((home_goals_ft > away_goals_ft)::INT) AS home_win FROM fact_match
                 WHERE is_finished AND league_shortcut = ? GROUP BY 1 ORDER BY MIN(kickoff_utc)""", [lg])


def brier():
    return q("SELECT model, AVG(brier) AS brier, COUNT(*) AS matches FROM backtest_prediction GROUP BY 1 ORDER BY 2")


def report_card():
    st.title("Model report card")
    st.write("Tested on 2019/20 to 2025/26, seasons never used for fitting. Lower Brier is better.")
    for col, r in zip(st.columns(3), brier().itertuples()):
        with col:
            card(r.model, f"{r.brier:.4f}", f"{r.matches:,} matches")
    cal = q("SELECT * FROM v_calibration WHERE model <> 'baseline' AND n >= 30 ORDER BY bucket")
    cal["result"] = cal.result.map({"H": "Home win", "D": "Draw", "A": "Away win"})
    fig = px.line(cal, x="predicted", y="actual", color="result", facet_col="model", markers=True,
                  title="Calibration: closer to the dotted line is better")
    fig.add_shape(type="line", x0=0, y0=0, x1=1, y1=1, line=dict(dash="dot", color=GREY), row="all", col="all")
    chart(fig)


def data_sql():
    st.title("Data health and SQL")
    health, play = st.tabs(["Data health", "SQL playground"])
    with health:
        for title, sql in [
            ("Pipeline run log", "SELECT * FROM etl_run_log ORDER BY run_id DESC LIMIT 20"),
            ("Quality rules, latest result of each", """SELECT rule_name, table_name, severity, passed, failed_rows
             FROM dq_results QUALIFY ROW_NUMBER() OVER (PARTITION BY rule_name ORDER BY check_id DESC) = 1
             ORDER BY passed, severity"""),
            ("Official table exceptions", """SELECT league_shortcut, season_start_year, team_name, official_points,
             computed_points, reason FROM table_validation JOIN dim_team USING (team_id)
             LEFT JOIN known_exception USING (league_shortcut, season_start_year, team_id, points_diff)
             WHERE points_diff <> 0 ORDER BY 1, 2, 3""")]:
            st.subheader(title)
            st.dataframe(q(sql), hide_index=True, width="stretch")
    with play:
        examples = {
            "Champions": "SELECT league_shortcut, season_start_year, team_name, points FROM mart_standings\n"
                         "JOIN dim_team USING (team_id) WHERE matchday = 34 AND position = 1 ORDER BY 1, 2",
            "Highest Elo ratings": "SELECT team_name, MAX(rating_after) AS peak FROM elo_rating\n"
                                   "JOIN dim_team USING (team_id) GROUP BY 1 ORDER BY 2 DESC LIMIT 10",
            "Goals by 15 minutes": "SELECT LEAST((minute - 1) // 15, 5) * 15 AS from_minute, COUNT(*) AS goals\n"
                                   "FROM fact_goal WHERE minute BETWEEN 1 AND 130 GROUP BY 1 ORDER BY 1"}
        name = st.selectbox("Example", list(examples))
        sql = st.text_area("Query (read-only, one SELECT)", examples[name], height=140, key=name)
        st.caption("Tables: " + ", ".join(q("SELECT table_name FROM duckdb_tables() ORDER BY 1").table_name))
        if st.button("Run query", type="primary"):
            try:
                found = connection().extract_statements(sql)
                if len(found) != 1 or found[0].type.name != "SELECT":
                    st.error("Only a single SELECT statement is allowed.")
                else:
                    cur = connection().cursor().execute(sql)
                    st.dataframe(cur.df().head(1000), hide_index=True, width="stretch")
            except Exception as error:
                st.error(str(error))


def findings():
    st.title("Findings and recommendations")
    st.caption("Calculated from the full data. The sidebar league filter does not apply here.")
    b = dict(zip(brier().model, brier().brier))
    bl1, bl2 = closed_doors("bl1").set_index("period").home_win, closed_doors("bl2").set_index("period").home_win
    fav = q("""SELECT league_shortcut l, AVG((outcome = CASE WHEN p_home >= p_away THEN 'H' ELSE 'A' END)::INT) s
               FROM backtest_prediction JOIN fact_match USING (match_id) WHERE model = 'elo_logit' GROUP BY 1""")
    fav = dict(zip(fav.l, fav.s))
    st.subheader("Key findings")
    cols = st.columns(2)
    items = [("Ratings beat the naive guess, modestly", f"{1 - b['elo_logit'] / b['baseline']:.1%} better",
              f"Brier {b['elo_logit']:.4f} against {b['baseline']:.4f}"),
             ("bl1 home wins fell behind closed doors", f"{bl1['Before']:.1%} to {bl1['Closed doors']:.1%}",
              f"Suggestive only. bl2 went {bl2['Before']:.1%} to {bl2['Closed doors']:.1%}"),
             ("The 2. Bundesliga is harder to call", f"{fav['bl2']:.1%} vs {fav['bl1']:.1%}",
              "Share of matches won by the favourite, bl2 against bl1"),
             ("Draws are the blind spot", "Never the top pick",
              "The model gives draws a share but does not single them out")]
    for i, item in enumerate(items):
        with cols[i % 2]:
            card(*item)
    st.subheader("Recommendations")
    for tag, text in [
        ("Data-backed", "Quote probabilities, not single predicted results, especially in the 2. Bundesliga."),
        ("Data-backed", "Treat draw forecasts as weak and say so wherever predictions are shown."),
        ("Reasoned, not measured", "Refit the home bonus on recent seasons with a separate validation window."),
        ("Data gap", "Add squad value, injuries and transfers before trusting early-season odds."),
        ("Data gap", "Get complete attendance before drawing conclusions about crowd size.")]:
        st.markdown(f"**{tag}.** {text}")
    st.markdown("""<div class="limits"><h3>Limitations</h3><ul>
<li>Volunteer-entered data: some goals, minutes and most attendance figures are missing.</li>
<li>Data ends at 2025/26, so predictions ignore current form and summer changes.</li>
<li>Simulations for 2011/12 to 2018/19 are in-sample.</li>
<li>Clubs arriving from the 3. Liga start at an average rating, which is a guess.</li>
<li>The bl2 2010/11 official table is empty, so that season could not be verified.</li>
<li>Patterns here are associations, not proven causes.</li></ul></div>""", unsafe_allow_html=True)


st.set_page_config(page_title="Bundesliga Match Intelligence", page_icon="⚽", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)
st.logo(str(ROOT / "assets" / "logo.svg"), size="large")
page = st.navigation([st.Page(f, title=t, icon=f":material/{i}:") for f, t, i in [
    (time_machine, "Time Machine", "history"), (team_profile, "Team Profile", "shield"),
    (predictor, "Match Predictor", "sports_soccer"), (title_race, "Title Race", "emoji_events"),
    (home_lab, "Home Advantage Lab", "stadium"), (report_card, "Model Report Card", "fact_check"),
    (data_sql, "Data & SQL", "database"), (findings, "Findings", "summarize")]])
league = st.sidebar.radio("League", list(NAMES), format_func=NAMES.get)
st.sidebar.image(str(ROOT / "assets" / f"{league}.png"))
st.sidebar.caption("Data: OpenLigaDB. Portfolio project, not affiliated with the Bundesliga.")
page.run()
