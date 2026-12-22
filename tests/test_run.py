from datetime import date, timedelta
from uuid import uuid4

import pytest

from pipeline import config
from pipeline.run import parse_args, plan_jobs, window_start, yesterday

CITY_ID = uuid4()


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows


class FakeConn:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, sql):
        return FakeResult(self.rows)


def city_row(last_weather=None, last_air=None):
    return (CITY_ID, "Kigali", -1.95, 30.0588, last_weather, last_air)


def test_first_run_starts_at_backfill_date():
    assert window_start(None) == config.BACKFILL_START_DATE


def test_next_run_goes_back_overlap_days():
    assert window_start(date(2026, 12, 15)) == date(2026, 12, 15) - timedelta(days=config.OVERLAP_DAYS)


def test_window_never_starts_before_backfill_date():
    assert window_start(date(2025, 1, 3)) == config.BACKFILL_START_DATE


def test_plan_has_weather_and_air_job_per_city():
    jobs = plan_jobs(FakeConn([city_row()]), end_date=date(2026, 12, 21))
    assert [job.source for job in jobs] == ["weather", "air"]
    assert all(job.start_date == config.BACKFILL_START_DATE for job in jobs)
    assert all(job.end_date == date(2026, 12, 21) for job in jobs)


def test_plan_uses_each_source_own_last_date():
    jobs = plan_jobs(
        FakeConn([city_row(last_weather=date(2026, 12, 15), last_air=date(2026, 12, 10))]),
        end_date=date(2026, 12, 21),
    )
    starts = {job.source: job.start_date for job in jobs}
    assert starts == {"weather": date(2026, 12, 8), "air": date(2026, 12, 3)}


def test_plan_explicit_start_overrides_last_date():
    jobs = plan_jobs(
        FakeConn([city_row(last_weather=date(2026, 12, 15))]),
        start_date=date(2025, 3, 1),
        end_date=date(2025, 3, 31),
    )
    assert all(job.start_date == date(2025, 3, 1) for job in jobs)


def test_plan_end_defaults_to_yesterday():
    jobs = plan_jobs(FakeConn([city_row()]))
    assert all(job.end_date == yesterday() for job in jobs)


def test_no_options_means_incremental():
    args = parse_args([])
    assert args.start is None and args.end is None


def test_date_options_are_parsed():
    args = parse_args(["--start", "2025-01-01", "--end", "2025-01-31"])
    assert (args.start, args.end) == (date(2025, 1, 1), date(2025, 1, 31))


@pytest.mark.parametrize(
    "argv",
    [
        ["--start", "2025-02-01", "--end", "2025-01-01"],
        ["--end", (date.today()).isoformat()],
        ["--start", "not-a-date"],
    ],
)
def test_bad_options_are_rejected(argv):
    with pytest.raises(SystemExit):
        parse_args(argv)
