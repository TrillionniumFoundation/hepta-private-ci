"""One-command simulated service with a real SDK process exit and serial restarts."""
import asyncio
from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
from secrets import token_hex
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from stream_owner import require

CUTS = ("approved", "reserved", "effect", "ack", "learned", "credited")
INTERRUPTED = 73


def setup(folder):
    with closing(sqlite3.connect(folder/"flow.db")) as db, db:
        db.execute("CREATE TABLE flow(launch INT, asked INT, approvals INT, "
                   "reserved INT, ack INT, credit INT, declined INT, skipped INT)")
        db.execute("INSERT INTO flow VALUES(0,0,0,0,0,0,0,0)")
    with closing(sqlite3.connect(folder/"effect.db")) as effect, effect:
        # One committed row is the local simulated operation itself.
        effect.execute("CREATE TABLE actual(done INT)")


def point(when, expected):
    if when == expected:
        os._exit(INTERRUPTED)


class Market:
    def __init__(self, folder, db, when):
        self.folder, self.db, self.when = folder, db, when

    def probe(self, name):
        require(name == "S", "one fixed option")
        with self.db:
            require(self.db.execute("UPDATE flow SET reserved=1 WHERE reserved=0 AND ack=0 "
                                    "AND credit=0 AND declined=0").rowcount == 1, "used")
        point(self.when, "reserved")
        with closing(sqlite3.connect(self.folder/"effect.db")) as db, db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("INSERT INTO actual VALUES(1)")
        point(self.when, "effect")
        with self.db:
            self.db.execute("UPDATE flow SET ack=1")
        point(self.when, "ack")
        return "Y"


async def fresh(paths, folder, db, attempt, when, approve):
    from ..bulk.run import Builder, opened, single
    from ..rebind.run import summary
    from ..visible.adapter import Visible
    from .drive import restore

    private = folder/f"sim{attempt}"
    private.mkdir(mode=0o700)
    stats = summary()
    with opened(private, *paths, "join") as owner:
        with single(paths[1], stats["shutdown"]) as group:
            phase = stats["execution"]
            stamp, kind = Builder().compile(owner, group, phase)
            require(kind == "first" and group.read(owner, stamp, 7, phase) == 0, "cold read")
            group.retire(owner, stamp, phase, permit_hold=False)

        def request(stage, number):
            if stage == "tool":
                require(number == 1, "one command")
                with db:
                    db.execute("UPDATE flow SET asked=asked+1")
                return approve
            # Explicitly scoped local script only.
            return stage in ("serve", "observe", "begin", "item", "terminal")

        def after(n):
            require(n == 1 and approve, "single approval")
            with db:
                db.execute("UPDATE flow SET approvals=approvals+1")
            point(when, "approved")

        trial = Visible(owner, stamp, 7, 0, token_hex(32), request, Counter())
        await restore(trial, Market(folder, db, when), Counter(), after=after,
                      learned=lambda: point(when, "learned"))
        require(trial.learned == trial.served == approve, "wrong disposition")
        require(owner.meter["feedback_n"] == int(approve), "feedback")
        if approve:
            with db:
                require(db.execute("UPDATE flow SET credit=1 WHERE ack=1 AND credit=0").rowcount
                        == 1, "one credit")
            point(when, "credited")
        else:
            with db:
                db.execute("UPDATE flow SET declined=1")


def launch(folder, when, decision, *programs):
    from host.native_cell.exercise import offline
    folder = Path(folder)
    require(when in CUTS and decision in ("allow", "decline"), "scenario")
    require(folder.is_dir() and (folder/"flow.db").is_file(), "private simulation")
    with offline(), closing(sqlite3.connect(folder/"flow.db")) as db:
        db.execute("PRAGMA synchronous=FULL")
        with db:
            db.execute("UPDATE flow SET launch=launch+1")
            [(attempt, taken, declined)] = db.execute("SELECT launch,reserved,declined FROM flow")
            if taken or declined or attempt > 2:
                db.execute("UPDATE flow SET skipped=skipped+1")
                return
        # No SDK state, receipt or previous authority carries to a fresh run.
        asyncio.run(fresh(tuple(Path(x) for x in programs), folder, db, attempt,
                          when if attempt == 1 else None, attempt == 1 or decision == "allow"))


def count(path, table):
    with closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT count(*) FROM "+table).fetchone()[0]


def inspect(folder):
    result = Counter()
    with closing(sqlite3.connect(folder/"flow.db")) as db:
        db.row_factory = sqlite3.Row
        result.update(dict(db.execute("SELECT * FROM flow").fetchone()))
    result["actual"] = count(folder/"effect.db", "actual")
    for path in folder.glob("sim*/service.sqlite"):
        result["learned"] += count(path, "cell_counts")
        with closing(sqlite3.connect(path)) as db:
            result["done"] += db.execute("SELECT count(*) FROM claim WHERE done=1").fetchone()[0]
    result["files"] = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
    return dict(result)


def lifecycle(paths, when, decision):
    require(decision == "allow" or when == "approved", "applicable control")
    rows = []
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        setup(folder)
        for attempt in range(3):
            t = clock()
            child = subprocess.run([sys.executable, "-B", "-m", __package__+".crash",
                                    "--local", tmp, when, decision, *paths],
                                   capture_output=True, timeout=60,
                                   env={"OPENAI_AGENTS_DISABLE_TRACING": "1", "TMPDIR": tmp,
                                        "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                                        "MKL_NUM_THREADS": "1"})
            elapsed = clock()-t
            expected = INTERRUPTED if attempt == 0 else 0
            require(child.returncode == expected and not child.stdout and not child.stderr,
                    "unexpected child status")
            row = inspect(folder)
            require(row["credit"] <= row["done"] <= row["learned"] <= row["ack"]
                    <= row["actual"] <= row["reserved"] <= 1, "consumption order")
            rows.append(dict(counts=row, elapsed_ns=elapsed, exit=expected))
        a, b, c = (r["counts"] for r in rows)
        for k in ("asked", "approvals", "reserved", "actual", "ack", "learned", "done", "credit"):
            require(b[k] == c[k] and (when == "approved" or a[k] == b[k]), "no replay")
        require(a["approvals"] == 1 and b["asked"] == 1+int(when == "approved"), "fresh grant")
        require(c["skipped"] == 2-int(when == "approved"), "already accounted")
        return rows


def run(*programs):
    paths = tuple(Path(s).resolve(strict=True) for s in programs)
    start = clock()
    panel = {k: lifecycle(paths, k, "allow") for k in CUTS}
    panel["decline"] = lifecycle(paths, "approved", "decline")
    return dict(elapsed_ns=clock()-start, stages=panel)


if __name__ == "__main__":
    if sys.argv[1] == "--local":
        launch(*sys.argv[2:])
    else:
        print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
