CREATE TABLE staging.cities (
    city_id    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name       TEXT NOT NULL UNIQUE,
    district   TEXT NOT NULL,
    latitude   NUMERIC(7,4) NOT NULL,
    longitude  NUMERIC(7,4) NOT NULL
);

CREATE TABLE raw.api_responses (
    response_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source       TEXT NOT NULL CHECK (source IN ('weather', 'air')),
    city_id      UUID NOT NULL REFERENCES staging.cities (city_id),
    params       JSONB NOT NULL,
    payload      JSONB NOT NULL,
    fetched_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE staging.daily_weather (
    city_id           UUID NOT NULL REFERENCES staging.cities (city_id),
    date              DATE NOT NULL,
    temp_max_c        NUMERIC(4,1),
    temp_min_c        NUMERIC(4,1),
    precipitation_mm  NUMERIC(5,1),
    wind_max_kmh      NUMERIC(5,1),
    loaded_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (city_id, date)
);

CREATE TABLE staging.daily_air_quality (
    city_id    UUID NOT NULL REFERENCES staging.cities (city_id),
    date       DATE NOT NULL,
    pm2_5_avg  NUMERIC(6,2),
    pm10_avg   NUMERIC(6,2),
    loaded_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (city_id, date)
);

CREATE TABLE ops.pipeline_runs (
    run_id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at    TIMESTAMPTZ,
    status         TEXT NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'success', 'failed')),
    rows_weather   INT,
    rows_air       INT,
    error_message  TEXT
);
