"""Exact, conditional saved-feature certificate for simultaneous rank-one A/B edits.

No neural execution or proposal construction. The original effective-weight
gate is unchanged. Both factors may vary inside the explicitly declared box.
"""
from fractions import Fraction as Q
from last_row_bound import N, U, TAU, K, norm_up

BMIN = Q(1, 1 << 16)
BMAX = Q(1 << 16)
AMAX = Q(1 << 32)
M = Q(1 << 40)
ETA = 4 * M * TAU


class JointFactorEnvelope:
    def __init__(self, parent_a, parent_b, current_a, current_b, parent_norm, radius):
        if len(parent_a) != N or len(current_a) != N:
            raise ValueError("rank-one width768")
        if not all(isinstance(x, Q) for x in (*parent_a, *current_a,
                                             parent_b, current_b, parent_norm, radius)):
            raise ValueError("exact rational inputs")
        if not TAU < abs(parent_b) < 1 or not TAU < abs(current_b) < 1:
            raise ValueError("bounded normal original B")
        if min(parent_norm, radius) < 0 or max(norm_up(parent_a), norm_up(current_a)) > 1:
            raise ValueError("bounded original factors and nonnegative ball")
        self.v0 = tuple(parent_b * x for x in parent_a)
        self.vc = tuple(current_b * x for x in current_a)
        self.current_b = abs(current_b)
        self.x0 = norm_up(self.v0)
        self.xc = norm_up(self.vc)
        self.radius = radius
        # Original factors are bounded by one, so the old 4*tau inversion holds.
        t = 4 * N * TAU
        self.w = (parent_norm + t) / (1 - U) + (1 + U) * self.x0 + t
        qmax = parent_norm + radius
        if max(self.w, qmax) >= M or AMAX * BMAX >= Q(1 << 120):
            raise ValueError("initial reconstruction overflow exclusion")
        # Candidate B is normal. Only A may be DAZ-flushed in its product.
        # Its product is finite before inversion because ||A||<=2^32, |B|<=2^16.
        eta_mul = (BMAX + 4) * TAU
        self.pre_x = (self.w + (qmax + 3 * N * TAU) / (1 - U)
                      + N * eta_mul) / (1 - U)
        self.pre_a = self.pre_x / BMIN
        if self.pre_a >= min(M, AMAX) or self.pre_x >= M:
            raise ValueError("candidate factor range not proved")
        self.c = 2 * U + U * U
        self.k = (2 + U) * N * ETA
        self.x = ((1 + self.c) * self.x0 + radius + 2 * U * self.w
                  + 2 * self.k) / (1 - self.c)
        self.displacement = radius + self.reconstruction(self.x) + self.reconstruction(self.x0)
        self.lowrank_factor = (1 + U) / (1 - K * U) - 1
        self.old_constant = ((1 + U) * self.current_b * K / (1 - K * U) + 1) * ETA
        self.new_constant = ((1 + U) * BMAX * K / (1 - K * U) + 1) * ETA

    def reconstruction(self, x):
        return U * self.w + self.c * x + self.k

    def lowrank_error(self, x, gnorm, candidate):
        return self.lowrank_factor * x * gnorm + (self.new_constant if candidate else self.old_constant)

    def errors(self, gnorm, saved_score):
        if min(gnorm, abs(saved_score)) < 0 or gnorm >= M:
            raise ValueError("bounded feature norm")
        if max(self.pre_a, self.xc / self.current_b) * gnorm >= M / 2:
            raise ValueError("dot absolute partial sums not bounded")
        old_low = self.lowrank_error(self.xc, gnorm, False)
        new_low = self.lowrank_error(self.x, gnorm, True)
        old_add = U * (abs(saved_score) + ETA) / (1 - U) + ETA
        base_output = (abs(saved_score) + ETA) / (1 - U) + self.xc * gnorm + old_low
        if base_output + self.pre_x * gnorm + self.lowrank_error(self.pre_x, gnorm, True) >= M / 2:
            raise ValueError("final addition range not proved")
        new_add = U * (base_output + self.x * gnorm + new_low) + ETA
        return old_low + old_add, new_low + new_add

    def row(self, g, scores):
        if len(g) != 7 or len(scores) != 7 or any(len(v) != N for v in g):
            raise ValueError("seven source-bound feature rows")
        if not all(isinstance(x, Q) for v in g for x in v) or not all(isinstance(x, Q) for x in scores):
            raise ValueError("exact saved words only")
        winner = max(range(7), key=lambda i: (scores[i], -i))
        errors = [self.errors(norm_up(v), s) for v, s in zip(g, scores)]
        pairs = []
        for j in range(7):
            if j == winner:
                continue
            diff = tuple(a - b for a, b in zip(g[winner], g[j]))
            dnorm = norm_up(diff)
            saved_gap = scores[winner] - scores[j]
            shift = sum(((a - b) * h for a, b, h in zip(self.v0, self.vc, diff)), Q(0))
            gap = saved_gap + shift - self.displacement * dnorm - sum(errors[winner]) - sum(errors[j])
            pairs.append({"rival": j, "saved_gap": saved_gap,
                          "parent_center_shift_exact": shift, "feature_difference_norm_upper": dnorm,
                          "joint_factor_F32_gap_lower": gap, "strict_certificate": gap > 0})
        return {"winner": winner, "all_six_strict": all(x['strict_certificate'] for x in pairs), "pairs": pairs}
