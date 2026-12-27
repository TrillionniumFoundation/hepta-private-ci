"""Consume monotonically ordered checkpoints before any model release."""
import json
from pathlib import Path
import sqlite3

# A distinct state format. No transition from an earlier moment-reporting ledger.
SCHEMA = "batch_only_v1"


def allow(path, seed, stage, snapshots):
    expected = {0, 1, 2, 3} if stage != 4 else {1, 2, 3}
    if (type(stage) is not int or stage not in range(5) or set(snapshots) != expected or
            type(seed) is not int or any(len(v) != 32 for v in snapshots.values())):
        raise PermissionError("bad checkpoint")
    identity = {str(j): stamp.hex() for j, stamp in snapshots.items()}
    with_history = Path(path).exists()
    db = sqlite3.connect(path, isolation_level=None)
    try:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        if not tables and not with_history and stage == 0:
            db.execute("CREATE TABLE batch_only_v1(stage INTEGER PRIMARY KEY, seed INTEGER, source TEXT)")
        elif tables != [SCHEMA]:
            raise PermissionError("foreign ledger")
        rows = db.execute("SELECT stage,seed,source FROM batch_only_v1 ORDER BY stage").fetchall()
        if [r[0] for r in rows] != list(range(stage)):
            raise PermissionError("replay or skip")
        for _, key, values in rows:
            saved = json.loads(values)
            if stage == 4:
                del saved["0"]
            if seed != key or saved != identity:
                raise PermissionError("snapshot or group drift")
        db.execute("INSERT INTO batch_only_v1 VALUES (?, ?, ?)", (stage, seed, json.dumps(identity)))
        db.execute("COMMIT")
    finally:
        db.close()


def negatives(root):
    from ..hidden_aggregate import policy

    old, live = root/"old.db", root/"test.db"
    stamps = {v: bytes([v])*32 for v in range(4)}
    subset = {v: value for v, value in stamps.items() if v}
    altered = stamps.copy()
    altered[0] = bytes([6])*32

    def refused(path, seed, step, receipts):
        try:
            allow(path, seed, step, receipts)
        except PermissionError:
            return True
        return False

    policy.allow(old, "guarded", 11, stamps)
    output = dict(foreign=refused(old, 11, 0, stamps))
    allow(live, 11, 0, stamps)
    output.update(replay=refused(live, 11, 0, stamps), skip=refused(live, 11, 2, stamps),
                  directions=refused(live, 29, 1, stamps), inputs=refused(live, 11, 1, altered),
                  wrong_owner=refused(live, 11, 1, subset))
    for step in range(1, 4):
        allow(live, 11, step, stamps)
    allow(live, 11, 4, subset)
    output.update(retry_exit=refused(live, 11, 4, subset), rollback=refused(live, 11, 0, stamps))
    return output
