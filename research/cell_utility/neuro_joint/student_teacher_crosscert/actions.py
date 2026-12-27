"""Construct early actions before reading any unavailable label or future response."""
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import json
from struct import unpack
import sys
from time import process_time_ns, perf_counter_ns
import numpy as np

ROOT = Path(__file__).parent
INPUT = ROOT.parent/"student_teacher_crossedits"/"input.json"
PREVIOUS = ROOT.parent/"student_teacher_crosssync"/"audit.json"
ORDERS = tuple(permutations(range(3)))
WAIT = 2


def check(ok):
    if not ok:
        raise ValueError("early action mismatch")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def now():
    return process_time_ns(), perf_counter_ns()


def elapsed(start):
    return [x-y for x, y in zip(now(), start, strict=True)]


def load(packet):
    meta = json.loads(INPUT.read_bytes())
    check(digest(packet) == meta["packet"])
    index = 0
    with packet.open("rb") as stream:
        check(stream.read(4) == b"HED1")
        for panel in meta["records"]:
            n, u, m = unpack("<IIH", stream.read(10))
            check((n, u, m) == (panel["opportunities"], panel["states"], 468))
            order = np.frombuffer(stream.read(4*n), dtype="<u2").reshape(2, -1)
            frequency = np.bincount(order[0], minlength=u)
            check(np.array_equal(frequency, np.bincount(order[1], minlength=u)))
            for _ in range(m):
                size = stream.read(1)[0]
                packets = stream.read(168)
                demand = np.frombuffer(stream.read(6*u), dtype=np.uint8).reshape(u, 6)
                check(int(demand.max()) <= size)
                stream.seek(u, 1)  # late decisions are not available to this path
                route = ORDERS[index%6]
                h = index//6%2
                index += 1
                for step in (3, 5):
                    source = route[1] if step == 3 else route[0]
                    if step == 3:
                        # Neither previous half is usable for the source without a catalog.
                        keep = [j for j in range(6) if j//2 != source and j%2 != h]
                        missing = [2*source, 2*source+1]
                    else:
                        missing = [2*source+h]
                        keep = [j for j in range(6) if j not in missing]
                    rows = np.frombuffer(packets, dtype=np.uint8).reshape(6, 4, 7)
                    # Data exposed to inference is copied, excluding every missing label.
                    seen = rows[keep].copy().reshape(-1, 7)
                    keys = rows[:, :, :6].copy()[missing].reshape(-1, 6)
                    yield panel["mode"], step, source, demand, seen, keys, frequency
        check(not stream.read(1) and index == 2808)


def known(rows):
    # 0 = no match, 1 = allow, 2 = veto
    table = np.zeros(145, dtype=np.uint8)
    np.maximum.at(table, rows[:, :6], 1+rows[:, 6, None])
    return table


def latest(table, demand):
    levels = table[demand]
    which = 5-np.argmax(levels[:, ::-1] != 0, axis=1)
    return levels[np.arange(len(levels)), which]


def classify(table, demand, binding=None, *, permission=False):
    if not permission:
        return np.full(len(demand), WAIT, dtype=np.uint8)
    possible = table.copy()
    if binding is None:
        possible[1:] |= 4
    else:
        possible[binding] |= 4
    top = latest(possible, demand)
    # A binding is either fixed or absent by construction. Optional and
    # mandatory missing rows may all occur together with arbitrary labels.
    return np.where((top >= 4) & (top != 6), WAIT, top == 1).astype(np.uint8)


def main(packet, target):
    start = now()
    timings = np.zeros((4, 2), dtype=np.int64)
    events = calls = 0
    with target.open("xb") as stream:
        for _, _, _, requests, seen, binding, weights in load(packet):
            t = now()
            lookup = known(seen)
            raw = latest(lookup, requests) == 1
            timings[0] += elapsed(t)
            t = now()
            broad = classify(lookup, requests, permission=True)
            timings[1] += elapsed(t)
            t = now()
            narrowed = classify(lookup, requests, binding, permission=True)
            timings[2] += elapsed(t)
            t = now()
            denied = classify(lookup, requests, binding)
            check(np.all(denied == WAIT) and np.all((broad == WAIT) | (broad == narrowed)))
            # Near side retains no late actions or task outcomes.
            stream.write(np.stack([raw, broad, narrowed], axis=1).astype(np.uint8).tobytes())
            calls += len(raw)
            events += int(weights.sum())
            timings[3] += elapsed(t)
    check(calls == 7529184 and target.stat().st_size == calls*3 and events == 20332*468*2)
    sources = {name: digest(ROOT/name) for name in ("PLAN.md", "actions.py", "test_actions.py")}
    record = dict(files=sources, baseline=digest(PREVIOUS), packet=digest(packet),
                  unique=calls, frequency=events, early=digest(target), bytes=target.stat().st_size)
    return record, dict(zip(("prepare", "dictionary", "binding", "check"), timings.tolist(), strict=True),
                        total=elapsed(start))


def store(result, timing):
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(timing, indent=2, sort_keys=True), file=out)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    check(len(sys.argv) == 4)
    store(*main(Path(sys.argv[2]), Path(sys.argv[3])))
