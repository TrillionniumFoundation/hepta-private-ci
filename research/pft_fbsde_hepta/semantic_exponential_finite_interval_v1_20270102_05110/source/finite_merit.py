"""First-order interval merit; shared arithmetic is disclosed, not an external oracle."""
from fractions import Fraction as F

from finite_common import (
    Interval, ZERO, ONE, budget_only, interval, iscale, isum,
    midpoint, iadd,
)


def merit_bounds(parent, g_beta, g_B, budget):
    b = budget_only(budget)
    K, V = len(parent.B), len(parent.B[0])
    b.check(len(g_beta) == K and len(g_B) == K, "gradient_shape")
    alpha = b.sub(ONE, b.mul(F(V), parent.delta))
    clipped, square_terms = [], []
    for item in g_beta:
        cut = interval(b.maximum((b.neg(ONE), item.lo)), b.minimum((ONE, item.hi)), b)
        clipped.append(cut)
        left2, right2 = b.mul(cut.lo, cut.lo), b.mul(cut.hi, cut.hi)
        upper = b.maximum((left2, right2))
        if b.cmp(cut.lo, ZERO) <= 0 and b.cmp(cut.hi, ZERO) >= 0:
            lower = ZERO
        else:
            lower = b.minimum((left2, right2))
        square_terms.append(Interval(lower, upper))
    row_gaps = []
    for j in range(K):
        b.check(len(g_B[j]) == V, "gradient_row_shape")
        vertices = []
        for winner in range(V):
            terms = []
            for v in range(V):
                target = b.add(parent.delta, alpha if v == winner else ZERO)
                terms.append(iscale(g_B[j][v], b.sub(parent.B[j][v], target), b))
            vertices.append(isum(terms, b))
        row_gaps.append(Interval(
            b.maximum((ZERO,) + tuple(x.lo for x in vertices)),
            b.maximum((ZERO,) + tuple(x.hi for x in vertices))))
    beta_square = isum(square_terms, b)
    gap = isum(row_gaps, b)
    merit = iadd(beta_square, gap, b)
    return {"A": merit, "Gamma_B": gap, "beta_square": beta_square,
            "g_beta_clipped": tuple(clipped),
            "m_beta": tuple(midpoint(x, b) for x in clipped),
            "m_B": tuple(tuple(midpoint(x, b) for x in row) for row in g_B)}
