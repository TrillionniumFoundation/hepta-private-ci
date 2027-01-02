"""Numeric belief leases reuse the existing SQLite owner and adoption contract.

Cells have independent identities and leases in one transactional database.
This adapter does not provide distributed consensus or external tool rights.
"""
from dataclasses import dataclass
import hashlib
import io
import json
from pathlib import Path
import platform
import sqlite3
import sys
import zipfile

import numpy as np

from ..leased_stem_20261230 import owner as leased
from ..numeric_belief_20261231 import model as numeric
from ..regime_belief_20261231 import model as regime

MODEL_CODECS = {numeric.SCHEMA: numeric.Belief, regime.SCHEMA: regime.RegimeBelief}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


RUNTIME_PROFILE = dict(python=platform.python_version(), numpy=np.__version__,
                       sqlite=sqlite3.sqlite_version, machine=platform.machine(),
                       byteorder=sys.byteorder)
OWNER_RUNTIME_ID = sha(canonical(RUNTIME_PROFILE) + Path(__file__).read_bytes()
                       + Path(leased.__file__).read_bytes())
SCHEMA = "hepta.persistent-numeric-belief.v1"


@dataclass(frozen=True)
class BoundBelief:
    """Bind the numeric model to the owner's typed state and runtime contract."""
    model: numeric.Belief | regime.RegimeBelief

    def __post_init__(self):
        if type(self.model) not in (numeric.Belief, regime.RegimeBelief):
            raise ValueError("explicit numeric or regime Belief codec required")

    def __getattr__(self, name):
        return getattr(self.model, name)

    @property
    def core_id(self):
        return sha(canonical([SCHEMA, self.identity, self.runtime_id, OWNER_RUNTIME_ID]))

    @property
    def runtime_id(self):
        return numeric.RUNTIME_ID if type(self.model) is numeric.Belief else regime.RUNTIME_ID

    def validate_state(self, state):
        self.model.validate(state)


class BeliefOwner(leased.Owner):
    """Typed scalar-observation adapter; all writes use inherited transactions.

    Existing leases remain pinned across adoption/rollback. Every weight change
    requires genesis or complete observation replay for a new lease. Evaluators
    are trusted application components, not authenticated independent witnesses.
    """

    def __init__(self, path, *, retention_tolerance=2e-6):
        super().__init__(path, retention_tolerance=retention_tolerance)
        self.db.execute("""CREATE TABLE IF NOT EXISTS belief_origins(
            session TEXT PRIMARY KEY REFERENCES sessions(id),
            anchor TEXT NOT NULL, receipt TEXT NOT NULL)""")

    def _put_model(self, model):
        bound = model if isinstance(model, BoundBelief) else BoundBelief(model)
        super()._put_model(bound)

    def _model(self, identity):
        row = self.db.execute("SELECT core,payload,payload_sha,revoked FROM models WHERE id=?",
                              (identity,)).fetchone()
        if row is None or row[3]:
            raise ValueError("unknown or revoked model")
        if sha(row[1]) != row[2]:
            raise ValueError("model bytes changed")
        cached = self.cache.get(identity)
        bound = cached[2] if cached is not None and cached[:2] == (row[2], row[0]) else None
        if bound is None:
            with zipfile.ZipFile(io.BytesIO(row[1])) as archive:
                infos = archive.infolist()
                if (sum(item.file_size for item in infos) > 1048576
                        or len({item.filename for item in infos}) != len(infos)):
                    raise ValueError("bounded nonduplicate model archive required")
            with np.load(io.BytesIO(row[1]), allow_pickle=False) as archive:
                schema = json.loads(archive["metadata"].tobytes())["schema"]
            codec = MODEL_CODECS.get(schema)
            if codec is None:
                raise ValueError("unknown belief codec")
            bound = BoundBelief(codec.loads(row[1]))
        if bound.identity != identity or bound.core_id != row[0]:
            raise ValueError("model/runtime identity mismatch")
        self.cache[identity] = (row[2], row[0], bound)
        return bound

    def _frontier_commit(self, session, cursor):
        row = self.db.execute("SELECT start_cursor,cursor,cell,epoch,model FROM sessions WHERE id=?",
                              (session,)).fetchone()
        if row is None or not row[0] <= cursor <= row[1]:
            raise ValueError("invalid event frontier")
        if cursor == row[0]:
            origin = self.db.execute("SELECT anchor,receipt FROM belief_origins WHERE session=?",
                                     (session,)).fetchone()
            if origin is None or sha(origin[1].encode()) != origin[0]:
                raise ValueError("invalid origin receipt")
            receipt = json.loads(origin[1])
            if ((receipt["session"], receipt["cell"], receipt["epoch"], receipt["model"],
                 receipt["cursor"], receipt["owner_runtime"])
                    != (session, row[2], row[3], row[4], cursor, OWNER_RUNTIME_ID)):
                raise ValueError("origin scope identity mismatch")
            return origin[0]
        event = self.db.execute("SELECT input_sha,result,input,elapsed FROM events WHERE session=? AND seq=?",
                                (session, cursor-1)).fetchone()
        if event is None:
            raise ValueError("event prefix incomplete")
        result = json.loads(event[1])
        observation = json.loads(event[2])
        if (type(observation) is not int or observation not in (-1, 1)
                or event[2] != canonical(observation) or event[3] != 1.0
                or event[0] != sha(event[2]) or result["input_sha"] != event[0]):
            raise ValueError("event input/receipt identity mismatch")
        commit = result.pop("commit")
        if (sha(canonical(result)) != commit
                or (result["session"], result["cell"], result["epoch"], result["model"],
                    result["sequence"], result["owner_runtime"])
                != (session, row[2], row[3], row[4], cursor-1, OWNER_RUNTIME_ID)):
            raise ValueError("event receipt identity mismatch")
        return commit

    def _create_session(self, session, cell, epoch, model, state, origin=None, replay_origin=None):
        bound = self._model(model)
        bound.validate_state(state)
        raw = bound.checkpoint(state)
        start = state.cursor if origin is not None else 0
        if origin is None and state.cursor != 0:
            raise ValueError("fresh lease must start at genesis")
        receipt = dict(schema=SCHEMA, kind="lease", cell=cell, session=session,
            epoch=epoch, model=model, runtime=bound.runtime_id, owner_runtime=OWNER_RUNTIME_ID,
            cursor=state.cursor, state_sha=sha(raw), parent_session=origin,
            parent_commit=None if origin is None else self._frontier_commit(origin, start),
            replay_source=None if replay_origin is None else dict(session=replay_origin[0],
                cursor=replay_origin[1], commit=self._frontier_commit(*replay_origin)))
        encoded = canonical(receipt).decode()
        self.db.execute("""INSERT INTO sessions(id,cell,epoch,model,cursor,state,state_sha,
            parent_session,start_cursor) VALUES(?,?,?,?,?,?,?,?,?)""",
            (session, cell, epoch, model, state.cursor, raw, sha(raw), origin, start))
        self.db.execute("INSERT INTO belief_origins VALUES(?,?,?)", (session, sha(encoded.encode()), encoded))

    def _session(self, session):
        row = self.db.execute("""SELECT cell,epoch,model,cursor,state,state_sha,closed
            FROM sessions WHERE id=?""", (session,)).fetchone()
        if row is None or row[6]:
            raise ValueError("unknown or closed episode")
        if sha(row[4]) != row[5]:
            raise ValueError("state bytes changed")
        model = self._model(row[2])
        state = model.restore(row[4])
        if state.cursor != row[3]:
            raise ValueError("state/event cursor mismatch")
        self._frontier_commit(session, state.cursor)
        start = self.db.execute("SELECT start_cursor FROM sessions WHERE id=?", (session,)).fetchone()[0]
        if state.cursor == start:
            encoded = self.db.execute("SELECT receipt FROM belief_origins WHERE session=?", (session,)).fetchone()[0]
        else:
            encoded = self.db.execute("SELECT result FROM events WHERE session=? AND seq=?",
                                      (session, state.cursor-1)).fetchone()[0]
        receipt = json.loads(encoded)
        if (receipt["state_sha"] != row[5] or receipt["model"] != model.identity
                or receipt["session"] != session or receipt["cell"] != row[0]
                or receipt["epoch"] != row[1] or receipt["runtime"] != model.runtime_id
                or receipt["owner_runtime"] != OWNER_RUNTIME_ID):
            raise ValueError("state/receipt identity mismatch")
        return row, model, state

    def _apply(self, session, sequence, observation, row, model, state):
        updated, evidence = model.step(observation, state)
        raw = model.checkpoint(updated)
        payload = canonical(observation)
        result = dict(schema=SCHEMA, kind="observation", session=session, cell=row[0],
            sequence=sequence, epoch=row[1], model=model.identity, runtime=model.runtime_id,
            owner_runtime=OWNER_RUNTIME_ID, input_sha=sha(payload), state_sha=sha(raw),
            previous=self._frontier_commit(session, sequence), values=model.outputs(updated).tolist(),
            evidence=evidence)
        result["commit"] = sha(canonical(result))
        self.db.execute("INSERT INTO events VALUES(?,?,?,?,?,?)",
            (session, sequence, sha(payload), canonical(result).decode(), payload, 1.0))
        self.db.execute("UPDATE sessions SET cursor=?,state=?,state_sha=? WHERE id=?",
                        (updated.cursor, raw, sha(raw), session))
        return result, updated

    def step(self, session, sequence, observation):
        if (type(sequence) is not int or sequence < 0
                or type(observation) is not int or observation not in (-1, 1)):
            raise ValueError("valid sequence and scalar integer observation required")
        request = sha(canonical(observation))
        with self.transaction():
            row, model, state = self._session(session)
            old = self.db.execute("SELECT input_sha,result FROM events WHERE session=? AND seq=?",
                                  (session, sequence)).fetchone()
            if old:
                if old[0] != request:
                    raise ValueError("same event index with different input")
                self._frontier_commit(session, sequence+1)
                return json.loads(old[1])
            if sequence != state.cursor:
                raise ValueError("out-of-order event")
            return self._apply(session, sequence, observation, row, model, state)[0]

    def _timeline(self, session, until, depth=0):
        if depth > 64 or until > 100000:
            raise ValueError("prefix replay budget exceeded")
        row = self.db.execute("SELECT parent_session,start_cursor,cursor FROM sessions WHERE id=?",
                              (session,)).fetchone()
        if row is None or not row[1] <= until <= row[2]:
            raise ValueError("invalid replay frontier")
        self._frontier_commit(session, row[1])
        origin = json.loads(self.db.execute("SELECT receipt FROM belief_origins WHERE session=?",
                                           (session,)).fetchone()[0])
        if row[0] is None:
            result = []
        else:
            if origin["parent_commit"] != self._frontier_commit(row[0], row[1]):
                raise ValueError("ancestral frontier identity mismatch")
            result = self._timeline(row[0], row[1], depth+1)
        events = self.db.execute("""SELECT seq,input_sha,input,elapsed,result FROM events
            WHERE session=? AND seq>=? AND seq<? ORDER BY seq""", (session, row[1], until)).fetchall()
        if [e[0] for e in events] != list(range(row[1], until)):
            raise ValueError("event prefix incomplete")
        previous = self._frontier_commit(session, row[1])
        for sequence, expected, raw, elapsed, encoded in events:
            observation = json.loads(raw)
            event = json.loads(encoded)
            if (type(observation) is not int or observation not in (-1, 1)
                    or expected != sha(raw) or raw != canonical(observation) or elapsed != 1.0
                    or event["input_sha"] != expected or event["previous"] != previous):
                raise ValueError("replay event input/chain identity mismatch")
            previous = self._frontier_commit(session, sequence+1)
            result.append(observation)
        return result

    def replay_with_active(self, source_session, new_session):
        """Recompute observations, including exact ancestral prefixes, atomically."""
        with self.transaction():
            old_row, _, old_state = self._session(source_session)
            timeline = self._timeline(source_session, old_state.cursor)
            active = self.active(old_row[0])
            model = self._model(active["model"])
            state = model.initial()
            self._create_session(new_session, old_row[0], active["epoch"], model.identity, state,
                                 replay_origin=(source_session, old_state.cursor))
            row = (old_row[0], active["epoch"])
            for sequence, observation in enumerate(timeline):
                _, state = self._apply(new_session, sequence, observation, row, model, state)
            return dict(model=model.identity, epoch=active["epoch"], replayed_events=state.cursor,
                        commit=self._frontier_commit(new_session, state.cursor))

    def snapshot(self, session):
        with self.transaction():
            row, model, state = self._session(session)
            return dict(cell=row[0], epoch=row[1], model=model.identity, cursor=state.cursor,
                        runtime=model.runtime_id, owner_runtime=OWNER_RUNTIME_ID,
                        commit=self._frontier_commit(session, state.cursor)), state
