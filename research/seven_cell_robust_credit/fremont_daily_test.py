"""Arithmetic, daily allocation, transcript and negative checks before scoring Fremont."""
from fractions import Fraction
from itertools import combinations, product
from pathlib import Path
import sys

from fremont_daily import (LIMIT, NAMES, SCALE, STARTS, budget, check, engine, evaluate,
                           fingerprint, fit, optimize, pick, score, tasks, wire)


def test(wheel):
    batch = []
    for t in range(26):
        xs = [(h, h + 24 * (t % 2), (t * 9 + h) % 21) for h in range(24)]
        ys = [(h * h + t) % 12 for h in range(24)]
        batch.append((str(t), xs, ys))
    model = fit(batch)
    tested = 0
    for j, x in product(range(48), [0, 3, 10, 19, 1_000_000]):
        pairs = [(a, y) for _, features, labels in batch
                 for (_, k, a), y in zip(features, labels, strict=True) if k == j]
        d = sum(abs(a - y) for a, y in pairs)
        q = Fraction((x + 20) * d, sum(a + 20 for a, y in pairs))
        r = Fraction(sum(abs(x - y) for a, y in pairs), len(pairs))
        l = abs(Fraction(sum(y for a, y in pairs), len(pairs)) - x)
        for n, expected in zip(NAMES, [x, q, r, l, Fraction(d, len(pairs)), (q + r)/2], strict=True):
            check(score(n, j, x, model) == int(expected * SCALE))
            tested += 1
    for n in NAMES:
        for _, xs, ys in batch:
            views = xs[:11]
            got = pick(n, views, model)
            scores = {h: score(n, j, x, model) for h, j, x in views}
            best = min(combinations(scores, 2), key=lambda c: -sum(scores[i] for i in c))
            check(got == list(best))
        q = evaluate(batch, n, model)
        swapped = evaluate([(t, xs, [999999] * len(ys)) for t, xs, ys in batch], n, model)
        check(q["actions"] == swapped["actions"] and q["loss"] != swapped["loss"])
        check(q["fees"] == 26 * 6 * 20)
    module = engine(wheel)
    trials = []
    for seed, start in product(range(8), STARTS):
        def measure(n, i):
            j = NAMES.index(n)
            if seed in (0, 1):
                return (LIMIT - 1) * seed
            if seed == 2:
                return (5 - j) * 100 if i < 6 else j * 100
            return ((j + seed + 1) * 85993 * (i + 3) + i**2) % LIMIT
        e, a = optimize(module, 2013 + seed, start, measure, "E")
        h, b = optimize(module, 2013 + seed, start, measure, "H")
        check(a == b and e == a["external"] and h in a["accepted"])
        charge = budget(tasks(batch), a["trace"])
        check(charge["calls"] == 60 + 4 * len(a["accepted"]))
        check(charge["fees"] == 5 * charge["repeated_labels"])
        if seed in (0, 1):
            check(e == h == start)
        if seed == 2:
            check(e != h)
        trials.append([a, e, h, charge])
    return dict(arithmetic=tested, optimum=26 * len(NAMES), trials=len(trials),
                trace=fingerprint(trials))


if __name__ == "__main__":
    sys.stdout.buffer.write(wire(test(Path(sys.argv[1]))))
