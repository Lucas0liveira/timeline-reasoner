# Historian's Timeline Reasoner

A reasoning engine for uncertain, conflicting historical dates. Events are
known only roughly ("c. 1172", "between July and October 1190", "before
1200"), sources disagree about what happened before what, and some sources
are more trustworthy than others. The goal is to combine all of this using
**Allen's interval algebra** and **numeric date constraints**: derive what
must be true, find which statements conflict, and explain why.

This repository is the **starter**: it stores events with uncertain dates,
their sources and the statements relating them, and draws them on a simple
timeline. It does no reasoning yet.

## Run it

Requirements: Python 3.10+ and `make`.

```sh
make install   # pip install -r requirements.txt (FastAPI, uvicorn, pytest, httpx)
make run       # serves the timeline at http://127.0.0.1:8001
make test      # runs the test suite
```

If your Python command is not `python` (for example `python3` or `py`), pass
it to make: `make test PYTHON=python3`.

On first start the app creates `timeline.db` (SQLite) from
`data/third_crusade.json`. Delete the file to reload the example data.
Everything works offline.

## What works now

- **Date model** (`engine/dates.py`): exact dates (day, month or year
  precision), ranges, "circa" with a configurable margin
  (`DEFAULT_CIRCA_MARGIN_YEARS`, or per date in years or days) and
  open-ended dates ("before 1200", "after 1180"). An event is stored as an
  interval with earliest/latest start and earliest/latest end; open bounds
  are `None`. Dates are given as structured specs, e.g.
  `{"kind": "circa", "date": "1172", "margin_years": 1}`, and are taken as
  written (no Julian/Gregorian conversion).
- **Allen relations** (`engine/allen.py`): the 13 relations as an enum with
  inverses and conventional symbols, and a function returning the relation
  between two exactly known intervals.
- **Storage** (`engine/storage.py`): SQLite tables for events, sources (name,
  type, trust 0–1) and statements (event A, relation, event B, source).
- **Example dataset** (`data/third_crusade.json`): 36 events of the Third
  Crusade (1187–1194), 9 sources and 42 statements. Two sources, *Annales
  Fictae* and *Chronicon Exemplum*, are **fictional** and marked as such: they
  exist to contradict the real sources so that later conflict detection has
  something to find. Statements attributed to real sources summarise the
  commonly accepted order of events; they are not passage-level citations.
- **API** (`app/main.py`): `GET /api/events`, `GET /api/events/{id}` (event,
  statements involving it, sources), `GET /api/sources`.
- **Timeline page** (`web/`): plain JavaScript + SVG. Each event is a bar:
  pale over the whole range in which it may have happened, dark where it was
  certainly going on, dashed when open-ended. Scroll to zoom, drag to pan,
  click an event to see its sources and statements.
- **Tests** (`tests/`): date model, relation inverses, relation detection on
  exact intervals, storage round-trip, and the example data and API.

## Project layout

```
engine/  date model, Allen relations, SQLite storage
app/     FastAPI app
web/     the timeline page (HTML + plain JavaScript)
data/    example dataset
tests/   pytest tests
```

## Roadmap

1. **Composition table and propagation**: Allen's 13×13 composition table
   and path-consistency propagation over disjunctive relations.
2. **Backtracking**: search for consistent scenarios where propagation alone
   is not enough.
3. **Numeric constraints**: combine qualitative relations with the numeric
   date bounds (simple temporal networks) to tighten each event's range.
4. **Minimal conflict sets**: find the smallest sets of statements that cannot
   all be true, weighted by source trust.
5. **Explanations**: show the chain of statements behind each conclusion or
   conflict.
6. **Historical date parsing**: read phrases such as "c. 1190", "the spring of
   1191" or "shortly after Easter"; regnal years and calendar conversion.
7. **Timeline UI**: show derived ranges, conflicts and explanations; edit
   events and statements.
8. **Encyclopedia layer**: people, places and sources linked to events.
9. **Scale**: thousands of events and statements.
10. **Probability bands**: likelihood within ranges instead of hard bounds.

## Licence

MIT, see [LICENSE](LICENSE).
