"""Exact binary decision trees. No service/evaluation feedback enters this solver."""
from collections import Counter
from functools import lru_cache
from itertools import permutations, product, groupby
from typing import NamedTuple


def outcomes(n):
    return tuple(product((x for x in range(1 << n) if x.bit_count() == 3),
                         (0, 1), ("any", "one", "parity")))


def answer(hypothesis, query):
    mask, base, family = hypothesis
    k = (mask & query).bit_count()
    flip = (k > 0 if family == "any" else k == 1 if family == "one" else k % 2)
    return int(base ^ flip)


def members(bits):
    while bits:
        low = bits & -bits
        yield low.bit_length()-1
        bits ^= low


class Value(NamedTuple):
    errors: int
    reads: int
    demos: int
    minimax: int


class Solver:
    def __init__(self, n):
        if n not in (5, 6):
            raise ValueError("finite study dimensions")
        self.n = n
        self.hypotheses = outcomes(n)
        self.universe = (1 << len(self.hypotheses))-1
        self.menu = tuple(x for x in range(1 << n) if x.bit_count() <= 2 or x+1 == 1 << n)
        self.yes = {x: sum(1 << j for j, h in enumerate(self.hypotheses) if answer(h, x))
                    for x in self.menu}
        # Every three-coordinate subset has six hypotheses (directions and families).
        self.edges = tuple(tuple(members(m)) for m, _, _ in self.hypotheses[::6])
        self.offsets = {e: 6*i for i, e in enumerate(self.edges)}
        self.canonical = lru_cache(maxsize=None)(self._canonical)
        self.value = lru_cache(maxsize=None)(self._value)
        self.transitions = lru_cache(maxsize=None)(self._transitions)
        self.order = lru_cache(maxsize=None)(self._order)

    def _order(self, coordinates):
        rename = {x: i for i, x in enumerate(coordinates)}
        return tuple(self.offsets[tuple(sorted(rename[k] for k in e))] for e in self.edges)

    def _canonical(self, s):
        # Canonical colored 3-uniform hypergraph, invariant to coordinate order only.
        # A coordinate is in at most ten triples. Four bits per color avoid carries.
        if s == self.universe:
            return s
        signatures = [0]*self.n
        blocks = []
        for j, edge in enumerate(self.edges):
            color = (s >> (6*j)) & 63
            if color:
                blocks.append((j, color))
                for k in edge:
                    signatures[k] += 1 << (4*color)
        key = signatures.__getitem__
        groups = [tuple(permutations(group)) for _, group in
                  groupby(sorted(range(self.n), key=key), key=key)]
        best = self.universe
        for parts in product(*groups):
            order = self.order(sum(parts, ()))
            best = min(best, sum(col << order[j] for j, col in blocks))
        return best

    def split(self, s, q):
        right = s & self.yes[q]
        return s ^ right, right

    def _transitions(self, s):
        unique = set()
        for q in self.menu:
            left, right = self.split(s, q)
            if left and right:
                unique.add((self.canonical(left), self.canonical(right)))
        return sorted(unique, key=lambda z: abs(z[0].bit_count()-z[1].bit_count()))

    def _pair(self, left, right, depth):
        z = self.value(left, depth-1)
        y = self.value(right, depth-1)
        count = left.bit_count()+right.bit_count()
        return Value(z.errors+y.errors, count+right.bit_count()+z.reads+y.reads,
                     count+z.demos+y.demos, max(1+z.minimax, 2+y.minimax))

    def _value(self, s, depth):
        count = s.bit_count()
        best = Value(count-1, 0, 0, 0)
        if count < 2 or depth == 0:
            return best
        limit = 1 << (depth-1)
        for left, right in self.transitions(s):
            if max(0, left.bit_count()-limit)+max(0, right.bit_count()-limit) > best.errors:
                continue
            candidate = self._pair(left, right, depth)
            if candidate.errors < best.errors:
                best = candidate
            elif candidate.errors == best.errors:
                # The last field is a separate objective; do not claim one policy
                # simultaneously attains the expected- and worst-cost optima.
                best = Value(*min(best[:3], candidate[:3]), min(best.minimax, candidate.minimax))
        return best

    def query(self, s, depth, *, worst=False):
        target = self.value(self.canonical(s), depth)
        if depth == 0 or s.bit_count() == 1:
            return None
        for q in self.menu:
            left, right = self.split(s, q)
            if not left or not right:
                continue
            option = self._pair(self.canonical(left), self.canonical(right), depth)
            if (option.errors == target.errors and
                    (option.minimax == target.minimax if worst else option[:3] == target[:3])):
                return q
        raise ValueError("cannot realize optimum")

    def certificate(self, depth, *, worst=False):
        queue = [(self.universe, (), 0)]
        errors = reads = demos = worst_read = 0
        histogram = Counter()
        while queue:
            s, path, cost = queue.pop()
            q = self.query(s, depth-len(path), worst=worst)
            if q is None:
                n = s.bit_count()
                errors += n-1
                reads += n*cost
                demos += n*len(path)
                worst_read = max(worst_read, cost)
                histogram[(len(path), cost, n)] += 1
            else:
                if q in path:
                    raise ValueError("duplicate question")
                for response, child in enumerate(self.split(s, q)):
                    queue.append((child, path+(q,), cost+1+response))
        result = Value(errors, reads, demos, worst_read)
        optimal = self.value(self.universe, depth)
        if not (result.errors == optimal.errors and
                (result.minimax == optimal.minimax if worst else result[:3] == optimal[:3])):
            raise ValueError("policy cost mismatch")
        return dict(errors=errors, reads=reads, demos=demos, worst=worst_read,
                    leaves=[[*k, v] for k, v in sorted(histogram.items())])


def manual(engine, s, route, history):
    n = engine.n
    if not history:
        return 0
    base = history[0][1]
    yes = [x for x, sign in history if x.bit_count() == 1 and sign != base]
    units = sum(x.bit_count() == 1 for x, _ in history)
    if route == "old" and units < 5:
        return 1 << units
    if route == "manual" and len(yes) < 3 and units-len(yes) < n-3:
        return 1 << units
    if not any(x.bit_count() == 2 for x, _ in history):
        possible = {engine.hypotheses[i][0] for i in members(s)}
        if len(possible) != 1:
            raise ValueError("ambiguous active set")
        return sum(1 << i for i in list(members(possible.pop()))[:2])
    if route == "manual" and s.bit_count() > 1:
        return (1 << n)-1
    return None
