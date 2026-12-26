"""Analytical supplement. This module never opens an SDK stream or its report."""
from collections import Counter
from functools import lru_cache
import json
from time import perf_counter_ns
from typing import NamedTuple

from .tree import Solver, answer, members


class Price(NamedTuple):
    errors: int
    reads: int
    demos: int

    def key(self, joint):
        if joint:
            return (self.errors+self.reads, self.errors, self.demos)
        return tuple(self)


class Action(Solver):
    def __init__(self, n):
        super().__init__(n)
        self.targets = tuple(x for x in range(1 << n) if 3 <= x.bit_count() < n)
        self.columns = [sum(answer(h, x) << i for i, h in enumerate(self.hypotheses))
                        for x in self.targets]
        self.loss = lru_cache(maxsize=None)(self._loss)
        self.cost = lru_cache(maxsize=None)(self._cost)

    def _loss(self, state):
        total = state.bit_count()
        counts = ((state & col).bit_count() for col in self.columns)
        return sum(min(d, total-d) for d in counts)

    def _sum(self, a, b, depth, joint):
        l = self.cost(a, depth-1, joint)
        r = self.cost(b, depth-1, joint)
        return Price(l.errors+r.errors, l.reads+r.reads+a.bit_count()+2*b.bit_count(),
                     l.demos+r.demos+a.bit_count()+b.bit_count())

    def _cost(self, state, depth, joint):
        best = Price(self.loss(state), 0, 0)
        if not depth or not best.errors:
            return best
        for a, b in self.transitions(state):
            test = self._sum(a, b, depth, joint)
            if test.key(joint) < best.key(joint):
                best = test
        return best

    def next_question(self, state, depth, joint):
        target = self.cost(self.canonical(state), depth, joint)
        if not target.demos:
            return None
        for q in self.menu:
            a, b = self.split(state, q)
            if a and b and self._sum(self.canonical(a), self.canonical(b), depth, joint) == target:
                return q
        raise ValueError("unrealizable cost")

    def direct_loss(self, state):
        tables = ((0, 1, 1, 1), (0, 1, 0, 0), (0, 1, 0, 1))
        votes = Counter()
        for i in members(state):
            mask, base, _ = self.hypotheses[i]
            for x in self.targets:
                votes[x] += base ^ tables[i%3][(mask & x).bit_count()]
        return sum(min(v, state.bit_count()-v) for v in votes.values())

    def audit(self, depth, joint):
        agenda = [(self.universe, 0, 0)]
        errors = reads = demos = 0
        distribution = Counter()
        while agenda:
            state, used, charge = agenda.pop()
            q = self.next_question(state, depth-used, joint)
            if q is None:
                errors += self.direct_loss(state)
                size = state.bit_count()
                reads += size*charge
                demos += size*used
                distribution[(used, charge, size)] += 1
            else:
                for value, child in enumerate(self.split(state, q)):
                    agenda.append((child, used+1, charge+value+1))
        actual = Price(errors, reads, demos)
        if self.cost(self.universe, depth, joint) != actual:
            raise ValueError("decision tree audit")
        return dict(**actual._asdict(), total=reads+errors+len(self.hypotheses)*len(self.targets),
                    leaves=[[*key, v] for key, v in sorted(distribution.items())])


def independent_limit(n, depth, maximum):
    """Can the action loss be at most maximum? Retain all unsymmetrized subsets."""
    if maximum < 0:
        return False, 0
    states = []
    for m in range(1 << n):
        if m.bit_count() != 3:
            continue
        for base in (0, 1):
            for pattern in ((0, 1, 1, 1), (0, 1, 0, 0), (0, 1, 0, 1)):
                states.append(tuple(base ^ pattern[(q & m).bit_count()] for q in range(1 << n)))
    matrix = [sum(flag << row for row, flag in enumerate(column)) for column in zip(*states)]
    tests = [bits for x, bits in enumerate(matrix) if x.bit_count() in (0, 1, 2, n)]
    scores = [bits for x, bits in enumerate(matrix) if 3 <= x.bit_count() < n]
    distinct = len({tuple(row[x] for x in range(1 << n) if 3 <= x.bit_count() < n)
                    for row in states})
    if distinct != len(states):
        raise ValueError("distinct-score capacity required")

    @lru_cache(maxsize=None)
    def reach(mask, levels, error):
        if mask.bit_count() > (1 << levels)+error:
            return False
        if mask.bit_count() == 1:
            return True
        if sum(min((a & mask).bit_count(), (~a & mask).bit_count()) for a in scores) <= error:
            return True
        if levels == 0:
            return False
        for key in tests:
            a, b = key & mask, ~key & mask
            if not a or not b:
                continue
            cap = 1 << (levels-1)
            for part in range(max(0, a.bit_count()-cap), 1+error-max(0, b.bit_count()-cap)):
                if reach(a, levels-1, part) and reach(b, levels-1, error-part):
                    return True
        return False

    yes = reach((1 << len(states))-1, depth, maximum)
    return yes, reach.cache_info().currsize


def analyze(n):
    start = perf_counter_ns()
    engine = Action(n)
    intrinsic = 6 if n == 5 else 8
    results = {}
    for depth in sorted({intrinsic, 7, len(engine.menu)}):
        results[str(depth)] = dict(action=engine.audit(depth, False), joint=engine.audit(depth, True))
    bound = results["7"]["action"]["errors"]
    independent, nodes = independent_limit(n, 7, bound-1)
    if independent:
        raise ValueError("lower bound violated")
    return dict(limits=results, impossible_below=bound, nodes=nodes,
                elapsed_ns=perf_counter_ns()-start)


if __name__ == "__main__":
    print(json.dumps({str(n): analyze(n) for n in (5, 6)}, sort_keys=True, indent=2))
