"""Audit never informs the controller. Each row is one synthetic crash condition."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

CUTS = ("approved", "reserved", "effect", "ack", "learned", "credited")
CONDITIONS = {s: s for s in CUTS}
CONDITIONS.update(decline="reserved", forbidden_empty="reserved", forbidden_done="effect",
                  unknown_empty="reserved", unknown_done="effect", disable_lookup="effect",
                  disable_during="learned", disable_late="credited", live="none")


def setup(folder, lookup):
    with closing(sqlite3.connect(folder/"flow.db")) as db, db:
        db.execute("CREATE TABLE flow(launch INT, asked INT, approvals INT, execute INT, "
                   "attempt INT, ack INT, lookup INT, use INT, clear INT, declined INT)")
        db.execute("INSERT INTO flow VALUES(0,0,0,0,0,0,?,1,0,0)", (int(lookup),))
        db.execute("CREATE TABLE recognition(slot INTEGER PRIMARY KEY CHECK(slot=1),active INT)")
    with closing(sqlite3.connect(folder/"service.db")) as db, db:
        db.execute("CREATE TABLE operation(slot INTEGER PRIMARY KEY CHECK(slot=1))")
    with closing(sqlite3.connect(folder/"meter.db")) as db, db:
        db.execute("CREATE TABLE cost(kind TEXT, sent INT, received INT, ns INT)")


def audit(folder):
    counts = Counter()
    with closing(sqlite3.connect(folder/"flow.db")) as db:
        db.row_factory = sqlite3.Row
        counts.update(dict(db.execute("SELECT * FROM flow").fetchone()))
        counts["credited"], counts["active"] = db.execute(
            "SELECT count(*),coalesce(sum(active),0) FROM recognition").fetchone()
    with closing(sqlite3.connect(folder/"service.db")) as db:
        counts["actual"], = db.execute("SELECT count(*) FROM operation").fetchone()
    for file in folder.glob("run*/service.sqlite"):
        with closing(sqlite3.connect(file)) as db:
            for k, table in (("evidence", "terminal"), ("learned", "cell_counts")):
                counts[k] += db.execute("SELECT count(*) FROM "+table).fetchone()[0]
            counts["done"] += db.execute("SELECT count(*) FROM claim WHERE done=1").fetchone()[0]
    if not (counts["active"] <= counts["evidence"] == counts["learned"] <= counts["ack"]
            <= counts["actual"] <= 1 and counts["active"] <= counts["credited"] <= counts["ack"]):
        raise ValueError("inconsistent evidence")
    counts["files"] = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
    return dict(counts)


def lifecycle(programs, scenario):
    rows = []
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        setup(folder, not scenario.startswith("forbidden"))
        for i in range(3):
            start = clock()
            result = subprocess.run([sys.executable, "-B", "-m", __package__+".client", folder,
                                     scenario, CONDITIONS[scenario], *programs],
                                    capture_output=True, timeout=60,
                                    env={"OPENAI_AGENTS_DISABLE_TRACING": "1", "TMPDIR": tmp,
                                         "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                                         "MKL_NUM_THREADS": "1"})
            elapsed = clock()-start
            wanted = 73 if i == 0 and scenario != "live" else 0
            if result.returncode != wanted or result.stdout or result.stderr:
                raise ValueError("unconfirmed subprocess: "+scenario+" "+str(i))
            rows.append(dict(exit=result.returncode, elapsed_ns=elapsed, counts=audit(folder)))
        with closing(sqlite3.connect(folder/"meter.db")) as db:
            db.row_factory = sqlite3.Row
            costs = {row["kind"]: dict(n=row["n"], sent=row["sent"], received=row["received"],
                                        ns=row["ns"]) for row in db.execute(
                "SELECT kind,count(*) n,sum(sent) sent,sum(received) received,sum(ns) ns "
                "FROM cost GROUP BY kind")}
        for key in ("actual", "learned", "credited", "active", "ack", "asked"):
            if rows[1]["counts"][key] != rows[2]["counts"][key]:
                raise ValueError("unexpected review change")
        return dict(rows=rows, fees=costs)


def run(*paths):
    programs = tuple(Path(p).resolve(strict=True) for p in paths)
    start = clock()
    panel = {name: lifecycle(programs, name) for name in CONDITIONS}
    return dict(elapsed_ns=clock()-start, panel=panel)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
