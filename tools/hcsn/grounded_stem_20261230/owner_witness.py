"""One external acknowledgement frontier. Isolated Python 3, standard library only."""
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

MAX_OBS = 2**52 - 2
LIMIT = 2*MAX_OBS + 1
DOMAIN = "clock-external-witness/1"
BASE = {"op", "identity", "session"}
KEYS = ("attempt", "seq", "kind", "request")
FIELDS = KEYS + ("state", "receipt")
SCHEMA = (
    "CREATE TABLE frontier (id INTEGER PRIMARY KEY CHECK (id=1), profile TEXT NOT NULL, "
    "session TEXT NOT NULL, n INTEGER NOT NULL, root TEXT NOT NULL, pending TEXT NOT NULL, seal TEXT NOT NULL)",
    "CREATE TABLE book (attempt INTEGER PRIMARY KEY, seq INTEGER NOT NULL, kind TEXT NOT NULL, "
    "request TEXT NOT NULL, state TEXT, receipt TEXT, seal TEXT NOT NULL)",
)


class Refusal(Exception):
    pass


def require(value, code="corrupt"):
    if not value:
        raise Refusal(code)


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def sha(text):
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def tag(*fields):
    return sha(encode(fields))


def seed(identity, session):
    return tag("clock-owner-span/1", identity, sha(session))


def extend(root, row):
    return tag("append/1", root, *(row[k] for k in FIELDS[1:]))


def digest(x):
    return type(x) is str and re.fullmatch("[0-9a-f]{64}", x) is not None


def valid_scope(identity, session):
    return (digest(identity) and type(session) is str and session.isascii()
            and 1 <= len(session) <= 128 and "\x00" not in session)


def valid_event(m, code):
    require(type(m["attempt"]) is int and type(m["seq"]) is int, code)
    require(1 <= m["attempt"] <= LIMIT and m["seq"] == m["attempt"]-1,
            "attempt" if code == "malformed" else code)
    require(m["kind"] in ("forecast", "observe", "terminal") and digest(m["request"]), code)


def validate(m):
    require(type(m) is dict and BASE <= set(m) and valid_scope(m["identity"], m["session"]), "malformed")
    op = m["op"]
    require(op in ("init", "status", "begin", "commit"), "malformed")
    keys = BASE.copy()
    if op in ("begin", "commit"):
        keys.update(KEYS if op == "begin" else FIELDS)
        if "fault" in m:
            keys.add("fault")
            require(m["fault"] in ("before", "after"), "malformed")
    require(set(m) == keys, "malformed")
    if op in ("begin", "commit"):
        valid_event(m, "malformed")
        if op == "commit":
            require(digest(m["state"]) and digest(m["receipt"]), "malformed")


def legal(n, kind):
    return (kind == "observe" if n % 2 else
            kind == "terminal" or (kind == "forecast" and n < LIMIT-1))


def key(m):
    return {k: m[k] for k in KEYS}


def frontier(profile, session, n, root, pending):
    fields = (profile, session, n, root, encode(pending))
    return fields + (tag(DOMAIN, "frontier", *fields),)


def entry(profile, session, row):
    fields = tuple(row.get(k) for k in FIELDS)
    return fields + (tag(DOMAIN, "event", profile, session, *fields),)


def load(db, profile, session):
    meta = db.execute("SELECT * FROM frontier").fetchall()
    require(len(meta) == 1 and len(meta[0]) == 7 and meta[0][0] == 1)
    stored = meta[0][1:]
    require(valid_scope(*stored[:2]) and type(stored[2]) is int and digest(stored[3]))
    require(stored[-1] == tag(DOMAIN, "frontier", *stored[:-1]))
    require(stored[:2] == (profile, session), "scope")
    rows, n, root, pending, closed = [], 0, seed(profile, session), None, False
    for data in db.execute("SELECT * FROM book ORDER BY attempt"):
        require(len(data) == 7 and not closed and pending is None)
        row = dict(zip(FIELDS, data[:6]))
        valid_event(row, "corrupt")
        require(row["seq"] == n and legal(n, row["kind"]))
        require(entry(profile, session, row) == data)
        if row["state"] is None:
            require(row["receipt"] is None)
            pending = key(row)
        else:
            require(digest(row["state"]) and digest(row["receipt"]))
            root, n, closed = extend(root, row), n+1, row["kind"] == "terminal"
        rows.append(row)
    require(frontier(profile, session, n, root, pending) == stored)
    return rows, n, root, pending, closed


def decide(m, rows, n, pending, closed, fresh):
    op = m["op"]
    if op == "init":
        return "created" if fresh else "exists"
    if op == "status":
        return "status"
    i = m["seq"]
    require(i <= n, "attempt")
    if i < n:
        require(all(rows[i][k] == m[k] for k in (FIELDS if op == "commit" else KEYS)), "conflict")
        return "committed_repeat"
    require(not closed, "closed")
    if pending is not None:
        require(key(m) == pending, "conflict")
        return "committed" if op == "commit" else "pending_repeat"
    require(op == "begin", "unpaired")
    require(legal(n, m["kind"]), "phase")
    return "begun"


def exchange(path, msg):
    """Return one dict. Faults intentionally exit this process at an SQL boundary."""
    db = None
    try:
        validate(msg)
        path = Path(path).absolute()
        profile, session = msg["identity"], msg["session"]
        fresh = False
        if msg["op"] == "init":
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(fd)
                fresh = True
            except FileExistsError:
                pass
        require(path.is_file() and not path.is_symlink(), "missing")
        db = sqlite3.connect(path.as_uri()+"?mode=rw", uri=True, timeout=15, isolation_level=None)
        db.execute("PRAGMA synchronous=FULL")
        require(db.execute("PRAGMA synchronous").fetchone() == (2,), "storage")
        require(db.execute("PRAGMA journal_mode").fetchone() == ("delete",), "storage")
        db.execute("BEGIN IMMEDIATE")
        if fresh:
            for statement in SCHEMA:
                db.execute(statement)
            initial = frontier(profile, session, 0, seed(profile, session), None)
            db.execute("INSERT INTO frontier VALUES(1,?,?,?,?,?,?)", initial)
        rows, n, root, pending, closed = load(db, profile, session)
        code = decide(msg, rows, n, pending, closed, fresh)
        if code in ("begun", "committed"):
            if code == "begun":
                pending = key(msg)
                db.execute("INSERT INTO book VALUES(?,?,?,?,?,?,?)", entry(profile, session, pending))
            else:
                row = entry(profile, session, msg)
                cursor = db.execute("UPDATE book SET state=?,receipt=?,seal=? "
                                    "WHERE attempt=? AND state IS NULL AND receipt IS NULL", row[4:]+row[:1])
                require(cursor.rowcount == 1)
                n, root, pending = n+1, extend(root, msg), None
            state = frontier(profile, session, n, root, pending)
            require(db.execute("UPDATE frontier SET n=?,root=?,pending=?,seal=? WHERE id=1",
                               state[2:]).rowcount == 1)
            if msg.get("fault") == "before":
                os._exit(71)
        db.execute("COMMIT")
        if code in ("begun", "committed") and msg.get("fault") == "after":
            os._exit(72)
        return dict(ok=True, code=code, n=n, root=root, pending=pending)
    except Refusal as exc:
        return dict(ok=False, code=str(exc))
    except sqlite3.Error as exc:
        num = (getattr(exc, "sqlite_errorcode", 0) or 0) & 255
        code = "busy" if num in (5, 6) else "corrupt" if num in (1, 11, 19, 26) else "storage"
        return dict(ok=False, code=code)
    except (OSError, ValueError, TypeError):
        return dict(ok=False, code="storage")
    finally:
        if db is not None:
            db.close()  # Uncommitted proposals roll back.


def unique(pairs):
    d = dict(pairs)
    require(len(d) == len(pairs), "malformed")
    return d


def run(path):
    try:
        raw = sys.stdin.buffer.read(4097)
        require(len(raw) <= 4096 and b"\n" not in raw.removesuffix(b"\n"), "malformed")
        m = json.loads(raw.decode("ascii"), object_pairs_hook=unique)
        answer = exchange(path, m)
    except (ValueError, Refusal, RecursionError):
        answer = dict(ok=False, code="malformed")
    print(encode(answer), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 -IB owner_witness.py NEW_OR_EXISTING_DB")
    run(sys.argv[1])
