"""Fixed, already committed, model-independent observations only.

All producers and the live eligibility register are inside one trusted host.
Does not accept outside deltas, offer suggestions or rebase a stale update.
"""
from contextlib import closing
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
import sqlite3
from threading import Lock

import numpy as np

from host import Controller, LEARN
from host.controller import _copy_event, _seconds, _time
from prefix import encoded, root
import stream_owner as stream
from stream_owner import opaque, require


@dataclass(frozen=True)
class Evidence:
    source_id: str
    unit: str
    episode_digest: str
    policy_root: str
    platform_suggested: bool
    model_selected: bool
    model_acted: bool
    model_stopped: bool
    model_scored: bool
    model_chose_to_keep: bool


@dataclass(frozen=True)
class Request:
    domain: str
    source_id: str
    unit: str
    _token: str = field(repr=False)

    @property
    def learn_id(self):
        return opaque(self._token)


def request(domain, source, group, trial, learn):
    require(domain in stream.DOMAINS and type(trial) is int and 0 <= trial < 4, "fixed unit")
    opaque(learn)
    return Request(domain, opaque(source), root([domain, opaque(group), trial]), learn)


def _structured(domain, events, success):
    require(type(success) is bool, "explicit terminal outcome")
    n = 0
    for n, event in enumerate(events, 1):
        require(n <= 511, "episode bound")
        yield _copy_event(event, domain)
    require(n > 0, "empty episode")
    yield dict(kind="end", seq=n, success=success)


def commitment(domain, events, *, success):
    """For the external preregistering host. A digest by itself proves no provenance."""
    digest = sha256()
    for item in _structured(domain, events, success):
        digest.update(encoded(item) + b"\n")
    return digest.hexdigest()


_RULES = (
    "CREATE TRIGGER passive_new BEFORE INSERT ON grants WHEN NEW.purpose!='local-fit-v1' "
    "BEGIN SELECT RAISE(ABORT,'passive purpose only'); END",
    "CREATE TRIGGER passive_change BEFORE UPDATE OF purpose ON grants "
    "BEGIN SELECT RAISE(ABORT,'immutable passive purpose'); END",
    "CREATE TRIGGER passive_only BEFORE INSERT ON seen WHEN host_batch_connection()!=1 "
    "BEGIN SELECT RAISE(ABORT,'passive batch only'); END",
)


def _check_database(db):
    rules = {sql for sql, in db.execute("SELECT sql FROM sqlite_master WHERE type='trigger'")}
    require(rules == set(_RULES) and not db.execute(
        "SELECT 1 FROM grants WHERE purpose!=?", (stream.FIT,)).fetchone(), "passive database required")


class Passive:
    """Dedicated local database with LEARN grants only. No general host migration."""

    def __init__(self, path, domain, lookup, *, create=False, clock=_seconds):
        self.domain, self._lookup = domain, lookup
        self._reader = Path(path).absolute().as_uri() + "?mode=ro"
        if not create:
            # Reject a general host database before any clock or expiry sweep.
            with closing(sqlite3.connect(self._reader, uri=True, isolation_level=None)) as reader:
                _check_database(reader)
        self._local = Controller(path, domain, create=create, clock=clock)
        try:
            self._local._store.db.create_function("host_batch_connection", 0, lambda: 1)
            with self._local._transaction():
                store = self._local._store
                if create:
                    require(not store.db.execute("SELECT 1 FROM grants").fetchone()
                            and not store.db.execute("SELECT 1 FROM seen").fetchone()
                            and store._read()[1] == 0, "new empty owner required")
                    for sql in _RULES:
                        store.db.execute(sql)
                self._check()
        except BaseException:
            self.close()
            raise

    def _check(self):
        _check_database(self._local._store.db)

    def close(self):
        self._local.close()

    def grant(self, source, *, until, approved=False):
        return self._local.grant(source, LEARN, until=until, approved=approved)

    def withdraw(self, source):
        return self._local.withdraw(source)

    def _authorize(self, item):
        require(type(item) is Request and item.domain == self.domain, "request type or domain")
        for value in (item.source_id, item.unit, item.learn_id):
            opaque(value)
        self._local._authorize(item.source_id, item.learn_id, LEARN)
        proof = self._lookup(item.source_id, item.unit)
        require(type(proof) is Evidence and proof.source_id == item.source_id
                and proof.unit == item.unit, "missing or mismatched eligibility")
        opaque(proof.episode_digest)
        opaque(proof.policy_root)
        require(all(flag is False for flag in (proof.platform_suggested, proof.model_selected,
                                               proof.model_acted, proof.model_stopped,
                                               proof.model_scored, proof.model_chose_to_keep)),
                "not an independent fixed observation")
        return proof

    def begin(self, items):
        require(type(items) is tuple and 1 <= len(items) <= 4, "batch size")
        with self._local._transaction():
            self._check()
            proofs = tuple(self._authorize(item) for item in items)
            require(len({item.unit for item in items}) == len(items), "repeated unit in batch")
            base = self._local._store._read()[-1]
        return _Batch(self, base, items, proofs)


class _Batch:
    def __init__(self, owner, base, items, proofs):
        self._owner, self._base, self._items, self._proofs = owner, base, items, proofs
        self._claimed, self._parts, self._lock = set(), {}, Lock()
        self._latest = 0

    def collect(self, index, events, *, success):
        """One producer per slot. Compute only the original integer moments."""
        require(type(index) is int and 0 <= index < len(self._items), "slot")
        with self._lock:
            require(index not in self._claimed, "slot already claimed")
            self._claimed.add(index)
        domain = self._owner.domain
        with closing(sqlite3.connect(self._owner._reader, uri=True, isolation_level=None)) as reader:
            checked = self._checked_events(reader, index, events)
            fingerprint, stats = stream.accumulate(domain, _structured(domain, checked, success))
        require(fingerprint == self._proofs[index].episode_digest, "fixed episode differs")
        packed = None if stats is None else stats.astype("<u2").tobytes()
        with self._lock:
            self._parts[index] = packed
        return 0 if packed is None else len(packed)

    def _checked_events(self, reader, index, events):
        item = self._items[index]
        now, iterator = 0, None
        while True:
            rows = reader.execute(
                "SELECT l.until,t.last,s.checksum FROM leases l JOIN grants g ON g.id=l.id "
                "CROSS JOIN host_time t CROSS JOIN state s WHERE l.id=? AND l.source=? "
                "AND l.purpose=? AND g.purpose=?",
                (item.learn_id, item.source_id, LEARN, stream.FIT)).fetchall()
            if len(rows) != 1:
                raise PermissionError("missing active learning permission")
            until, high_water, version = rows[0]
            current = _time(self._owner._local._clock())
            require(current >= max(now, high_water) and current < until, "clock or expiry")
            now = current
            with self._lock:
                self._latest = max(self._latest, current)
            require(version == self._base, "stale batch")
            require(self._owner._lookup(item.source_id, item.unit) == self._proofs[index],
                    "eligibility changed")
            if iterator is None:
                iterator = iter(events)
            try:
                yield next(iterator)
            except StopIteration:
                return

    def _recheck(self):
        self._owner._check()
        current = tuple(self._owner._authorize(item) for item in self._items)
        require(current == self._proofs, "eligibility changed")

    def commit(self):
        """Use the controller thread. Every fresh record succeeds or none do."""
        with self._lock:
            require(len(self._parts) == len(self._items), "incomplete batch")
            parts = tuple(self._parts[i] for i in range(len(self._items)))
        store = self._owner._local._store
        with self._owner._local._transaction() as now:
            require(now >= self._latest, "clock moved backwards after collection")
            self._recheck()
            instance, revision, total, version = store._read()
            decisions, fresh, by_source = [], [], {}
            for item, proof, packed in zip(self._items, self._proofs, parts, strict=True):
                prior = store.db.execute("SELECT owner,fingerprint FROM seen WHERE unit=?",
                                         (item.unit,)).fetchone()
                if prior is not None:
                    require(prior == (item.learn_id, proof.episode_digest),
                            "conflicting or withdrawn unit")
                    decisions.append("duplicate")
                    continue
                fresh.append((item.unit, item.learn_id, proof.episode_digest))
                if packed is None:
                    decisions.append("failed")
                    continue
                if item.learn_id not in by_source:
                    by_source[item.learn_id] = np.zeros(store.shape, dtype=np.int64)
                by_source[item.learn_id] += np.frombuffer(packed, dtype="<u2").reshape(store.shape)
                decisions.append("learned")
            if fresh:
                require(version == self._base, "stale batch")
                count = store.db.execute("SELECT count(*) FROM seen").fetchone()[0]
                require(count + len(fresh) <= 65_536, "group cap")
                store.db.executemany("INSERT INTO seen VALUES (?,?,?)", fresh)
            if by_source:
                for key, delta in by_source.items():
                    part, = store.db.execute("SELECT contribution FROM grants WHERE id=?", (key,)).fetchone()
                    updated = np.frombuffer(part, dtype="<u2").reshape(store.shape) + delta
                    require(updated.max() <= stream.MAX_ROWS, "per-source cap")
                    store.db.execute("UPDATE grants SET contribution=? WHERE id=?",
                                     (updated.astype("<u2").tobytes(), key))
                    total += delta
                store._replace(instance, revision, total)
                store._read()
            self._recheck()
        return tuple(decisions)
