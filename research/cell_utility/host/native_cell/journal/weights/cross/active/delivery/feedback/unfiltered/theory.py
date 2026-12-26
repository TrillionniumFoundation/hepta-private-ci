"""Public feature intersections determine the initial query mask before any answer."""
from collections import Counter
from itertools import product
import json
from math import comb

from ....tree import answer
from ..policy import MAIN, Policy, WORLDS
from ..utility.theory import EXAMPLE, PANEL

ALL = (EXAMPLE, *PANEL)
LESSONS = tuple(x for x in range(64) if x not in ALL)


def votes(z, x):
    cells = ((x & z).bit_count(), (z & ~x).bit_count(),
             (x & ~z).bit_count(), 6-(x | z).bit_count())
    count = 0
    for indices in product(*(range(n+1) for n in cells)):
        if sum(indices) != 3:
            continue
        a, b, c, _ = indices
        old, new = a+b, a+c
        flips = int(bool(old) != bool(new))+int((old == 1) != (new == 1))+(old+new) % 2
        weight = 1
        for size, selected in zip(cells, indices, strict=True):
            weight *= comb(size, selected)
        count += weight*flips
    return count


def choose():
    def loss(z):
        scores = [abs(votes(z, x)-30) for x in ALL]
        return -sum(scores), sum(bool(v) for v in scores), z
    return min(LESSONS, key=loss)


def order(z, inputs):
    weights = {x: abs(30-votes(z, x)) for x in inputs}
    return tuple(sorted((x for x in inputs if weights[x]), key=lambda x: (-weights[x], x)))


def rule(n, observed):
    if observed not in (0, 1):
        raise ValueError("requires a live observation")
    return int(n < 30 if observed else n > 30)


def curve(z, inputs):
    gains = sorted((abs(30-votes(z, x)) for x in inputs), reverse=True)
    saved = 0
    result = [dict(cap=0, queries=0, saved=0, low=0, high=0)]
    for i, gap in enumerate(gains, 1):
        saved += 2*gap
        count = sum(bool(d) for d in gains[:i])
        result.append(dict(cap=i, queries=count, saved=saved,
                           low=saved//2-30*count, high=saved//2+30*count))
    return result


def summary(z, inputs):
    mask = set(order(z, inputs))
    stats = Counter()
    for world in WORLDS:
        label = answer(world, z)
        model = Policy("vote", [(z, label)])
        for x in inputs:
            n = votes(z, x)
            act = rule(n, label)
            if act != model.predict(x) or (act and x not in mask):
                raise ValueError("inconsistent strategy")
            y = answer(world, x)
            stats.update(help=int(act and y), harm=int(act and not y),
                         saved=y-int(act != y), cold=y, misses=int(act != y))
    points = curve(z, inputs)
    last = points[-1]
    if (stats["help"], -stats["harm"], stats["saved"]) != (last["high"], last["low"], last["saved"]):
        raise ValueError("selective permissions")
    return dict(questions=len(mask), inputs=len(inputs), totals=stats, curve=points)


def analyze():
    if len(LESSONS) != 23 or set(ALL) != set(MAIN):
        raise ValueError("overlapping tasks")
    by_size = {}
    for z in LESSONS:
        key = str(z.bit_count())
        point = curve(z, ALL)[-1]
        if point != by_size.setdefault(key, point):
            raise ValueError("inconsistent symmetry")
    selected = choose()
    return dict(selected=selected, classes=by_size,
                spontaneous=summary(EXAMPLE, PANEL), prior=summary(selected, ALL))


if __name__ == "__main__":
    print(json.dumps(analyze(), sort_keys=True, separators=(",", ":")))
