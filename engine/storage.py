"""SQLite storage for events, sources and statements.

- events: an uncertain interval (four day ordinals, NULL = unbounded) plus the
  structured specs it was built from and an optional source for the date
- sources: name, type, trust in [0, 1]
- statements: "event A <Allen relation> event B", according to a source
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from engine.allen import Relation
from engine.dates import UncertainInterval, point_from_spec

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
    id    TEXT PRIMARY KEY,
    name  TEXT NOT NULL,
    type  TEXT NOT NULL,
    trust REAL NOT NULL CHECK (trust >= 0 AND trust <= 1),
    note  TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS events (
    id             TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    description    TEXT NOT NULL DEFAULT '',
    earliest_start INTEGER,
    latest_start   INTEGER,
    earliest_end   INTEGER,
    latest_end     INTEGER,
    start_spec     TEXT NOT NULL,
    end_spec       TEXT,
    date_source_id TEXT REFERENCES sources(id)
);
CREATE TABLE IF NOT EXISTS statements (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    event_a   TEXT NOT NULL REFERENCES events(id),
    relation  TEXT NOT NULL,
    event_b   TEXT NOT NULL REFERENCES events(id),
    source_id TEXT NOT NULL REFERENCES sources(id),
    note      TEXT NOT NULL DEFAULT ''
);
"""


@dataclass(frozen=True)
class Source:
    id: str
    name: str
    type: str
    trust: float
    note: str = ""


@dataclass(frozen=True)
class Event:
    id: str
    name: str
    interval: UncertainInterval
    start_spec: dict
    end_spec: dict | None = None
    description: str = ""
    date_source_id: str | None = None


@dataclass(frozen=True)
class Statement:
    event_a: str
    relation: Relation
    event_b: str
    source_id: str
    note: str = ""
    id: int | None = None


def event_from_specs(id: str, name: str, start: dict, end: dict | None = None,
                     description: str = "", date_source_id: str | None = None) -> Event:
    interval = UncertainInterval.from_points(point_from_spec(start),
                                             point_from_spec(end) if end else None)
    return Event(id, name, interval, start, end, description, date_source_id)


class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        with self._conn() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # --- writing -----------------------------------------------------------

    def add_source(self, s: Source) -> None:
        with self._conn() as c:
            self._insert_source(c, s)

    def add_event(self, e: Event) -> None:
        with self._conn() as c:
            self._insert_event(c, e)

    def add_statement(self, st: Statement) -> int:
        with self._conn() as c:
            return self._insert_statement(c, st)

    def load_dataset(self, data: dict) -> None:
        """Insert all sources, events and statements of a dataset in one transaction."""
        with self._conn() as c:
            for s in data["sources"]:
                self._insert_source(c, Source(s["id"], s["name"], s["type"], s["trust"], s.get("note", "")))
            for e in data["events"]:
                self._insert_event(c, event_from_specs(e["id"], e["name"], e["start"], e.get("end"),
                                                       e.get("description", ""), e.get("date_source")))
            for st in data["statements"]:
                self._insert_statement(c, Statement(st["a"], Relation(st["relation"]), st["b"],
                                                    st["source"], st.get("note", "")))

    @staticmethod
    def _insert_source(c, s: Source) -> None:
        c.execute("INSERT INTO sources VALUES (?, ?, ?, ?, ?)", (s.id, s.name, s.type, s.trust, s.note))

    @staticmethod
    def _insert_event(c, e: Event) -> None:
        iv = e.interval
        c.execute(
            "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (e.id, e.name, e.description, iv.earliest_start, iv.latest_start,
             iv.earliest_end, iv.latest_end, json.dumps(e.start_spec),
             json.dumps(e.end_spec) if e.end_spec else None, e.date_source_id))

    @staticmethod
    def _insert_statement(c, st: Statement) -> int:
        cur = c.execute(
            "INSERT INTO statements (event_a, relation, event_b, source_id, note) VALUES (?, ?, ?, ?, ?)",
            (st.event_a, st.relation.value, st.event_b, st.source_id, st.note))
        return cur.lastrowid

    # --- reading -----------------------------------------------------------

    @staticmethod
    def _event(row) -> Event:
        return Event(
            id=row["id"], name=row["name"],
            interval=UncertainInterval(row["earliest_start"], row["latest_start"],
                                       row["earliest_end"], row["latest_end"]),
            start_spec=json.loads(row["start_spec"]),
            end_spec=json.loads(row["end_spec"]) if row["end_spec"] else None,
            description=row["description"], date_source_id=row["date_source_id"])

    @staticmethod
    def _statement(row) -> Statement:
        return Statement(row["event_a"], Relation(row["relation"]), row["event_b"],
                         row["source_id"], row["note"], row["id"])

    def get_event(self, event_id: str) -> Event | None:
        with self._conn() as c:
            row = c.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
        return self._event(row) if row else None

    def list_events(self) -> list[Event]:
        with self._conn() as c:
            rows = c.execute("SELECT * FROM events ORDER BY COALESCE(earliest_start, latest_start), id").fetchall()
        return [self._event(r) for r in rows]

    def get_source(self, source_id: str) -> Source | None:
        with self._conn() as c:
            row = c.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
        return Source(row["id"], row["name"], row["type"], row["trust"], row["note"]) if row else None

    def list_sources(self) -> list[Source]:
        with self._conn() as c:
            rows = c.execute("SELECT * FROM sources ORDER BY id").fetchall()
        return [Source(r["id"], r["name"], r["type"], r["trust"], r["note"]) for r in rows]

    def list_statements(self) -> list[Statement]:
        with self._conn() as c:
            rows = c.execute("SELECT * FROM statements ORDER BY id").fetchall()
        return [self._statement(r) for r in rows]

    def statements_for(self, event_id: str) -> list[Statement]:
        with self._conn() as c:
            rows = c.execute("SELECT * FROM statements WHERE event_a = ? OR event_b = ? ORDER BY id",
                             (event_id, event_id)).fetchall()
        return [self._statement(r) for r in rows]
