"""Narrow, same-controller opt-in integration for the two local simulation domains."""
from contextlib import contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import secrets
import stat
import time

import numpy as np

from prefix import ACTIONS, CUES, DOMAINS, Prefix, encoded, root
import stream_owner as stream
from stream_owner import opaque, require


LEARN = "host-local-learn-v1"
SHADOW = "host-local-shadow-v1"
PURPOSES = {LEARN: stream.FIT, SHADOW: stream.CHECK}


def _seconds():
    return int(time.time())


def _time(value):
    require(type(value) is int and 0 <= value < 2**63, "integer Unix seconds required")
    return value


class _Store(stream.Owner):
    # Plain stream_owner access must not silently skip the lease policy.
    def _digest(self, instance, revision, blob):
        return root(["host-leased-store-v1", super()._digest(instance, revision, blob)])


@dataclass(frozen=True)
class Suggestion:
    """Label for display or comparison only. No arguments or execution callback."""
    label: str
    after_seq: int
    version: str


class Controller:
    """Trusted local owner. Never pass this object or its database to an agent."""

    def __init__(self, path, domain, *, create=False, clock=_seconds):
        path = Path(path).absolute()
        require(type(create) is bool and domain in DOMAINS, "controller configuration")
        if os.name == "posix":
            parent = path.parent.lstat()
            require(stat.S_ISDIR(parent.st_mode) and parent.st_uid == os.geteuid()
                    and stat.S_IMODE(parent.st_mode) == 0o700, "private directory required")
        if create:
            os.close(os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600))
        meta = path.lstat()
        require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1, "private regular file required")
        if os.name == "posix":
            require(meta.st_uid == os.geteuid() and stat.S_IMODE(meta.st_mode) == 0o600,
                    "private file required")
        if not create:
            require(meta.st_size > 0, "missing controller state")
        self._clock, self._store = clock, _Store(path, domain)
        db = self._store.db
        try:
            db.execute("PRAGMA synchronous=FULL")
            if create:
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute("CREATE TABLE host_time(last INTEGER NOT NULL)")
                    db.execute("INSERT INTO host_time VALUES (?)", (_time(clock()),))
                    db.execute("CREATE TABLE leases(id TEXT PRIMARY KEY, source TEXT NOT NULL, "
                               "purpose TEXT NOT NULL, until INTEGER NOT NULL, UNIQUE(source,purpose))")
            with self._transaction():
                pass
        except BaseException:
            self.close()
            raise

    def close(self):
        self._store.close()

    def _remove(self, key):
        store = self._store
        row = store.db.execute("SELECT purpose, contribution FROM grants WHERE id=?", (key,)).fetchone()
        if row is None:
            return False
        if row[0] == stream.FIT:
            instance, revision, total, _ = store._read()
            delta = np.frombuffer(row[1], dtype="<u2").reshape(store.shape)
            store._replace(instance, revision, total - delta)
            store.db.execute("UPDATE seen SET owner=NULL, fingerprint=NULL WHERE owner=?", (key,))
        store.db.execute("DELETE FROM grants WHERE id=?", (key,))
        store.db.execute("DELETE FROM leases WHERE id=?", (key,))
        return True

    @contextmanager
    def _transaction(self):
        db = self._store.db
        with db:
            db.execute("BEGIN IMMEDIATE")
            now = _time(self._clock())
            [(last,)] = db.execute("SELECT last FROM host_time")
            require(now >= last, "clock moved backwards")
            grants = dict(db.execute("SELECT id,purpose FROM grants"))
            leases = db.execute("SELECT id,purpose,until FROM leases").fetchall()
            require(len(grants) == len(leases) and all(
                purpose in PURPOSES and grants.get(key) == PURPOSES[purpose]
                for key, purpose, _ in leases), "lease inventory")
            for key, _, until in leases:
                if _time(until) <= now:
                    self._remove(key)
            if last < now:
                db.execute("UPDATE host_time SET last=?", (now,))
            db.execute("SAVEPOINT operation")
            after = now
            try:
                yield now
                after = _time(self._clock())
                require(after >= now, "clock moved backwards")
                if after > now:
                    if db.execute("SELECT 1 FROM leases WHERE until<=?", (after,)).fetchone():
                        raise PermissionError("lease expired during callback")
                    db.execute("UPDATE host_time SET last=?", (after,))
            except BaseException:
                # Keep the initial expiry sweep even if this operation is rejected.
                db.execute("ROLLBACK TO operation")
                if after > now:
                    expired = db.execute("SELECT id FROM leases WHERE until<=?", (after,)).fetchall()
                    for key, in expired:
                        self._remove(key)
                    db.execute("UPDATE host_time SET last=?", (after,))
                db.commit()
                raise
            db.execute("RELEASE operation")

    def grant(self, source, purpose, *, until, approved=False):
        require(approved is True and purpose in PURPOSES, "explicit local permission required")
        source_id = opaque(source)
        store = self._store
        with self._transaction() as now:
            require(_time(until) > now, "expired permission")
            require(store.db.execute("SELECT count(*) FROM leases").fetchone()[0] < 128, "grant cap")
            token = secrets.token_hex(32)
            key = opaque(token)
            part = np.zeros(store.shape, dtype="<u2").tobytes() if purpose == LEARN else None
            store.db.execute("INSERT INTO grants VALUES (?,?,?)", (key, PURPOSES[purpose], part))
            store.db.execute("INSERT INTO leases VALUES (?,?,?,?)", (key, source_id, purpose, until))
        return token

    def revoke(self, token):
        with self._transaction():
            return self._remove(opaque(token))

    def withdraw(self, source):
        with self._transaction():
            keys = self._store.db.execute("SELECT id FROM leases WHERE source=?",
                                          (opaque(source),)).fetchall()
            return sum(self._remove(key) for key, in keys)

    def _authorize(self, source_id, key, purpose):
        if not self._store.db.execute("SELECT 1 FROM leases WHERE source=? AND id=? AND purpose=?",
                                      (source_id, key, purpose)).fetchone():
            raise PermissionError("source or purpose not authorized")

    def version(self, source, shadow):
        with self._transaction():
            self._authorize(opaque(source), opaque(shadow), SHADOW)
            return self._store._read()[-1]

    def start(self, source, group, trial, *, learn=None, shadow=None, expected=None):
        return _Session(self, source, group, trial, learn, shadow, expected)


def _copy_event(event, domain):
    require(type(event) is dict and len(event) <= 4 and all(type(k) is str for k in event),
            "event required")
    kind = event.get("kind")
    require(type(kind) is str and kind in ("user", "assistant", "tool")
            and set(event) == stream.FIELDS[kind] | {"kind", "seq"}
            and type(event["seq"]) is int and 0 <= event["seq"] < 511, "event schema")
    if kind == "user":
        cues = event["cues"]
        require(type(cues) is list and len(cues) <= len(CUES)
                and all(type(c) is str and c in CUES for c in cues)
                and sorted(set(cues)) == cues, "local cues")
        return dict(event, cues=cues.copy())
    if kind == "assistant":
        require(type(event["action"]) is str and event["action"] in ACTIONS[domain]
                and type(event["parallel"]) is bool
                and not (event["parallel"] and event["action"] == "reply"), "action")
    return event.copy()


class _Session:
    """Ephemeral, bounded prefix. Replay the entire group after a process loss."""

    def __init__(self, controller, source, group, trial, learn, shadow, expected):
        require(type(trial) is int and 0 <= trial < 4, "trial")
        require(learn is not None or shadow is not None, "no requested purpose")
        self._host = controller
        self._source = opaque(source)
        self._learn = None if learn is None else opaque(learn)
        self._shadow = None if shadow is None else opaque(shadow)
        self._domain = controller._store.domain
        self._unit = root([self._domain, opaque(group), trial])
        self._prefix, self._events, self._last = Prefix(), [], None
        with controller._transaction():
            self._active()
            self._version = controller._store._read()[-1]
            require(expected is None or expected == self._version, "stale model")
            known = controller._store.db.execute("SELECT owner FROM seen WHERE unit=?",
                                                 (self._unit,)).fetchone()
            self._replay = known is not None
            require(not self._replay or (self._learn is not None and known == (self._learn,)),
                    "conflicting or withdrawn unit")

    def _active(self):
        require(self._events is not None, "closed episode")
        if self._learn is not None:
            self._host._authorize(self._source, self._learn, LEARN)
        if self._shadow is not None:
            self._host._authorize(self._source, self._shadow, SHADOW)

    def cancel(self):
        self._prefix = self._events = self._last = None

    def push(self, event):
        """Accept one sanitized callback. An identical retry of the last one is harmless."""
        try:
            with self._host._transaction():
                self._active()
                _, _, total, version = self._host._store._read()
                require(version == self._version, "stale model")
                item = _copy_event(event, self._domain)
                if self._events and item == self._events[-1]:
                    return self._last
                require(item["seq"] == len(self._events), "callback sequence")
                previous = self._events[-1]["kind"] if self._events else None
                kind = item["kind"]
                if kind == "user":
                    require(previous in (None, "assistant"), "user order")
                    self._prefix.observe_user(" ".join(item["cues"]))
                elif kind == "assistant":
                    require(previous in (None, "tool", "user"), "assistant order")
                    self._prefix.observe_action(ACTIONS[self._domain].index(item["action"]),
                                                item["parallel"])
                else:
                    require(previous in ("assistant", "tool") and self._prefix.last != 0, "tool order")
                self._events.append(item)
                self._last = None
                if self._shadow and not self._replay and kind != "assistant":
                    x = np.array((*self._prefix.before(kind), 1), dtype=np.int64)
                    if total[x[0], 64, 64] > 0:
                        weights = stream.heads(total)["after_" + kind]
                        # Match the native unique-maximum contract. An ambiguous prefix
                        # is still an observation; it authorizes no shadow suggestion.
                        scores = np.asarray(weights,dtype=np.int64) @ x
                        winners = np.flatnonzero(scores == scores.max())
                        if winners.size == 1:
                            label = ACTIONS[self._domain][int(winners[0])]
                            self._last = Suggestion(label, item["seq"], version)
                return self._last
        except BaseException:
            self.cancel()
            raise

    def finish(self, *, success):
        """Explicit terminal event. No fit grant means no episode materialization."""
        try:
            with self._host._transaction():
                self._active()
                require(type(success) is bool and self._events, "explicit terminal outcome")
                end = dict(kind="end", seq=len(self._events), success=success)
                fingerprint, delta = stream.accumulate(self._domain, (*self._events, end))
                store = self._host._store
                instance, revision, total, version = store._read()
                if self._learn is None:
                    require(version == self._version, "stale model")
                    return "observed"
                prior = store.db.execute("SELECT owner,fingerprint FROM seen WHERE unit=?",
                                         (self._unit,)).fetchone()
                if prior is not None:
                    require(prior == (self._learn, fingerprint), "conflicting or withdrawn unit")
                    return "duplicate"
                require(version == self._version, "stale model")
                require(store.db.execute("SELECT count(*) FROM seen").fetchone()[0] < 65536, "group cap")
                store.db.execute("INSERT INTO seen VALUES (?,?,?)", (self._unit, self._learn, fingerprint))
                if delta is None:
                    return "failed"
                part, = store.db.execute("SELECT contribution FROM grants WHERE id=?",
                                         (self._learn,)).fetchone()
                updated = np.frombuffer(part, dtype="<u2").reshape(store.shape) + delta
                store._replace(instance, revision, total + delta)
                store.db.execute("UPDATE grants SET contribution=? WHERE id=?",
                                 (updated.astype("<u2").tobytes(), self._learn))
                return "learned"
        finally:
            self.cancel()
