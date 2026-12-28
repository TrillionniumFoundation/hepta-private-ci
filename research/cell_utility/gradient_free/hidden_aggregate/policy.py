"""Durable authorization consumed before any aggregate is forwarded."""
import json
import sqlite3


def allow(path, method, seed, snapshots):
    """One initial release, then at most one subset with owner zero excluded."""
    if (method not in ("guarded", "short", "linear", "unrestricted") or type(seed) is not int
            or not all(type(k) is int and type(v) is bytes and len(v) == 32 for k, v in snapshots.items())):
        raise PermissionError("invalid snapshot")
    identity = {str(k): v.hex() for k, v in snapshots.items()}
    db = sqlite3.connect(path, isolation_level=None)
    try:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS issued(step INTEGER PRIMARY KEY, method TEXT, seed INTEGER, state TEXT)")
        history = db.execute("SELECT step, method, seed, state FROM issued ORDER BY step").fetchall()
        if not history:
            if set(snapshots) != {0, 1, 2, 3}:
                raise PermissionError("initial membership")
        elif len(history) == 1:
            step, first, key, state = history[0]
            prior = json.loads(state)
            del prior["0"]
            if step != 0 or first != method or key != seed or prior != identity:
                raise PermissionError("changed snapshots or replay")
        else:
            raise PermissionError("release limit")
        db.execute("INSERT INTO issued VALUES (?, ?, ?, ?)",
                   (len(history), method, seed, json.dumps(identity, sort_keys=True)))
        db.execute("COMMIT")
    finally:
        db.close()


def negatives(path):
    """Exercise separate connections, interruptions, and attempts to change a surviving owner."""
    from hashlib import sha256
    snapshots = {i: sha256(bytes([i])).digest() for i in range(4)}
    subset = {k: v for k, v in snapshots.items() if k}
    other = {k: v for k, v in snapshots.items() if k != 1}
    changed = dict(subset)
    changed[3] = sha256(b"changed").digest()

    def reject(method, seed, subjects):
        try:
            allow(path, method, seed, subjects)
        except PermissionError:
            return True
        return False

    results = dict(missing_first=reject("guarded", 11, subset))
    allow(path, "guarded", 11, snapshots)
    # Simulated interruption after the authorization but before delivery.
    results.update(retry=reject("guarded", 11, snapshots), seed=reject("guarded", 29, subset),
                   method=reject("linear", 11, subset), content=reject("guarded", 11, changed),
                   wrong_owner=reject("guarded", 11, other))
    allow(path, "guarded", 11, subset)
    results.update(repeat=reject("guarded", 11, subset), rejoin=reject("guarded", 11, snapshots))
    return results
