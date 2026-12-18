"""Independent Decimal full paths and exact-rational polynomial error bounds."""
from decimal import Decimal, localcontext
from fractions import Fraction
import math

from enumerate_paths import decimal_paths, policies


def full_path_values(graph, policy, budget, eta):
    with localcontext() as context:
        context.prec = 70
        paths = decimal_paths(graph, policy, "root", budget)
        if sum(p for p, _, _ in paths) != 1:
            raise ValueError("The exact finite law must have total mass one")
        risk = Decimal.from_float(float(eta))
        if risk == 0:
            value = sum(p * payoff for p, payoff, _ in paths)
            return value, value, Decimal(1), paths
        moment = sum(p * (-risk * payoff).exp() for p, payoff, _ in paths)
        return (Decimal(1) - moment) / risk, -moment.ln() / risk, moment, paths


def all_policies(graph, budget, eta):
    values = []
    for policy in policies(graph):
        try:
            u, ce, moment, paths = full_path_values(graph, policy, budget, eta)
        except ValueError:
            continue
        values.append((u, ce, policy, moment, paths))
    if not values:
        raise ValueError("No physically complete policy")
    return max(values, key=lambda row: row[1]), values


def terminal_value(action, eta):
    return full_path_values({"root": (action,)}, {"root": action.name}, 2, eta)[0]


def exact_polynomial(coefficients, eta):
    x = Fraction.from_float(float(eta)) - 1
    basis = [Fraction(1), x]
    for _ in range(2, 9):
        basis.append(2 * x * basis[-1] - basis[-2])
    return sum(Fraction.from_float(float(c)) * t
               for c, t in zip(coefficients, basis, strict=True))


def fraction_record(value):
    if value < 0:
        raise ValueError("Only nonnegative error bounds are serialized here")
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "upper_float64": math.nextafter(float(value), math.inf)}


def uniform_bound(coefficients, action):
    """Bound the entire [0,2] curve, not an empirical validation maximum."""
    if len(coefficients) != 9 or any(not math.isfinite(float(c)) for c in coefficients):
        raise ValueError("Finite degree8 coefficients required")
    weights = [Fraction.from_float(float(c)) for c in coefficients]
    mass = [(Fraction(str(a.probability)), Fraction(str(a.reward))) for a in action.atoms]
    if (sum(p for p, _ in mass) != 1 or any(p <= 0 or not -1 <= r <= Fraction(5, 2) for p, r in mass)
            or any(a.successor is not None for a in action.atoms)):
        raise ValueError("The exact registered bounded terminal law is required")
    if sum(abs(c) for c in weights) > 2 ** 20:
        raise ValueError("The registered binary64 evaluation bound needs bounded coefficient norm")
    order = 40
    powers = [((-1) ** k) * sum(p * r ** (k + 1) for p, r in mass)
              / math.factorial(k + 1) for k in range(order + 1)]
    shifted = [sum(powers[k] * math.comb(k, m) for k in range(m, order + 1))
               for m in range(order + 1)]
    chebyshev = [Fraction(0) for _ in range(order + 1)]
    for m, coefficient in enumerate(shifted):
        for j in range(m // 2 + 1):
            degree = m - 2 * j
            factor = Fraction(math.comb(m, j), 2 ** (m if degree == 0 else m - 1))
            chebyshev[degree] += coefficient * factor
    residual = sum(abs(value - (weights[k] if k < 9 else 0))
                   for k, value in enumerate(chebyshev))
    # exp(2*abs(r)) <= exp(5) < 3**5 = 243; all other arithmetic is rational.
    tail = Fraction(243 * 2 ** 41, math.factorial(42)) * sum(p * abs(r) ** 42 for p, r in mass)
    rounding = Fraction(1, 2 ** 38) * (1 + sum(abs(c) for c in weights))
    total = residual + tail + rounding
    return total, {
        "domain": [0, 2], "series_degree": order,
        "polynomial_residual_l1": fraction_record(residual),
        "series_remainder": fraction_record(tail), "binary64_evaluation_envelope": fraction_record(rounding),
        "uniform_projected_head_error": fraction_record(total),
        "rational_arithmetic": True,
        "scope": "Registered terminal support and degree8 scalar recurrence under binary64 round-to-nearest.",
    }


def decimal_fraction(value):
    with localcontext() as context:
        context.prec = 70
        return Decimal(value.numerator) / Decimal(value.denominator)
