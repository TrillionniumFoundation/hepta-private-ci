"""An independent one-byte endpoint for one dedicated synthetic lesson."""
from contextlib import closing
import json
import sqlite3
import sys
import time


S = [[0, 1], [1, 0], [0, 0], [0, 0], [0, 0]]
D = [[0, 1], [0, 1], [0, 0], [1, 0], [0, 0]]


def answer(db, frame):
    if frame not in (b"C", b"V", b"Q"):
        raise ValueError("unsupported operation")
    with db:
        db.execute("BEGIN IMMEDIATE")
        [(epoch, active, claimed, policy, purpose, expected)] = db.execute("SELECT * FROM scope")
        if not active or (frame != b"C" and not claimed):
            return False
        if db.execute("SELECT epoch,policy FROM cell_profile").fetchall() != [(epoch, policy)]:
            return False
        if int(time.time()) < db.execute("SELECT last FROM host_time").fetchone()[0]:
            return False
        column = "c.counts" if frame == b"Q" else "0"
        rows = db.execute(
            f"SELECT l.until,{column} FROM entry e "
            "JOIN claim h ON h.task=e.task AND h.done=1 "
            "JOIN cell_counts c ON c.lease=e.owner "
            "JOIN cell_approval p ON p.id=e.consent AND p.lease=c.lease "
            "JOIN leases l ON l.id=c.lease AND l.purpose='host-local-learn-v1' "
            "JOIN adapter_consent a ON a.id=l.id AND a.source=l.source "
            "AND a.purpose=l.purpose AND a.until=l.until "
            "WHERE e.slot=63 AND e.first=0 AND e.role='lesson' AND e.use=? AND a.policy=?",
            (purpose, expected)).fetchall()
        if len(rows) != 1 or int(time.time()) >= rows[0][0]:
            return False
        if frame == b"C":
            if claimed:
                raise ValueError("one registration")
            db.execute("UPDATE scope SET claimed=1")
        if frame != b"Q":
            return True
        counts = json.loads(rows[0][1])
        if counts not in (S, D) or any(type(v) is not int for pair in counts for v in pair):
            raise ValueError("unexpected observation")
        return counts == D


def main(path):
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA synchronous=FULL")
        sys.stdout.buffer.write(b"R")
        sys.stdout.buffer.flush()
        while frame := sys.stdin.buffer.read(1):
            sys.stdout.buffer.write(b"1" if answer(db, frame) else b"0")
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    main(sys.argv[1])
