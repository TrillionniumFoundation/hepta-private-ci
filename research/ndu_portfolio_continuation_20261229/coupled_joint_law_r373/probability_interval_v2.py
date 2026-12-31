"""Exact rational enclosures with a proved moment bracket and feasible shortcut.

No floating point, sampling, model execution, or third-party solver.
"""
from fractions import Fraction as F
from math import isqrt


def need(condition, message):
    if not condition:
        raise ValueError(message)


def rational(value):
    need(type(value) in (int, str, F), "exact rational input required")
    return F(value)


def sqrt_interval(value, bits=112):
    value = rational(value)
    need(value >= 0 and type(bits) is int and 1 <= bits <= 4096, "square root domain")
    scale = 1 << bits
    integer = isqrt((value.numerator * scale * scale) // value.denominator)
    lower = F(integer, scale)
    upper = lower if lower * lower == value else F(integer + 1, scale)
    need(lower * lower <= value <= upper * upper, "square root enclosure")
    return lower, upper


def moments(p, values):
    mean = sum((pi * yi for pi, yi in zip(p, values)), F(0))
    variance = sum((pi * (yi - mean) ** 2 for pi, yi in zip(p, values)), F(0))
    return mean, variance


def root_terms(p, values, threshold):
    positive = [max(F(0), threshold - yi) for yi in values]
    first = sum((pi * vi for pi, vi in zip(p, positive)), F(0))
    second = sum((pi * vi * vi for pi, vi in zip(p, positive)), F(0))
    return first, second, positive


def chi_square(p, q):
    return sum(((qi - pi) ** 2 / pi for pi, qi in zip(p, q)), F(0))


def solve(p, values, beta, delta, root_bits=80, sqrt_bits=112, maximum_iterations=512):
    p, values = tuple(map(rational, p)), tuple(map(rational, values))
    beta, delta = rational(beta), rational(delta)
    need(len(p) == len(values) > 0, "nonempty aligned support")
    need(all(pi > 0 for pi in p) and sum(p) == 1, "positive normalized probabilities")
    need(beta >= 0 and delta > 0, "risk/time domain")
    need(type(root_bits) is int and 1 <= root_bits <= 4096, "root precision")
    need(type(maximum_iterations) is int and 1 <= maximum_iterations <= 8192, "finite iteration budget")
    mean, variance = moments(p, values)
    old_sqrt = sqrt_interval(1 + variance / delta, sqrt_bits)
    old_value = (mean - beta * delta * (old_sqrt[1] - 1),
                 mean - beta * delta * (old_sqrt[0] - 1))
    original_feasible = all(yi <= mean or beta * beta * (yi - mean) ** 2 <= 1 + variance / delta
                            for yi in values)
    common = {"p": p, "values": values, "beta": beta, "delta": delta,
              "mean": mean, "variance": variance, "original_value": old_value,
              "original_optimizer_nonnegative": original_feasible}
    if beta == 0 or variance == 0:
        return {**common, "value": (mean, mean), "feasible_q": p,
                "q_bounds": tuple((pi, pi) for pi in p), "primal_value": (mean, mean),
                "inner_gap_upper": F(0), "chi_square": F(0),
                "root": None if beta == 0 else (values[0] + 1 / beta,) * 2,
                "iterations": 0, "bracket_expansions": 0, "guaranteed_zero": (),
                "guaranteed_positive": tuple(range(len(p))), "unresolved_support": ()}
    constant = 1 + beta * beta * delta

    def residual(threshold):
        first, second, _ = root_terms(p, values, threshold)
        return second + delta - constant * first * first

    lower = min(values) + 1 / beta
    upper = mean + old_sqrt[1] / beta
    if original_feasible:
        lower = max(lower, mean + old_sqrt[0] / beta)
    need(lower <= upper and residual(lower) >= 0 >= residual(upper),
         "proved moment bracket endpoints")
    initial_bracket = (lower, upper)
    expansions = 0
    tolerance = F(1, 1 << root_bits)
    iterations = 0
    while upper - lower > tolerance:
        need(iterations < maximum_iterations, "bisection budget exhausted")
        middle = (lower + upper) / 2
        sign = residual(middle)
        if sign == 0:
            lower = upper = middle
        elif sign > 0:
            lower = middle
        else:
            upper = middle
        iterations += 1
    need(residual(lower) >= 0 >= residual(upper), "true root bracket signs")
    first_low, _, positive_low = root_terms(p, values, lower)
    first_high, _, positive_high = root_terms(p, values, upper)
    need(first_low > 0, "root bracket too coarse for probability bounds")
    q = tuple(pi * vi / first_high for pi, vi in zip(p, positive_high))
    q_bounds = tuple((pi * vl / first_high, min(F(1), pi * vu / first_low))
                     for pi, vl, vu in zip(p, positive_low, positive_high))
    need(sum(q) == 1 and all(qi >= 0 for qi in q), "feasible probability vector")
    divergence = chi_square(p, q)
    need(0 <= divergence < beta * beta * delta, "strictly feasible quadratic ball")
    penalty_sqrt = sqrt_interval(1 - divergence / (beta * beta * delta), sqrt_bits)
    penalty = (beta * delta * (1 - penalty_sqrt[1]),
               beta * delta * (1 - penalty_sqrt[0]))
    expectation = sum((qi * yi for qi, yi in zip(q, values)), F(0))
    primal = (expectation + penalty[0], expectation + penalty[1])
    minimum = min(values)
    lower_value = max(minimum, minimum + sum((bound[0] * (yi - minimum)
                         for bound, yi in zip(q_bounds, values)), F(0)) + penalty[0])
    upper_value = min(mean, primal[1])
    need(lower_value <= upper_value, "optimal value interval ordering")
    zero = tuple(i for i, yi in enumerate(values) if upper <= yi)
    positive = tuple(i for i, yi in enumerate(values) if yi < lower)
    unresolved = tuple(i for i in range(len(p)) if i not in zero and i not in positive)
    return {**common, "root": (lower, upper), "root_residuals": (residual(lower), residual(upper)),
            "iterations": iterations, "bracket_expansions": expansions,
            "root_initial_bracket": initial_bracket, "root_strategy": "moment-bracket-v2",
            "value": (lower_value, upper_value), "feasible_q": q, "q_bounds": q_bounds,
            "primal_value": primal, "inner_gap_upper": primal[1] - lower_value,
            "chi_square": divergence, "guaranteed_zero": zero,
            "guaranteed_positive": positive, "unresolved_support": unresolved}


def exact_kkt(p, values, beta, delta, threshold, q):
    """Check supplied rational KKT witnesses independently of bisection."""
    p, values, q = tuple(map(rational, p)), tuple(map(rational, values)), tuple(map(rational, q))
    beta, delta, threshold = map(rational, (beta, delta, threshold))
    need(len(p) == len(values) == len(q) and sum(p) == sum(q) == 1, "KKT normalization")
    need(all(pi > 0 for pi in p) and all(qi >= 0 for qi in q) and beta > 0 and delta > 0,
         "KKT feasible probability domain")
    h1, h2, positive = root_terms(p, values, threshold)
    need(h1 > 0 and h2 + delta == (1 + beta * beta * delta) * h1 * h1, "exact root equation")
    kappa = 1 / h1
    need(all(qi == pi * vi / h1 for pi, vi, qi in zip(p, positive, q)), "exact optimum weights")
    divergence = chi_square(p, q)
    need(divergence == delta * (beta * beta - kappa * kappa)
         and 0 <= divergence < beta * beta * delta, "KKT interior ball")
    multiplier = 1 / kappa - threshold
    for pi, yi, qi in zip(p, values, q):
        nu = max(F(0), yi - threshold)
        need(yi + multiplier + (qi / pi - 1) / kappa - nu == 0 and qi * nu == 0,
             "KKT stationarity and complementarity")
    penalty = delta * (beta - kappa)
    return {"q": q, "threshold": threshold, "kappa": kappa, "penalty": penalty,
            "chi_square": divergence, "value": sum((qi * yi for qi, yi in zip(q, values)), F(0)) + penalty}
