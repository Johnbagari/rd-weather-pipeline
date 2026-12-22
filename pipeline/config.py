import os
from datetime import date

from dotenv import load_dotenv

load_dotenv()


def _require(name):
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


DB_SETTINGS = {
    "host": _require("DB_HOST"),
    "port": _require("DB_PORT"),
    "dbname": _require("DB_NAME"),
    "user": _require("DB_USER"),
    "password": _require("DB_PASSWORD"),
}

WEATHER_API_URL = _require("WEATHER_API_URL")
AIR_QUALITY_API_URL = _require("AIR_QUALITY_API_URL")

WEATHER_DAILY_VARIABLES = [
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "wind_speed_10m_max",
]
AIR_QUALITY_HOURLY_VARIABLES = ["pm2_5", "pm10"]
TIMEZONE = "Africa/Kigali"

BACKFILL_START_DATE = date(2025, 1, 1)
OVERLAP_DAYS = 7

REQUEST_TIMEOUT_SECONDS = 30
MAX_RETRIES = 3
BACKOFF_BASE_SECONDS = 2
RETRY_STATUS_CODES = {429, 500, 502, 503, 504}
