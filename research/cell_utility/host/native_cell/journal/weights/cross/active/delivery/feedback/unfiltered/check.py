"""One current eligibility bit per query. Even a previous success cannot be reused."""
import sqlite3
import sys
import time


def test(db, claim):
    with db:
        db.execute("BEGIN IMMEDIATE")
        epoch, enabled, granted = db.execute("SELECT epoch,enabled,granted FROM use_scope").fetchone()
        if not enabled or (not claim and not granted):
            return False
        if db.execute("SELECT epoch FROM cell_profile").fetchone() != (epoch,):
            return False
        now = int(time.time())
        if now < db.execute("SELECT last FROM host_time").fetchone()[0]:
            return False
        total, until = db.execute(
            "SELECT count(*), min(l.until) FROM entry e "
            "JOIN claim h ON h.task=e.task AND h.done=1 "
            "JOIN cell_counts c ON c.lease=e.owner "
            "JOIN cell_approval p ON p.id=e.consent AND p.lease=c.lease "
            "JOIN leases l ON l.id=c.lease AND l.purpose='host-local-learn-v1' "
            "JOIN adapter_consent a ON a.id=l.id AND a.source=l.source "
            "AND a.purpose=l.purpose AND a.until=l.until").fetchone()
        if total != 1 or int(time.time()) >= until:
            return False
        if claim:
            if granted:
                raise ValueError("one registration only")
            db.execute("UPDATE use_scope SET granted=1")
        return True


def serve(path):
    from contextlib import closing
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA synchronous=FULL")
        sys.stdout.buffer.write(b"R")
        sys.stdout.buffer.flush()
        while True:
            frame = sys.stdin.buffer.read(1)
            if not frame:
                return
            if frame not in (b"C", b"V"):
                raise ValueError("unknown phase")
            sys.stdout.buffer.write(b"1" if test(db, frame == b"C") else b"0")
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    serve(sys.argv[1])
