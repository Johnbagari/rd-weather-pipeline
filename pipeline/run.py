import logging
from datetime import date, timedelta

import psycopg

from pipeline import config
from pipeline.extract import extract
from pipeline.load import load
from pipeline.quality import run_quality_checks
from pipeline.transform import transform

logger = logging.getLogger(__name__)


def default_window():
    end_date = date.today() - timedelta(days=7)
    return end_date - timedelta(days=6), end_date


def start_run(conn):
    return conn.execute(
        "INSERT INTO ops.pipeline_runs DEFAULT VALUES RETURNING run_id"
    ).fetchone()[0]


def finish_run(conn, run_id, status, rows_weather=None, rows_air=None, error_message=None):
    conn.execute(
        """
        UPDATE ops.pipeline_runs
        SET finished_at = now(),
            status = %s,
            rows_weather = %s,
            rows_air = %s,
            error_message = %s
        WHERE run_id = %s
        """,
        (status, rows_weather, rows_air, error_message, run_id),
    )


def run():
    start_date, end_date = default_window()
    with psycopg.connect(**config.DB_SETTINGS, autocommit=True) as conn:
        run_id = start_run(conn)
        logger.info("Run %d started for %s to %s", run_id, start_date, end_date)
        try:
            extract(start_date, end_date)
            weather, air = transform(conn)
            run_quality_checks(weather, air)
            rows_weather, rows_air = load(conn, weather, air)
        except Exception as error:
            finish_run(conn, run_id, "failed", error_message=f"{type(error).__name__}: {error}")
            logger.exception("Run %d failed", run_id)
            raise
        finish_run(conn, run_id, "success", rows_weather, rows_air)
        logger.info("Run %d succeeded", run_id)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run()
