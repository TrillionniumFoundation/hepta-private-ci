"""Recoverable view of *already verified* public SDK events, never an authority.

The caller supplies a fresh head from its own trusted writer, serializes updates
with that writer, and keeps the public feature table immutable. No user records,
signing, economic receipts, or production publication are supported here.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import sqlite3

import numpy as np

from massive_cell import SOURCES, respond
from massive_panel import body, require
from massive_updates import Local


@dataclass(frozen=True)
class Head:
    domain: str
    version: int
    digest: str


def integer(n, limit):
    require(type(n) is int and 0 <= n < limit, "outside panel")


def fingerprint(template):
    # These are public tables, including the immutable meaning of each row.
    h = sha256(body(["massive-projection-v1", template.leaf.fit.ridge]))
    for a in (template.x, template.owner, template.leaf.fit.base):
        h.update(body(a.shape))
        h.update(a.astype("<f8").tobytes())
    return h.hexdigest()


def genesis(template):
    tag = fingerprint(template)
    return Head(tag, 0, tag)


def advance(previous, event):
    return Head(previous.domain, previous.version + 1,
                sha256(body([previous.domain, previous.version, previous.digest, event])).hexdigest())


SCHEMA = (
    "CREATE TABLE cursor (single INTEGER PRIMARY KEY CHECK(single=1),"
    " domain TEXT NOT NULL, version INTEGER NOT NULL, digest TEXT NOT NULL)",
    "CREATE TABLE sources (who INTEGER PRIMARY KEY, epoch INTEGER NOT NULL, steps INTEGER NOT NULL)",
    "CREATE TABLE seen (who INTEGER, row_id INTEGER, service INTEGER, intent INTEGER,"
    " PRIMARY KEY(who,row_id), FOREIGN KEY(who) REFERENCES sources(who) ON DELETE CASCADE)",
    "CREATE TABLE used (request INTEGER PRIMARY KEY, at_version INTEGER NOT NULL, row_id INTEGER NOT NULL)",
)


class Projection:
    """One local file per immutable fixture. Reopen never creates an empty replacement."""

    def __init__(self, folder, template, *, create=False):
        self.x = template.x.copy()
        self.owner = template.owner.copy()
        self.prior = template.leaf.fit.base.copy()
        self.lam = template.leaf.fit.ridge
        for arr in (self.x, self.owner, self.prior):
            arr.setflags(write=False)
        self.initial = genesis(template)
        path = Path(folder).resolve() / "support.sqlite"
        if create:
            with path.open("xb"):
                pass
        db = sqlite3.connect(path.as_uri()+"?mode=rw", uri=True, timeout=10, isolation_level=None)
        self.db = db
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            if create:
                with self._transaction():
                    for stmt in SCHEMA:
                        db.execute(stmt)
                    db.execute("INSERT INTO cursor VALUES(1,?,0,?)",
                               (self.initial.domain, self.initial.digest))
            require(self.head().domain == self.initial.domain, "other model or features")
        except BaseException:
            db.close()
            raise

    @contextmanager
    def _transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.execute("COMMIT")
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def close(self):
        self.db.close()

    def head(self):
        row = self.db.execute("SELECT domain,version,digest FROM cursor WHERE single=1").fetchone()
        require(row is not None, "uninitialized view")
        return Head(*row)

    def _apply(self, order, event):
        require(type(event) is tuple and 2 <= len(event) <= 8, "event")
        op, who, *args = event
        require(type(who) is int and who in SOURCES, "source")
        s = self.db.execute("SELECT epoch,steps FROM sources WHERE who=?", (who,)).fetchone()
        if op == "enable":
            require(s is None and len(args)==2 and args[0] is True and type(args[1]) is bool,
                    "missing explicit learning permission")
            self.db.execute("INSERT INTO sources VALUES(?,?,?)", (who,order,args[1]))
            return
        require(s is not None and args and type(args[0]) is int and args[0] == s[0], "stale epoch")
        if op == "withdraw":
            require(len(args)==1, "withdraw")
            self.db.execute("DELETE FROM sources WHERE who=?", (who,))
            return
        require(op == "observed" and len(args)==6, "event kind")
        _, row, service, intent, route_ok, complete = args
        integer(row,len(self.x))
        integer(service,18)
        integer(intent,60)
        require(self.owner[intent] == service and type(route_ok) is bool and
                type(complete) is bool and (not complete or route_ok), "invalid outcome")
        route = service if complete or (route_ok and s[1]) else None
        leaf = intent if complete else None
        for first, last in self.db.execute("SELECT service,intent FROM seen WHERE row_id=?", (row,)):
            require(first is None or route is None or first == route, "conflicting route")
            require(last is None or leaf is None or last == leaf, "conflicting leaf")
        # Record even rejected attempts once, but never keep their failed label.
        self.db.execute("INSERT INTO seen VALUES(?,?,?,?)", (who,row,route,leaf))

    def project(self, previous, events, expected):
        """Consume an ordered, nonempty chunk from a verified owner, or roll it all back."""
        require(type(events) in (list,tuple) and 0 < len(events) <= 1024, "chunk")
        with self._transaction():
            cursor = self.head()
            require(cursor == previous, "parent changed")
            for event in events:
                self._apply(cursor.version + 1,event)
                cursor = advance(cursor,event)
            require(cursor == expected, "owner head mismatch")
            self.db.execute("UPDATE cursor SET version=?,digest=? WHERE single=1",
                            (cursor.version,cursor.digest))
        return cursor

    def _rebuild(self):
        state = Local(self.x,self.owner,self.prior,self.lam)
        for who, steps in self.db.execute("SELECT who,steps FROM sources ORDER BY who"):
            state.grant(who,learn=True,steps=bool(steps))
        for who,row,route,leaf in self.db.execute(
                "SELECT who,row_id,service,intent FROM seen WHERE service IS NOT NULL ORDER BY row_id,who"):
            # A prefix-only witness contributes exactly its checked service, no leaf.
            if leaf is None:
                stage = state.route.stage(state.x[row],row,who,route,True)
                state.route.apply(row,stage)
            else:
                state.deliver(state.begin(who,row),route,leaf,route_ok=True,complete=True)
        residual = max(state.verify())
        return state,residual

    def inspect(self, expected):
        with self._transaction():
            require(expected == self.head(), "stale view")
            state,err = self._rebuild()
            return (int(np.count_nonzero(state.route.bits)),int(np.count_nonzero(state.leaf.bits)),
                    err, self.db.execute("SELECT count(*) FROM used").fetchone()[0])

    def predict_once(self, expected, request, row):
        """Calculate locally under the same lock as the version check. No external side effects."""
        integer(request,2**63)
        integer(row,len(self.x))
        with self._transaction():
            require(self.head() == expected, "stale view")
            self.db.execute("INSERT INTO used VALUES(?,?,?)", (request,expected.version,row))
            state,_ = self._rebuild()
            require(np.any(state.leaf.bits), "no learned leaf")
            x = self.x[row:row+1]
            answer = int(respond(x@state.leaf.fit.w,state.owner,x@state.route.fit.w)[0])
        return answer
