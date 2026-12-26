"""Analysis only. No service process can call this solver or issue auxiliary lessons."""
from functools import lru_cache
from itertools import combinations
import json

from ....tree import answer
from ..unfiltered.theory import ALL, WORLDS


def decision(worlds, loss, menu, cap):
    # Each candidate lecture may only be on a non-target input.
    questions = [(x, sum(answer(h, x) << j for j, h in enumerate(worlds))) for x in menu]
    full = (1 << len(worlds))-1
    bad = sum(1 << j for j, fail in enumerate(loss) if fail)

    @lru_cache(maxsize=65536)
    def feasible(state, depth):
        if (state & bad) in (0, state):
            return -1
        if not depth:
            return None
        for x, yes in questions:
            hi = state & yes
            if not hi or hi == state:
                continue
            if feasible(hi, depth-1) is not None and feasible(state ^ hi, depth-1) is not None:
                return x
        return None

    depth = next(d for d in range(cap+1) if feasible(full, d) is not None)
    table = dict(questions)

    def walk(state, bound):
        x = feasible(state, bound)
        if x == -1:
            return 0, 0, 0
        hi = state & table[x]
        am, ar, ac = walk(state ^ hi, bound-1)
        bm, br, bc = walk(hi, bound-1)
        return 1+max(am, bm), ar+br+state.bit_count()+hi.bit_count(), ac+bc+state.bit_count()

    witness, reads, lessons = walk(full, depth)
    if witness != depth:
        raise ValueError("depth certificate")
    first = feasible(full, depth)
    feasible.cache_clear()
    return dict(depth=depth, first=first, example_s_first_reads=reads,
                example_lessons=lessons)


def analyze():
    menu = [x for x in range(64) if x.bit_count() <= 2]
    worlds = [h for h in WORLDS if answer(h, 63)]
    gains = [sum(2*answer(h, x)-1 for x in ALL) for h in worlds]
    loss = [n < 0 for n in gains]
    probes = [sum(1+answer(h, x) for h in worlds) for x in menu]
    fixed = [2**i+2**j for start in (0, 3)
             for i, j in combinations(range(start, start+3), 2)]
    patterns = {}
    for h, bad in zip(worlds, loss, strict=True):
        pattern = tuple(answer(h, x) for x in fixed)
        if patterns.setdefault(pattern, bad) != bad:
            raise ValueError("ambiguous fixed certificate")
    return dict(avoidable=sum(-n for n in gains if n < 0), first_min_reads=min(probes),
                fixed=fixed, fixed_reads=sum(sum(1+answer(h, x) for h in worlds) for x in fixed),
                decision=decision(worlds, loss, menu, len(fixed)))


if __name__ == "__main__":
    print(json.dumps(analyze(), sort_keys=True, separators=(",", ":")))
