"""New finite interval witnesses: centered variance and integer sqrt, no DS import.

The existing independent gate uses pairwise variance and square comparisons;
it does not import this implementation or find square roots.
"""
from fractions import Fraction as F
from math import isqrt
import wa_contract as C
from wa_io import need
from wa_graph import bounded, ivwire


class Work:
    def __init__(self, check):
        self.check = check
        self.enclosures = self.points = self.sqrts = self.variance_terms = 0
    def outward(self, a, b):
        self.check(); a, b = bounded(a), bounded(b); need(a <= b, 'Ordered exact interval')
        return F((a.numerator * C.GRID) // a.denominator, C.GRID), -F(((-b).numerator * C.GRID) // b.denominator, C.GRID)
    def box(self, v):
        a, b = max(C.K[0], v[0]), min(C.K[1], v[1])
        need(a <= b, 'Invariant value box intersection, not silent operand clipping')
        return a, b
    def point(self, p, v, h, beta):
        self.check(); self.points += 1; need(self.points <= 162, 'At most 162 new scalar points')
        need(len(p) == len(v) and len(p) in (2, 16) and sum(p) == 1 and min(p) > 0
             and all(C.K[0] <= x <= C.K[1] for x in v), 'Every actual risk operand in proved box')
        mean = bounded(sum((a * x for a, x in zip(p, v)), F(0)))
        var = F(0)
        for a, x in zip(p, v):
            self.variance_terms += 1; need(self.variance_terms <= 2592, 'Finite centered-variance terms')
            var = bounded(var + a * (x - mean) ** 2)
        operand = bounded(1 + var / h)
        n = isqrt((operand.numerator << 144) // operand.denominator); self.sqrts += 1
        lo = F(n, C.GRID); hi = lo if lo * lo == operand else F(n + 1, C.GRID)
        need(1 <= lo <= hi and lo * lo <= operand <= hi * hi, 'Exact directed sqrt witness')
        return self.outward(mean + h * beta * (1 - hi), mean + h * beta * (1 - lo)), ivwire((lo, hi))
    def enclosure(self, p, kids, h, beta):
        self.enclosures += 1; need(self.enclosures <= 81, '78 own/all-option action enclosures plus three initial')
        low, lower_proof = self.point(p, [x[0] for x in kids], h, beta)
        high, upper_proof = self.point(p, [x[1] for x in kids], h, beta)
        return self.box(self.outward(low[0], high[1])), {'lower': lower_proof, 'upper': upper_proof}
    def counts(self):
        return {'risk_enclosures': self.enclosures, 'risk_points': self.points,
            'isqrt_calls': self.sqrts, 'centered_variance_terms': self.variance_terms,
            'new_model_native_codec_calls': 0, 'parameter_updates': 0}

