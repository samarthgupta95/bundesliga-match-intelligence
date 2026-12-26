"""The app's database: exported CSVs loaded into an in-memory DuckDB."""
from pathlib import Path

import duckdb
import streamlit as st

DATA = Path(__file__).resolve().parents[1] / "data" / "app"


@st.cache_resource
def connection():
    con = duckdb.connect()
    for f in DATA.glob("*.csv"):
        con.execute(f"CREATE TABLE {f.stem} AS SELECT * FROM read_csv_auto('{f.as_posix()}', sample_size=-1)")
    con.execute("SET enable_external_access=false")
    con.execute("SET lock_configuration=true")
    return con


@st.cache_data
def q(sql, params=None):
    return connection().cursor().execute(sql, params or []).df()
