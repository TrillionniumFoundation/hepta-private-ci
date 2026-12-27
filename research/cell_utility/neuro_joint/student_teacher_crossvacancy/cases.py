"""Explicit checked examples of replacement, absence and reuse under all four formats."""
from collections import Counter
from itertools import product
from .node import deliver, offer, EMPTY
from ..student_teacher_crosssync.state import Receiver, check, HEADER, MODES, bit, request, PUSH

Q = bytes(range(1, 7))
ALLOW = (Q+b"\0")*4
VETO = (Q+b"\1")*4
# Old version, known active, present, new version, new active, replacement.
CASES = {
    "still_empty": (1, False, False, 1, False, False),
    "new": (1, False, False, 2, True, False),
    "retained": (1, True, True, 1, True, False),
    "withdraw": (1, True, True, 2, False, False),
    "replace": (1, True, True, 2, True, True),
    "skip": (1, True, True, 3, True, True),
    "missing": (1, True, False, 1, True, False),
}
POLICIES = (*MODES, "empty")


def stamp(pair, old):
    i = 0 if old else 3
    return pair[0][i], pair[1][i], int(pair[0][i+1])+2*int(pair[1][i+1])


def session(pair, s, mode):
    receiver = Receiver()
    receiver.open(1, 1)
    catalog, *data = deliver(s, stamp(pair, True), receiver.poll("push", s), (ALLOW, ALLOW))
    check(receiver.receive(s, catalog) == "applied")
    for cell in data:
        slot = HEADER.unpack_from(cell)[0] % 2
        if pair[slot][2]:
            check(receiver.receive(s, cell) == "applied")
    receiver.open(1, 2)
    for j in range(3):
        if j != s:
            packet, = deliver(j, (1, 1, 0), request(PUSH+j, 1, 2), (None, None))
            check(receiver.receive(j, packet) == "applied")
    current = stamp(pair, False)
    bodies = [VETO if row[5] else ALLOW for row in pair]
    ask = offer(receiver, s) if mode == "empty" else receiver.poll(mode, s)
    catalog, *frames = deliver(s, current, ask, bodies)
    total = len(ask)+len(catalog)+sum(map(len, frames))
    check(receiver.receive(s, catalog) == "applied")
    for i in range(2):
        if pair[i][0] != pair[i][3]:
            check(receiver.cells[2*s+i] is None)
    for frame in frames:
        check(receiver.receive(s, frame) in ("applied", "repeat"))
    if mode in ("pull", "empty"):
        for i in (0, 1):
            if bit(receiver.missing(s), i):
                check(not receiver.ready())
                get = receiver.fetch(s, i)
                value, = deliver(s, current, get, bodies)
                check(receiver.receive(s, value) == "applied")
                total += len(get)+len(value)
    check(receiver.ready())
    goal = [b if bit(current[2], i) else None for i, b in enumerate(bodies)]
    check(receiver.cells[2*s:2*s+2] == goal)
    correct = ALLOW in goal and VETO not in goal
    check(receiver.predict(Q) == correct)
    for k in range(145):
        expected = (2 if VETO in goal else int(ALLOW in goal)) if k in Q else 0
        check(receiver.code(k) == expected)
    return total, correct


def sweep():
    count = Counter()
    records = {}
    for names in product(CASES, repeat=2):
        pair = [CASES[name] for name in names]
        active = sum(x[4] for x in pair)
        missing = sum(x[4] and not x[2] for x in pair)
        changed = sum(x[4] and x[2] and x[0] != x[3] for x in pair)
        demand = missing+changed
        totals = dict(push=15+35*active, pull=15+42*demand, have=20+35*demand,
                      empty=15+35*demand+7*changed)
        for s in range(3):
            outputs = set()
            for mode in POLICIES:
                fee, action = session(pair, s, mode)
                check(fee == totals[mode])
                outputs.add(action)
            check(len(outputs) == 1)
        count["covered"] += 1
        count["lower"] += changed == 0
        count["tied_best"] += totals["empty"] == min(totals.values())
        count["strict_loss"] += totals["empty"] > min(totals.values())
        records["+".join(names)] = dict(bytes=totals, action=outputs.pop())
    return dict(counters=count, table=records)


if __name__ == "__main__":
    print(sweep()["counters"])
