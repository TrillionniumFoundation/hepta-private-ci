"""One fixed H=2 PGF: exact coefficients by two independent recurrences.

No sampled trees, model grid, neural library, or provider call.
"""

import argparse
from fractions import Fraction as F
import json
from pathlib import Path


CAP = 64


def multiply(a, b, limit):
    out = [F(0)] * (limit + 1)
    for i, x in enumerate(a[: limit + 1]):
        for j, y in enumerate(b[: limit + 1 - i]):
            out[i + j] += x * y
    return out


def shift(a):
    return [F(0)] + a[:-1]


def inverse_one_minus(a):
    assert a[0] == 0
    out = [F(1)] + [F(0)] * (len(a) - 1)
    for n in range(1, len(a)):
        out[n] = sum(a[j] * out[n - j] for j in range(1, n + 1))
    return out


def pgf_recursion():
    s = f = [F(0), F(1, 2)] + [F(0)] * (CAP - 1)
    product = [F(1)] + [F(0)] * CAP
    for h in range(3):
        repeated = multiply(shift(s), inverse_one_minus(shift(f)), CAP)
        product = multiply(product, repeated, CAP)
        if h < 2:
            child_failure = [x / 2 for x in shift(f)]
            renewal = inverse_one_minus(child_failure)
            s, f = multiply(shift(s), renewal, CAP), multiply(child_failure, renewal, CAP)
    return product


def integer_polynomial_product(a, b):
    out = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return out


def closed_rational_coefficients():
    factors = [[2, 0, -1], [4, 0, -1, -1], [8, 0, -2, -1, -1]]
    denominator = [1]
    for factor in factors:
        denominator = integer_polynomial_product(denominator, factor)
    assert sum(denominator) == 8
    mean = 9 - F(sum(i * x for i, x in enumerate(denominator)), sum(denominator))
    assert mean == F(65, 4)
    out = []
    for n in range(CAP + 1):
        numerator = 8 if n == 9 else 0
        out.append((numerator - sum(
            denominator[j] * out[n - j] for j in range(1, min(n + 1, len(denominator)))
        )) / F(denominator[0]))
    return out, denominator, mean


def exact(value):
    value = F(value)
    return f"{value.numerator:#x}/{value.denominator:#x}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    coefficients = pgf_recursion()
    independent, denominator, mean = closed_rational_coefficients()
    assert coefficients == independent
    assert all(p >= 0 for p in coefficients)
    assert all(p == 0 for p in coefficients[:9]) and coefficients[9] == F(1, 8)
    tail = 1 - sum(coefficients)
    assert 0 < tail < 1
    assert F(65, 8) ** 2 > 66
    result = {
        "schema": "hepta.fixed-half-global-primitive-tail.exact.v1",
        "status": "passed",
        "scope": "One H2/CAP64 dominating PGF, 0 random/neural/provider calls; not the actual cost law.",
        "primitive_cap": CAP,
        "horizon": 2,
        "denominator_integer_coefficients": denominator,
        "coefficient_count_compared": len(coefficients),
        "dominating_mean": exact(mean),
        "coefficients": [exact(x) for x in coefficients],
        "tail_probability": exact(tail),
        "tail_probability_decimal_display": float(tail),
        "bias_over_uniform_edge_score_bound": exact(2 * tail),
        "sqrt66_score_bias_rational_upper": exact(F(65, 4) * tail),
        "sqrt66_score_bias_rational_upper_decimal_display": float(F(65, 4) * tail),
    }
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
