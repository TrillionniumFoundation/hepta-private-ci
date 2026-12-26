"""No selected prices, success labels, or unobserved options enter these rules."""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from math import factorial, prod

from ..direct_flight.simulator import check, digest
from ..direct_flight_period.policy import ORDER

SHAMS = tuple(f"sham{i}" for i in range(16))
NAMES = ("primary", "binary", "lag", "cycle")+SHAMS


def proxy(h, options=ORDER):
    check(isinstance(h, int) and 0 <= h <= 384, "change count")
    return min(options, key=lambda k: 70000*h*(k-1)+768*70*(48//k))


def decide(name, day, changes):
    d = len(changes)
    if name == "cycle":
        return (4, 8, 2)[d % 3]
    if d == 0 or (d == 1 and (name in SHAMS or name == "lag")):
        return 4
    if name == "lag":
        return proxy(changes[-2])
    if name in SHAMS:
        j = int(digest(["stale-implicit-v1", SHAMS.index(name), day]), 16) % (d-1)
        return proxy(changes[j])
    return proxy(changes[-1], (8, 4) if name == "binary" else ORDER)


def verify(name, day, tables, selected):
    past = [sum((x ^ y).bit_count() for x, y in zip(a.to_bytes(48, "little"), b.to_bytes(48, "little")))
            for a, b in zip(tables, tables[1:])]
    t = len(past)
    k = 4
    if name == "cycle":
        k = (4, 8, 2)[t % 3]
    elif name in ("primary", "binary") and past or name not in ("primary", "binary") and t >= 2:
        if name in SHAMS:
            index = int(digest(["stale-implicit-v1", int(name[4:]), day]), 16) % len(past[:-1])
        else:
            index = -2 if name == "lag" else -1
        candidates = [n for n in ORDER if name != "binary" or n in (4, 8)]
        k = min(candidates, key=lambda n: Fraction(7*past[index]*(n-1), 768)+Fraction(70*48, 10000*n))
    check(k == selected, "independent choice")


def permutations(days, schedule):
    check(len(days) == len(schedule) and len(days) > 1, "permutation horizon")
    fixed = days[0][schedule[0]]
    counts = Counter(schedule[1:])
    initial = tuple(counts[k] for k in ORDER)

    @lru_cache(None)
    def solve(left):
        if not any(left):
            return 0, 0, 0, 1
        now = days[len(days)-sum(left)]
        total = count = 0
        minima, maxima = [], []
        for i, k in enumerate(ORDER):
            if left[i] > 0:
                value = now[k]
                child = left[:i]+(left[i]-1,)+left[i+1:]
                lo, hi, score, n = solve(child)
                minima.append(value+lo)
                maxima.append(value+hi)
                total += value*n+score
                count += n
        return min(minima), max(maxima), total, count

    lo, hi, total, count = solve(initial)
    size = len(schedule)-1
    check(factorial(size) == prod(factorial(v) for v in initial)*count, "distinct orders")
    check(total*size == count*sum(day[k]*n for day in days[1:] for k, n in counts.items()),
          "marginal value")
    return dict(minimum=lo+fixed, maximum=hi+fixed, numerator=total+fixed*count, count=count)
