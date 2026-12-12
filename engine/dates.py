"""Uncertain historical dates.

A *point* in time (the start or end of an event) is known only to lie in a
range of days: ``PointRange(earliest, latest)``. Either bound may be ``None``
for open-ended knowledge ("before 1200" has no earliest bound).

An *event* is an ``UncertainInterval``: a start point range and an end point
range, i.e. earliest/latest start and earliest/latest end.

Days are proleptic Gregorian ordinals from ``datetime.date.toordinal()``.
Dates in the data are taken as written (no Julian/Gregorian conversion).
ISO-style strings are accepted at three precisions: ``YYYY``, ``YYYY-MM`` and
``YYYY-MM-DD``; a coarser precision covers the whole year or month.
"""
from __future__ import annotations

import calendar
import datetime as dt
from dataclasses import dataclass

DEFAULT_CIRCA_MARGIN_YEARS = 5

_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def parse_iso(text: str) -> tuple[int, int]:
    """Return (first_day, last_day) ordinals covered by a YYYY[-MM[-DD]] string."""
    parts = text.strip().split("-")
    try:
        nums = [int(p) for p in parts]
    except ValueError:
        raise ValueError(f"not a YYYY[-MM[-DD]] date: {text!r}") from None
    if len(nums) == 1:
        y = nums[0]
        return dt.date(y, 1, 1).toordinal(), dt.date(y, 12, 31).toordinal()
    if len(nums) == 2:
        y, m = nums
        last = calendar.monthrange(y, m)[1]
        return dt.date(y, m, 1).toordinal(), dt.date(y, m, last).toordinal()
    if len(nums) == 3:
        d = dt.date(*nums).toordinal()
        return d, d
    raise ValueError(f"not a YYYY[-MM[-DD]] date: {text!r}")


def ordinal_to_iso(day: int | None) -> str | None:
    return None if day is None else dt.date.fromordinal(day).isoformat()


def _shift_years(day: int, years: int) -> int:
    d = dt.date.fromordinal(day)
    y = d.year + years
    return d.replace(year=y, day=min(d.day, calendar.monthrange(y, d.month)[1])).toordinal()


@dataclass(frozen=True)
class PointRange:
    """A moment known to lie between two days (inclusive); None = unbounded."""
    earliest: int | None
    latest: int | None

    def __post_init__(self):
        if self.earliest is not None and self.latest is not None and self.earliest > self.latest:
            raise ValueError("earliest must not be after latest")

    @property
    def is_exact(self) -> bool:
        return self.earliest is not None and self.earliest == self.latest


def exact(date: str) -> PointRange:
    """An exactly known date. At month or year precision it covers that month or year."""
    first, last = parse_iso(date)
    return PointRange(first, last)


def date_range(earliest: str, latest: str) -> PointRange:
    """Somewhere between two dates (inclusive)."""
    return PointRange(parse_iso(earliest)[0], parse_iso(latest)[1])


def circa(date: str, margin_years: int | None = None, margin_days: int | None = None) -> PointRange:
    """Around a date, widened by a margin on each side.

    The margin is given in days or years; if neither is given,
    DEFAULT_CIRCA_MARGIN_YEARS is used.
    """
    first, last = parse_iso(date)
    if margin_days is not None:
        return PointRange(first - margin_days, last + margin_days)
    years = DEFAULT_CIRCA_MARGIN_YEARS if margin_years is None else margin_years
    return PointRange(_shift_years(first, -years), _shift_years(last, years))


def before(date: str) -> PointRange:
    """Strictly before the date (before its first day). No earliest bound."""
    return PointRange(None, parse_iso(date)[0] - 1)


def after(date: str) -> PointRange:
    """Strictly after the date (after its last day). No latest bound."""
    return PointRange(parse_iso(date)[1] + 1, None)


def point_from_spec(spec: dict) -> PointRange:
    """Build a PointRange from a structured spec such as
    {"kind": "circa", "date": "1172", "margin_years": 1}."""
    kind = spec.get("kind")
    if kind == "exact":
        return exact(spec["date"])
    if kind == "range":
        return date_range(spec["from"], spec["to"])
    if kind == "circa":
        return circa(spec["date"], spec.get("margin_years"), spec.get("margin_days"))
    if kind == "before":
        return before(spec["date"])
    if kind == "after":
        return after(spec["date"])
    raise ValueError(f"unknown date kind: {kind!r}")


def _fmt(text: str) -> str:
    parts = text.split("-")
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return f"{_MONTHS[int(parts[1]) - 1]} {parts[0]}"
    return f"{int(parts[2])} {_MONTHS[int(parts[1]) - 1]} {parts[0]}"


def describe_spec(spec: dict) -> str:
    """Human-readable label for a structured spec (display only)."""
    kind = spec["kind"]
    if kind == "exact":
        return _fmt(spec["date"])
    if kind == "range":
        return f"{_fmt(spec['from'])} – {_fmt(spec['to'])}"
    if kind == "circa":
        if spec.get("margin_days") is not None:
            margin = f"±{spec['margin_days']} d"
        else:
            margin = f"±{spec.get('margin_years', DEFAULT_CIRCA_MARGIN_YEARS)} y"
        return f"c. {_fmt(spec['date'])} ({margin})"
    if kind == "before":
        return f"before {_fmt(spec['date'])}"
    if kind == "after":
        return f"after {_fmt(spec['date'])}"
    raise ValueError(f"unknown date kind: {kind!r}")


@dataclass(frozen=True)
class UncertainInterval:
    """An event whose start and end are each known only within a range of days."""
    earliest_start: int | None
    latest_start: int | None
    earliest_end: int | None
    latest_end: int | None

    def __post_init__(self):
        PointRange(self.earliest_start, self.latest_start)  # validates order
        PointRange(self.earliest_end, self.latest_end)
        if (self.earliest_start is not None and self.latest_end is not None
                and self.earliest_start > self.latest_end):
            raise ValueError("the event cannot end before it starts")

    @classmethod
    def from_points(cls, start: PointRange, end: PointRange | None = None) -> "UncertainInterval":
        """Build from a start and an end point. Without an end, the event is a
        single moment: its end lies in the same range as its start."""
        end = start if end is None else end
        return cls(start.earliest, start.latest, end.earliest, end.latest)

    @classmethod
    def exact_days(cls, start: str, end: str | None = None) -> "UncertainInterval":
        """An event from one exactly known day to another (inclusive)."""
        s = parse_iso(start)
        e = parse_iso(end or start)
        if s[0] != s[1] or e[0] != e[1]:
            raise ValueError("exact_days needs YYYY-MM-DD dates")
        return cls(s[0], s[0], e[0], e[0])

    @property
    def start(self) -> PointRange:
        return PointRange(self.earliest_start, self.latest_start)

    @property
    def end(self) -> PointRange:
        return PointRange(self.earliest_end, self.latest_end)

    @property
    def is_exact(self) -> bool:
        return self.start.is_exact and self.end.is_exact

    def to_iso_dict(self) -> dict:
        return {
            "earliest_start": ordinal_to_iso(self.earliest_start),
            "latest_start": ordinal_to_iso(self.latest_start),
            "earliest_end": ordinal_to_iso(self.earliest_end),
            "latest_end": ordinal_to_iso(self.latest_end),
        }
