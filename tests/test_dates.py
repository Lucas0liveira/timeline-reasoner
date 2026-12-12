import datetime as dt

import pytest

from engine import dates
from engine.dates import (PointRange, UncertainInterval, after, before, circa, date_range,
                          describe_spec, exact, parse_iso, point_from_spec)


def d(text):
    return dt.date.fromisoformat(text).toordinal()


def test_parse_iso_precisions():
    assert parse_iso("1191-07-12") == (d("1191-07-12"), d("1191-07-12"))
    assert parse_iso("1191-02") == (d("1191-02-01"), d("1191-02-28"))
    assert parse_iso("1192-02") == (d("1192-02-01"), d("1192-02-29"))  # leap year
    assert parse_iso("1191") == (d("1191-01-01"), d("1191-12-31"))


@pytest.mark.parametrize("bad", ["", "abc", "1191-13", "1191-02-30", "1191-1-1-1"])
def test_parse_iso_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        parse_iso(bad)


def test_exact_day_and_coarser_precision():
    assert exact("1191-07-12") == PointRange(d("1191-07-12"), d("1191-07-12"))
    assert exact("1191-07-12").is_exact
    assert exact("1190") == PointRange(d("1190-01-01"), d("1190-12-31"))
    assert not exact("1190").is_exact


def test_range():
    assert date_range("1190-07", "1190-10") == PointRange(d("1190-07-01"), d("1190-10-31"))


def test_circa_default_and_configurable_margin(monkeypatch):
    assert circa("1172", margin_years=1) == PointRange(d("1171-01-01"), d("1173-12-31"))
    assert circa("1191-04-15", margin_days=10) == PointRange(d("1191-04-05"), d("1191-04-25"))
    assert circa("1190") == PointRange(d("1185-01-01"), d("1195-12-31"))
    monkeypatch.setattr(dates, "DEFAULT_CIRCA_MARGIN_YEARS", 2)
    assert circa("1190") == PointRange(d("1188-01-01"), d("1192-12-31"))


def test_circa_from_leap_day():
    assert circa("1192-02-29", margin_years=1) == PointRange(d("1191-02-28"), d("1193-02-28"))


def test_open_ended():
    assert before("1200") == PointRange(None, d("1199-12-31"))
    assert after("1180") == PointRange(d("1181-01-01"), None)
    assert after("1193-03-04") == PointRange(d("1193-03-05"), None)


def test_point_range_order_is_validated():
    with pytest.raises(ValueError):
        PointRange(10, 5)


def test_point_from_spec_matches_constructors():
    assert point_from_spec({"kind": "exact", "date": "1191-07-12"}) == exact("1191-07-12")
    assert point_from_spec({"kind": "range", "from": "1190-07", "to": "1190-10"}) == date_range("1190-07", "1190-10")
    assert point_from_spec({"kind": "circa", "date": "1172", "margin_years": 1}) == circa("1172", 1)
    assert point_from_spec({"kind": "before", "date": "1200"}) == before("1200")
    assert point_from_spec({"kind": "after", "date": "1180"}) == after("1180")
    with pytest.raises(ValueError):
        point_from_spec({"kind": "sometime"})


def test_interval_from_points():
    siege = UncertainInterval.from_points(exact("1189-08-28"), exact("1191-07-12"))
    assert siege.earliest_start == siege.latest_start == d("1189-08-28")
    assert siege.earliest_end == siege.latest_end == d("1191-07-12")
    assert siege.is_exact


def test_moment_event_has_same_start_and_end_range():
    death = UncertainInterval.from_points(date_range("1190-07", "1190-10"))
    assert death.start == death.end
    assert not death.is_exact


def test_open_ended_interval():
    written = UncertainInterval.from_points(after("1192"), before("1200"))
    assert written.earliest_start == d("1193-01-01") and written.latest_start is None
    assert written.earliest_end is None and written.latest_end == d("1199-12-31")
    assert written.to_iso_dict() == {
        "earliest_start": "1193-01-01", "latest_start": None,
        "earliest_end": None, "latest_end": "1199-12-31",
    }


def test_interval_cannot_end_before_it_starts():
    with pytest.raises(ValueError):
        UncertainInterval.from_points(exact("1191"), exact("1190"))


def test_exact_days_requires_day_precision():
    assert UncertainInterval.exact_days("1191-09-07").is_exact
    with pytest.raises(ValueError):
        UncertainInterval.exact_days("1191-09")


def test_describe_spec():
    assert describe_spec({"kind": "exact", "date": "1191-07-12"}) == "12 Jul 1191"
    assert describe_spec({"kind": "range", "from": "1190-07", "to": "1190-10"}) == "Jul 1190 – Oct 1190"
    assert describe_spec({"kind": "circa", "date": "1172", "margin_years": 1}) == "c. 1172 (±1 y)"
    assert describe_spec({"kind": "before", "date": "1200"}) == "before 1200"
