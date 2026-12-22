import logging

import psycopg

from pipeline import config
from pipeline.transform import transform

logger = logging.getLogger(__name__)

KEY_COLUMNS = ["city_id", "date"]
TEMPERATURE_COLUMNS = ["temp_max_c", "temp_min_c"]
MIN_TEMPERATURE_C = -5
MAX_TEMPERATURE_C = 45


class DataQualityError(Exception):
    pass


def check_keys(name, df):
    if df.empty:
        return [f"{name}: table is empty"]

    problems = []
    for column in KEY_COLUMNS:
        nulls = int(df[column].isna().sum())
        if nulls:
            problems.append(f"{name}: {nulls} null value(s) in {column}")

    duplicates = int(df.duplicated(KEY_COLUMNS).sum())
    if duplicates:
        problems.append(f"{name}: {duplicates} duplicate (city_id, date) row(s)")
    return problems


def check_weather_values(df):
    problems = []
    for column in TEMPERATURE_COLUMNS:
        out_of_range = int(((df[column] < MIN_TEMPERATURE_C) | (df[column] > MAX_TEMPERATURE_C)).sum())
        if out_of_range:
            problems.append(
                f"weather: {out_of_range} {column} value(s) outside "
                f"{MIN_TEMPERATURE_C} to {MAX_TEMPERATURE_C}"
            )

    negative_rain = int((df["precipitation_mm"] < 0).sum())
    if negative_rain:
        problems.append(f"weather: {negative_rain} negative precipitation_mm value(s)")
    return problems


def run_quality_checks(weather, air):
    problems = check_keys("weather", weather) + check_keys("air", air) + check_weather_values(weather)
    if problems:
        raise DataQualityError("Quality checks failed:\n- " + "\n- ".join(problems))
    logger.info("Quality checks passed: %d weather rows, %d air rows", len(weather), len(air))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with psycopg.connect(**config.DB_SETTINGS) as conn:
        weather, air = transform(conn)
    run_quality_checks(weather, air)
