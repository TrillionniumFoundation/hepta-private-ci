"""SQLite research prototype for fixed, valueless, single-writer tasks."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import NamedTuple


class Receipt(NamedTuple):
    task: str
    serial: int


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def connect(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=5)
    mode = db.execute("PRAGMA journal_mode=WAL").fetchone()[0]
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA foreign_keys=ON")
    if mode != "wal" or db.execute("PRAGMA synchronous").fetchone() != (2,):
        db.close()
        raise RuntimeError("WAL with FULL synchronous mode required")
    return db


class Ledger:
    """A local stand-in for a service with immutable receipts indexed by task."""

    def __init__(self, path):
        self.db = connect(path)
        self.db.execute("""CREATE TABLE IF NOT EXISTS entries(
            serial INTEGER PRIMARY KEY, task TEXT NOT NULL UNIQUE)""")

    def lookup(self, key):
        row = self.db.execute("SELECT task, serial FROM entries WHERE task=?", (key,)).fetchone()
        return Receipt(*row) if row else None

    def accept(self, key):
        with transaction(self.db):
            self.db.execute("INSERT INTO entries(task) VALUES(?) ON CONFLICT(task) DO NOTHING", (key,))
            result = self.lookup(key)
        return result

    def close(self):
        self.db.close()


class Outbox:
    """Record one unit on receipt publication. A task key denotes immutable terms."""

    def __init__(self, path, ledger):
        self.ledger = ledger
        self.db = connect(path)
        self.observations = {}
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS facts(
                task TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('D','Q','F','U')),
                PRIMARY KEY(task,kind)) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS cancelled(task TEXT PRIMARY KEY) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS pending(task TEXT PRIMARY KEY) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS receipts(
                task TEXT PRIMARY KEY, serial INTEGER UNIQUE NOT NULL) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS usage(
                task TEXT PRIMARY KEY REFERENCES receipts(task),
                units INTEGER NOT NULL CHECK(units=1)) WITHOUT ROWID;
        """)

    def pending(self, key):
        return self.db.execute("SELECT 1 FROM pending WHERE task=?", (key,)).fetchone() is not None

    def record(self, key, kind):
        with transaction(self.db):
            if self.db.execute("SELECT 1 FROM cancelled WHERE task=?", (key,)).fetchone():
                return
            fresh = self.db.execute(
                "INSERT INTO facts VALUES(?,?) ON CONFLICT(task,kind) DO NOTHING", (key, kind)
            ).rowcount
            if fresh and self.db.execute(
                "SELECT count(*) FROM facts WHERE task=?", (key,)
            ).fetchone()[0] == 4:
                self.db.execute("INSERT INTO pending VALUES(?)", (key,))

    def cancel(self, key):
        with transaction(self.db):
            if self.pending(key) or self.db.execute(
                "SELECT 1 FROM receipts WHERE task=?", (key,)
            ).fetchone():
                return
            self.db.execute("INSERT INTO cancelled VALUES(?) ON CONFLICT(task) DO NOTHING", (key,))

    def read(self, key):
        if self.pending(key):
            self.observations[key] = self.ledger.lookup(key)

    def submit(self, key):
        if self.pending(key):
            # The external commit is independent of the local receipt transaction.
            self.observations[key] = self.ledger.accept(key)

    def save(self, key):
        item = self.observations.get(key)
        if item is None or item.task != key:
            return
        with transaction(self.db):
            if self.pending(key):
                self.db.execute("INSERT INTO receipts VALUES(?,?)", item)
                self.db.execute("INSERT INTO usage VALUES(?,1)", (key,))
                self.db.execute("DELETE FROM pending WHERE task=?", (key,))
        self.observations.pop(key, None)

    def recover(self):
        """Read the ledger first. Only submit a command when its entry is absent."""
        actions = []
        for (key,) in self.db.execute("SELECT task FROM pending ORDER BY task").fetchall():
            self.read(key)
            actions.append((key, "read"))
            if self.observations[key] is None:
                self.submit(key)
                actions.append((key, "submit"))
            self.save(key)
            actions.append((key, "save"))
        return actions

    def close(self):
        self.observations.clear()
        self.db.close()


@contextmanager
def open_pair(directory, ledger_class=Ledger):
    root = Path(directory)
    ledger = ledger_class(root / "ledger.sqlite")
    try:
        client = Outbox(root / "control.sqlite", ledger)
        try:
            yield client
        finally:
            client.close()
    finally:
        ledger.close()
