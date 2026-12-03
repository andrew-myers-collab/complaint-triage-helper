"""Reference dates from the awareness date. No holiday calendar."""

from datetime import date, timedelta

LABEL = ("Reference dates only. The reviewer decides which time frame, if any, applies "
         "(see 21 CFR 803.50 and 803.53).")


def plus_work_days(day, count):
    """Add count work days (Monday to Friday) to day."""
    while count > 0:
        day += timedelta(days=1)
        if day.weekday() < 5:
            count -= 1
    return day


def reference_dates(aware):
    """Return the reference dates for an awareness date (date or YYYY-MM-DD)."""
    if isinstance(aware, str):
        aware = date.fromisoformat(aware)
    return {
        "aware": aware.isoformat(),
        "plus_30_calendar_days": (aware + timedelta(days=30)).isoformat(),
        "plus_5_work_days": plus_work_days(aware, 5).isoformat(),
    }
