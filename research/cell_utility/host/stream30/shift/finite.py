"""Finite enumeration of possibilities, with no access to a timing run or to service data."""
from itertools import product
from collections import Counter
import json

from .rule import Rule

# Any fixed permutation and any fixed ordering are equivalent by relabeling.
BASIS = tuple(range(6))
MODES = "VRQHS"


def suffix(offsets, mode):
    rule = Rule(mode) if mode != "V" else None
    # First round after a version change. All ordinary completions approved.
    if rule is not None:
        for i, b in enumerate(BASIS):
            rule.confirmed(i, b, BASIS if mode in "HS" else ())
    right = wrong = empty = 0
    for i, shift in enumerate(offsets):
        prior = BASIS if mode in "HS" else ()
        guess = rule.read(i, prior) if rule is not None else BASIS[i]
        outcome = (BASIS[i]+shift) % 6
        if guess is None:
            empty += 1
        elif guess == outcome:
            right += 1
        else:
            wrong += 1
        if rule is not None:
            rule.confirmed(i, outcome, prior)
    assert right+wrong+empty == 6
    return right, wrong, empty, 6+wrong


def exact():
    out = {}
    for kind in ("common", "separate"):
        states = 6 if kind == "common" else 6**6
        totals = {}
        for mode in MODES:
            grid = ([(i,)*6 for i in range(6)] if kind == "common" else
                    product(range(6), repeat=6))
            hist = Counter(suffix(state, mode) for state in grid)
            assert sum(hist.values()) == states
            sums = [sum(event[i]*count for event, count in hist.items()) for i in range(4)]
            if kind == "separate":
                assert sums[1] == 5*sums[0] and sums[3] == states*6+sums[1]
            totals[mode] = dict(sum=sums, histogram=[list(key)+[v] for key, v in sorted(hist.items())])
        assert totals["R"] == totals["V"]
        assert totals["H"] == totals["Q"]
        if kind == "common":
            assert totals["V"]["sum"] == [6, 30, 0, 66]
            assert totals["Q"]["sum"] == [31, 5, 0, 41]
            assert totals["S"]["sum"] == [6, 5, 25, 41]
        out[kind] = dict(cases=states, counts=totals)
    return out


if __name__ == "__main__":
    print(json.dumps(exact(), separators=(",", ":")))
