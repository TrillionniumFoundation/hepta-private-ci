"""Local SQLite publication barrier. All callers use the same serialization lock."""
import base64
from contextlib import contextmanager, ExitStack
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
from time import perf_counter_ns

NODES = ("local0", "local1", "local2", "local3", "model")
EXIT = 73


def canonical(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False)


def key(request):
    return sha256(canonical(request).encode()).hexdigest()


def require(test, message):
    if not test:
        raise PermissionError(message)


def crash(point, active):
    if point == active:
        os._exit(EXIT)


@contextmanager
def connect(root, name, create=False):
    path = root/(name+".db")
    if create:
        require(not path.exists(), "refuse overwrite")
    conn = sqlite3.connect(path.resolve().as_uri()+("?mode=rwc" if create else "?mode=rw"),
                           uri=True, isolation_level=None)
    try:
        conn.execute("PRAGMA synchronous=FULL")
        require(conn.execute("PRAGMA journal_mode=DELETE").fetchone()[0] == "delete", "journal unavailable")
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction(conn):
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        conn.rollback()
        raise
    else:
        conn.commit()


def admin(conn):
    (data,) = conn.execute("SELECT value FROM meta WHERE id=1").fetchone()
    return json.loads(data)


def put(conn, metadata):
    conn.execute("INSERT OR REPLACE INTO meta VALUES(1,?)", (canonical(metadata),))


def setup(conn):
    conn.execute("CREATE TABLE meta(id INTEGER PRIMARY KEY CHECK(id=1),value TEXT NOT NULL)")


def fingerprint(conn, node, metric):
    h = sha256()
    queries = ["SELECT value FROM meta WHERE id=1"]
    if node != "model":
        queries.append("SELECT * FROM projection ORDER BY task,ordinal")
    else:
        queries += ["SELECT * FROM basis", "SELECT * FROM packet ORDER BY task,actor",
                    "SELECT * FROM head"]
    for sql in queries:
        h.update(sql.encode())
        for row in conn.execute(sql):
            for column in row:
                if isinstance(column, bytes):
                    raw = column
                    if node != "model":
                        metric["scanned"] += 1
                else:
                    raw = canonical(column).encode()
                h.update(len(raw).to_bytes(8, "little"))
                h.update(raw)
    return h.hexdigest()


def position(conn, digest, current, pending):
    node = admin(conn)
    if current == digest:
        return "old"
    if (pending and node["claim"] == pending["id"] and node["previous"] == digest
            and node["version"] == pending["version"]+1):
        return "committed"
    raise PermissionError("unexpected local state")


def validate(dbs, record, counts):
    task = record["pending"]
    positions, digests = {}, {}
    for name in NODES:
        digest = fingerprint(dbs[name], name, counts)
        expected = record["digests"][name]
        local = task if task and name in ("model", "local"+str(task["owner"])) else None
        positions[name] = position(dbs[name], expected, digest, local)
        digests[name] = digest
    if task and positions["model"] == "committed":
        require(positions["local"+str(task["owner"])] == "committed", "source rollback")
    return positions, digests


def prepare(gate, dbs, state, request, actor, fault):
    require(type(request) is dict and set(request) == {
        "id", "owner", "task", "ordinal", "version", "basis", "bits"}, "malformed event")
    require(all(type(request[p]) is int for p in ("owner", "task", "ordinal", "version", "bits"))
            and isinstance(request["id"], str) and 1 <= len(request["id"]) <= 64
            and actor == request["owner"] and type(actor) is int and actor in range(4),
            "unauthorized caller")
    existing = gate.execute("SELECT digest,version FROM receipt WHERE event=?", (request["id"],)).fetchone()
    if existing:
        require(existing[0] == key(request), "event conflict")
        return existing[1]
    require(request["basis"] == state["basis"] and request["bits"] == state["bits"]
            and request["version"] == state["version"], "outdated request")
    if state["pending"]:
        require(request == state["pending"], "different change pending")
        return None
    node = dbs["local"+str(actor)]
    row = node.execute("SELECT 1 FROM projection WHERE task=? AND ordinal=?",
                       (request["task"], request["ordinal"])).fetchone()
    require(row is not None, "unknown local record")
    count = node.execute("SELECT count(*) FROM projection WHERE task=?", (request["task"],)).fetchone()[0]
    require(count >= 9, "insufficient remaining support")
    state["pending"] = request
    with transaction(gate):
        put(gate, state)
        crash(1, fault)
    crash(2, fault)
    return None


def complete(gate, dbs, state, positions, digests, metrics, fault):
    task = state["pending"]
    actor, target, ordinal = task["owner"], task["task"], task["ordinal"]
    name = "local"+str(actor)
    member = dbs[name]
    central = dbs["model"]
    version = state["version"]+1
    mark = dict(version=version, claim=task["id"])
    if positions[name] == "old":
        with transaction(member):
            deleted = member.execute("DELETE FROM projection WHERE task=? AND ordinal=?", (target, ordinal))
            require(deleted.rowcount == 1, "missing local target")
            put(member, dict(mark, previous=digests[name]))
            crash(3, fault)
        crash(4, fault)
        digests[name] = fingerprint(member, name, metrics)
    require(member.execute("SELECT 1 FROM projection WHERE task=? AND ordinal=?",
                           (target, ordinal)).fetchone() is None, "uncommitted erasure")
    if positions["model"] == "old":
        from . import model
        with transaction(central):
            n, domain = central.execute(
                "SELECT n,substr(body,1,1) FROM packet WHERE task=? AND actor=?", (target, actor)).fetchone()
            keep = [a for a, in member.execute("SELECT body FROM projection WHERE task=? ORDER BY ordinal",
                                                (target,))]
            require(len(keep) == n-1 and len(keep) >= 8, "ambiguous membership")
            geometry = central.execute("SELECT * FROM basis").fetchone()
            packet = model.compress(geometry, keep, state["bits"], domain[0])
            metrics.update(decoded=len(keep), regenerated=len(packet))
            central.execute("UPDATE packet SET n=?,body=? WHERE task=? AND actor=?",
                            (len(keep), packet, target, actor))
            digest, head = model.refit(central)
            central.execute("UPDATE head SET digest=?,model=?", (digest, head))
            put(central, dict(mark, previous=digests["model"]))
            crash(5, fault)
        crash(6, fault)
        digests["model"] = fingerprint(central, "model", metrics)
    with transaction(gate):
        gate.execute("INSERT INTO receipt VALUES(?,?,?)", (task["id"], key(task), version))
        state.update(pending=None, digests=digests, version=version)
        put(gate, state)
        crash(7, fault)
    crash(8, fault)
    return dict(status="published", version=version)


def session(root, job):
    start = perf_counter_ns()
    metrics = dict(scanned=0, decoded=0, regenerated=0)
    fault = job.get("fault", 0)
    with (root/"writer.lock").open("rb") as lock, ExitStack() as stack:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        gate = stack.enter_context(connect(root, "gate"))
        state = admin(gate)
        operation = job["operation"]
        if operation == "read":
            require(not state["pending"], "pending publication")
            require(job["version"] == state["version"] and job["basis"] == state["basis"],
                    "wrong publication")
        dbs = {name: stack.enter_context(connect(root, name)) for name in NODES}
        positions, digests = validate(dbs, state, metrics)
        if operation == "read":
            model = dbs["model"]
            require(admin(model)["version"] == state["version"], "model version mismatch")
            digest, weights = model.execute("SELECT * FROM head").fetchone()
            result = dict(status="ready", version=state["version"], digest=digest,
                          head=base64.b64encode(weights).decode())
        elif operation in ("submit", "recover"):
            old = None
            if operation == "submit":
                old = prepare(gate, dbs, state, job["request"], job["actor"], fault)
            if old is not None:
                result = dict(status="duplicate", version=old)
            elif state["pending"] is None:
                result = dict(status="idle", version=state["version"])
            else:
                result = complete(gate, dbs, state, positions, digests, metrics, fault)
        else:
            raise PermissionError("unsupported operation")
    result.update(metrics, internal_ms=(perf_counter_ns()-start)/1e6)
    return result


if __name__ == "__main__":
    try:
        output = session(Path(sys.argv[1]), json.load(sys.stdin))
    except (PermissionError, sqlite3.DatabaseError, FileNotFoundError, KeyError, TypeError, ValueError):
        output = dict(status="blocked")
    print(canonical(output))
