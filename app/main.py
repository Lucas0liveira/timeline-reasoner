"""FastAPI app serving the timeline data and the timeline page.

On first start the SQLite database (timeline.db, or $TIMELINE_DB) is created
and filled from data/third_crusade.json. Delete the file to reload the data.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from engine.dates import describe_spec
from engine.storage import Event, Source, Store

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "data" / "third_crusade.json"
DB_PATH = Path(os.environ.get("TIMELINE_DB", ROOT / "timeline.db"))


def open_store(db_path: Path = DB_PATH, dataset: Path = DATASET) -> Store:
    fresh = not db_path.exists()
    store = Store(db_path)
    if fresh:
        store.load_dataset(json.loads(dataset.read_text(encoding="utf-8")))
    return store


store = open_store()
app = FastAPI(title="Historian's Timeline Reasoner")


def event_json(e: Event) -> dict:
    label = describe_spec(e.start_spec)
    if e.end_spec:
        label = f"{label} → {describe_spec(e.end_spec)}"
    return {"id": e.id, "name": e.name, "description": e.description, "date_label": label,
            "date_source": e.date_source_id, **e.interval.to_iso_dict()}


def source_json(s: Source) -> dict:
    return {"id": s.id, "name": s.name, "type": s.type, "trust": s.trust, "note": s.note}


@app.get("/api/events")
def list_events():
    return [event_json(e) for e in store.list_events()]


@app.get("/api/sources")
def list_sources():
    return [source_json(s) for s in store.list_sources()]


@app.get("/api/events/{event_id}")
def event_detail(event_id: str):
    e = store.get_event(event_id)
    if e is None:
        raise HTTPException(status_code=404, detail=f"unknown event: {event_id}")
    names = {ev.id: ev.name for ev in store.list_events()}
    sources = {s.id: s for s in store.list_sources()}
    statements = [{
        "id": st.id,
        "a": {"id": st.event_a, "name": names[st.event_a]},
        "relation": st.relation.value,
        "b": {"id": st.event_b, "name": names[st.event_b]},
        "source": source_json(sources[st.source_id]),
        "note": st.note,
    } for st in store.statements_for(event_id)]
    cited = {st["source"]["id"] for st in statements}
    if e.date_source_id:
        cited.add(e.date_source_id)
    return {
        "event": event_json(e),
        "date_source": source_json(sources[e.date_source_id]) if e.date_source_id else None,
        "statements": statements,
        "sources": [source_json(sources[s]) for s in sorted(cited)],
    }


app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
