import logging
from datetime import datetime
from pathlib import Path

import pandas as pd
import psycopg

from pipeline import config

logger = logging.getLogger(__name__)

WEATHER_COLUMNS = {
    "time": "date",
    "temperature_2m_max": "temp_max_c",
    "temperature_2m_min": "temp_min_c",
    "precipitation_sum": "precipitation_mm",
    "wind_speed_10m_max": "wind_max_kmh",
}
WEATHER_VALUE_COLUMNS = ["temp_max_c", "temp_min_c", "precipitation_mm", "wind_max_kmh"]

AIR_COLUMNS = {"pm2_5": "pm2_5_avg", "pm10": "pm10_avg"}
AIR_VALUE_COLUMNS = ["pm2_5_avg", "pm10_avg"]

SNAPSHOT_FOLDER = Path("data/clean")


def load_latest_responses(conn):
    return conn.execute(
        """
        SELECT DISTINCT ON (city_id, source) city_id, source, payload
        FROM raw.api_responses
        ORDER BY city_id, source, fetched_at DESC
        """
    ).fetchall()


def load_responses(conn, response_ids):
    return conn.execute(
        "SELECT city_id, source, payload FROM raw.api_responses WHERE response_id = ANY(%s)",
        (response_ids,),
    ).fetchall()


def transform_weather(city_id, payload):
    df = pd.DataFrame(payload["daily"]).rename(columns=WEATHER_COLUMNS)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    df[WEATHER_VALUE_COLUMNS] = df[WEATHER_VALUE_COLUMNS].astype("float64")
    df["city_id"] = city_id
    return df[["city_id", "date", *WEATHER_VALUE_COLUMNS]]


def transform_air(city_id, payload):
    hourly = pd.DataFrame(payload["hourly"])
    hourly["date"] = pd.to_datetime(hourly["time"]).dt.date
    hourly[list(AIR_COLUMNS)] = hourly[list(AIR_COLUMNS)].astype("float64")
    df = (
        hourly.groupby("date", as_index=False)[list(AIR_COLUMNS)]
        .mean()
        .round(2)
        .rename(columns=AIR_COLUMNS)
    )
    df["city_id"] = city_id
    return df[["city_id", "date", *AIR_VALUE_COLUMNS]]


def transform(conn, response_ids=None):
    if response_ids is None:
        responses = load_latest_responses(conn)
    else:
        responses = load_responses(conn, response_ids)
    if not responses:
        raise RuntimeError("No raw responses found in raw.api_responses")

    weather_frames = []
    air_frames = []
    for city_id, source, payload in responses:
        if source == "weather":
            weather_frames.append(transform_weather(city_id, payload))
        elif source == "air":
            air_frames.append(transform_air(city_id, payload))

    weather = pd.concat(weather_frames, ignore_index=True).sort_values(["city_id", "date"], ignore_index=True)
    air = pd.concat(air_frames, ignore_index=True).sort_values(["city_id", "date"], ignore_index=True)
    return weather, air


def save_snapshot(weather, air, folder=SNAPSHOT_FOLDER):
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    for name, df in (("daily_weather", weather), ("daily_air_quality", air)):
        path = folder / f"{name}_{stamp}.parquet"
        df.astype({"city_id": "string"}).to_parquet(path, index=False)
        logger.info("Snapshot saved: %s", path)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with psycopg.connect(**config.DB_SETTINGS) as conn:
        weather, air = transform(conn)

    logger.info("Weather: %d rows, Air: %d rows", len(weather), len(air))
    print(weather.head(), "\n")
    print(air.head())
    save_snapshot(weather, air)
