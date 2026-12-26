"""All policies are fixed from the public family, menu and consent calendar."""
from dataclasses import dataclass
from functools import lru_cache
import json
from typing import NamedTuple

from ..policy import SUPPORT, UNIVERSE
from ..unfiltered.theory import ALL, LESSONS


class Price(NamedTuple):
    cost: int
    teaching: int
    questions: int

    def plus(self, other):
        return Price(*(a+b for a, b in zip(self, other, strict=True)))


ZERO = Price(0, 0, 0)


@dataclass
class Plan:
    inputs: tuple
    consent: frozenset
    start: int
    policy: dict
    values: dict
    fixed: int

    def select(self, arm, i, state, used):
        if used or arm == "natural":
            return None
        if arm == "fixed":
            if i:
                raise ValueError("missing fixed question")
            return self.fixed
        if arm not in ("option", "hand"):
            raise ValueError("unknown policy")
        return self.policy[i, state]


def build(inputs, consent, menu=LESSONS, universe=UNIVERSE):
    if not menu or not inputs or set(menu) & set(inputs):
        raise ValueError("disjoint nonempty domains")
    inputs, consent = tuple(inputs), frozenset(consent)
    if not consent <= set(range(len(inputs))):
        raise ValueError("bad calendar")
    policy = {}

    def serve(i, state, available):
        high = state & SUPPORT[inputs[i]]
        low = state ^ high
        misses = min(high.bit_count(), low.bit_count())
        subgroups = (high, low) if i in consent else (state,)
        result = Price(misses, 0, 0)
        for child in subgroups:
            if child:
                result = result.plus(solve(i+1, child, available))
        return result

    def teach(i, state, x):
        high = state & SUPPORT[x]
        low = state ^ high
        reads = state.bit_count()+high.bit_count()
        result = Price(reads, reads, state.bit_count())
        for child in (high, low):
            if child:
                result = result.plus(solve(i, child, False))
        return result

    @lru_cache(maxsize=None)
    def solve(i, state, available):
        if i == len(inputs):
            return ZERO
        wait = serve(i, state, available)
        if not available:
            return wait
        best = wait, -1
        for x in menu:
            if (state & SUPPORT[x]) not in (0, state):
                best = min(best, (teach(i, state, x), x))
        policy[i, state] = best[1] if best[1] >= 0 else None
        return best[0]

    natural = solve(0, universe, False)
    fixed, query = min((teach(0, universe, x), x) for x in menu)
    option = solve(0, universe, True)
    if not option <= min(natural, fixed):
        raise ValueError("infeasible price comparison")
    values = dict(natural=natural, fixed=fixed, option=option)
    solve.cache_clear()
    return Plan(inputs, consent, universe, policy, values, query)


def calendar(n):
    return {"none": (), "first": (0,), "early": (0, 1, 2),
            "spaced": tuple(range(0, n, 4)), "all": tuple(range(n))}


PARTS = (ALL[:20], ALL[20:])


def primary():
    return tuple(build(xs, calendar(len(xs))["early"]) for xs in PARTS)


def analyze():
    results = {}
    for j, inputs in enumerate(PARTS):
        table = results[str(j+1)] = {}
        for name, authorized in calendar(len(inputs)).items():
            plan = build(inputs, authorized)
            row = {}
            for mode, (cost, teaching, questions) in plan.values.items():
                row[mode] = dict(service_misses=cost-teaching, teaching_reads=teaching,
                                 questions=questions, all_reads=cost+len(inputs)*120)
            table[name] = dict(fixed=plan.fixed, option=plan.policy[0, UNIVERSE], values=row)
    return results


if __name__ == "__main__":
    print(json.dumps(analyze(), sort_keys=True, separators=(",", ":")))
