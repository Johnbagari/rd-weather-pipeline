import logging
import math

logger = logging.getLogger(__name__)

WEATHER_COLUMNS = ["city_id", "date", "temp_max_c", "temp_min_c", "precipitation_mm", "wind_max_kmh"]
AIR_COLUMNS = ["city_id", "date", "pm2_5_avg", "pm10_avg"]

WEATHER_UPSERT = """
    INSERT INTO staging.daily_weather
        (city_id, date, temp_max_c, temp_min_c, precipitation_mm, wind_max_kmh, loaded_at)
    VALUES (%s, %s, %s, %s, %s, %s, now())
    ON CONFLICT (city_id, date) DO UPDATE SET
        temp_max_c = EXCLUDED.temp_max_c,
        temp_min_c = EXCLUDED.temp_min_c,
        precipitation_mm = EXCLUDED.precipitation_mm,
        wind_max_kmh = EXCLUDED.wind_max_kmh,
        loaded_at = EXCLUDED.loaded_at
"""

AIR_UPSERT = """
    INSERT INTO staging.daily_air_quality
        (city_id, date, pm2_5_avg, pm10_avg, loaded_at)
    VALUES (%s, %s, %s, %s, now())
    ON CONFLICT (city_id, date) DO UPDATE SET
        pm2_5_avg = EXCLUDED.pm2_5_avg,
        pm10_avg = EXCLUDED.pm10_avg,
        loaded_at = EXCLUDED.loaded_at
"""


def _clean(value):
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def to_records(df, columns):
    return [
        tuple(_clean(value) for value in row)
        for row in df[columns].itertuples(index=False, name=None)
    ]


def load(conn, weather, air):
    with conn.transaction():
        with conn.cursor() as cur:
            cur.executemany(WEATHER_UPSERT, to_records(weather, WEATHER_COLUMNS))
            cur.executemany(AIR_UPSERT, to_records(air, AIR_COLUMNS))
    logger.info("Loaded %d weather rows and %d air rows", len(weather), len(air))
    return len(weather), len(air)
