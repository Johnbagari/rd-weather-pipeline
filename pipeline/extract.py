import logging
import time
from datetime import date, timedelta

import psycopg
import requests
from psycopg.types.json import Jsonb

from pipeline import config

logger = logging.getLogger(__name__)


def get_cities(conn):
    return conn.execute(
        "SELECT city_id, name, latitude, longitude FROM staging.cities ORDER BY name"
    ).fetchall()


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


def save_response(conn, source, city_id, params, payload):
    conn.execute(
        "INSERT INTO raw.api_responses (source, city_id, params, payload) VALUES (%s, %s, %s, %s)",
        (source, city_id, Jsonb(params), Jsonb(payload)),
    )


def extract(start_date, end_date):
    saved = 0
    with psycopg.connect(**config.DB_SETTINGS) as conn:
        cities = get_cities(conn)
        logger.info("Extracting %s to %s for %d cities", start_date, end_date, len(cities))

        for city_id, name, latitude, longitude in cities:
            requests_to_make = [
                ("weather", config.WEATHER_API_URL, weather_params(latitude, longitude, start_date, end_date)),
                ("air", config.AIR_QUALITY_API_URL, air_quality_params(latitude, longitude, start_date, end_date)),
            ]
            for source, url, params in requests_to_make:
                payload = fetch_json(url, params)
                save_response(conn, source, city_id, params, payload)
                conn.commit()
                saved += 1
                logger.info("Saved %s for %s", source, name)

    logger.info("Done: %d responses saved", saved)
    return saved


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    end = date.today() - timedelta(days=7)
    start = end - timedelta(days=6)
    extract(start, end)
