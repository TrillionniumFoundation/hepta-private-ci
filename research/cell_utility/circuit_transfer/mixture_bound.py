"""Exact all-mixture bound. Loss ticks are tenths, costs are 1/100 per action."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as Q
from math import gcd


@dataclass(frozen=True)
class Law:
    # Each bin is (loss tick, count). Only mean action count enters the objective.
    bins: tuple
    calls: int

    def __post_init__(self):
        if (not isinstance(self.bins, tuple) or not self.bins
                or any(type(x) is not int or type(v) is not int or v <= 0 for x, v in self.bins)
                or tuple(x for x, _ in self.bins) != tuple(sorted(set(x for x, _ in self.bins)))
                or type(self.calls) is not int or self.calls < self.n):
            raise ValueError("finite loss law")

    @property
    def n(self):
        return sum(v for _, v in self.bins)

    def line(self, e):
        # 200*n*F evaluated at eta=e/10.
        return sum(v*(-20*x-100*max(x-e, 0)-5*e) for x, v in self.bins) - 2*self.calls

    def j(self):
        # Evaluate by sorting and splitting the boundary atom, independent of line().
        remaining = self.n
        tail = 0
        for loss, k in self.bins[::-1]:
            take = min(remaining, 20*k)
            tail += loss*take
            remaining -= take
            if not remaining:
                break
        return Q(-20*sum(x*v for x,v in self.bins)-5*tail-2*self.calls, 200*self.n)


def merge(laws, atom_weights=None):
    if atom_weights is None:
        atom_weights = [1]*len(laws)
    bins, calls = Counter(), 0
    for law, weight in zip(laws, atom_weights, strict=True):
        if type(weight) is not int or weight <= 0:
            raise ValueError("positive atom weight")
        calls += weight*law.calls
        for x, k in law.bins:
            bins[x] += weight*k
    return Law(tuple(sorted(bins.items())), calls)


def attainable(before, after, witness):
    indices, w = zip(*witness)
    if not 1 <= len(set(indices)) == len(indices) <= 2 or any(
            type(i) is not int or not 0 <= i < len(before) for i in indices):
        raise ValueError("witness")
    return (merge([after[i] for i in indices], w).j()
            - merge([before[i] for i in indices], w).j())


def changes_at_crossings(new):
    # For each pair, loss mass above a cut is nonincreasing in the cut.
    # The >= variant is the preceding > cut on the pooled support.
    rem = [19*row.n for row in new]
    events = {}
    for i, law in enumerate(new):
        for x, count in law.bins:
            events.setdefault(x, []).append((i, count))
    pairs = set()
    for x in sorted(events):
        for i, count in events[x]:
            rem[i] -= 20*count
        positive = [i for i,v in enumerate(rem) if v > 0]
        negative = [i for i,v in enumerate(rem) if v < 0]
        for i in positive:
            for j in negative:
                # Absolute unnormalized atom weights, not probability of a group.
                a, b = -rem[j], rem[i]
                g = gcd(a, b)
                pairs.add(tuple(sorted(((i, a//g), (j, b//g)))))
    return sorted(pairs)


def bound(before, after):
    if not before or len(before) != len(after) or any(
            u.n != v.n for u, v in zip(before, after)):
        raise ValueError("paired laws")
    singles = [v.j()-u.j() for u,v in zip(before, after)]
    smallest = min(singles)
    witness = ((singles.index(smallest), 1),)
    best = smallest
    cells = changes_at_crossings(after)
    if cells:
        def matrix(rows):
            ticks = sorted(set(x for law in rows for x, _ in law.bins))
            return [[row.line(e) for e in ticks] for row in rows]

        old, new = matrix(before), matrix(after)
        for pair in cells:
            (i, a), (j, b) = pair
            def high(m):
                return max(a*x+b*y for x,y in zip(m[i],m[j]))
            denominator = 200*(a*before[i].n+b*before[j].n)
            raw = high(new)-high(old)
            if raw*best.denominator < best.numerator*denominator:
                best = Q(raw, denominator)
                witness = pair
    if best != attainable(before, after, witness):
        raise ValueError("primal witness")
    equal_atoms = merge(after).j()-merge(before).j()
    if best > equal_atoms:
        raise ValueError("pooled contradiction")
    return dict(worst=str(best), endpoint=str(smallest), pooled=str(equal_atoms),
                witness=[list(w) for w in witness], crossings=len(cells),
                wins=sum(d > 0 for d in singles), ties=singles.count(0),
                losses=sum(d < 0 for d in singles))
