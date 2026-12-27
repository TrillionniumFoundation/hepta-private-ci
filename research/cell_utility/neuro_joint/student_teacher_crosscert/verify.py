"""Independent verification of the sealed early votes, including both label endpoints."""
from collections import Counter, defaultdict
from itertools import permutations, product
from math import prod
from pathlib import Path
from struct import unpack
import sys
import json
import numpy as np

from .actions import ROOT, PREVIOUS, INPUT, WAIT, check, digest, store, now, elapsed
from ..student_teacher_crosshistory.logic import CASES, race

HISTORY = ROOT.parent/"student_teacher_crosshistory"/"results.json"


def codes(rows):
    out = np.zeros(145, dtype=np.uint8)
    for row in rows:
        label = int(row[6])+1
        for k in row[:6]:
            if label > out[k]:
                out[k] = label
    return out


def outcome(table, requests):
    x = np.zeros(len(requests), dtype=np.uint8)
    for k in requests.T:
        x = np.where(table[k] != 0, table[k], x)
    return x == 1


def brute(known, unbound, req, optional):
    # Within each active subset, the matching depth is fixed before assigning
    # any labels. The all-allow and all-veto completions bound every labeling.
    union = np.zeros(len(req), dtype=bool)
    intersection = np.ones(len(req), dtype=bool)
    for mask in (range(4) if optional else (1,)):
        surfaces = [i for i in range(len(unbound)) if mask & (1<<i)]
        for label in (1, 2):
            temp = known.copy()
            for i in surfaces:
                for slot in unbound[i]:
                    temp[slot] = np.maximum(temp[slot], label)
            answer = outcome(temp, req)
            union |= answer
            intersection &= answer
    return np.where(intersection, 1, np.where(union, WAIT, 0))


def free(known, req):
    # For a particular request a missing row can match all its registered
    # keys simultaneously. A veto completion makes every request a possible
    # 'no'. A supporting completion works unless the top key is vetoed.
    maybe = known.copy()
    maybe[maybe == 0] = 1
    maybe[0] = 0
    return np.where(outcome(maybe, req), WAIT, 0)


def partition(correct, stale, seen, broad, bound):
    check(not np.any((broad != WAIT) & (broad != correct)))
    check(not np.any((bound != WAIT) & (bound != correct)))
    check(not np.any((broad != WAIT) & (broad != bound)))
    return dict(total=np.ones(len(correct), dtype=bool), yes=correct,
                stale_extra=stale & ~correct, stale_miss=~stale & correct,
                seen_extra=seen & ~correct, seen_miss=~seen & correct,
                broad_off=broad == 0, broad_on=broad == 1, broad_pending=broad == WAIT,
                bound_off=bound == 0, bound_on=bound == 1, bound_pending=bound == WAIT,
                pending_true=(bound == WAIT) & correct)


def add(ledger, marks, weight):
    for name, flag in marks.items():
        ledger["unique"][name] += int(np.count_nonzero(flag))
        ledger["frequency"][name] += int(np.dot(weight, flag))


def archive(path, early):
    baseline = json.loads(PREVIOUS.read_bytes())
    order = tuple(permutations(range(3)))
    parts = defaultdict(lambda: dict(unique=Counter(), frequency=Counter()))
    index = 0
    with path.open("rb") as stream, early.open("rb") as pick:
        check(stream.read(4) == b"HED1")
        for panel in json.loads(INPUT.read_bytes())["records"]:
            n, u, jobs = unpack("<IIH", stream.read(10))
            check(n == panel["opportunities"] and u == panel["states"] and jobs == 468)
            queue = np.frombuffer(stream.read(4*n), dtype="<u2").reshape(2, n)
            weight = np.bincount(queue[-1], minlength=u)
            for _ in range(jobs):
                stream.read(1)
                data = np.frombuffer(stream.read(168), dtype=np.uint8).reshape(6, 4, 7)
                req = np.frombuffer(stream.read(u*6), dtype=np.uint8).reshape(u, 6)
                history = np.frombuffer(stream.read(u), dtype=np.uint8)
                route = order[index%6]
                h = index//6%2
                index += 1
                for q, origin in ((3, route[1]), (5, route[0])):
                    if q == 3:
                        accepted = [2*s+1-h for s in range(3) if s != origin]
                        missing = [2*origin, 2*origin+1]
                        delayed = accepted+missing
                        desired = accepted+[2*origin+1-h]
                    else:
                        missing = [2*origin+h]
                        accepted = [k for k in range(6) if k not in missing]
                        delayed = accepted
                        desired = list(range(6))
                    known = codes(data[accepted].reshape(-1, 7))
                    recorded = np.frombuffer(pick.read(3*u), dtype=np.uint8).reshape(u, 3)
                    actual = outcome(codes(data[desired].reshape(-1, 7)), req)
                    if q == 5:
                        check(np.array_equal(actual, history >> 7))
                    stale = outcome(codes(data[delayed].reshape(-1, 7)), req)
                    seen = outcome(known, req)
                    broad = free(known, req)
                    bound = brute(known, data[missing, :, :6], req, q == 3)
                    check(np.array_equal(np.column_stack((seen, broad, bound)), recorded))
                    flags = partition(actual, stale, seen, broad, bound)
                    name = f'{q}/{panel["mode"]}/{"ART"[origin]}'
                    add(parts[name], flags, weight)
        check(index == 2808 and not stream.read(1) and not pick.read(1))
    total = {}
    for q in ("3", "5", "all"):
        entries = [v for k, v in parts.items() if q=="all" or k[0] == q]
        total[q] = {w: sum([item[w] for item in entries], Counter()) for w in ("frequency", "unique")}
        if q != "all":
            counts = total[q]["unique"]
            before = baseline["stages"][int(q)-1]
            check(counts["total"] == before["withheld"])
            check(counts["stale_extra"]+counts["stale_miss"] == before["unsafe_queries"])
    return dict(parts=parts, overall=total)

def joint():
    source = json.loads(HISTORY.read_bytes())
    sets = []
    for s in range(3):
        groups = Counter()
        for c in CASES:
            (fresh, retained, wanted), _, _ = race("hint", {s: c}, [s], False, True)[s]
            # Suppress all rows of an unconfirmed directory, including old
            # rows that will turn out to have had unchanged values.
            allowed = (0, 0) if c[2] is None else retained
            groups[(fresh, allowed, retained, wanted)] += 1
        sets.append(groups)
    tally = Counter()
    for entries in product(*(x.items() for x in sets)):
        statuses, n = zip(*entries, strict=True)
        count = prod(n)
        if all(x[0] for x in statuses):
            tally["already_ready"] += count
            continue
        tally["pending"] += count
        a, b, c = [(sum(p[i][0] for p in statuses), sum(p[i][1] for p in statuses))
                   for i in (1, 2, 3)]
        seen, old, target = [bool(entries and not vetoes) for entries, vetoes in (a, b, c)]
        tally["yes"] += count*int(target)
        tally["stale_extra"] += count*int(old and not target)
        tally["stale_miss"] += count*int(not old and target)
        tally["seen_extra"] += count*int(seen and not target)
        tally["seen_miss"] += count*int(not seen and target)
        # Every slot uses the exact same structural vector. A missing label
        # may still be an allow or veto. Only a confirmed veto dominates it.
        if a[1] > 0:
            check(not target)
            tally["certified_no"] += count
        else:
            tally["still_unknown"] += count
    original = source["occupancy"]["combined"]
    check(tally["pending"] == original["stopped"] and tally["already_ready"] == original["ready"])
    check(tally["stale_extra"] == original["would_enable"] and
          tally["stale_miss"] == original["would_suppress"])
    check(tally["yes"] == original["target"]-original["yes"])
    return dict(totals=tally, factors=list(map(len, sets)), histories=digest(HISTORY))


def main(path, early):
    start = now()
    frozen = json.loads((ROOT/"actions.json").read_bytes())
    check(frozen["baseline"] == digest(PREVIOUS))
    for key, d in frozen["files"].items():
        check(digest(ROOT/key) == d)
    check(digest(path) == frozen["packet"] and digest(early) == frozen["early"])
    replay = archive(path, early)
    times = dict(archive=elapsed(start))
    tick = now()
    synthetic = joint()
    times["joint"] = elapsed(tick)
    times["total"] = elapsed(start)
    return dict(archive=replay, synthetic=synthetic,
                files={k: digest(ROOT/k) for k in ("actions.json", "verify.py")}), times


if __name__ == "__main__":
    check(len(sys.argv) == 4)
    store(*main(Path(sys.argv[2]), Path(sys.argv[3])))
