from datetime import date
from uuid import uuid4

import pandas as pd

from pipeline.load import AIR_COLUMNS, WEATHER_COLUMNS, to_records

CITY_ID = uuid4()


def test_records_follow_column_order():
    df = pd.DataFrame(
        {
            "pm10_avg": [17.97],
            "date": [date(2026, 12, 7)],
            "pm2_5_avg": [17.59],
            "city_id": [CITY_ID],
        }
    )
    assert to_records(df, AIR_COLUMNS) == [(CITY_ID, date(2026, 12, 7), 17.59, 17.97)]


def test_nan_becomes_none_so_postgres_stores_null():
    df = pd.DataFrame(
        {
            "city_id": [CITY_ID],
            "date": [date(2026, 12, 7)],
            "temp_max_c": [float("nan")],
            "temp_min_c": [15.6],
            "precipitation_mm": [0.0],
            "wind_max_kmh": [10.1],
        }
    )
    assert to_records(df, WEATHER_COLUMNS) == [(CITY_ID, date(2026, 12, 7), None, 15.6, 0.0, 10.1)]


def test_zero_is_kept_and_not_treated_as_missing():
    df = pd.DataFrame({"city_id": [CITY_ID], "date": [date(2026, 12, 7)], "pm2_5_avg": [0.0], "pm10_avg": [0.0]})
    assert to_records(df, AIR_COLUMNS) == [(CITY_ID, date(2026, 12, 7), 0.0, 0.0)]
