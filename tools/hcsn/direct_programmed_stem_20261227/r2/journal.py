"""Atomic local state and exact request replay for directly authored HCSN skills.

Scope is a namespace, not authentication. SQLite owns atomic publication.
Record hashes bind bytes and detect corruption; they do not authenticate a DB
owner. The store has no authority to perform external actions.
"""

import hashlib
import json
from pathlib import Path
import sqlite3

SCHEMA = "hepta.hcsn.skill-journal.v1"
MAX_JSON_BYTES = 1_048_576
MAX_REVISION = 65_535


def canonical(value):
    text = json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)
    if len(text.encode("utf-8")) > MAX_JSON_BYTES:
        raise ValueError("bounded JSON payload exceeded")
    return text


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def scope_key(scope):
    if (type(scope) is not dict or set(scope) != {"principal", "run", "cell"}
            or any(type(v) is not str or not 1 <= len(v) <= 256 for v in scope.values())):
        raise ValueError("scope requires bounded principal, run and cell strings")
    return canonical(scope)


def counter(value, name, minimum=0):
    if type(value) is not int or not minimum <= value <= MAX_REVISION:
        raise ValueError(f"invalid {name}")
    return value


def identity(value):
    if (type(value) is not str or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)):
        raise ValueError("model_identity must be a lowercase SHA256")
    return value


class Journal:
    """A local SQLite connection; each accepted mutation has one durable row."""

    def __init__(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path, timeout=15, isolation_level=None)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys=ON")
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA synchronous=FULL")
        version = self.connection.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, 1):
            self.close()
            raise ValueError("unsupported local journal version")
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                scope TEXT PRIMARY KEY, revision INTEGER NOT NULL,
                generation INTEGER NOT NULL, state_json TEXT NOT NULL,
                head_digest TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS events (
                scope TEXT NOT NULL, revision INTEGER NOT NULL,
                request_id TEXT NOT NULL, request_digest TEXT NOT NULL,
                record_json TEXT NOT NULL, record_digest TEXT NOT NULL,
                PRIMARY KEY(scope, revision), UNIQUE(scope, request_id)
            );
            PRAGMA user_version=1;
        """)

    def close(self):
        self.connection.close()

    def _record(self, row):
        value = json.loads(row["record_json"])
        if (digest(value) != row["record_digest"] or value["schema"] != SCHEMA
                or digest(value["request"]) != row["request_digest"]
                or value["request_id"] != row["request_id"]
                or value["revision"] != row["revision"]
                or scope_key(value["scope"]) != row["scope"]):
            raise ValueError("journal record integrity mismatch")
        return value

    def _current(self, key):
        row = self.connection.execute("SELECT * FROM sessions WHERE scope=?", (key,)).fetchone()
        if row is None:
            return None
        event = self.connection.execute(
            "SELECT * FROM events WHERE scope=? AND revision=?", (key, row["revision"])).fetchone()
        if event is None:
            raise ValueError("session head lacks a committed event")
        record = self._record(event)
        state = json.loads(row["state_json"])
        if (record["state"] != state or event["record_digest"] != row["head_digest"]
                or state["generation"] != row["generation"]):
            raise ValueError("session and event head differ")
        return dict(revision=row["revision"], generation=row["generation"],
                    state=state, head_digest=row["head_digest"])

    def read(self, scope):
        key = scope_key(scope)
        self.connection.execute("BEGIN")
        try:
            answer = self._current(key)
            self.connection.execute("COMMIT")
        except BaseException:
            if self.connection.in_transaction:
                self.connection.execute("ROLLBACK")
            raise
        if answer is None:
            raise KeyError("unknown session scope")
        return answer

    def snapshot_at(self, scope, revision):
        key = scope_key(scope)
        counter(revision, "historical revision")
        row = self.connection.execute(
            "SELECT * FROM events WHERE scope=? AND revision=?", (key, revision)).fetchone()
        if row is None:
            raise KeyError("unknown historical revision")
        return self._record(row)["state"]

    def transact(self, scope, request_id, expected_revision, expected_generation,
                 request, transition):
        """Publish transition output once; identical retries replay the old output."""
        key = scope_key(scope)
        frozen_scope = json.loads(key)
        if type(request_id) is not str or not 1 <= len(request_id) <= 256:
            raise ValueError("request_id must be a bounded nonempty string")
        counter(expected_revision, "expected_revision", minimum=-1)
        counter(expected_generation, "expected_generation", minimum=1)
        frozen_request = json.loads(canonical(dict(payload=request,
            expected_revision=expected_revision, expected_generation=expected_generation)))
        request_digest = digest(frozen_request)
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            previous_request = self.connection.execute(
                "SELECT * FROM events WHERE scope=? AND request_id=?",
                (key, request_id)).fetchone()
            if previous_request is not None:
                record = self._record(previous_request)
                if previous_request["request_digest"] != request_digest:
                    raise ValueError("request_id reused for a different request")
                self.connection.execute("COMMIT")
                return record["response"]
            current = self._current(key)
            if current is None:
                if expected_revision != -1 or expected_generation != 1:
                    raise ValueError("new sessions require revision -1 and generation 1")
                revision, previous_digest, state = 0, None, None
            else:
                if (current["revision"] != expected_revision
                        or current["generation"] != expected_generation):
                    raise ValueError("stale session revision or generation")
                revision = counter(expected_revision + 1, "next revision")
                previous_digest = current["head_digest"]
                state = json.loads(canonical(current["state"]))
            candidate, outputs = transition(state)
            candidate = json.loads(canonical(candidate))
            outputs = json.loads(canonical(outputs))
            if type(candidate) is not dict or type(outputs) is not dict:
                raise ValueError("transition must return JSON state and output objects")
            generation = counter(candidate.get("generation"), "next generation", minimum=1)
            model_identity = identity(candidate.get("model_identity"))
            if current is None:
                if generation != 1:
                    raise ValueError("initial publication generation must be one")
            elif generation not in (expected_generation, expected_generation + 1):
                raise ValueError("generation must stay fixed or advance by one")
            elif generation == expected_generation and model_identity != current["state"]["model_identity"]:
                raise ValueError("model change requires a new generation")
            reserved = {"ok", "revision", "generation", "model_identity", "scope", "request_id"}
            if set(outputs) & reserved:
                raise ValueError("transition output shadows journal bindings")
            response = dict(ok=True, revision=revision, generation=generation,
                            model_identity=model_identity, scope=frozen_scope,
                            request_id=request_id, **outputs)
            record = dict(schema=SCHEMA, scope=frozen_scope, revision=revision,
                          previous_digest=previous_digest, request_id=request_id,
                          request=frozen_request, state=candidate, response=response)
            record_json, record_digest = canonical(record), digest(record)
            self.connection.execute(
                "INSERT INTO events VALUES(?,?,?,?,?,?)",
                (key, revision, request_id, request_digest, record_json, record_digest))
            self.connection.execute(
                "INSERT INTO sessions VALUES(?,?,?,?,?) ON CONFLICT(scope) DO UPDATE SET "
                "revision=excluded.revision,generation=excluded.generation,"
                "state_json=excluded.state_json,head_digest=excluded.head_digest",
                (key, revision, generation, canonical(candidate), record_digest))
            self.connection.execute("COMMIT")
            return response
        except BaseException:
            if self.connection.in_transaction:
                self.connection.execute("ROLLBACK")
            raise

    def audit(self, scope):
        key, previous = scope_key(scope), None
        self.connection.execute("BEGIN")
        try:
            rows = self.connection.execute(
                "SELECT * FROM events WHERE scope=? ORDER BY revision", (key,)).fetchall()
            for revision, row in enumerate(rows):
                record = self._record(row)
                if record["revision"] != revision or record["previous_digest"] != previous:
                    raise ValueError("journal continuity mismatch")
                previous = row["record_digest"]
            current = self._current(key)
            if current is None or len(rows) != current["revision"] + 1 or previous != current["head_digest"]:
                raise ValueError("journal head mismatch")
            self.connection.execute("COMMIT")
            return dict(schema=SCHEMA, committed_events=len(rows),
                        revision=current["revision"], generation=current["generation"],
                        head_digest=previous, complete=True)
        except BaseException:
            if self.connection.in_transaction:
                self.connection.execute("ROLLBACK")
            raise
