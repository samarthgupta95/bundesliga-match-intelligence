"""Run with: python -m src.pipeline [--mode full|incremental]"""
import argparse
import logging

from prefect import flow, task
from prefect.cache_policies import NO_CACHE
from sqlalchemy import text

from src.config import LAST_SEASON, get_engine
from src.extract.openligadb import fetch_missing, refresh_unfinished
from src.load.load import create_schema, load, validate_tables
from src.models.refresh import run_simulations, update_elo
from src.quality.rules import run_checks
from src.transform.parse import transform

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("pipeline")


def logged(engine, step, work):
    """Run one step and record it in etl_run_log. work receives the run_id."""
    with engine.begin() as conn:
        run_id = conn.execute(text("INSERT INTO etl_run_log (pipeline_step, status) VALUES (:s, 'RUNNING') "
                                   "RETURNING run_id"), {"s": step}).scalar()

    def close(status, extracted=None, loaded=None, error=None):
        with engine.begin() as conn:
            conn.execute(text(
                "UPDATE etl_run_log SET finished_at = now(), status = :st, rows_extracted = :e, rows_loaded = :l, "
                "error_message = :err, watermark = (SELECT MAX(last_update_utc)::text FROM fact_match) "
                "WHERE run_id = :id"),
                {"st": status, "e": extracted, "l": loaded, "err": error, "id": run_id})
    try:
        result, extracted, loaded = work(run_id)
    except Exception as error:
        close("FAILED", error=str(error)[:2000])
        log.error("Step %s failed: %s", step, error)
        raise
    close("SUCCESS", extracted, loaded)
    log.info("Step %s done (rows loaded: %s)", step, loaded)
    return result


def not_a_quality_failure(task_, task_run, state):
    """Retry crashes (network, database). A failed quality rule would fail again, so don't."""
    try:
        state.result()
    except ValueError:
        return False
    except Exception:
        return True
    return False


@task(retries=3, retry_delay_seconds=5, retry_condition_fn=not_a_quality_failure, cache_policy=NO_CACHE)
def step(engine, name, work):
    return logged(engine, name, work)


@flow(name="bundesliga-match-intelligence")
def run(mode="full"):
    engine = get_engine()
    create_schema(engine)

    def extract(_):
        keys = fetch_missing(LAST_SEASON)
        if mode == "incremental":
            keys |= refresh_unfinished()
        return keys, len(keys), None
    keys = step(engine, "extract", extract)
    if mode == "incremental" and not keys:
        log.info("Nothing new. Database left unchanged.")
        return

    def transform_load(_):
        frames = transform(None if mode == "full" else keys)
        rows = load(engine, frames)
        validate_tables(engine, frames["official"])
        return None, len(frames["fact_match"]), rows
    step(engine, "transform_load", transform_load)

    def checks(stage):
        def work(run_id):
            run_checks(engine, run_id, stage)
            return None, None, None
        return work
    step(engine, "quality_load", checks("load"))   # an ERROR here stops everything below
    step(engine, "elo_backtest", lambda _: (None, None, update_elo(engine)))
    step(engine, "simulate", lambda _: (None, None, run_simulations(engine, None if mode == "full" else keys)))
    step(engine, "quality_model", checks("model"))

    def refresh(_):
        with engine.begin() as conn:
            conn.execute(text("REFRESH MATERIALIZED VIEW mart_standings"))
        return None, None, None
    step(engine, "refresh_marts", refresh)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["full", "incremental"], default="full")
    run(parser.parse_args().mode)
