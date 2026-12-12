import sqlite3

import pytest

from engine.allen import Relation
from engine.storage import Source, Statement, Store, event_from_specs


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "test.db")


def test_round_trip(store):
    src = Source("ambroise", "Ambroise, Estoire de la guerre sainte", "chronicle", 0.8, "eyewitness")
    store.add_source(src)
    siege = event_from_specs("siege_acre", "Siege of Acre",
                             {"kind": "exact", "date": "1189-08-28"},
                             {"kind": "exact", "date": "1191-07-12"},
                             description="Long siege", date_source_id="ambroise")
    sibylla = event_from_specs("sibylla", "Death of Sibylla",
                               {"kind": "range", "from": "1190-07", "to": "1190-10"})
    written = event_from_specs("written", "Estoire composed",
                               {"kind": "after", "date": "1192"}, {"kind": "before", "date": "1200"})
    for e in (siege, sibylla, written):
        store.add_event(e)
    sid = store.add_statement(Statement("sibylla", Relation.DURING, "siege_acre", "ambroise", "n"))

    assert store.get_source("ambroise") == src
    assert store.get_event("siege_acre") == siege
    assert store.get_event("sibylla") == sibylla
    assert store.get_event("written") == written  # NULL bounds survive
    assert store.get_event("nope") is None
    assert [e.id for e in store.list_events()] == ["siege_acre", "sibylla", "written"]
    assert store.list_sources() == [src]
    st = store.statements_for("siege_acre")
    assert st == [Statement("sibylla", Relation.DURING, "siege_acre", "ambroise", "n", sid)]
    assert store.statements_for("sibylla") == st
    assert store.statements_for("written") == []


def test_data_survives_reopening(tmp_path):
    path = tmp_path / "persist.db"
    Store(path).add_source(Source("s", "S", "annals", 0.5))
    assert Store(path).get_source("s").trust == 0.5


def test_trust_must_be_between_0_and_1(store):
    with pytest.raises(sqlite3.IntegrityError):
        store.add_source(Source("bad", "Bad", "annals", 1.5))


def test_statement_needs_existing_events(store):
    store.add_source(Source("s", "S", "annals", 0.5))
    with pytest.raises(sqlite3.IntegrityError):
        store.add_statement(Statement("x", Relation.BEFORE, "y", "s"))
