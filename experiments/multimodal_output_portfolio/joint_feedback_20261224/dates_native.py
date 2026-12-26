"""Independent Q24 replay at every possible delivery prefix, including late charge release."""
import json
import os
from pathlib import Path
import sys
import numpy as np

from av_data import dump
from native_debit import bind, ROOT, ELF, digest
from debit import reserve, UNIT, PRICES
from resource_opt import require

CHARGE = (0, UNIT//4, UNIT//4, UNIT//2)


def replay(debit, get, deliver):
    cash, future = 15*UNIT, UNIT
    total = (0, 0, 0, 0)
    for t, fee in enumerate(CHARGE):
        future -= fee
        a, expected = get(t)
        receipt = reserve(debit, total, a, cash)
        if receipt is None:
            return None
        total, cash = receipt
        if cash+future != expected:
            return None
        if deliver(t):
            return total, cash+future
    return None


def run(image, root):
    fn = bind(image)
    ref = json.loads((ROOT/"dates-results.json").read_bytes())
    trace = root/"dates"/"private.dat"
    require(digest(trace) == ref["trace"] and digest(ROOT/"dates-freeze.json") == ref["freeze"],
            "table identity")
    paths = np.fromfile(trace, dtype="<u4").reshape(-1, 4, 5)
    require(len(paths) == ref["plans"], "rows")
    counts = [0, 0]
    stops = [0]*4
    refused = 0

    def debit(*args):
        counts[0] += 1
        return fn(*args)

    for path in paths:
        rows = path.tolist()
        correct = [0]*4
        paid = 0
        for end in range(4):
            def fetch(t):
                require(t <= end, "lookahead")
                counts[1] += 1
                return rows[t][:4], rows[t][4]
            outcome = replay(debit, fetch, lambda t: t == end)
            paid += CHARGE[end]
            correct = [x+y for x, y in zip(correct, rows[end][:4], strict=True)]
            left = 16*UNIT-paid-sum(c*z for c, z in zip(PRICES, correct))
            require(outcome == (tuple(correct), left), "reconciliation")
            stops[end] += 1
        for bad in (([0, 0, 0, UNIT], 0), (rows[0][:4], rows[0][4]+1)):
            def forbidden(t):
                require(t == 0, "read after invalid")
                return bad
            require(replay(fn, forbidden, lambda t: False) is None, "refusal")
            refused += 1
    require(counts == [40*len(paths), 10*len(paths)], "invocations")
    return dict(shared=ELF, trace=ref["trace"], plans=len(paths), stops=stops,
                reads=counts[1], calls=counts[0], refused=refused, mismatch=0)


if __name__ == "__main__":
    r = run(Path(sys.argv[1]), Path(os.environ["AV_CACHE"]))
    print(dump(ROOT/"dates-native.json", r))
