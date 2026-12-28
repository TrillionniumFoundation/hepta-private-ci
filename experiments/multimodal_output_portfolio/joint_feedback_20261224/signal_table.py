"""Portable Q24 feedback maps. Each table has one initial row and one row per signal bin."""
from base64 import b64decode, b64encode
import hashlib
import json
from pathlib import Path
import struct
import zlib
from debit import UNIT
from spread import spread

ROOT = Path(__file__).resolve().parent
COUNT = 65536
KEYS = ("dynamic", "independent", "commit", "equal")


def check(ok):
    if not ok:
        raise ValueError("inconsistent action table")


def quantities(row):
    values = tuple(spread(i, *row) for i in range(4))
    check(min(values) >= 0 and sum(values) == UNIT)
    return values


def unpack(data):
    n = data["rows"]
    check(n in (2, COUNT+1))
    size = 6*(n-2)
    z = zlib.decompressobj()
    binary = z.decompress(b64decode(data["deltas"], validate=True), size+1)
    check(len(binary) == size and z.eof and not z.unused_data)
    rows = [tuple(v) for v in data["start"]]
    check(len(rows) == 2 and all(len(v) == 3 and all(type(q) is int for q in v) for v in rows))
    for delta in struct.iter_unpack("<hhh", binary):
        rows.append(tuple(v+d for v, d in zip(rows[-1], delta)))
    return tuple(rows)


def read():
    tables = json.loads((ROOT/"signal-table.json").read_bytes())
    seen = json.loads((ROOT/"spread-results.json").read_bytes())
    check(set(tables) == set(KEYS))
    response = {}
    for name in KEYS:
        rows = unpack(tables[name])
        raw = b"".join(struct.pack("<4I", *quantities(c)) for c in rows)
        entry = seen["plans"][name]
        check(hashlib.sha256(raw).hexdigest() == entry["quantities"] and len(rows) == entry["rows"])
        response[name] = rows
    return response


def slot(signal):
    p, q = signal.as_integer_ratio()
    return 1+max(0, min(COUNT-1, ((p+9*q)*COUNT)//(18*q)))


def action(rows, signal=None, fn=spread):
    """No signal returns the initial allocation. Supply the observed first increment for recourse."""
    i = 0 if signal is None else (1 if len(rows) == 2 else slot(signal))
    cuts = rows[i]
    y = tuple(fn(k, *cuts) for k in range(4))
    check(y == quantities(cuts))
    return y


def generate():
    import numpy as np
    from signal_bounds import feedback
    from merton_signal import EQUAL
    book = json.loads((ROOT/"signal-results.json").read_bytes())["candidates"]
    result = {}
    for name in KEYS:
        p = book[name][-1] if name != "equal" else dict(first=EQUAL.tolist(), last=EQUAL.tolist())
        u, _, b = feedback(name, p, 1 if p["last"] is not None else COUNT)
        cuts = np.rint(UNIT*np.vstack((u, b)).cumsum(1)[:, :3]).astype(np.int64)
        delta = np.diff(cuts[1:], axis=0)
        check(np.array_equal(delta, delta.astype("<i2")))
        raw = zlib.compress(delta.astype("<i2").tobytes(), 9)
        result[name] = dict(start=cuts[:2].tolist(), rows=len(cuts), deltas=b64encode(raw).decode("ascii"))
    (ROOT/"signal-table.json").write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
    read()


if __name__ == "__main__":
    generate()
