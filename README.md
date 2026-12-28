# Bundesliga Match Intelligence

An end-to-end analytics project on 16 seasons (2010/11 to 2025/26) of the 1. and 2. Bundesliga: 9,792 matches from OpenLigaDB, loaded into PostgreSQL, checked against the official tables, rated with Elo, simulated with Monte Carlo and shown in a Streamlit dashboard. It asks **how strong is each team really, what is home advantage worth, and how far can these predictions be trusted?**

**Live dashboard:** [_Click here to access the Dashboard!_](https://bundesliga-match-intelligence-insights.streamlit.app/)

---

## Repository structure

```
├── app/                 Streamlit app (streamlit_app.py, db.py, ui.py)
├── assets/              App logo and league logos
├── data/app/            CSV snapshot the app reads
├── data/raw/            API responses (not in Git)
├── docs/                ER diagram, data dictionary, performance, findings
├── notebooks/           Extraction notebook
├── sql/                 Schema, indexes, analysis queries
├── src/                 Pipeline, models, quality rules, app data export
├── tests/
├── requirements.txt             App only (used by Streamlit Cloud)
└── requirements-pipeline.txt    Pipeline and tests
```

## Business questions

1. What did the table look like after any matchday?
2. How has each club's strength changed?
3. What are the chances of each result in a given fixture?
4. Who was likely to win the title or go down, matchday by matchday?
5. Did home advantage change in empty stadiums?
6. How good is the model on seasons it never saw?

## Workflow

```
API -> data/raw -> parse -> PostgreSQL -> quality checks -> Elo + backtest -> simulation
                                              |
                                              +-> data/app CSVs -> DuckDB -> Streamlit
```

The dashboard runs SQL in DuckDB over an exported snapshot, so it deploys without a hosted database. It does not query PostgreSQL live.

## Key findings snapshot

| Area | Finding |
|---|---|
| Data | Official points match in 31 of 32 league-seasons (the bl2 2010/11 API table is empty). Goal rows match the score in 96.25% of matches. |
| Model | Test Brier 0.6143 (Elo logit) and 0.6147 (Elo Poisson) against 0.6512 for the baseline. |
| Home advantage | bl1 home wins: 45.6% before, 40.1% behind closed doors, 44.1% after. bl2 did not fall. |
| Strength | Highest rating reached: Bayern, 2046. |

## Recommendations snapshot

| Recommendation | Strength of support |
|---|---|
| Quote probabilities, not single predicted results | Data-backed |
| Treat draw forecasts as weak | Data-backed |
| Refit the home bonus with a separate validation window | Reasoned, not measured |
| Add squad, injury, transfer and attendance data | Data gap |

## Limitations and biases

- Volunteer-entered data with missing goals, minutes and attendance.
- Data ends at 2025/26, so predictions ignore current form.
- Simulations for 2011/12 to 2018/19 are in-sample.
- Clubs new from the 3. Liga get an average rating.
- The closed-doors drop is suggestive, not proven.
- The model essentially never picks a draw as the likeliest result.

## Streamlit dashboard

| Page | What it shows |
|---|---|
| Time Machine | Table after any matchday, with a points race you can play |
| Team Profile | Elo history, home and away points, last 10 results |
| Match Predictor | Win, draw, loss and scoreline heatmap |
| Title Race | Title, top 4 and relegation odds by matchday |
| Home Advantage Lab | Home win rate by season and around closed doors |
| Model Report Card | Brier scores and calibration |
| Data & SQL | Run log, quality rules, exceptions and a read-only SQL playground |
| Findings | Findings, recommendations and limitations |

## How to run

Dashboard only:

```bash
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

To rebuild the data, install `requirements-pipeline.txt`, create a PostgreSQL database, copy `.env.example` to `.env`, then:

```bash
python -m src.pipeline
python -m src.export_app_data
pytest
```

To deploy, create an app on share.streamlit.io with the main file `app/streamlit_app.py`.

## Tech stack

Python, pandas, NumPy, SciPy, PostgreSQL, Prefect, pytest, DuckDB, Streamlit, Plotly.

Logos belong to their owners. This project is not affiliated with the Bundesliga or DFL.

## Author

**Samarth Gupta**
GitHub: [github.com/samarthgupta95](https://github.com/samarthgupta95)
