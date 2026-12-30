from datetime import date

import pytest

from civic_agent.deadlines import add_working_days, is_working_day, load_holidays


def test_weekend_is_not_a_working_day():
    assert is_working_day(date(2027, 1, 15))  # Friday
    assert not is_working_day(date(2027, 1, 16))  # Saturday
    assert not is_working_day(date(2027, 1, 17))  # Sunday


def test_one_working_day_after_friday_skips_the_weekend():
    assert add_working_days(date(2027, 1, 15), 1) == date(2027, 1, 18)


def test_holiday_extends_the_deadline():
    holidays = {date(2027, 1, 18)}
    assert add_working_days(date(2027, 1, 15), 1, holidays) == date(2027, 1, 19)


def test_twenty_working_days_from_friday_publication():
    # Counting starts on Saturday 16 January and skips weekends.
    assert add_working_days(date(2027, 1, 15), 20) == date(2027, 2, 12)


def test_same_day_counting_includes_a_working_start_date():
    assert add_working_days(date(2027, 1, 15), 1, count_from="same_day") == date(2027, 1, 15)


def test_rejects_invalid_period():
    with pytest.raises(ValueError):
        add_working_days(date(2027, 1, 15), 0)


def test_load_holidays_from_example_file():
    holidays = load_holidays("examples/gazette/holidays.yaml")
    assert date(2027, 1, 1) in holidays
