"""Allen's interval algebra: the 13 basic relations between two intervals.

Intervals here are half-open [start, end) with start < end. For events stored
as inclusive days (first_day, last_day), use ``relation_of_days`` or
``relation_between``, which convert to [first_day, last_day + 1).
"""
from __future__ import annotations

from enum import Enum

from engine.dates import UncertainInterval


class Relation(Enum):
    BEFORE = "before"                # a ends before b starts (gap between them)
    AFTER = "after"
    MEETS = "meets"                  # a ends exactly where b starts
    MET_BY = "met_by"
    OVERLAPS = "overlaps"            # a starts first, they overlap, b ends last
    OVERLAPPED_BY = "overlapped_by"
    STARTS = "starts"                # same start, a ends first
    STARTED_BY = "started_by"
    DURING = "during"                # a lies strictly inside b
    CONTAINS = "contains"
    FINISHES = "finishes"            # same end, a starts later
    FINISHED_BY = "finished_by"
    EQUALS = "equals"

    @property
    def inverse(self) -> "Relation":
        return _INVERSE[self]

    @property
    def symbol(self) -> str:
        return _SYMBOL[self]


_PAIRS = [
    (Relation.BEFORE, Relation.AFTER),
    (Relation.MEETS, Relation.MET_BY),
    (Relation.OVERLAPS, Relation.OVERLAPPED_BY),
    (Relation.STARTS, Relation.STARTED_BY),
    (Relation.DURING, Relation.CONTAINS),
    (Relation.FINISHES, Relation.FINISHED_BY),
    (Relation.EQUALS, Relation.EQUALS),
]
_INVERSE = {}
for _a, _b in _PAIRS:
    _INVERSE[_a] = _b
    _INVERSE[_b] = _a

# Conventional one-letter symbols (Allen 1983); inverses carry an "i".
_SYMBOL = {
    Relation.BEFORE: "p", Relation.AFTER: "pi",
    Relation.MEETS: "m", Relation.MET_BY: "mi",
    Relation.OVERLAPS: "o", Relation.OVERLAPPED_BY: "oi",
    Relation.STARTS: "s", Relation.STARTED_BY: "si",
    Relation.DURING: "d", Relation.CONTAINS: "di",
    Relation.FINISHES: "f", Relation.FINISHED_BY: "fi",
    Relation.EQUALS: "e",
}


def relation(a_start, a_end, b_start, b_end) -> Relation:
    """Relation of interval a to interval b; both half-open with start < end."""
    if not (a_start < a_end and b_start < b_end):
        raise ValueError("intervals need start < end")
    if a_end < b_start:
        return Relation.BEFORE
    if b_end < a_start:
        return Relation.AFTER
    if a_end == b_start:
        return Relation.MEETS
    if b_end == a_start:
        return Relation.MET_BY
    if a_start == b_start and a_end == b_end:
        return Relation.EQUALS
    if a_start == b_start:
        return Relation.STARTS if a_end < b_end else Relation.STARTED_BY
    if a_end == b_end:
        return Relation.FINISHES if a_start > b_start else Relation.FINISHED_BY
    if b_start < a_start and a_end < b_end:
        return Relation.DURING
    if a_start < b_start and b_end < a_end:
        return Relation.CONTAINS
    return Relation.OVERLAPS if a_start < b_start else Relation.OVERLAPPED_BY


def relation_of_days(a_first: int, a_last: int, b_first: int, b_last: int) -> Relation:
    """Relation between two events given as inclusive day ranges."""
    return relation(a_first, a_last + 1, b_first, b_last + 1)


def relation_between(a: UncertainInterval, b: UncertainInterval) -> Relation:
    """Relation between two exactly known events. Uncertain events raise ValueError:
    reasoning over uncertain intervals is future work."""
    if not (a.is_exact and b.is_exact):
        raise ValueError("relation_between needs exactly known intervals")
    return relation_of_days(a.earliest_start, a.earliest_end, b.earliest_start, b.earliest_end)
