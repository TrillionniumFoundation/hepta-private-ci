"""Three physical tables. The host still recognizes predicates and updates the world."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sg_hia
from compose_cell import compile_ops, SOURCE
from sv_hia import _load, _check, need

PIN = "c8cb19e1ed5b8613c034799837664cef1a02c0be8a16bc8e768df8066b12c187"


def payload(which="planner"):
    if which == "planner":
        return _load("ip_weights.json", PIN)["planner"]
    return sg_hia.payload(which)


def expected(row, a, b, c, d):
    if row == 4:
        if d:
            return 0
        if a:
            return 3 if b and c else 2
        if b:
            return 4 if c else 1
        return 8
    if row == 5:
        if a:
            return 7
        if b:
            return 6
        return 5 if c or d else 0
    if row == 6:
        if not a:
            return 0
        if b:
            return 3 if d else 2
        return int(c)
    if not a:
        return 0
    if not b:
        return 1
    return (3 if d else 2) if c else 0


def verify(planner=None, selector=None, motor=None):
    actual = (planner, selector, motor)
    banks = []
    for which, received in zip(("planner", "selector", "motor"), actual):
        w = payload(which) if received is None else received
        _check(w)
        need(w == payload(which), "physical readback")
        banks.append(w)
    w, s, m = banks
    need(w[:4] == m[:4] == s[:4], "event rows")
    op, log = compile_ops()
    I = list(range(16))
    prefix = [op(I, w[i]) for i in range(4)]
    states = [op(prefix[i//4], w[i%4]) for i in I]
    active = set()
    for j, v in enumerate(states):
        need(v == [j]*16, "routing")
        bits = [bool(j & bit) for bit in (8, 4, 2, 1)]
        for r in range(4, 8):
            got = op(v, w[r])
            need(got == [expected(r, *bits)]*16, "decision")
            if r in (4, 5) and 1 <= got[0] <= 7:
                active.add(got[0])
        move = op(v, m[5])
        need(move == [4 if j//4 == j%4 else 0 if j//4 < j%4 else 2]*16, "priority")
    role = op(states[12], s[7])
    truth = op(op(role, [15]+list(range(15))), s[7])
    need(role == [4]*16 and truth == [8]*16, "eligibility")
    need(active == set(range(1, 8)) and log["good"] == 103, "coverage")
    SOURCE.check()
    return dict(vm=log, opcodes=sorted(active), planner=planner is not None,
                selector=selector is not None, motor=motor is not None)


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True))
