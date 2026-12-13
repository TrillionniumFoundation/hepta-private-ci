"""Check durable single-authority replay separately from the in-memory panel runs."""
import concurrent.futures
import ctypes
import os
from pathlib import Path
import subprocess
import sys
import threading

from core import CAP, TTL
from ledger import Ledger, Reject

SCOPE = "qualification"
WORKERS = 8


def child(root, op, edge):
    functions = {}
    for name, n in (("reserve", 4), ("receipt", 5)):
        fn = getattr(ctypes.CDLL(str(root / (name + ".so"))), name)
        fn.argtypes = [ctypes.c_int64] * n
        fn.restype = ctypes.c_int64
        functions[name] = fn
    book = Ledger(functions, SCOPE, path=root / "crash.sqlite", create=False)
    def trace(statement):
        if edge == "before" and statement == "COMMIT":
            os._exit(71)
    book.db.set_trace_callback(trace)
    if op == "issue":
        book.issue(SCOPE, 1, 1, 1, 0)
    else:
        book.receive(SCOPE, 1, 1, 2, 1)
    os._exit(72)


def recovery(f, root):
    path = root / "crash.sqlite"
    Ledger(f, SCOPE, path=path).db.close()
    def crash(op, edge):
        command = [sys.executable, "-B", str(Path(__file__).resolve()), str(root), op, edge]
        assert subprocess.run(command).returncode == (71 if edge == "before" else 72)
        return Ledger(f, SCOPE, path=path, create=False)
    b = crash("issue", "before")
    assert b.live() == 0 and b.db.execute("SELECT count(*) FROM book").fetchone()[0] == 0
    b.db.close()
    b = crash("issue", "after")
    assert b.live() == 1 and b.free(1) == 0
    assert b.issue(SCOPE, 1, 1, 1, 0) == (1, False)
    b.db.close()
    b = crash("receive", "before")
    assert b.live() == 1 and b.free(1) == 0
    b.db.close()
    b = crash("receive", "after")
    assert b.live() == 0 and b.free(1) == 2
    assert b.receive(SCOPE, 1, 1, 3, 1) == "duplicate" and b.free(1) == 2
    b.db.close()


def check(f, root):
    recovery(f, root)
    path = root / "race.sqlite"
    holder = Ledger(f, SCOPE, path=path)

    def compete(method, *args):
        arrived = [threading.Event() for _ in range(WORKERS)]
        def worker(flag):
            b = Ledger(f, SCOPE, path=path, create=False)
            def entered(statement):
                if statement == "BEGIN IMMEDIATE":
                    flag.set()
            b.db.set_trace_callback(entered)
            try:
                return getattr(b, method)(SCOPE, *args)
            finally:
                b.db.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
            holder.db.execute("BEGIN IMMEDIATE")
            try:
                jobs = [pool.submit(worker, signal) for signal in arrived]
                assert all(event.wait(10) for event in arrived)
            finally:
                holder.db.rollback()
            return [j.result() for j in jobs]

    issue = compete("issue", 1, 1, 1, 0)
    assert issue.count((1, True)) == 1 and issue.count((1, False)) == WORKERS - 1
    assert holder.live() == 1 and holder.free(1) == 0
    # Move to another window before settling the old exposure.
    assert holder.issue(SCOPE, 2, 2, 1, 0) == (1, True)
    settled = compete("receive", 1, 1, 3, 1)
    assert settled.count("settled") == 1 and settled.count("duplicate") == WORKERS - 1
    assert holder.live() == 1 and holder.free(1) == 2 and holder.free(2) == 0
    timeouts = compete("receive", 2, 2, 2 + TTL, None)
    assert timeouts.count("expired") == 1 and timeouts.count("late") == WORKERS - 1
    assert holder.receive(SCOPE, 2, 2, 3 + TTL, 1) == "late"
    assert holder.live() == 0 and holder.free(1) == 2 and holder.free(2) == 0
    assert holder.receive(SCOPE, 1, 1, 4 + TTL, 0) == "conflict"
    before = list(holder.db.iterdump())
    cases = [(holder.issue, SCOPE, 1, 1, 0, 0),
             (holder.issue, SCOPE, 1, 2, 1, 0),
             (holder.issue, SCOPE, 3, 2, 1, 0),
             (holder.issue, "other", 1, 1, 1, 0),
             (holder.receive, SCOPE, 1, 2, 4 + TTL, 1),
             (holder.receive, "other", 1, 1, 4 + TTL, 1),
             (holder.receive, SCOPE, 3, 2, 4 + TTL, 1),
             (holder.receive, SCOPE, 2, 2, 4 + TTL, 2),
             (Ledger, f, "other", True, path, False),
             (Ledger, f, SCOPE, False, path, False)]
    for method, *args in cases:
        try:
            method(*args)
        except Reject:
            pass
        else:
            raise AssertionError("invalid operation accepted")
        assert list(holder.db.iterdump()) == before
    holder.db.close()

    # A controlled burst consumes the entire cap even with surplus balance.
    b = Ledger(f, "burst")
    for i in range(1, CAP + 1):
        assert b.issue("burst", i, 1, 1, 0) == (1, True)
        assert b.receive("burst", i, 1, i, 1) == "settled"
    for i in range(CAP + 1, 2 * CAP + 1):
        assert b.issue("burst", i, 1, 1, 0) == (1, True)
    assert b.live() == CAP and b.free(1) == 1
    assert b.issue("burst", 2 * CAP + 1, 1, 1, 0) == (0, True)
    assert b.receive("burst", CAP + 1, 1, CAP + 1 + TTL, 1) == "expired"
    assert b.live() == CAP - 1 and b.free(1) == 1
    b.db.close()
    return dict(crash_exits=4, race_workers=WORKERS, race_rounds=3,
                new_issues=1, new_settlements=1, new_expiries=1,
                rejected_without_mutation=len(cases), burst_cap=CAP)


if __name__ == "__main__":
    child(Path(sys.argv[1]), sys.argv[2], sys.argv[3])
