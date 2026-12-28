"""Score-only feasibility diagnostics for *constant* Ward weights."""
from dataclasses import dataclass

from ..selector import check


@dataclass(frozen=True)
class Curve:
    refit: float
    a: float
    g: float

    def __post_init__(self):
        check(self.a >= 0 and 0 <= self.refit <= 1 and abs(self.g) <= 1, "risk coefficients")

    def risk(self, w):
        return self.refit - self.a*w*(1-w) - self.g*w

    def minimum_at(self):
        if self.a == 0:
            return float(self.g > 0)
        return min(1., max(0., .5+.5*self.g/self.a))

    def reference(self, continuous):
        return self.risk(self.minimum_at()) if continuous else min(self.risk(z) for z in (0., .5, 1.))

    def interval(self, limit):
        # Return feasible inner endpoints. Bisect around a constrained minimizer.
        middle = self.minimum_at()
        if self.risk(middle) > limit:
            return None
        def edge(end):
            if self.risk(end) <= limit:
                return end
            left, right = middle, end
            for _ in range(60):
                candidate = (left+right)/2
                if self.risk(candidate) <= limit:
                    left = candidate
                else:
                    right = candidate
            return left
        return [edge(0.), edge(1.)]


def certificate(curves, continuous):
    refs = {name: c.reference(continuous) for name, c in curves.items()}

    def limits(tolerance):
        return {k: c.interval(refs[k]+tolerance) for k, c in curves.items()}

    def intersect(ranges):
        if any(v is None for v in ranges.values()):
            return None
        left = max(v[0] for v in ranges.values())
        right = min(v[1] for v in ranges.values())
        return [left, right] if left <= right else None

    low, high = -1., 1.
    for _ in range(55):
        t = (low+high)/2
        if intersect(limits(t)) is None:
            low = t
        else:
            high = t
    bracket = intersect(limits(high))
    check(bracket is not None and high-low < 1e-12, "bracket width")
    w = sum(bracket)/2
    errors = {name: c.risk(w)-refs[name] for name, c in curves.items()}
    check(abs(max(errors.values())-high) < 1e-12, "minimax mismatch")
    intervals = limits(.001)
    return dict(reference=refs, intervals=intervals, intersection=intersect(intervals),
                minmax_low=low, minmax_high=high, witness=w, excess_at_witness=errors)
