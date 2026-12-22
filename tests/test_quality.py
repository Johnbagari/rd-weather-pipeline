from datetime import date
from uuid import uuid4

import pandas as pd
import pytest

from pipeline.quality import DataQualityError, run_quality_checks

CITY_ID = uuid4()


@pytest.fixture
def weather():
    return pd.DataFrame(
        {
            "city_id": [CITY_ID, CITY_ID],
            "date": [date(2026, 12, 7), date(2026, 12, 8)],
            "temp_max_c": [23.6, 26.4],
            "temp_min_c": [15.6, 15.2],
            "precipitation_mm": [4.8, 0.0],
            "wind_max_kmh": [10.1, 15.4],
        }
    )


@pytest.fixture
def air():
    return pd.DataFrame(
        {
            "city_id": [CITY_ID, CITY_ID],
            "date": [date(2026, 12, 7), date(2026, 12, 8)],
            "pm2_5_avg": [17.59, 16.0],
            "pm10_avg": [17.97, 16.29],
        }
    )


def test_good_data_passes(weather, air):
    run_quality_checks(weather, air)


def test_empty_table_is_rejected(weather, air):
    with pytest.raises(DataQualityError, match="weather: table is empty"):
        run_quality_checks(weather.iloc[0:0], air)


def test_null_key_is_rejected(weather, air):
    air.loc[0, "date"] = None
    with pytest.raises(DataQualityError, match="air: 1 null value"):
        run_quality_checks(weather, air)


def test_duplicate_city_and_date_is_rejected(weather, air):
    duplicated = pd.concat([weather, weather.iloc[[0]]], ignore_index=True)
    with pytest.raises(DataQualityError, match="duplicate"):
        run_quality_checks(duplicated, air)


@pytest.mark.parametrize("value", [45.1, -5.1, 60.0])
def test_temperature_outside_range_is_rejected(weather, air, value):
    weather.loc[0, "temp_max_c"] = value
    with pytest.raises(DataQualityError, match="temp_max_c"):
        run_quality_checks(weather, air)


@pytest.mark.parametrize("value", [45.0, -5.0])
def test_temperature_at_the_limits_is_allowed(weather, air, value):
    weather.loc[0, "temp_min_c"] = value
    run_quality_checks(weather, air)


def test_negative_rain_is_rejected(weather, air):
    weather.loc[0, "precipitation_mm"] = -3.0
    with pytest.raises(DataQualityError, match="negative precipitation"):
        run_quality_checks(weather, air)


def test_missing_measurement_is_allowed(weather, air):
    weather.loc[0, "temp_max_c"] = None
    run_quality_checks(weather, air)


def test_all_problems_are_reported_together(weather, air):
    weather.loc[0, "temp_max_c"] = 60.0
    weather.loc[1, "precipitation_mm"] = -1.0
    with pytest.raises(DataQualityError) as error:
        run_quality_checks(weather, air)
    assert "temp_max_c" in str(error.value)
    assert "negative precipitation" in str(error.value)
