"""Only the stage markers persist. This driver cannot inspect the external effect table."""
from collections import Counter
from contextlib import closing
import os
from pathlib import Path
from secrets import token_hex
import sqlite3
import subprocess
import sys
from time import perf_counter_ns as clock


def stop(cut, stage):
    if stage == cut:
        os._exit(73)


def send(folder, code):
    start = clock()
    frame = (code+"\n").encode()
    child = subprocess.run([sys.executable, "-I", "-B", Path(__file__).with_name("station.py"),
                            folder], input=frame, capture_output=True, timeout=20, env={})
    elapsed = clock()-start
    if code == "F":
        if child.returncode != 71 or child.stdout or child.stderr:
            raise RuntimeError("expected no receipt")
    elif child.returncode or child.stderr or child.stdout not in (b"Y\n", b"0\n", b"?\n", b"N\n"):
        raise RuntimeError("unexpected worker reply")
    # Fees are outside the operational ledger and are never used for a recovery decision.
    with closing(sqlite3.connect(folder/"meter.db")) as db, db:
        category = {"A": "action", "F": "action", "U": "query", "Q": "query",
                    "P": "check", "C": "credit", "V": "use"}[code]
        db.execute("INSERT INTO cost VALUES(?,?,?,?)",
                   (category, len(frame), len(child.stdout), elapsed))
    return child.stdout.strip().decode()


def disable(db):
    with db:
        db.execute("UPDATE flow SET use=0")
        db.execute("UPDATE recognition SET active=0")


def recognize(folder, db, revoke=False):
    # Pre-check and actual commit are two separate process transactions.
    if send(folder, "P") == "Y":
        if revoke:
            disable(db)
        answer = send(folder, "C")
        if (answer == "Y") == revoke:
            raise ValueError("recognition disposition")
    return send(folder, "V") == "Y"


class Local:
    def __init__(self, folder, db, cut):
        self.folder, self.db, self.cut = folder, db, cut

    def probe(self, choice):
        if choice != "S":
            raise ValueError("fixed task")
        with self.db:
            row = self.db.execute("UPDATE flow SET attempt=launch WHERE execute=1 AND ack=0 "
                                  "AND (attempt=0 OR clear=1)")
            if row.rowcount != 1:
                raise ValueError("missing permission or status")
        stop(self.cut, "reserved")
        reply = send(self.folder, "F" if self.cut == "effect" else "A")
        stop(self.cut, "effect")
        if reply != "Y":
            raise ValueError("service not confirmed")
        with self.db:
            self.db.execute("UPDATE flow SET ack=1, execute=0")
        stop(self.cut, "ack")
        return "Y"


async def fresh(folder, db, programs, attempt, cut, approval, live=False):
    from stream_owner import require
    from ..bulk.run import Builder, opened, single
    from ..rebind.run import stale, summary
    from ..visible.adapter import Visible
    from ..restore.drive import restore

    class Evidence(Visible):
        def complete(self, make_result):
            data = self.owner.db

            def authorized():
                result = make_result()
                with self.owner.host._transaction():
                    self.owner._valid(self.stamp)
                    data.execute("CREATE TEMP TRIGGER approved_completion AFTER INSERT ON "
                                 "main.cell_counts BEGIN INSERT INTO terminal VALUES(1); END")
                return result
            try:
                super().complete(authorized)
            finally:
                data.execute("DROP TRIGGER IF EXISTS temp.approved_completion")

    private = folder/f"run{attempt}"
    private.mkdir(mode=0o700)
    stats = summary()
    with opened(private, *programs, "join") as owner:
        with owner.host._transaction():
            owner.db.execute("CREATE TABLE terminal(slot INTEGER PRIMARY KEY CHECK(slot=1))")
            owner.db.execute("CREATE TRIGGER lose_evidence AFTER DELETE ON cell_counts BEGIN "
                             "DELETE FROM terminal; END")
        with single(programs[1], stats["shutdown"]) as group:
            phase = stats["execution"]
            stamp, kind = Builder().compile(owner, group, phase)
            require(kind == "first" and group.read(owner, stamp, 7, phase) == 0, "cold")
            group.retire(owner, stamp, phase, permit_hold=False)

        def request(stage, n):
            if stage != "tool":
                return stage in ("serve", "observe", "begin", "item", "terminal")
            require(n == 1, "one command")
            with db:
                db.execute("UPDATE flow SET asked=asked+1")
            return approval

        def after(n):
            require(n == 1 and approval, "one approval")
            with db:
                db.execute("UPDATE flow SET execute=1, approvals=approvals+1")
            stop(cut, "approved")

        task = token_hex(32)
        trial = Evidence(owner, stamp, 7, 0, task, request, Counter())
        await restore(trial, Local(folder, db, cut), Counter(), after=after,
                      learned=lambda: stop(cut, "learned"))
        require(trial.learned == trial.served == approval, "unexpected service")
        if not approval:
            with db:
                db.execute("UPDATE flow SET declined=1")
            return
        require(recognize(folder, db), "unrecognized terminal")
        stop(cut, "credited")
        if live:
            snapshot = owner.compile()
            require(snapshot.count == 1, "observed")
            owner.retract(task)
            stale(owner, snapshot)
            require(owner.compile().count == 0, "withdrawn")
            require(not recognize(folder, db), "old source still active")


def launch(tmp, scenario, cut, *programs):
    import asyncio
    from host.native_cell.exercise import offline
    folder = Path(tmp)
    if not (folder/"flow.db").is_file():
        raise ValueError("one prepared synthetic task")
    with offline(), closing(sqlite3.connect(folder/"flow.db")) as db:
        db.execute("PRAGMA synchronous=FULL")
        with db:
            db.execute("UPDATE flow SET launch=launch+1, execute=0, clear=0")
            attempt, reserved, ack = db.execute(
                "SELECT launch,attempt,ack FROM flow").fetchone()
        paths = tuple(Path(v) for v in programs)
        if attempt == 1:
            asyncio.run(fresh(folder, db, paths, attempt, cut, True, live=scenario == "live"))
            return
        if attempt == 3:
            # A repeat may only ask the consumer to reconcile an existing receipt.
            if ack:
                recognize(folder, db)
            return
        if attempt != 2:
            raise ValueError("one restart and one review only")
        if scenario == "disable_late":
            disable(db)
        if reserved and not ack:
            allowed, = db.execute("SELECT lookup FROM flow").fetchone()
            if not allowed:
                return
            reply = send(folder, "U" if scenario.startswith("unknown") else "Q")
            if scenario == "disable_lookup":
                with db:
                    db.execute("UPDATE flow SET lookup=0")
            with db:
                db.execute("BEGIN IMMEDIATE")
                allowed, = db.execute("SELECT lookup FROM flow").fetchone()
                if allowed and reply == "Y":
                    db.execute("UPDATE flow SET ack=1")
                    ack = 1
                elif allowed and reply == "0":
                    db.execute("UPDATE flow SET clear=1")
                else:
                    return
        if ack:
            recognize(folder, db, revoke=scenario == "disable_during")
            return
        asyncio.run(fresh(folder, db, paths, attempt, None, scenario != "decline"))


if __name__ == "__main__":
    launch(*sys.argv[1:])
