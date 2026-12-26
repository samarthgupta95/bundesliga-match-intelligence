"""Idempotent loading with INSERT ... ON CONFLICT."""
import pandas as pd
from psycopg2.extras import execute_values


def to_rows(df):
    """DataFrame to tuples, with NaN and NA turned into None."""
    return [tuple(None if pd.isna(v) else getattr(v, "item", lambda: v)() for v in row)
            for row in df.itertuples(index=False, name=None)]


def upsert(conn, df, table, key_cols):
    """Upsert a DataFrame using an open SQLAlchemy connection (caller owns the transaction)."""
    if df.empty:
        return 0
    cols = list(df.columns)
    updates = [c for c in cols if c not in key_cols]
    action = "DO UPDATE SET " + ", ".join(f"{c}=EXCLUDED.{c}" for c in updates) if updates else "DO NOTHING"
    sql = f"INSERT INTO {table} ({','.join(cols)}) VALUES %s ON CONFLICT ({','.join(key_cols)}) {action}"
    with conn.connection.cursor() as cursor:
        execute_values(cursor, sql, to_rows(df), page_size=5000)
    return len(df)
