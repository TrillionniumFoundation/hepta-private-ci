"""Independent exact checks of admission limits on frozen candidate streams."""
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
from math import comb


def _check(t, h, z, d):
    if any(type(x) is not int or x < 0 for x in (t, h, z, d)) or h+z > t or d == 0:
        raise ValueError("need T >= h+z, integer counts, d >= 1")


def limits(t, h, z, d):
    """All reachable final (false, hit) counts under arbitrary orders. d=1 means uncapped."""
    _check(t, h, z, d)
    return {f: (max(0, h+z-d*f), h)
            for f in range((z+d-1)//d, min(z, (t+d-1)//d)+1)}


def witness(t, h, z, d, false, hits):
    """Each trial is True for would hit, False for would miss, None for no candidate."""
    interval = limits(t, h, z, d).get(false)
    if interval is None or hits < interval[0] or hits > interval[1]:
        raise ValueError("impossible joint outcome")
    slots = [None]*t
    suffix = z+h-hits
    misses = z
    for i in range(false):
        end = min((i+1)*d, t)
        k = min(end-i*d, suffix-(false-i-1))
        wrong = min(k, misses-(false-i-1))
        slots[end-k:end] = [False]*wrong+[True]*(k-wrong)
        suffix -= k
        misses -= wrong
    for i, choice in enumerate(slots):
        if choice is None and hits:
            slots[i] = True
            hits -= 1
    assert suffix == misses == hits == 0
    return tuple(slots)


def prefix(choices, capacities):
    """Offline check using a running maximum, accepts any nondecreasing integer capacities."""
    steps = []
    total_false = over = admitted = last = offered_hits = 0
    for choice, cap in zip(choices, capacities, strict=True):
        if type(cap) is not int or cap < last or not (choice is None or type(choice) is bool):
            raise ValueError("ordered caps and boolean candidates required")
        last = cap
        if choice is True:
            offered_hits += 1
            admitted += (total_false-over < cap)
        if choice is False:
            total_false += 1
        over = max(over, total_false-cap)
        steps.append((total_false-over, admitted, over, offered_hits-admitted))
    return steps


@lru_cache(maxsize=256)
def arrangements(t, z, d):
    """Exact counts of placements of z false candidates and their denied non-false slots, by F."""
    _check(t, 0, z, d)
    states = {(0, 0): (1, 0)}
    for i in range(t):
        cap = 1+i//d
        next_states = defaultdict(lambda: [0, 0])
        for (seen, f), (ways, denied) in states.items():
            if seen < z:
                cell = next_states[seen+1, f+(f < cap)]
                cell[0] += ways
                cell[1] += denied
            if i-seen < t-z:
                cell = next_states[seen, f]
                cell[0] += ways
                cell[1] += denied+(ways if f == cap else 0)
        states = next_states
    out = tuple(sorted((f, ways, denied) for (n, f), (ways, denied) in states.items() if n == z))
    assert sum(ways for _, ways, _ in out) == comb(t, z)
    return out


def random_order(t, h, z, d):
    """Exact mass of F and conditional mean of hits for uniform permutations of frozen labels."""
    _check(t, h, z, d)
    return {f: (Fraction(ways, comb(t, z)),
                h-Fraction(h*denied, (t-z)*ways) if t > z else Fraction(0))
            for f, ways, denied in arrangements(t, z, d)}
