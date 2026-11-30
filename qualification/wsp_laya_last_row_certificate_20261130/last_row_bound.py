"""Exact saved-feature bounds; no model, proposal, or floating-point replay.

The F32 conclusion is conditional on the explicit arithmetic contract in
THEORY.md. The immutable incumbent base(g) path is cancelled, not merged.
"""
from fractions import Fraction as Q
from math import isqrt

N = 768
U = Q(1, 1 << 23)       # all IEEE binary32 rounding directions
TAU = Q(1, 1 << 126)    # includes gradual/FTZ/DAZ absolute losses
M = Q(1 << 16)
ETA = Q(1 << 18) * TAU
K = 2 * N
U64 = Q(1, 1 << 52)
K64 = 1 << 21          # exceeds the complete 768x768 norm reduction


def sqrt_up(x, bits=80):
    if not isinstance(x, Q) or x < 0:
        raise ValueError("nonnegative exact rational")
    scale = 1 << bits
    lo = isqrt((x.numerator << (2 * bits)) // x.denominator)
    return Q(lo if Q(lo * lo, scale * scale) == x else lo + 1, scale)


def norm_up(v):
    return sqrt_up(sum((x * x for x in v), Q(0)))


def gamma(k, u):
    if not 0 <= k * u < 1:
        raise ValueError("finite roundoff factor")
    return k * u / (1 - k * u)


def norm_budgets(layers):
    """Outer balls for the recorded original F64 norm arithmetic contract.

    Exact q values are the F32 reconstructed effective weights. A successful
    floating norm gate is enclosed, not treated as an exact real inequality.
    """
    if set(layers) != {"scorer.1", "scorer.3", "act_head.2"}:
        raise ValueError("three original layers")
    g = gamma(K64, U64)
    d = {k: Q.from_float(v["base_squared"]) for k, v in layers.items()}
    n = {k: Q.from_float(v["delta_squared"]) for k, v in layers.items()}
    if any(x <= 0 for x in d.values()) or any(x < 0 for x in n.values()):
        raise ValueError("positive finite norm evidence")
    # One relative-error allowance for division and two for faithful sqrt.
    gate_factor = (1 + g) / ((1 - g) ** 2 * (1 - U64) ** 3)
    layer2 = Q.from_float(.005) ** 2 * d["scorer.3"] * gate_factor
    global2 = (Q.from_float(.0025) ** 2 * sum(d.values()) * gate_factor
               - sum(v for k, v in n.items() if k != "scorer.3") / (1 + g))
    if global2 < 0:
        raise ValueError("no remaining global ball")
    return {"parent_norm_upper": sqrt_up(d["scorer.3"] / (1 - g)),
            "current_distance_upper": sqrt_up(n["scorer.3"] / (1 - g)),
            "layer_radius_upper": sqrt_up(layer2),
            "global_only_radius_upper": sqrt_up(global2),
            "f64_roundoff_gamma": g}


class FixedBEnvelope:
    def __init__(self, parent_a, parent_b, current_a, current_b, parent_norm, radius):
        if len(parent_a) != N or len(current_a) != N:
            raise ValueError("exact rank-one width768")
        if not all(isinstance(x, Q) for x in (*parent_a, *current_a,
                                             parent_b, current_b, parent_norm, radius)):
            raise ValueError("exact rational input only")
        if not TAU < abs(current_b) < 1 or not TAU < abs(parent_b) < 1:
            raise ValueError("fixed nonzero normal B below one")
        if min(parent_norm, radius) < 0 or max(norm_up(parent_a), norm_up(current_a)) > 1:
            raise ValueError("bounded original factors and ball")
        self.v0 = tuple(parent_b * x for x in parent_a)
        self.vc = tuple(current_b * x for x in current_a)
        self.b = abs(current_b)
        self.x0 = norm_up(self.v0)
        self.xc = norm_up(self.vc)
        self.radius = radius
        # Parent multiplication/addition have <=4*tau absolute local error;
        # B and A are bounded by one, and B is normal (DAZ cannot zero it).
        t = 4 * N * TAU   # N is also an upper bound for sqrt(N).
        self.w = ((parent_norm + t) / (1 - U)
                  + (1 + U) * self.x0 + t)
        qmax = parent_norm + radius
        self.pre_x = (self.w + (qmax + t) / (1 - U) + t) / (1 - U)
        if self.pre_x / self.b >= M or max(self.w, qmax) >= M:
            raise ValueError("initial product/factor range not proved")
        self.c = 2 * U + U * U
        self.k = (2 + U) * N * ETA
        self.x = ((1 + self.c) * self.x0 + radius + 2 * U * self.w
                  + 2 * self.k) / (1 - self.c)
        self.displacement = radius + self.reconstruction(self.x) + self.reconstruction(self.x0)
        self.lowrank_factor = (1 + U) / (1 - K * U) - 1
        self.lowrank_constant = ((1 + U) * self.b * K / (1 - K * U) + 1) * ETA

    def reconstruction(self, x):
        return U * self.w + self.c * x + self.k

    def lowrank_error(self, x, gnorm):
        return self.lowrank_factor * x * gnorm + self.lowrank_constant

    def errors(self, gnorm, saved_score):
        # This pre-bound is independent of the sharpened candidate norm.
        if gnorm >= M or max(self.pre_x / self.b, self.xc / self.b) * gnorm >= M / 2:
            raise ValueError("dot/FMA partial-sum range not proved")
        old_low = self.lowrank_error(self.xc, gnorm)
        new_low = self.lowrank_error(self.x, gnorm)
        old_add = U * (abs(saved_score) + ETA) / (1 - U) + ETA
        base_output = (abs(saved_score) + ETA) / (1 - U) + self.xc * gnorm + old_low
        if base_output + self.pre_x * gnorm + self.lowrank_error(self.pre_x, gnorm) >= M / 2:
            raise ValueError("final addition range not proved")
        new_add = U * (base_output + self.x * gnorm + new_low) + ETA
        return old_low + old_add, new_low + new_add

    def row(self, g, scores):
        if len(g) != 7 or len(scores) != 7 or any(len(v) != N for v in g):
            raise ValueError("seven source-bound feature rows")
        if not all(isinstance(x, Q) for v in g for x in v) or not all(isinstance(x, Q) for x in scores):
            raise ValueError("exact saved words only")
        winner = max(range(7), key=lambda i: (scores[i], -i))
        norms = [norm_up(v) for v in g]
        errors = [self.errors(n, s) for n, s in zip(norms, scores)]
        pairs = []
        for other in range(7):
            if other == winner:
                continue
            diff = tuple(a - b for a, b in zip(g[winner], g[other]))
            dnorm = norm_up(diff)
            saved_gap = scores[winner] - scores[other]
            shift = sum(((a - b) * h for a, b, h in zip(self.v0, self.vc, diff)), Q(0))
            center = saved_gap + shift
            ideal = center - self.displacement * dnorm - errors[winner][0] - errors[other][0]
            actual = ideal - errors[winner][1] - errors[other][1]
            pairs.append({"rival": other, "saved_gap": saved_gap,
                          "parent_center_shift_exact": shift, "feature_difference_norm_upper": dnorm,
                          "ideal_factor_affine_gap_lower": ideal,
                          "fixed_B_F32_gap_lower": actual,
                          "strict_certificate": actual > 0})
        return {"winner": winner, "all_six_strict": all(p["strict_certificate"] for p in pairs),
                "pairs": pairs}
