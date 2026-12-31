"""Durable local owner for a frozen ClockOrgan; no device authority or model edits.

Sequence numbers identify events, not observations: forecast 0, observe 1,
forecast 2, observe 3, ... . A terminal query occupies the next event number.
"""
from contextlib import contextmanager
from pathlib import Path
import sqlite3

import numpy as np

from ..clock_organ_20261230.model import ClockOrgan
from .codec import (METHODS, MAX_OBSERVATIONS, canonical, identity, integer,
                    parse, restore, sha, snapshot)


class ClockOwner:
    """Every operation reloads the complete frontier while holding the SQLite lock.

    WAL/FULL durability relies on SQLite and filesystem guarantees. Stored hashes
    catch inconsistency, not whole-database rollback or hostile joint rewrites.
    """

    def __init__(self, path, *, create=False, protocol_commit=None):
        self.path = Path(path).resolve()
        if create:
            with self.path.open("xb"):
                pass
        elif not self.path.is_file():
            raise FileNotFoundError(self.path)
        self.db = sqlite3.connect(self.path.as_uri()+"?mode=rw", uri=True,
                                  timeout=15, isolation_level=None)
        try:
            self.db.execute("PRAGMA foreign_keys=ON")
            mode = self.db.execute("PRAGMA journal_mode=WAL").fetchone()[0]
            self.db.execute("PRAGMA synchronous=FULL")
            if mode != "wal" or self.db.execute("PRAGMA synchronous").fetchone()[0] != 2:
                raise ValueError("WAL/FULL unavailable for this database")
            if create:
                if protocol_commit is None:
                    raise ValueError("create requires an owner protocol reference")
                bound = identity(ClockOrgan(), protocol_commit)
                self._identity_text = canonical(bound)
                with self.transaction():
                    for statement in (
                        "CREATE TABLE metadata(id INTEGER PRIMARY KEY CHECK(id=1), identity TEXT NOT NULL, identity_sha TEXT NOT NULL)",
                        "CREATE TABLE sessions(id TEXT PRIMARY KEY, revision INTEGER NOT NULL CHECK(revision>=0), state TEXT NOT NULL, state_sha TEXT NOT NULL)",
                        "CREATE TABLE events(session TEXT NOT NULL REFERENCES sessions(id), seq INTEGER NOT NULL CHECK(seq>=0), kind TEXT NOT NULL CHECK(kind IN ('forecast','observe','terminal')), request_sha TEXT NOT NULL, input BLOB NOT NULL, receipt TEXT NOT NULL, receipt_sha TEXT NOT NULL, state_sha TEXT NOT NULL, PRIMARY KEY(session,seq))"):
                        self.db.execute(statement)
                    self.db.execute("INSERT INTO metadata VALUES(1,?,?)",
                                    (self._identity_text, sha(self._identity_text.encode())))
            else:
                row = self.db.execute("SELECT identity,identity_sha FROM metadata WHERE id=1").fetchone()
                if row is None or sha(row[0].encode()) != row[1]:
                    raise ValueError("database identity payload mismatch")
                bound = parse(row[0])
                if protocol_commit is not None and bound["owner_protocol_commit"] != protocol_commit:
                    raise ValueError("owner protocol commit mismatch")
                expected = identity(ClockOrgan(), bound["owner_protocol_commit"])
                if canonical(expected) != row[0]:
                    raise ValueError("current code/model/runtime does not own this database")
                self._identity_text = row[0]
            self._identity_sha = sha(self._identity_text.encode())
        except BaseException:
            self.db.close()
            raise

    @property
    def identity(self):
        return parse(self._identity_text)

    @contextmanager
    def transaction(self):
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

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()

    @staticmethod
    def _session_name(value):
        if type(value) is not str or not value or len(value) > 128 or "\x00" in value:
            raise ValueError("nonempty bounded session name required")
        return value

    def create_session(self, name):
        self._session_name(name)
        organ = ClockOrgan()
        raw = canonical(snapshot(organ, self.identity, {method: 0. for method in METHODS}))
        restore(parse(raw), self.identity)
        with self.transaction():
            meta = self.db.execute("SELECT identity,identity_sha FROM metadata WHERE id=1").fetchone()
            if meta != (self._identity_text, self._identity_sha):
                raise ValueError("database identity changed during ownership")
            self.db.execute("INSERT INTO sessions VALUES(?,0,?,?)", (name, raw, sha(raw.encode())))
        return self.snapshot(name)

    def _load(self, name):
        self._session_name(name)
        meta = self.db.execute("SELECT identity,identity_sha FROM metadata WHERE id=1").fetchone()
        if meta != (self._identity_text, self._identity_sha):
            raise ValueError("database identity changed during ownership")
        row = self.db.execute("SELECT revision,state,state_sha FROM sessions WHERE id=?", (name,)).fetchone()
        if row is None:
            raise KeyError(name)
        revision, raw, state_sha = row
        if sha(raw.encode()) != state_sha:
            raise ValueError("checkpoint checksum mismatch")
        organ, losses = restore(parse(raw), self.identity)
        expected = 2*organ.observations+int(organ.pending is not None)+int(organ.closed)
        if revision != expected:
            raise ValueError("event revision and full-state frontier differ")
        count, largest = self.db.execute("SELECT count(*),max(seq) FROM events WHERE session=?", (name,)).fetchone()
        if count != revision or (revision and largest != revision-1):
            raise ValueError("event sequence has a gap or extra event")
        if revision:
            last = self.db.execute("SELECT state_sha FROM events WHERE session=? AND seq=?", (name, revision-1)).fetchone()
            if last is None or last[0] != state_sha:
                raise ValueError("event and checkpoint were not committed together")
        return revision, organ, losses, raw, state_sha

    def snapshot(self, name):
        with self.transaction():
            revision, organ, losses, raw, state_sha = self._load(name)
            return dict(revision=revision, state_sha256=state_sha, checkpoint=parse(raw))

    @staticmethod
    def _input(inputs):
        if np.iscomplexobj(inputs):
            raise ValueError("real observation required before conversion")
        original = np.asarray(inputs)
        if original.dtype.kind not in "fiu":
            raise ValueError("numeric observation dtype required")
        value = np.array(original, dtype="<f8", order="C", copy=True)
        if (value.shape != (32,) or not np.isfinite(value).all() or np.max(abs(value)) > 1
                or value[0] not in (-1., 1.)):
            raise ValueError("observed numeric32 event required")
        return value

    def _before_commit(self, kind, sequence):
        """No-op instrumentation seam; tests may kill their own child process here."""

    def _event(self, name, sequence, kind, inputs=None):
        integer(sequence, 2*MAX_OBSERVATIONS+1)
        x = self._input(inputs) if kind == "observe" else None
        raw_input = b"" if x is None else x.tobytes()
        request = sha(canonical(dict(kind=kind, sequence=sequence, shape=None if x is None else [32],
                                     dtype=None if x is None else "<f8")).encode()+b"\x00"+raw_input)
        with self.transaction():
            revision, organ, losses, old_raw, old_sha = self._load(name)
            previous = self.db.execute(
                "SELECT kind,request_sha,input,receipt,receipt_sha FROM events WHERE session=? AND seq=?",
                (name, sequence)).fetchone()
            if previous is not None:
                if previous[:3] != (kind, request, raw_input):
                    raise ValueError("event sequence already used with another kind or input")
                if sha(previous[3].encode()) != previous[4]:
                    raise ValueError("saved receipt checksum mismatch")
                return parse(previous[3])
            if sequence != revision:
                raise ValueError("event must use the next committed sequence number")
            if kind == "forecast":
                if organ.observations >= MAX_OBSERVATIONS:
                    raise ValueError("counter limit permits terminal query, not another forecast")
                payload = organ.predict()
            elif kind == "observe":
                if organ.observations >= MAX_OBSERVATIONS:
                    raise ValueError("bounded observation counter exhausted")
                payload = organ.observe(x)
                if set(payload["losses"]) != set(METHODS):
                    raise ValueError("frozen method loss contract changed")
                losses = {method: losses[method]+payload["losses"][method] for method in METHODS}
            elif kind == "terminal":
                payload = organ.terminal_query()
            else:
                raise ValueError("unknown event kind")
            next_raw = canonical(snapshot(organ, self.identity, losses))
            restore(parse(next_raw), self.identity)
            next_sha = sha(next_raw.encode())
            receipt = dict(session=name, sequence=sequence, kind=kind, revision=revision+1,
                owner_identity_sha256=self._identity_sha, request_sha256=request,
                state_sha256=next_sha, result=payload, cumulative_losses=losses)
            encoded = canonical(receipt)
            self.db.execute("INSERT INTO events VALUES(?,?,?,?,?,?,?,?)",
                (name, sequence, kind, request, raw_input, encoded, sha(encoded.encode()), next_sha))
            changed = self.db.execute(
                "UPDATE sessions SET revision=?,state=?,state_sha=? WHERE id=? AND revision=? AND state_sha=?",
                (revision+1, next_raw, next_sha, name, revision, old_sha)).rowcount
            if changed != 1:
                raise RuntimeError("checkpoint compare-and-swap failed")
            self._before_commit(kind, sequence)
        return parse(encoded)  # Every new receipt is published after transaction COMMIT.

    def forecast(self, name, sequence):
        return self._event(name, sequence, "forecast")

    def observe(self, name, sequence, inputs):
        return self._event(name, sequence, "observe", inputs)

    def terminal(self, name, sequence):
        return self._event(name, sequence, "terminal")
