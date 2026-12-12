import itertools

import pytest

from engine.allen import Relation, relation, relation_between, relation_of_days
from engine.dates import UncertainInterval, date_range


def test_there_are_13_relations():
    assert len(Relation) == 13
    assert len({r.symbol for r in Relation}) == 13


def test_inverse_of_inverse_is_identity():
    for r in Relation:
        assert r.inverse.inverse is r


def test_inverse_pairs():
    assert Relation.BEFORE.inverse is Relation.AFTER
    assert Relation.MEETS.inverse is Relation.MET_BY
    assert Relation.OVERLAPS.inverse is Relation.OVERLAPPED_BY
    assert Relation.STARTS.inverse is Relation.STARTED_BY
    assert Relation.DURING.inverse is Relation.CONTAINS
    assert Relation.FINISHES.inverse is Relation.FINISHED_BY
    assert Relation.EQUALS.inverse is Relation.EQUALS
    assert sum(1 for r in Relation if r.inverse is r) == 1


# b is always [10, 20); a varies. One case per relation.
CASES = [
    ((1, 5), Relation.BEFORE),
    ((25, 30), Relation.AFTER),
    ((5, 10), Relation.MEETS),
    ((20, 25), Relation.MET_BY),
    ((5, 15), Relation.OVERLAPS),
    ((15, 25), Relation.OVERLAPPED_BY),
    ((10, 15), Relation.STARTS),
    ((10, 25), Relation.STARTED_BY),
    ((12, 18), Relation.DURING),
    ((5, 25), Relation.CONTAINS),
    ((15, 20), Relation.FINISHES),
    ((5, 20), Relation.FINISHED_BY),
    ((10, 20), Relation.EQUALS),
]


@pytest.mark.parametrize("a,expected", CASES)
def test_detects_each_relation(a, expected):
    assert relation(a[0], a[1], 10, 20) is expected


def test_cases_cover_all_relations():
    assert {r for _, r in CASES} == set(Relation)


def test_swapping_arguments_gives_the_inverse_exhaustively():
    points = range(6)
    intervals = [(s, e) for s, e in itertools.product(points, points) if s < e]
    seen = set()
    for a, b in itertools.product(intervals, intervals):
        r = relation(*a, *b)
        seen.add(r)
        assert relation(*b, *a) is r.inverse
    assert seen == set(Relation)


def test_invalid_interval_rejected():
    with pytest.raises(ValueError):
        relation(5, 5, 1, 2)


def test_inclusive_days():
    # consecutive days: [1, 1] and [2, 2] meet
    assert relation_of_days(1, 1, 2, 2) is Relation.MEETS
    assert relation_of_days(1, 1, 3, 3) is Relation.BEFORE
    assert relation_of_days(3, 3, 3, 3) is Relation.EQUALS


def test_relation_between_real_events():
    siege = UncertainInterval.exact_days("1189-08-28", "1191-07-12")
    fall = UncertainInterval.exact_days("1191-07-12")
    arsuf = UncertainInterval.exact_days("1191-09-07")
    march = UncertainInterval.exact_days("1191-08-22", "1191-09-10")
    assert relation_between(fall, siege) is Relation.FINISHES
    assert relation_between(siege, fall) is Relation.FINISHED_BY
    assert relation_between(arsuf, march) is Relation.DURING
    assert relation_between(siege, arsuf) is Relation.BEFORE


def test_relation_between_rejects_uncertain():
    vague = UncertainInterval.from_points(date_range("1190-07", "1190-10"))
    with pytest.raises(ValueError):
        relation_between(vague, UncertainInterval.exact_days("1191-01-01"))
