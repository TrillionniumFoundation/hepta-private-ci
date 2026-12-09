"""Exact finite-tree value bounds and a conditional gradient-gap bound."""

from fractions import Fraction as F
from math import isqrt


def sqrt_up(value, bits=192):
    value = F(value)
    if value < 0:
        raise ValueError("Negative square-root argument")
    scale = 1 << bits
    root = isqrt(value.numerator * scale * scale // value.denominator)
    if F(root * root, scale * scale) < value:
        root += 1
    return F(root, scale)


def value_bias(branching, income, beta, terminal_bounds):
    if not (len(branching) == len(income) == len(beta) and branching):
        raise ValueError("Horizon mismatch")
    if not all(type(n) is int and n > 0 for n in branching):
        raise ValueError("Invalid branching")
    if not all(i >= 0 and b > 0 for i, b in zip(income, beta, strict=True)):
        raise ValueError("Preference outside positive harmonic domain")
    m, upper = map(F, terminal_bounds)
    if not 0 < m <= upper:
        raise ValueError("Terminal envelope")
    bias, rows = F(0), []
    for depth in range(len(branching) - 1, -1, -1):
        i, b, n = F(income[depth]), F(beta[depth]), branching[depth]
        lipschitz = b / (i * m + b) ** 2
        half_curvature = i * b / (i * m + b) ** 3
        bias = lipschitz * bias + half_curvature * (upper - m) ** 2 / (4 * n)
        m, upper = m / (i * m + b), upper / (i * upper + b)
        rows.append({"depth": depth, "lower": str(m), "upper": str(upper),
                     "lipschitz": str(lipschitz), "half_curvature": str(half_curvature),
                     "downward_bias_bound": str(bias)})
    return {"root_lower": str(m), "root_upper": str(upper),
            "downward_bias_bound": str(bias), "per_depth": list(reversed(rows))}


def conditional_gradient_gap(bias_bound, error_hessian_bound, neighborhood_radius):
    """Requires a separately proved Hessian bound for e(theta)=W(theta)-J_n(theta).

    The returned bound is rigorous only if 0<=e<=B and ||Hessian(e)||op<=H
    hold on the entire radius-rho neighborhood, not merely at the sampled point.
    """
    B, H, rho = F(bias_bound), F(error_hessian_bound), F(neighborhood_radius)
    if B < 0 or H < 0 or rho <= 0:
        raise ValueError("Invalid uniform smoothness assumptions")
    if B == 0:
        return F(0)
    h = rho if H == 0 else min(rho, sqrt_up(B / H))
    return B / (2 * h) + H * h / 2


def planning_table():
    rows = []
    for branching in ((2, 2, 2), (4, 2, 2), (8, 4, 4), (32, 4, 4), (32, 8, 8)):
        product, cores = 1, 0
        for n in branching:
            product *= n
            cores += product
        bounds = value_bias(branching, (F(1, 16),) * 3, (F(1),) * 3, (F(1, 2), F(1)))
        rows.append({"branching": list(branching), "full_outputs_per_tree": product,
                     "core_calls_per_tree": cores, "encoder_calls_per_tree": 1,
                     "individual_media_per_tree": 4 * product, **bounds})
    return rows
