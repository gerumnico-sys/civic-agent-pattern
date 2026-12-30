"""Working-day deadline calculation with a pluggable holiday calendar."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Iterable

import yaml


def load_holidays(path: str | Path | None) -> set[date]:
    """Load ISO dates from a YAML list or from a mapping with a ``holidays`` key."""
    if not path:
        return set()
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or []
    if isinstance(raw, dict):
        raw = raw.get("holidays", [])
    holidays: set[date] = set()
    for item in raw:
        holidays.add(date.fromisoformat(str(item)))
    return holidays


def is_working_day(day: date, holidays: Iterable[date] | None = None) -> bool:
    blocked = set(holidays or [])
    return day.weekday() < 5 and day not in blocked


def add_working_days(
    start: date,
    working_days: int,
    holidays: Iterable[date] | None = None,
    *,
    count_from: str = "next_day",
) -> date:
    """Return the last day of a period of ``working_days`` working days.

    ``count_from="next_day"`` (the default) matches many administrative
    procedures: the publication or notification date itself does not count,
    and counting begins on the following calendar day.

    ``count_from="same_day"`` starts counting on ``start`` if that day is a
    working day.

    Weekends and dates in ``holidays`` are skipped. The returned date is
    inclusive: it is the last day on which a filing is still in time, under
    the counting rule you configured. Confirm the rule against the official
    notice before relying on it.
    """
    if working_days < 1:
        raise ValueError("working_days must be at least 1")
    if count_from not in {"next_day", "same_day"}:
        raise ValueError("count_from must be 'next_day' or 'same_day'")

    blocked = set(holidays or [])
    current = start + timedelta(days=1) if count_from == "next_day" else start
    remaining = working_days
    while True:
        if is_working_day(current, blocked):
            remaining -= 1
            if remaining == 0:
                return current
        current += timedelta(days=1)
