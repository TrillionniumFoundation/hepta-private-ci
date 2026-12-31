"""Local research owner for joint weights, b/ready/theta state and event progress.

SQLite transactions give process-local durable publication and deduplication.
This does not grant tool authority or detect a rollback of the whole database.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import io
import json
import sqlite3

import numpy as np

from .model import State, Stem, immutable


def encode_state(state):
    stream = io.BytesIO()
    meta = dict(core_id=state.core_id, cursor=state.cursor, physical_time=state.physical_time,
                receipt=state.receipt, receipt_cursor=state.receipt_cursor)
    np.savez(stream, metadata=np.frombuffer(json.dumps(meta, sort_keys=True).encode(), dtype="u1"),
             boundary=state.boundary, ready=state.ready, memory=state.memory)
    return stream.getvalue()


def decode_state(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        if set(data.files) != {"metadata", "boundary", "ready", "memory"}:
            raise ValueError("state payload keys")
        meta = json.loads(data["metadata"].tobytes())
        return State(**meta, **{k: immutable(data[k]) for k in ("boundary", "ready", "memory")})


@dataclass(frozen=True)
class Evaluation:
    old_loss: float
    new_loss: float
    retained_error: float
    independent_cases: int
    protocol: str


class Owner:
    """Future requests use active versions; each existing episode keeps its lease."""

    def __init__(self, path, *, native=None, retention_tolerance=2e-6):
        if not np.isfinite(retention_tolerance) or retention_tolerance < 0:
            raise ValueError("finite nonnegative retention tolerance required")
        self.db = sqlite3.connect(str(path), timeout=10, isolation_level=None)
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.native, self.retention_tolerance = native, retention_tolerance
        self.cache = {}
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS models(
          id TEXT PRIMARY KEY, core TEXT NOT NULL, payload BLOB NOT NULL,
          payload_sha TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS cells(
          id TEXT PRIMARY KEY, role TEXT NOT NULL, epoch INTEGER NOT NULL,
          model TEXT NOT NULL REFERENCES models(id));
        CREATE TABLE IF NOT EXISTS lineage(
          cell TEXT NOT NULL REFERENCES cells(id), epoch INTEGER NOT NULL,
          model TEXT NOT NULL REFERENCES models(id), reason TEXT NOT NULL,
          PRIMARY KEY(cell,epoch));
        CREATE TABLE IF NOT EXISTS sessions(
          id TEXT PRIMARY KEY, cell TEXT NOT NULL REFERENCES cells(id),
          epoch INTEGER NOT NULL, model TEXT NOT NULL REFERENCES models(id),
          cursor INTEGER NOT NULL, state BLOB NOT NULL, state_sha TEXT NOT NULL,
          closed INTEGER NOT NULL DEFAULT 0,
          parent_session TEXT REFERENCES sessions(id), start_cursor INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS events(
          session TEXT NOT NULL REFERENCES sessions(id), seq INTEGER NOT NULL,
          input_sha TEXT NOT NULL, result TEXT NOT NULL, input BLOB NOT NULL, elapsed REAL NOT NULL,
          PRIMARY KEY(session,seq));
        """)

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.execute("COMMIT")
        except BaseException:
            # SQLite can end the transaction itself after an error.
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def close(self):
        self.db.close()

    def _put_model(self, model):
        raw = model.dumps()
        self.db.execute("INSERT OR IGNORE INTO models(id,core,payload,payload_sha) VALUES(?,?,?,?)",
                        (model.identity, model.core_id, raw, hashlib.sha256(raw).hexdigest()))
        self._model(model.identity)

    def _model(self, identity):
        row = self.db.execute("SELECT payload,payload_sha,revoked FROM models WHERE id=?",
                              (identity,)).fetchone()
        if row is None or row[2]:
            raise ValueError("unknown or revoked model")
        if hashlib.sha256(row[0]).hexdigest() != row[1]:
            raise ValueError("model bytes changed")
        cached = self.cache.get(identity)
        if cached is None or cached[0] != row[1]:
            model = Stem.loads(row[0])
            if model.identity != identity:
                raise ValueError("model identity mismatch")
            cached = (row[1], model)
            self.cache[identity] = cached
        return cached[1]

    def active(self, cell):
        row = self.db.execute("SELECT epoch,model,role FROM cells WHERE id=?", (cell,)).fetchone()
        if row is None:
            raise ValueError("unknown cell")
        return dict(epoch=row[0], model=row[1], role=row[2])

    def register(self, cell, role, model):
        with self.transaction():
            self._put_model(model)
            self.db.execute("INSERT INTO cells VALUES(?,?,?,?)", (cell, role, 0, model.identity))
            self.db.execute("INSERT INTO lineage VALUES(?,?,?,?)", (cell, 0, model.identity, "direct"))

    def _create_session(self, session, cell, epoch, model, state, origin=None):
        self._model(model).validate_state(state)
        raw = encode_state(state)
        self.db.execute("INSERT INTO sessions(id,cell,epoch,model,cursor,state,state_sha,parent_session,start_cursor) VALUES(?,?,?,?,?,?,?,?,?)",
                        (session, cell, epoch, model, state.cursor, raw, hashlib.sha256(raw).hexdigest(),
                         origin, state.cursor if origin is not None else 0))

    def begin(self, cell, session):
        with self.transaction():
            active = self.active(cell)
            self._create_session(session, cell, active["epoch"], active["model"],
                                 self._model(active["model"]).initial())
        return active

    def _session(self, session):
        row = self.db.execute(
            "SELECT cell,epoch,model,cursor,state,state_sha,closed FROM sessions WHERE id=?",
            (session,)).fetchone()
        if row is None or row[6]:
            raise ValueError("unknown or closed episode")
        if hashlib.sha256(row[4]).hexdigest() != row[5]:
            raise ValueError("state bytes changed")
        state = decode_state(row[4])
        model = self._model(row[2])
        model.validate_state(state)
        if state.cursor != row[3]:
            raise ValueError("state/event cursor mismatch")
        return row, model, state

    def snapshot(self, session):
        with self.transaction():
            row, model, state = self._session(session)
            return dict(cell=row[0], epoch=row[1], model=model.identity, cursor=row[3]), state

    def step(self, session, sequence, inputs, *, elapsed=1.):
        """Compute a leased numerical event outside the database write lock.

        Publish only if its complete session frontier still matches. Concurrent
        identical events share the first durable result, including after later
        events advance that episode. Native backends must remain numerical;
        this optimistic path does not make external side effects retryable.
        """
        if np.iscomplexobj(inputs):
            raise ValueError("real numeric32 input required before event hashing")
        x = immutable(inputs)
        if type(sequence) is not int or sequence < 0 or not np.isfinite(elapsed):
            raise ValueError("valid event sequence and elapsed required")
        elapsed = float(elapsed)
        if not np.isfinite(elapsed):
            raise ValueError("finite elapsed snapshot required")
        request = hashlib.sha256(x.tobytes()+str((x.shape, float(elapsed))).encode()).hexdigest()
        with self.transaction():
            row, model, state = self._session(session)
            previous = self.db.execute("SELECT input_sha,result FROM events WHERE session=? AND seq=?",
                                       (session, sequence)).fetchone()
            if previous:
                if previous[0] != request:
                    raise ValueError("same event index with different input")
                return json.loads(previous[1])
            if sequence != state.cursor:
                raise ValueError("out-of-order event")
        values, updated, _ = model.step(x, state, elapsed=elapsed, native=self.native)
        result = dict(session=session, sequence=sequence, epoch=row[1],
                      model=model.identity, core=model.core_id, values=values.tolist())
        encoded = json.dumps(result, sort_keys=True, allow_nan=False)
        raw = encode_state(updated)
        with self.transaction():
            current, _, _ = self._session(session)
            previous = self.db.execute("SELECT input_sha,result FROM events WHERE session=? AND seq=?",
                                       (session, sequence)).fetchone()
            if previous:
                if previous[0] != request:
                    raise ValueError("same event index with different input")
                return json.loads(previous[1])
            if current != row:
                raise ValueError("episode frontier changed during computation")
            self.db.execute("INSERT INTO events VALUES(?,?,?,?,?,?)",
                            (session, sequence, request, encoded, x.tobytes(), float(elapsed)))
            self.db.execute("UPDATE sessions SET cursor=?,state=?,state_sha=? WHERE id=?",
                            (updated.cursor, raw, hashlib.sha256(raw).hexdigest(), session))
        return result

    def adopt(self, cell, candidate, expected_epoch, evaluate):
        """Evaluate an immutable snapshot without holding the database write lock.

        Publication rechecks the complete active version and revocation state
        in a new transaction. Existing leases retain their original models.
        The evaluator is still trusted and grants no device rights.
        """
        with self.transaction():
            active = self.active(cell)
            parent = self._model(active["model"])
            if expected_epoch != active["epoch"] or candidate.parent != parent.identity:
                raise ValueError("stale candidate base/epoch")
        result = evaluate(parent, candidate)
        if (not isinstance(result, Evaluation) or not result.protocol
                or type(result.independent_cases) is not int or result.independent_cases < 1
                or not all(np.isfinite(v) for v in
                           (result.old_loss, result.new_loss, result.retained_error))
                or result.old_loss-result.new_loss <= 1e-12
                or not 0 <= result.retained_error <= self.retention_tolerance):
            raise ValueError("independent task/retention acceptance failed")
        with self.transaction():
            if self.active(cell) != active:
                raise ValueError("stale candidate base/epoch after evaluation")
            # A matching epoch does not imply that the parent remains usable.
            self._model(parent.identity)
            self._put_model(candidate)
            epoch = active["epoch"]+1
            self.db.execute("UPDATE cells SET epoch=?,model=? WHERE id=?",
                            (epoch, candidate.identity, cell))
            self.db.execute("INSERT INTO lineage VALUES(?,?,?,?)",
                            (cell, epoch, candidate.identity, result.protocol))
        return epoch

    def continue_with_active(self, source_session, new_session):
        """Explicit new lease; existing history is reusable only for identical core."""
        with self.transaction():
            row, _, state = self._session(source_session)
            active = self.active(row[0])
            self._create_session(new_session, row[0], active["epoch"], active["model"], state,
                                 origin=source_session)

    def _timeline(self, session, until, depth=0):
        if depth > 64 or until > 100000:
            raise ValueError("prefix replay budget exceeded")
        row = self.db.execute("SELECT parent_session,start_cursor,cursor FROM sessions WHERE id=?",
                              (session,)).fetchone()
        if row is None or not row[1] <= until <= row[2]:
            raise ValueError("invalid replay frontier")
        result = [] if row[0] is None else self._timeline(row[0], row[1], depth+1)
        events = self.db.execute("SELECT seq,input_sha,input,elapsed FROM events WHERE session=? AND seq>=? AND seq<? ORDER BY seq",
                                 (session, row[1], until)).fetchall()
        if [e[0] for e in events] != list(range(row[1], until)):
            raise ValueError("event prefix incomplete")
        for sequence, expected, raw, elapsed in events:
            x = np.frombuffer(raw, dtype="<f8")
            actual = hashlib.sha256(raw+str((x.shape, float(elapsed))).encode()).hexdigest()
            if x.shape != (32,) or expected != actual:
                raise ValueError("replay event input identity mismatch")
            result.append((sequence, x, elapsed, expected))
        return result

    def replay_with_active(self, source_session, new_session):
        """Replay a fixed numerical prefix outside the database write lock.

        Publication rechecks the source frontier, active version and complete
        retained inputs. External tool actions are never replayed. A changed
        frontier rejects this attempt so the caller can select a fresh prefix.
        """
        with self.transaction():
            row, _, old_state = self._session(source_session)
            timeline = self._timeline(source_session, old_state.cursor)
            active = self.active(row[0])
            model = self._model(active["model"])
        prefix = tuple((sequence, request, x.tobytes(), elapsed)
                       for sequence, x, elapsed, request in timeline)
        initial = state = model.initial()
        events = []
        for sequence, x, elapsed, request in timeline:
            values, state, _ = model.step(x, state, elapsed=elapsed, native=self.native)
            result = dict(session=new_session, sequence=sequence, epoch=active["epoch"],
                          model=model.identity, core=model.core_id, values=values.tolist())
            events.append((new_session, sequence, request,
                           json.dumps(result, sort_keys=True, allow_nan=False),
                           x.tobytes(), float(elapsed)))
        raw = encode_state(state)
        with self.transaction():
            current, _, _ = self._session(source_session)
            if current != row or self.active(row[0]) != active:
                raise ValueError("replay source frontier or active version changed")
            retained = self._timeline(source_session, old_state.cursor)
            if tuple((sequence, request, x.tobytes(), elapsed)
                     for sequence, x, elapsed, request in retained) != prefix:
                raise ValueError("replay retained event prefix changed")
            self._create_session(new_session, row[0], active["epoch"], model.identity, initial)
            self.db.executemany("INSERT INTO events VALUES(?,?,?,?,?,?)", events)
            self.db.execute("UPDATE sessions SET cursor=?,state=?,state_sha=? WHERE id=?",
                            (state.cursor, raw, hashlib.sha256(raw).hexdigest(), new_session))
        return dict(model=model.identity, epoch=active["epoch"], replayed_events=state.cursor)

    def divide(self, source_session, child_cell, child_session, role):
        """Clone the exact leased parent's full frontier, not its current active head."""
        with self.transaction():
            row, model, state = self._session(source_session)
            self.db.execute("INSERT INTO cells VALUES(?,?,?,?)", (child_cell, role, 0, model.identity))
            self.db.execute("INSERT INTO lineage VALUES(?,?,?,?)",
                            (child_cell, 0, model.identity, "exact-parent-frontier"))
            self._create_session(child_session, child_cell, 0, model.identity, state,
                                 origin=source_session)

    def rollback(self, cell, expected_epoch, target_identity):
        with self.transaction():
            active = self.active(cell)
            if expected_epoch != active["epoch"]:
                raise ValueError("stale rollback epoch")
            known = self.db.execute("SELECT 1 FROM lineage WHERE cell=? AND model=?",
                                    (cell, target_identity)).fetchone()
            if known is None:
                raise ValueError("rollback target outside cell lineage")
            self._model(target_identity)
            epoch = active["epoch"]+1
            self.db.execute("UPDATE cells SET epoch=?,model=? WHERE id=?", (epoch, target_identity, cell))
            self.db.execute("INSERT INTO lineage VALUES(?,?,?,?)", (cell, epoch, target_identity, "rollback"))
        return epoch

    def revoke(self, identity):
        """Explicitly stop even old leases; rollback alone only changes future leases."""
        with self.transaction():
            self.db.execute("UPDATE models SET revoked=1 WHERE id=?", (identity,))

    def finish(self, session):
        with self.transaction():
            self._session(session)
            self.db.execute("UPDATE sessions SET closed=1 WHERE id=?", (session,))
