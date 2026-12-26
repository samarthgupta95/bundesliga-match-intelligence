"""Snapshot the PostgreSQL tables the app needs into data/app/*.csv."""
import pandas as pd

from src.config import ROOT, get_engine

TABLES = ["dim_team", "fact_match", "fact_goal", "mart_standings", "elo_rating", "model_params",
          "backtest_prediction", "v_calibration", "v_team_match", "sim_results", "table_validation",
          "known_exception", "etl_run_log", "dq_results"]


def main():
    out = ROOT / "data" / "app"
    out.mkdir(parents=True, exist_ok=True)
    engine = get_engine()
    for name in TABLES:
        df = pd.read_sql(f"SELECT * FROM {name}", engine)
        for col in df.select_dtypes(include="datetimetz"):
            df[col] = df[col].dt.tz_convert("UTC").dt.tz_localize(None)
        df.to_csv(out / f"{name}.csv", index=False)
        print(name, len(df))


if __name__ == "__main__":
    main()
