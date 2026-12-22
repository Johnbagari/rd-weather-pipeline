import argparse
import logging
from datetime import date, timedelta

import psycopg

from pipeline import config
from pipeline.extract import Job, extract
from pipeline.load import load
from pipeline.quality import run_quality_checks
from pipeline.transform import transform

logger = logging.getLogger(__name__)

LAST_LOADED_SQL = """
    SELECT c.city_id, c.name, c.latitude, c.longitude,
           (SELECT max(w.date) FROM staging.daily_weather w WHERE w.city_id = c.city_id),
           (SELECT max(a.date) FROM staging.daily_air_quality a WHERE a.city_id = c.city_id)
    FROM staging.cities c
    ORDER BY c.name
"""


def yesterday():
    return date.today() - timedelta(days=1)


def window_start(last_loaded):
    if last_loaded is None:
        return config.BACKFILL_START_DATE
    return max(last_loaded - timedelta(days=config.OVERLAP_DAYS), config.BACKFILL_START_DATE)


def plan_jobs(conn, start_date=None, end_date=None):
    end_date = end_date or yesterday()
    jobs = []
    for city_id, name, latitude, longitude, last_weather, last_air in conn.execute(LAST_LOADED_SQL).fetchall():
        for source, last_loaded in (("weather", last_weather), ("air", last_air)):
            start = start_date or window_start(last_loaded)
            if start <= end_date:
                jobs.append(Job(city_id, name, latitude, longitude, source, start, end_date))
    return jobs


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


def run(start_date=None, end_date=None):
    with psycopg.connect(**config.DB_SETTINGS, autocommit=True) as conn:
        run_id = start_run(conn)
        try:
            jobs = plan_jobs(conn, start_date, end_date)
            if not jobs:
                finish_run(conn, run_id, "success", 0, 0)
                logger.info("Run %d: nothing to load", run_id)
                return

            logger.info(
                "Run %d started: %d requests, earliest date %s, latest date %s",
                run_id, len(jobs), min(j.start_date for j in jobs), max(j.end_date for j in jobs),
            )
            response_ids = extract(jobs)
            weather, air = transform(conn, response_ids)
            run_quality_checks(weather, air)
            rows_weather, rows_air = load(conn, weather, air)
        except Exception as error:
            finish_run(conn, run_id, "failed", error_message=f"{type(error).__name__}: {error}")
            logger.exception("Run %d failed", run_id)
            raise
        finish_run(conn, run_id, "success", rows_weather, rows_air)
        logger.info("Run %d succeeded", run_id)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Load Rwanda weather and air quality data. With no options, loads only what is new."
    )
    parser.add_argument("--start", type=date.fromisoformat, help="first date to load, YYYY-MM-DD")
    parser.add_argument("--end", type=date.fromisoformat, help="last date to load, YYYY-MM-DD (default: yesterday)")
    args = parser.parse_args(argv)

    if args.end and args.end > yesterday():
        parser.error("--end cannot be later than yesterday")
    if args.start and args.start > (args.end or yesterday()):
        parser.error("--start must be on or before --end")
    return args


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    run(args.start, args.end)
