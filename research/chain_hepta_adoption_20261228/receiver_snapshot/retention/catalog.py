"""Two-generation local payload retention with append-only request receipts."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pack(plan):
    return json.dumps(plan, sort_keys=True, separators=(",", ":"))


def identity(plan):
    return sha(pack(plan).encode())


def connect(path, create=False):
    path = Path(path).resolve()
    if create:
        with path.open("xb"):
            pass
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, isolation_level=None)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        if create:
            db.execute("PRAGMA page_size=4096")
            db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        check(db.execute("PRAGMA journal_mode").fetchone() == ("wal",), "WAL")
        check(db.execute("PRAGMA synchronous").fetchone() == (2,), "FULL")
        check(db.execute("PRAGMA foreign_keys").fetchone() == (1,), "foreign keys")
        if create:
            db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE history(
                    generation INTEGER PRIMARY KEY,
                    request TEXT NOT NULL UNIQUE,
                    plan TEXT NOT NULL
                );
                CREATE TABLE frames(
                    plan TEXT PRIMARY KEY,
                    body TEXT NOT NULL
                );
                CREATE TABLE content(
                    digest TEXT PRIMARY KEY,
                    data BLOB NOT NULL
                );
                CREATE TABLE refs(
                    plan TEXT NOT NULL REFERENCES frames(plan) ON DELETE CASCADE,
                    slot INTEGER NOT NULL,
                    digest TEXT NOT NULL REFERENCES content(digest),
                    PRIMARY KEY(plan, slot)
                );
                CREATE INDEX shared ON refs(digest);
                COMMIT;
            """)
        return db
    except BaseException:
        db.close()
        raise


@contextmanager
def transaction(db, write=False):
    # Join the caller's read snapshot, including a writer's before-commit view.
    if not write and db.in_transaction:
        yield
        return
    db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def layout(plan):
    parts = plan["parts"]
    check(len(parts) == 6, "six members")
    cursor = 0
    for i, part in enumerate(parts):
        check(part["index"] == i and part["offset"] == cursor and
              type(part["length"]) is int and part["length"] > 0, "ordered members")
        cursor += part["length"]
    check(cursor == plan["size"], "complete coverage")
    return parts


def materialize(db, plan, group=None):
    parts = layout(plan)
    check(group is None or group in (0, 1, 2), "pair")
    first, stop = (0, 6) if group is None else (2 * group, 2 * group + 2)
    rows = db.execute("""
        SELECT r.slot, r.digest, c.data FROM refs AS r
        JOIN content AS c ON c.digest=r.digest
        WHERE r.plan=? AND r.slot>=? AND r.slot<? ORDER BY r.slot
    """, (identity(plan), first, stop))
    chunks = []
    for slot, pin, chunk in rows:
        check(slot == first + len(chunks), "slot")
        item = parts[slot]
        check(len(chunk) == item["length"] and pin == item["sha256"] == sha(chunk), "member read")
        chunks.append(chunk)
    check(len(chunks) == stop - first, "all selected members")
    raw = b"".join(chunks)
    if group is None:
        check(len(raw) == plan["size"] and sha(raw) == plan["frame"], "assembled frame")
    return raw


def read(db, group=None, rollback=False):
    with transaction(db):
        head = db.execute("""
            SELECT generation, plan FROM history ORDER BY generation DESC LIMIT 1 OFFSET ?
        """, (int(bool(rollback)),)).fetchone()
        check(head is not None, "retained generation")
        generation, key = head
        body, = db.execute("SELECT body FROM frames WHERE plan=?", (key,)).fetchone()
        plan = json.loads(body)
        check(identity(plan) == key, "retained plan")
        return generation, key, materialize(db, plan, group)


def publish(db, previous, plan, request, raw=None, before_commit=None):
    """Install supplied bytes or reselect a retained plan. A replay reads its old receipt."""
    body = pack(plan)
    plan = json.loads(body)
    key = sha(body.encode())
    with transaction(db, write=True):
        prior = db.execute("SELECT generation,plan FROM history WHERE request=?", (request,)).fetchone()
        if prior:
            check(prior == (previous + 1, key), "request and transition")
            return prior[0], False
        tip, = db.execute("SELECT COALESCE(MAX(generation),0) FROM history").fetchone()
        check(tip == previous, "previous generation")
        existing = db.execute("SELECT body FROM frames WHERE plan=?", (key,)).fetchone()
        if existing is None:
            parts = layout(plan)
            check(raw is not None and len(raw) == plan["size"] and sha(raw) == plan["frame"],
                  "complete bytes needed for a new or retired plan")
            db.execute("INSERT INTO frames VALUES(?,?)", (key, body))
            for item in parts:
                offset, length = item["offset"], item["length"]
                chunk = raw[offset:offset + length]
                pin = item["sha256"]
                check(len(chunk) == length and sha(chunk) == pin, "member input")
                db.execute("INSERT INTO content VALUES(?,?) ON CONFLICT(digest) DO NOTHING", (pin, chunk))
                db.execute("INSERT INTO refs VALUES(?,?,?)", (key, item["index"], pin))
        else:
            check(existing == (body,), "retained metadata")
        material = materialize(db, plan)
        if raw is not None:
            check(material == raw, "stored byte equality")
        generation = tip + 1
        db.execute("INSERT INTO history VALUES(?,?,?)", (generation, request, key))
        # The old snapshot, if any, stays alive through SQLite's reader end mark.
        db.execute("""
            DELETE FROM frames WHERE plan NOT IN (
                SELECT plan FROM history ORDER BY generation DESC LIMIT 2
            )
        """)
        db.execute("DELETE FROM content WHERE NOT EXISTS (SELECT 1 FROM refs WHERE refs.digest=content.digest)")
        if before_commit is not None:
            before_commit()
        return generation, True


def stats(db):
    """Measure quiescent logical counts and file lengths, including local allocated blocks."""
    result = {}
    with transaction(db):
        for table in ("history", "frames", "refs", "content"):
            result[table] = db.execute("SELECT count(*) FROM " + table).fetchone()[0]
        result["payload_bytes"] = db.execute("SELECT COALESCE(sum(length(data)),0) FROM content").fetchone()[0]
        for name in ("page_size", "page_count", "freelist_count"):
            result[name] = db.execute("PRAGMA " + name).fetchone()[0]
        filename = db.execute("PRAGMA database_list").fetchone()[2]
    for label, suffix in (("db", ""), ("wal", "-wal"), ("shm", "-shm")):
        try:
            s = Path(filename + suffix).stat()
            result[label + "_bytes"] = s.st_size
            result[label + "_allocated"] = s.st_blocks * 512
        except FileNotFoundError:
            result[label + "_bytes"] = result[label + "_allocated"] = 0
    return result


def reclaim(db):
    """Run only after all readers and other writers have quiesced."""
    check(not db.in_transaction, "connection outside a transaction")
    for phase in ("before", "after"):
        if phase == "after":
            db.execute("VACUUM")
        state = db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        check(state == (0, 0, 0), "checkpoint " + phase)
    return stats(db)
