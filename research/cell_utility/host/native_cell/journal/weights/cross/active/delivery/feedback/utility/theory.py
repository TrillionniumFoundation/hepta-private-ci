"""Finite equal-prior and partial-identification calculations. No scoring access at decision time."""
from collections import Counter
from itertools import product
import json
from math import comb

from ....tree import answer
from ..policy import MAIN, WORLDS, Policy


EXAMPLE = 7
PANEL = tuple(x for x in MAIN if x != EXAMPLE)
PREFIXES = (0, 1, 4, 10, 20, 40)


def orbit(x):
    return ((x & 7).bit_count(), (x & 56).bit_count())


def disagreement(a, b):
    # Four disjoint cells of a mask under the teaching and target bits.
    sizes = a, 3-a, b, 3-b
    flips = total = 0
    for i, j, k, l in product(*(range(n+1) for n in sizes)):
        if i+j+k+l != 3:
            continue
        ways = (comb(a, i)*comb(3-a, j)*comb(b, k)*comb(3-b, l))
        old, new = i+j, i+k
        changed = int(bool(old) != bool(new))+int((old == 1) != (new == 1))+(old+new) % 2
        flips += ways*changed
        total += 3*ways
    if total != 60:
        raise ValueError("incomplete combination count")
    return flips


def directory():
    return {key: disagreement(*key) for key in {orbit(x) for x in PANEL}}


def first(table, x, observed):
    if type(observed) is not int or observed not in (0, 1):
        raise ValueError("missing teaching bit")
    votes = table[orbit(x)]
    return int(votes < 30 if observed else votes > 30)


def worlds():
    return tuple(h for h in WORLDS if answer(h, EXAMPLE) == 0)


def bands(rows, learned):
    # For each hidden context, expose only a prefix of the first-hit bits.
    # Either the action with or the action without the lesson suffices to reconstruct those labels.
    results = {}
    for k in PREFIXES:
        missing = sum(learned[k:])
        lower, upper, broad_lo, broad_hi, widths = [], [], [], [], []
        dist = Counter()
        for truth, delta in rows:
            options = [sum(values) for labels, values in rows if truth[:k] == labels[:k]]
            lo, hi = min(options), max(options)
            center = sum(delta[:k])
            if not center-missing <= lo <= sum(delta) <= hi <= center+missing:
                raise ValueError("invalid range")
            lower.append(lo)
            upper.append(hi)
            broad_lo.append(center-missing)
            broad_hi.append(center+missing)
            widths.append(hi-lo)
            dist.update(exact=int(lo == hi), always_help=int(lo > 0), always_harm=int(hi < 0),
                        sign_open=int(lo <= 0 <= hi))
        results[str(k)] = dict(raw=[sum(broad_lo), sum(broad_hi)], joint=[sum(lower), sum(upper)],
                               worst_width=max(widths), **dist)
    return results


def analyze():
    eligible = worlds()
    if len(eligible) != 60 or len(PANEL) != 40:
        raise ValueError("panel")
    table = directory()
    policy = Policy("vote", [(EXAMPLE, 0)])
    learned = tuple(first(table, x, 0) for x in PANEL)
    pairs, spread, cells = [], Counter(), {}
    for x, action in zip(PANEL, learned, strict=True):
        votes = sum(answer(h, x) for h in eligible)
        a, b = orbit(x)
        if votes != table[a, b] or action != policy.predict(x):
            raise ValueError("orbit mismatch")
        totals = cells.setdefault(f"{a},{b}", Counter())
        totals.update(inputs=1, yes=votes, cold_misses=votes, misses=min(votes, 60-votes))
    for h in eligible:
        labels = tuple(answer(h, x) for x in PANEL)
        values = tuple(y-int(y != a) for y, a in zip(labels, learned, strict=True))
        spread[str(sum(values))] += 1
        pairs.append((labels, values))
    total = sum(sum(d) for _, d in pairs)
    complementary = sum(sum(y-int(y != a) for x, a in zip(PANEL, learned, strict=True)
                            for y in (answer(h, x),)) for h in WORLDS if h not in eligible)
    cold = sum(sum(row) for row, _ in pairs)
    if total != -complementary or cold-total != sum(c["misses"] for c in cells.values()):
        raise ValueError("complement")
    return dict(worlds=len(eligible), tests=len(PANEL), changes=sum(learned),
                taught_misses=cold-total, cold_misses=cold, saved=total,
                opposite=complementary, gains=spread, orbits=cells,
                bands=bands(pairs, learned))


if __name__ == "__main__":
    print(json.dumps(analyze(), sort_keys=True, separators=(",", ":")))
