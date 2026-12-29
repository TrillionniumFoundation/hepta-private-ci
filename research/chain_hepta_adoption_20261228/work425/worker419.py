"""Child process. One SQLite connection and no access to the original response directory."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sqlite3
import sys

DIR = Path(__file__).resolve().parent
INDEX = "bddb70ffdff44a9ffc5355f1b41b71552a98a7f7e1520072c1b4dc8fdd32b785"
PINS = "8a0683c0d8085f00dbd28e442680469096e7feb736ee403e29926f853ad6abbb"
EMPTY = bytes(32)


def sha(b):
    return sha256(b).hexdigest()


def check(value, label):
    if not value:
        raise ValueError(label)


def component(name, label, expected):
    path = DIR/name
    check(sha(path.read_bytes()) == expected, name)
    return runpy.run_path(str(path))[label]


Reader = component("reader408.py", "Reader", "26b0528b560bd1003ce43ac921d56942700528bafe9ce16ba0f1fbb5f753cb2d")
Receiver = component("stripe412.py", "Receiver", "95fed0f50719885964493bbb2c373f80a9ab7f525cf0e425fdc97b5b762867d9")


def send(**value):
    print(json.dumps(value, sort_keys=True), flush=True)


def one(conn, sql):
    rows = conn.execute(sql).fetchall()
    check(len(rows) == 1, "exactly one row")
    return rows[0]


def schema(conn, data):
    conn.execute("CREATE TABLE meta(k INTEGER PRIMARY KEY CHECK(k=1), directory BLOB NOT NULL, pins BLOB NOT NULL)")
    conn.execute("CREATE TABLE parts(seq INTEGER NOT NULL, role TEXT NOT NULL, q BLOB NOT NULL, "
                 "r BLOB NOT NULL, PRIMARY KEY(seq,role))")
    conn.execute("CREATE TABLE history(seq INTEGER PRIMARY KEY, id BLOB NOT NULL, prev BLOB NOT NULL, "
                 "UNIQUE(seq,id))")
    conn.execute("CREATE TABLE head(k INTEGER PRIMARY KEY CHECK(k=1), seq INTEGER NOT NULL, id BLOB NOT NULL, "
                 "FOREIGN KEY(seq,id) REFERENCES history(seq,id))")
    for table in ("meta", "parts", "history"):
        for op in ("UPDATE", "DELETE"):
            conn.execute(f"CREATE TRIGGER fixed_{table}_{op} BEFORE {op} ON {table} BEGIN "
                         "SELECT RAISE(ABORT, 'append only'); END")
    conn.execute("INSERT INTO meta VALUES(1,?,?)", (b64decode(data["index"]), b64decode(data["pins"])))
    conn.execute("INSERT INTO history VALUES(0,?,?)", (EMPTY, EMPTY))
    conn.execute("INSERT INTO head VALUES(1,0,?)", (EMPTY,))


def snapshot(conn, candidate=False):
    check(conn.in_transaction, "single snapshot")
    seq, identity = one(conn, "SELECT seq,id FROM head WHERE k=1")
    table, raw = one(conn, "SELECT directory,pins FROM meta WHERE k=1")
    check(sha(raw) == PINS and sha(table) == INDEX, "independent descriptor pins")
    pins = json.loads(raw)
    hist = conn.execute("SELECT seq,id,prev FROM history ORDER BY seq").fetchall()
    check(len(hist) == seq+1 and hist[0] == (0,EMPTY,EMPTY) and hist[-1][1] == identity, "whole history")
    stop = seq + int(candidate)
    r = Receiver(table, INDEX)
    reader = Reader.from_receiver(r, pins["size"], pins["expected_sha256"], pins["pin"], pins["frame_sha256"])
    previous = EMPTY
    transcript = sha256()
    moments = []
    for i in range(1, stop+1):
        parts = conn.execute("SELECT role,q,r FROM parts WHERE seq=? ORDER BY role", (i,)).fetchall()
        check("".join(x[0] for x in parts) == ("ABC","AC","BC","AB")[i-1], "published parts")
        for role, q, v in parts:
            check(q[36:37] == role.encode(), "published role")
            r.accept(v, q)
            transcript.update(q)
            transcript.update(v)
        a = reader.switch(i)
        ref = pins["frames"][i-1]
        check(a.frame[69:101] == previous, "predecessor")
        check((a.sequence,a.micros) == (i,ref["micros"]), "sequence and time")
        check(sha(a.frame) == ref["checkpoint"] and a.frame[-32:].hex() == ref["checkpoint_id"], "frame")
        check(sha(a.hidden) == ref["hidden"] and sha(a.visible) == ref["visible"], "signed readouts")
        if i <= seq:
            check(hist[i] == (i,a.frame[-32:],previous), "published history link")
        previous = a.frame[-32:]
        for word in (a.frame, a.hidden, a.visible):
            transcript.update(word)
        moments.append(transcript.hexdigest())
    if stop == 4:
        check(reader.verify_all() == pins["expected_sha256"], "complete HRS1")
    return dict(seq=stop, id=previous.hex(), transcript=transcript.hexdigest(),
                frames=stop, transferred=r.ledger["wire_B"]), moments


def read_once(conn, candidate=False):
    conn.execute("BEGIN")
    snap, _ = snapshot(conn, candidate)
    conn.execute("COMMIT")
    return snap


def writer(conn, mode, step):
    if mode == "stage" and step == 1:
        check(one(conn, "PRAGMA journal_mode=WAL") == ("wal",), "WAL")
    conn.execute("PRAGMA synchronous=FULL")
    conn.execute("PRAGMA foreign_keys=ON")
    check(one(conn,"PRAGMA journal_mode") == ("wal",) and one(conn,"PRAGMA synchronous") == (2,), "durable mode")
    check(one(conn, "PRAGMA foreign_keys") == (1,), "FK enabled")
    if mode == "fold":
        before = read_once(conn)
        status = one(conn, "PRAGMA wal_checkpoint(TRUNCATE)")
        check(status == (0,0,0) and before == read_once(conn), "normal checkpoint")
        send(event="folded", view=before)
        return
    conn.execute("BEGIN IMMEDIATE")
    if mode == "stage":
        data = json.loads(input())
        if step == 1:
            schema(conn, data)
        for role, (q,r) in sorted(data["group"].items()):
            conn.execute("INSERT INTO parts VALUES(?,?,?,?)", (step,role,b64decode(q),b64decode(r)))
    old, prior = snapshot(conn)
    check(old["seq"] == step-1, "compare current entry")
    pending, paths = snapshot(conn, True)
    check(paths[:-1] == prior and pending["seq"] == step, "same immutable prefix")
    latest = bytes.fromhex(pending["id"])
    prev = bytes.fromhex(old["id"])
    if mode == "stage":
        conn.execute("COMMIT")
        check(read_once(conn) == old and read_once(conn,True) == pending, "durable unexposed stage")
        send(event="staged", old=old, pending=pending)
        return
    conn.execute("INSERT INTO history VALUES(?,?,?)", (step,latest,prev))
    if mode == "before_pointer":
        check(conn.in_transaction, "history pending")
        conn.close()  # deliberate normal close without commit
        send(event="closed_before_pointer", old=old)
        return
    if mode == "publish":
        send(event="history_uncommitted", old=old)
        check(input() == "advance", "writer coordination")
    row = conn.execute("UPDATE head SET seq=?,id=? WHERE k=1 AND seq=? AND id=?",
                       (step,latest,step-1,prev))
    check(row.rowcount == 1 and snapshot(conn)[0] == pending, "expected predecessor and pointer")
    if mode == "before_commit":
        check(conn.in_transaction, "head pending")
        conn.close()
        send(event="closed_before_commit", old=old)
        return
    check(mode == "publish", "publication")
    send(event="head_uncommitted", pending=pending)
    check(input() == "commit", "publish")
    conn.execute("COMMIT")
    check(read_once(conn) == pending, "writer sees whole next version")
    send(event="published", pending=pending)


def reader(conn):
    conn.execute("PRAGMA query_only=ON")
    check(one(conn,"PRAGMA query_only") == (1,), "read only")
    for line in sys.stdin:
        command = line.strip()
        if command == "stop":
            if conn.in_transaction:
                conn.execute("COMMIT")
            return
        if command == "open":
            conn.execute("BEGIN")
        if command in ("open","repeat"):
            value = snapshot(conn)[0]
        elif command == "once":
            value = read_once(conn)
        elif command == "renew":
            conn.execute("COMMIT")
            conn.execute("BEGIN")
            value = snapshot(conn)[0]
        else:
            raise ValueError("reader command")
        send(event=command, view=value)


def main():
    mode, name, step = sys.argv[1:4]
    step = int(step)
    flag = "ro" if mode == "read" else ("rwc" if mode == "stage" and step == 1 else "rw")
    db = Path(name).resolve().as_uri() + "?mode=" + flag
    conn = sqlite3.connect(db, uri=True, isolation_level=None, timeout=5)
    try:
        if mode == "read":
            reader(conn)
        else:
            writer(conn, mode, step)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
