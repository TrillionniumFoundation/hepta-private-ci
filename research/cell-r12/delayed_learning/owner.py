"""Research owner for causal full-information statistics; no model promotion API."""
import hashlib
import json
import sqlite3

from native import LIMIT


def packed(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True)


def digest(value):
    return hashlib.sha256(packed(value).encode()).hexdigest()


def require(condition):
    if not condition:
        raise ValueError("invalid scope, generation, clock, event or credit")


def validate_parent(parent, scope, generation):
    if parent is not None:
        value = {k: v for k, v in parent.items() if k != "digest"}
        require(parent.get("digest") == digest(value) and parent.get("scope") == scope)
        require(parent.get("generation") == generation - 1)
        require(parent.get("selection_authority") is False)
        require(len(parent["scores"]) == 6 and all(type(x) is int and 0 <= x <= LIMIT
                                                   for x in parent["scores"]))


class Owner:
    def __init__(self, operations, scope, generation, path=":memory:", parent=None):
        require(isinstance(scope, str) and 0 < len(scope) <= 512)
        require(type(generation) is int and 1 <= generation < 2**31)
        validate_parent(parent, scope, generation)
        self.operations, self.scope, self.generation = operations, scope, generation
        self.db = sqlite3.connect(path, timeout=20, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS head(id INTEGER PRIMARY KEY CHECK(id=1),
                scope TEXT, generation INTEGER, clock INTEGER,
                last_tick INTEGER, scores TEXT, initial TEXT, parent TEXT);
            CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, tick INTEGER UNIQUE,
                votes TEXT, selected INTEGER, before_digest TEXT);
            CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY, label INTEGER,
                arrived INTEGER, late INTEGER);
            CREATE TABLE IF NOT EXISTS revoked(id TEXT PRIMARY KEY, arrived INTEGER);
        """)
        initial = [0] * 6 if parent is None else parent["scores"]
        parent_id = "" if parent is None else parent["digest"]
        require(len(initial) == 6 and all(type(x) is int and 0 <= x <= LIMIT for x in initial))
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("SELECT scope,generation,initial,parent FROM head").fetchall()
            if not rows:
                db.execute("INSERT INTO head VALUES(1,?,?,0,0,?,?,?)",
                           (scope, generation, packed(initial), packed(initial), parent_id))
            else:
                require(rows == [(scope, generation, packed(initial), parent_id)])

    def scores(self):
        return json.loads(self.db.execute("SELECT scores FROM head").fetchone()[0])

    def issue(self, scope, generation, event_id, tick, votes):
        require(scope == self.scope and type(generation) is int and generation == self.generation)
        require(type(tick) is int and 1 <= tick < 2**31)
        require(isinstance(event_id, str) and 0 < len(event_id) <= 256)
        require(len(votes) == 6 and all(type(x) is int and x in (0, 1) for x in votes))
        encoded = packed(list(votes))
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT tick,votes,selected FROM events WHERE id=?",
                             (event_id,)).fetchone()
            if old is not None:
                require(old[:2] == (tick, encoded))
                return votes[old[2]], False
            clock, previous, scores = db.execute("SELECT clock,last_tick,scores FROM head").fetchone()
            require(tick > previous and tick >= clock)
            values = json.loads(scores)
            selected = self.operations.choose(values)
            db.execute("INSERT INTO events VALUES(?,?,?,?,?)",
                       (event_id, tick, encoded, selected, digest(values)))
            db.execute("UPDATE head SET clock=?,last_tick=?", (tick, tick))
            return votes[selected], True

    def receive(self, scope, generation, event_id, now, label):
        require(scope == self.scope and type(generation) is int and generation == self.generation)
        require(type(now) is int and 0 < now < 2**31 and type(label) is int and label in (0, 1))
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            event = db.execute("SELECT tick,votes FROM events WHERE id=?", (event_id,)).fetchone()
            require(event is not None and now >= event[0])
            if db.execute("SELECT 1 FROM revoked WHERE id=?", (event_id,)).fetchone():
                return "revoked"
            old = db.execute("SELECT label FROM receipts WHERE id=?", (event_id,)).fetchone()
            if old is not None:
                return "duplicate" if old[0] == label else "conflict"
            clock, encoded = db.execute("SELECT clock,scores FROM head").fetchone()
            require(now >= clock)
            updated = [self.operations.add(score, vote, label)
                       for score, vote in zip(json.loads(encoded), json.loads(event[1]), strict=True)]
            late = int(now - event[0] >= 32)
            db.execute("INSERT INTO receipts VALUES(?,?,?,?)", (event_id, label, now, late))
            db.execute("UPDATE head SET clock=?,scores=?", (now, packed(updated)))
            return "late" if late else "applied"

    def _rebuild(self, seed):
        scores = list(seed)
        rows = self.db.execute("""SELECT e.id,e.votes,r.label,r.arrived
            FROM events e JOIN receipts r ON e.id=r.id
            WHERE NOT EXISTS(SELECT 1 FROM revoked v WHERE v.id=e.id) ORDER BY e.tick""").fetchall()
        for _, votes, label, _ in rows:
            scores = [self.operations.add(x, v, label)
                      for x, v in zip(scores, json.loads(votes), strict=True)]
        return scores, digest(rows)

    def revoke(self, event_id, now):
        """Remove a source from local statistics; committed action history is immutable."""
        require(type(now) is int and 0 < now < 2**31)
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            require(db.execute("SELECT 1 FROM events WHERE id=?", (event_id,)).fetchone() is not None)
            clock, initial = db.execute("SELECT clock,initial FROM head").fetchone()
            require(now >= clock)
            db.execute("INSERT OR IGNORE INTO revoked VALUES(?,?)", (event_id, now))
            scores, _ = self._rebuild(json.loads(initial))
            db.execute("UPDATE head SET clock=?,scores=?", (now, packed(scores)))

    def snapshot(self, parent=None):
        """Return a rebuilt candidate. Supplying a new parent never changes live state."""
        validate_parent(parent, self.scope, self.generation)
        with self.db as db:
            db.execute("BEGIN")
            initial, prior = db.execute("SELECT initial,parent FROM head").fetchone()
            seed = json.loads(initial) if parent is None else parent["scores"]
            parent_id = prior if parent is None else parent["digest"]
            scores, dataset = self._rebuild(seed)
        value = dict(scope=self.scope, generation=self.generation, scores=scores,
                     source_digest=dataset, parent=parent_id, selection_authority=False)
        return dict(value, digest=digest(value))

    def close(self):
        self.db.close()
