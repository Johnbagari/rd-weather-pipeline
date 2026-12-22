from datetime import date
from uuid import uuid4

from pipeline.transform import transform_air, transform_weather

CITY_ID = uuid4()


def weather_payload(temp_max=(23.6, 26.4)):
    return {
        "daily": {
            "time": ["2026-12-07", "2026-12-08"],
            "temperature_2m_max": list(temp_max),
            "temperature_2m_min": [15.6, 15.2],
            "precipitation_sum": [4.8, 0.0],
            "wind_speed_10m_max": [10.1, 15.4],
        }
    }


def air_payload(times, pm2_5, pm10):
    return {"hourly": {"time": times, "pm2_5": pm2_5, "pm10": pm10}}


def hours_of(day, count=24):
    return [f"{day}T{hour:02d}:00" for hour in range(count)]


def test_weather_columns_match_staging_table():
    df = transform_weather(CITY_ID, weather_payload())
    assert list(df.columns) == [
        "city_id", "date", "temp_max_c", "temp_min_c", "precipitation_mm", "wind_max_kmh"
    ]


def test_weather_has_one_row_per_day_with_real_dates():
    df = transform_weather(CITY_ID, weather_payload())
    assert len(df) == 2
    assert df["date"].tolist() == [date(2026, 12, 7), date(2026, 12, 8)]
    assert (df["city_id"] == CITY_ID).all()


def test_weather_values_are_kept():
    df = transform_weather(CITY_ID, weather_payload())
    assert df["temp_max_c"].tolist() == [23.6, 26.4]
    assert df["precipitation_mm"].tolist() == [4.8, 0.0]


def test_weather_missing_value_becomes_nan():
    df = transform_weather(CITY_ID, weather_payload(temp_max=(None, 26.4)))
    assert df["temp_max_c"].isna().tolist() == [True, False]
    assert df["temp_max_c"].dtype == "float64"


def test_air_columns_match_staging_table():
    df = transform_air(CITY_ID, air_payload(hours_of("2026-12-07"), [10.0] * 24, [20.0] * 24))
    assert list(df.columns) == ["city_id", "date", "pm2_5_avg", "pm10_avg"]


def test_air_averages_24_hours_into_one_day():
    df = transform_air(
        CITY_ID,
        air_payload(hours_of("2026-12-07"), [10.0] * 12 + [20.0] * 12, [30.0] * 24),
    )
    assert len(df) == 1
    assert df.loc[0, "date"] == date(2026, 12, 7)
    assert df.loc[0, "pm2_5_avg"] == 15.0
    assert df.loc[0, "pm10_avg"] == 30.0


def test_air_splits_hours_by_day():
    times = hours_of("2026-12-07") + hours_of("2026-12-08")
    df = transform_air(CITY_ID, air_payload(times, [10.0] * 24 + [20.0] * 24, [1.0] * 48))
    assert df["date"].tolist() == [date(2026, 12, 7), date(2026, 12, 8)]
    assert df["pm2_5_avg"].tolist() == [10.0, 20.0]


def test_air_average_is_rounded_to_two_decimals():
    df = transform_air(CITY_ID, air_payload(hours_of("2026-12-07", 3), [1.0, 2.0, 2.0], [1.0, 1.0, 1.0]))
    assert df.loc[0, "pm2_5_avg"] == 1.67


def test_air_average_skips_missing_hours():
    df = transform_air(
        CITY_ID, air_payload(hours_of("2026-12-07", 3), [10.0, None, 20.0], [5.0, 5.0, 5.0])
    )
    assert df.loc[0, "pm2_5_avg"] == 15.0
