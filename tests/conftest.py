import os

TEST_SETTINGS = {
    "DB_HOST": "localhost",
    "DB_PORT": "5432",
    "DB_NAME": "test",
    "DB_USER": "test",
    "DB_PASSWORD": "test",
    "WEATHER_API_URL": "http://weather.test",
    "AIR_QUALITY_API_URL": "http://air.test",
}

for key, value in TEST_SETTINGS.items():
    os.environ.setdefault(key, value)
