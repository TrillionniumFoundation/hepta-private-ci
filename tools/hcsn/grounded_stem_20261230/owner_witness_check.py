"""Optional real process/SQLite tests. Creates disposable databases only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE/"owner_witness_plan.json").read_text(encoding="ascii"))
ROOTS = PLAN["roots"]
BASE = {k: PLAN[k] for k in ("identity", "session")}


def check(condition, what):
    if not condition:
        raise RuntimeError(what)


def message(op, i=0, **patch):
    m = dict(BASE, op=op)
    if op in ("begin", "commit"):
        kind, q, state, p = PLAN["events"][i] if i < 25 else PLAN["events"][0]
        m.update(attempt=i+1, seq=i, kind=kind, request=q)
        if op == "commit":
            m.update(state=state, receipt=p)
    return dict(m, **patch)


def pending(i):
    m = message("begin", i)
    return {k: m[k] for k in ("attempt", "seq", "kind", "request")}


def summary(code, n, waiting):
    return dict(ok=True, code=code, n=n, root=ROOTS[n], pending=pending(n) if waiting else None)


def call(path, m, rc=0):
    raw = m if type(m) is bytes else (json.dumps(m, separators=(",", ":"))+"\n").encode("ascii")
    p = subprocess.run([sys.executable, "-IB", str(HERE/"owner_witness.py"), str(path)],
                       input=raw, capture_output=True, timeout=45)
    check(p.returncode == rc, (rc, p.returncode, p.stderr[-512:]))
    if rc:
        check(not p.stdout, "fault emitted an acknowledgement")
        return None
    check(len(p.stdout.splitlines()) == 1, "single response")
    return json.loads(p.stdout)


def backup(source, destination):
    a, b = sqlite3.connect(source), sqlite3.connect(destination)
    try:
        a.backup(b)
    finally:
        b.close()
        a.close()


def race(db, different):
    check(call(db, message("init")) == summary("created", 0, False), "race init")
    candidates = [message("begin"), message("begin", request="7"*64) if different else message("begin")]
    barrier = threading.Barrier(2, timeout=30)
    def launch(m):
        barrier.wait()
        return call(db, m)
    with ThreadPoolExecutor(max_workers=2) as pool:
        result = list(pool.map(launch, candidates))
    codes = [x["code"] for x in result]
    check(sorted(codes) == ["begun", "conflict" if different else "pending_repeat"], "race codes")
    chosen = candidates[codes.index("begun")]
    snap = call(db, message("status"))
    check(snap["n"] == 0 and snap["root"] == ROOTS[0] and snap["pending"]["request"] == chosen["request"],
          "race recovery")
    return sorted(codes)


def trial(tmp, archive):
    db, cold = tmp/"client.sqlite", tmp/"cold.sqlite"
    exits = []
    for j, (op, i, patch, want, n, waiting) in enumerate(PLAN["tests"]):
        m = message(op, i, **patch)
        success = False
        if type(want) is int:
            call(db, m, want)
            exits.append([op, want])
        else:
            answer = call(db, m)
            success = want in ("created", "exists", "status", "begun", "pending_repeat",
                               "committed", "committed_repeat")
            expected = summary(want, n, waiting) if success else dict(ok=False, code=want)
            check(answer == expected, ("case", j, answer, expected))
        if want == "missing":
            check(not db.exists(), "status created a new file")
        if want == "created":
            backup(db, cold)
        if want != "missing" and (type(want) is int or not success):
            check(call(db, message("status")) == summary("status", n, waiting), ("recovery", j))
    check(exits == [["begin", 71], ["begin", 72], ["commit", 71], ["commit", 72]], "cuts")
    duplicate = b'{"op":"status",'+json.dumps(message("status")).encode("ascii")[1:]
    malformed = [duplicate, b'{}\n{}\n', b"X"*4097,
                 json.dumps(message("begin", 3, seq=3.0)).encode("ascii")]
    for raw in malformed:
        check(call(db, raw) == dict(ok=False, code="malformed"), "wire shape")
    # This old, internally valid file still passes its own checks.
    check(call(cold, message("status")) == summary("status", 0, False), "rollback counterexample")
    check(call(db, message("status")) == summary("status", 3, False), "live status")
    mismatches = []
    for name, sql in (
            ("lost_event", "DELETE FROM book WHERE attempt=3"),
            ("wrong_state", "UPDATE book SET state=receipt WHERE attempt=1"),
            ("wrong_root", "UPDATE frontier SET root=profile")):
        dest = tmp/(name+".sqlite")
        backup(db, dest)
        con = sqlite3.connect(dest)
        try:
            con.execute(sql)
            con.commit()
        finally:
            con.close()
        check(call(dest, message("status")) == dict(ok=False, code="corrupt"), name)
        mismatches.append(name)
    same, different = race(tmp/"same.sqlite", False), race(tmp/"different.sqlite", True)
    if archive:
        for i in range(3, 25):
            check(call(db, message("begin", i)) == summary("begun", i, True), "archive begin")
            check(call(db, message("commit", i)) == summary("committed", i+1, False), "archive commit")
        check(call(db, message("begin", 25)) == dict(ok=False, code="closed"), "closed")
        check(call(db, message("commit", 0)) == summary("committed_repeat", 25, False), "closed retry")
    n = 25 if archive else 3
    check(call(db, message("status")) == summary("status", n, False), "last status")
    return dict(plan_cases=len(PLAN["tests"]), fault_exits=exits, wire_refusals=len(malformed),
                corrupt_refusals=mismatches, internally_valid_stale_copy=True, same=same,
                different=different, n=n, root=ROOTS[n], sqlite=sqlite3.sqlite_version, python=sys.version)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--scratch", type=Path, required=True)
    p.add_argument("--archive", action="store_true")
    args = p.parse_args()
    with TemporaryDirectory(prefix="witness-check-", dir=args.scratch) as tmp:
        print(json.dumps(trial(Path(tmp), args.archive), sort_keys=True))
