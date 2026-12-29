"""Local six-member catalog. No payload access or network traffic."""
from contextlib import closing, contextmanager
import hashlib
import itertools
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
PIN = "f015f58121003d9186b23fa0f139349e77b2711159bccb508049586a1225fd42"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pack(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def plans():
    raw = (ROOT / "p230.json").read_bytes()
    check(sha(raw) == PIN, "frozen projection")
    new = json.loads(raw)
    old = json.loads(raw)
    for name in ("receipt", "frame", "manifest"):
        old[name] = sha(("synthetic-old-" + name).encode())
    for part in old["parts"]:
        for key in ("sha256", "member"):
            part[key] = sha(f"synthetic-old-{part['index']}-{key}".encode())
    return old, new


def identity(plan):
    return sha(pack(plan).encode())


def complete(plan, members):
    if len(members) != 6 or members != plan["parts"]:
        return False
    offset = 0
    for index, item in enumerate(members):
        if item["index"] != index or item["offset"] != offset or item["length"] <= 0:
            return False
        offset += item["length"]
    return offset == plan["size"]


def connect(path, create=False):
    db = sqlite3.connect(path, isolation_level=None)
    if create:
        check(db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",), "WAL")
        db.executescript("""
        CREATE TABLE members(plan TEXT, slot INTEGER, body TEXT, PRIMARY KEY(plan,slot));
        CREATE TABLE history(generation INTEGER PRIMARY KEY, plan TEXT, request TEXT UNIQUE);
        """)
    db.execute("PRAGMA synchronous=FULL")
    check(db.execute("PRAGMA synchronous").fetchone() == (2,), "FULL")
    check(db.execute("PRAGMA journal_mode").fetchone() == ("wal",), "WAL retained")
    return db


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def stage(db, plan, row):
    key = identity(plan)
    index = row["index"]
    check(0 <= index < 6 and row == plan["parts"][index], "member matches plan")
    body = pack(row)
    with transaction(db):
        added = db.execute("INSERT INTO members VALUES(?,?,?) ON CONFLICT(plan,slot) DO NOTHING",
                           (key, index, body)).rowcount
        check(db.execute("SELECT body FROM members WHERE plan=? AND slot=?",
                         (key, index)).fetchone() == (body,), "readback")
        return added


def eligible(db, plan):
    rows = db.execute("SELECT body FROM members WHERE plan=? ORDER BY slot", (identity(plan),))
    return complete(plan, [json.loads(row[0]) for row in rows])


def publish(db, previous, plan, request, before_commit=None):
    key = identity(plan)
    with transaction(db):
        prior = db.execute("SELECT generation,plan FROM history WHERE request=?", (request,)).fetchone()
        if prior:
            check(prior == (previous + 1, key), "request binding")
            return prior[0], False
        tip, = db.execute("SELECT COALESCE(MAX(generation),0) FROM history").fetchone()
        check(tip == previous and eligible(db, plan), "expected generation and complete members")
        db.execute("INSERT INTO history VALUES(?,?,?)", (tip + 1, key, request))
        if before_commit:
            before_commit()
        return tip + 1, True


def view(db, group=None):
    # A single query ties the rows to one generation. Repeat queries under BEGIN
    # to preserve that snapshot when the caller fetches one pair at a time.
    lo, hi = (0, 6) if group is None else (2 * group, 2 * group + 2)
    records = db.execute("""
        SELECT h.generation,h.plan,m.body FROM history h JOIN members m ON h.plan=m.plan
        WHERE h.generation=(SELECT MAX(generation) FROM history)
        AND m.slot>=? AND m.slot<? ORDER BY m.slot
    """, (lo, hi)).fetchall()
    check(len(records) == hi - lo, "active member count")
    return [records[0][0], records[0][1], [json.loads(r[2]) for r in records]]


def expected(generation, plan, group=None):
    parts = plan["parts"]
    return [generation, identity(plan), parts if group is None else parts[2*group:2*group+2]]


def switch(path, writer, previous, old, new, request):
    before = expected(previous, old)
    after = expected(previous + 1, new)
    with closing(connect(path)) as held, closing(connect(path)) as short:
        held.execute("BEGIN")
        check(view(held, 0) == expected(previous, old, 0), "first pair pins old snapshot")

        def during():
            check(view(writer) == after and view(short) == before, "precommit isolation")
            check(view(held, 1) == expected(previous, old, 1), "second pair during change")

        check(publish(writer, previous, new, request, during) == (previous + 1, True), "commit")
        check(view(short) == after, "postcommit visibility")
        check(view(held, 2) == expected(previous, old, 2), "last pair after change")
        check(view(held) == before, "full old snapshot retained")
        held.commit()
        check(view(held) == after, "release and refresh snapshot")


def reopened(path, generation, plan):
    child = subprocess.run([sys.executable, "-ISBO", __file__, "--read", path],
                           check=True, capture_output=True)
    check(json.loads(child.stdout) == expected(generation, plan), "child full snapshot")


def exercise(path, order):
    old, new = plans()
    with closing(connect(path, True)) as writer:
        for item in old["parts"]:
            check(stage(writer, old, item) == 1, "initial metadata")
        check(publish(writer, 0, old, "bootstrap") == (1, True), "old selected")
        check(not eligible(writer, new), "empty staging")
        for i, index in enumerate(order):
            part = new["parts"][index]
            check(stage(writer, new, part) == 1, "new member")
            check(stage(writer, new, part) == 0, "same member retransmitted")
            check(eligible(writer, new) == (i == 5), "complete six only")
            check(view(writer) == expected(1, old), "staging does not switch")
    reopened(path, 1, old)
    sequence = [(old, new, "activate"), (new, old, "rollback"), (old, new, "reselect")]
    for previous, (source, target, request) in enumerate(sequence, 1):
        with closing(connect(path)) as writer:
            switch(path, writer, previous, source, target, request)
        reopened(path, previous + 1, target)
        with closing(connect(path)) as writer:
            # Replaying the original request after rollback must only return its receipt.
            check(publish(writer, 1, new, "activate") == (2, False), "first receipt")
            check(view(writer) == expected(previous + 1, target), "replay is inert")
            check(writer.execute("SELECT count(*) FROM members").fetchone() == (12,), "distinct rows")
            check(writer.execute("SELECT count(*) FROM history").fetchone() ==
                  (previous + 1,), "commit count")
    return "".join(map(str, order))


def enumerate_arrivals(plan):
    # All six-file permutations, including permutations splitting the source pairs.
    subsets = set()
    traces = checks = ready = 0
    for order in itertools.permutations(range(6)):
        present = {}
        for count in range(7):
            if count:
                slot = order[count - 1]
                present[slot] = plan["parts"][slot]
            indices = tuple(sorted(present))
            subsets.add(indices)
            result = complete(plan, [present[i] for i in indices])
            check(result == (count == 6), "prefix readiness")
            checks += 1
            ready += int(result)
        traces += 1
    return dict(permutations=traces, subsets=len(subsets), prefix_checks=checks, complete=ready)


def verify():
    old, new = plans()
    trials = []
    with tempfile.TemporaryDirectory(dir=ROOT) as directory:
        for order in itertools.permutations(range(3)):
            slots = [2 * group + part for group in order for part in (0, 1)]
            path = Path(directory) / f"trial{len(trials)}.sqlite"
            trials.append(exercise(path, slots))
        for slots in ([0, 2, 4, 1, 3, 5], [5, 3, 1, 4, 2, 0]):
            path = Path(directory) / f"trial{len(trials)}.sqlite"
            trials.append(exercise(path, slots))
    count = len(trials)
    return dict(scope="local-metadata-only", input_sha256=PIN,
                old_plan_synthetic=identity(old), new_plan_p230=identity(new),
                p230_frame_as_reported=new["frame"], covered_bytes=new["size"],
                payload_bytes_read=0, finite_model=enumerate_arrivals(new),
                sqlite=dict(orders=trials, journal="WAL", synchronous="FULL",
                            cross_group_changes=count * 3, held_snapshot_checks=count * 3,
                            fresh_process_reads=count * 4, duplicate_piece_receipts=count * 6,
                            duplicate_selection_receipts=count * 3,
                            per_database=dict(member_rows=12, history_rows=4,
                                              choices=["synthetic", "p230", "synthetic", "p230"])))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--read":
        path = Path(sys.argv[2]).resolve()
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            print(pack(view(db)))
    else:
        print(json.dumps(verify(), sort_keys=True, indent=2))
