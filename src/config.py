"""Paths, constants and the database connection."""
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
SQL_DIR = ROOT / "sql"

LEAGUES = {"bl1": ("1. Bundesliga", 1), "bl2": ("2. Bundesliga", 2)}
FIRST_SEASON = 2010
LAST_SEASON = 2025
TRAIN_SEASONS = range(2011, 2019)   # 2010 is a rating burn-in season
TEST_SEASONS = range(2019, 2026)
N_SIMS = 10_000

load_dotenv(ROOT / ".env")


def get_engine():
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is missing. Copy .env.example to .env and edit it.")
    return create_engine(url)
