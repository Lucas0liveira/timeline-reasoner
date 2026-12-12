import json

from fastapi.testclient import TestClient

from app.main import DATASET, app
from engine.allen import Relation, relation_between
from engine.storage import Store

DATA = json.loads(DATASET.read_text(encoding="utf-8"))
client = TestClient(app)


def test_dataset_size():
    assert 25 <= len(DATA["events"]) <= 40
    assert 35 <= len(DATA["statements"]) <= 50
    assert len(DATA["sources"]) >= 4


def test_dataset_loads_into_store(tmp_path):
    store = Store(tmp_path / "d.db")
    store.load_dataset(DATA)
    assert len(store.list_events()) == len(DATA["events"])
    assert len(store.list_statements()) == len(DATA["statements"])


def test_dataset_has_disagreeing_sources():
    # Some pair of events is described by different sources with different relations.
    by_pair = {}
    for st in DATA["statements"]:
        rel, a, b = Relation(st["relation"]), st["a"], st["b"]
        if a > b:
            a, b, rel = b, a, rel.inverse
        by_pair.setdefault((a, b), set()).add((rel, st["source"]))
    disagreements = [v for v in by_pair.values() if len({r for r, _ in v}) > 1]
    assert disagreements
    sources = {s for v in disagreements for _, s in v}
    assert len(sources) >= 2


def test_trusted_statements_on_exact_events_match_their_dates(tmp_path):
    # Sanity check of the example data, not a feature of the engine.
    store = Store(tmp_path / "d.db")
    store.load_dataset(DATA)
    fictional = {s["id"] for s in DATA["sources"] if "fictional" in s["type"]}
    events = {e.id: e for e in store.list_events()}
    for st in store.list_statements():
        a, b = events[st.event_a], events[st.event_b]
        if st.source_id in fictional or not (a.interval.is_exact and b.interval.is_exact):
            continue
        assert relation_between(a.interval, b.interval) is st.relation, (st.event_a, st.event_b)


def test_api_lists_events_with_ranges():
    events = client.get("/api/events").json()
    assert len(events) == len(DATA["events"])
    sibylla = next(e for e in events if e["id"] == "sibylla_death")
    assert sibylla["earliest_start"] == "1190-07-01" and sibylla["latest_start"] == "1190-10-31"
    nawadir = next(e for e in events if e["id"] == "nawadir_completed")
    assert nawadir["latest_end"] is None


def test_api_event_detail_has_sources_and_statements():
    body = client.get("/api/events/ayyadieh").json()
    assert body["event"]["name"] == "Massacre at Ayyadieh"
    srcs = {s["id"] for s in body["sources"]}
    assert {"ibn_shaddad", "annales_fictae", "chronicon_exemplum"} <= srcs
    assert len(body["statements"]) >= 3


def test_api_unknown_event_404():
    assert client.get("/api/events/nope").status_code == 404
