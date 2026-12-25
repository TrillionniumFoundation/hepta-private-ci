"""Reconstruct every name-free branch snapshot. Exercise adjacent additions and removals."""

import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import refresh

SNAPSHOTS = "refresh second third fourth fifth sixth seventh eighth ninth tenth".split()


def apply(old, delta):
    heads = old.copy()
    for i, j, vals in reversed(delta):
        heads[i:j] = [s.encode() for s in vals]
    return heads


def verify(name, old):
    doc = json.loads(Path(f"branch_{name}.json").read_text())
    rows = doc["comparisons"]
    delta = doc["delta"]
    new = apply(old, delta)
    assert len(new) == doc["total"] and len(set(new)) == doc["unique"]
    assert hashlib.sha256(b"".join(h + b"\n" for h in new)).hexdigest() == doc["sha256"]
    assert refresh.difference(new) == delta
    assert len(bytes.fromhex(doc["index"])) == 32
    assert (
        max(row["source_added"] for row in rows)
        <= doc["sources"]
        <= sum(row["source_added"] for row in rows)
    )
    for row, (i, j, vals) in zip(rows, delta, strict=True):
        assert row["tip"] == (vals[0] if vals else None)
        assert row["base"] == (old[i].decode() if j > i else refresh.BASE)
        assert row["matched"] <= row["changed"]
    print(name, doc["total"], doc["unique"], doc["sources"])


def synthetic():
    keys = [f"{i:040x}".encode() for i in range(15)]
    old = keys[:6]
    with patch.object(refresh, "current_heads", return_value=old):
        for i in range(7):
            for j in range(i, 7):
                for k in range(7):
                    new = old[:i] + keys[6 : 6 + k] + old[j:]
                    delta = refresh.difference(new)
                    assert apply(old, delta) == new
                    assert len(delta) == max(k, j - i)
                    assert all(
                        (end - start, len(v)) in {(0, 1), (1, 1), (1, 0)} for start, end, v in delta
                    )
        assert apply(old, refresh.difference(old + old)) == old + old
        try:
            refresh.difference([b"bad"])
        except ValueError:
            pass
        else:
            raise AssertionError("invalid object accepted")


if __name__ == "__main__":
    synthetic()
    for name in SNAPSHOTS:
        verify(name, refresh.current_heads())
