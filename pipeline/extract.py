import logging
import time
from typing import NamedTuple

import psycopg
import requests
from psycopg.types.json import Jsonb

from pipeline import config

logger = logging.getLogger(__name__)


class Job(NamedTuple):
    city_id: object
    name: str
    latitude: float
    longitude: float
    source: str
    start_date: object
    end_date: object


def fetch_json(url, params):
    for attempt in range(config.MAX_RETRIES + 1):
        try:
            response = requests.get(url, params=params, timeout=config.REQUEST_TIMEOUT_SECONDS)
        except (requests.ConnectionError, requests.Timeout) as error:
            if attempt == config.MAX_RETRIES:
                raise
            reason = type(error).__name__
        else:
            if response.status_code not in config.RETRY_STATUS_CODES:
                response.raise_for_status()
                return response.json()
            if attempt == config.MAX_RETRIES:
                response.raise_for_status()
            reason = f"HTTP {response.status_code}"

        wait = config.BACKOFF_BASE_SECONDS * 2 ** attempt
        logger.warning("%s, retry %d/%d in %ds", reason, attempt + 1, config.MAX_RETRIES, wait)
        time.sleep(wait)


def weather_params(latitude, longitude, start_date, end_date):
    return {
        "latitude": float(latitude),
        "longitude": float(longitude),
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "daily": ",".join(config.WEATHER_DAILY_VARIABLES),
        "timezone": config.TIMEZONE,
    }


def air_quality_params(latitude, longitude, start_date, end_date):
    return {
        "latitude": float(latitude),
        "longitude": float(longitude),
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "hourly": ",".join(config.AIR_QUALITY_HOURLY_VARIABLES),
        "timezone": config.TIMEZONE,
    }


def build_request(job):
    if job.source == "weather":
        return config.WEATHER_API_URL, weather_params(job.latitude, job.longitude, job.start_date, job.end_date)
    return config.AIR_QUALITY_API_URL, air_quality_params(job.latitude, job.longitude, job.start_date, job.end_date)


def save_response(conn, source, city_id, params, payload):
    return conn.execute(
        """
        INSERT INTO raw.api_responses (source, city_id, params, payload)
        VALUES (%s, %s, %s, %s)
        RETURNING response_id
        """,
        (source, city_id, Jsonb(params), Jsonb(payload)),
    ).fetchone()[0]


def extract(jobs):
    response_ids = []
    with psycopg.connect(**config.DB_SETTINGS) as conn:
        for job in jobs:
            url, params = build_request(job)
            payload = fetch_json(url, params)
            response_ids.append(save_response(conn, job.source, job.city_id, params, payload))
            conn.commit()
            logger.info("Saved %s for %s (%s to %s)", job.source, job.name, job.start_date, job.end_date)

    logger.info("Done: %d responses saved", len(response_ids))
    return response_ids
