"""Exact research checks for externally supplied component gain bounds."""

import argparse
from fractions import Fraction
import json
from pathlib import Path
import sys


def rational(value):
    """Accept exact integers, rational/decimal strings, or Fraction values."""
    if isinstance(value, bool) or not isinstance(value, (int, str, Fraction)):
        raise TypeError("use an integer or rational string, never a float/bool")
    return Fraction(value)


def weighted_norm(vector, weights):
    values = tuple(map(rational, vector))
    scales = tuple(map(rational, weights))
    if not values or len(values) != len(scales) or min(scales) <= 0:
        raise ValueError("matching nonempty vectors and positive weights required")
    return max(abs(value) / scale for value, scale in zip(values, scales))


def matvec(matrix, vector):
    rows = tuple(tuple(map(rational, row)) for row in matrix)
    values = tuple(map(rational, vector))
    if not rows or any(len(row) != len(values) for row in rows):
        raise ValueError("matrix/vector dimensions do not match")
    return tuple(sum(a * b for a, b in zip(row, values)) for row in rows)


def perturbation_bound(epsilon, kappa):
    """Algebraic bound only; fixed-point existence and uniform error are assumed."""
    error, gain = rational(epsilon), rational(kappa)
    if error < 0 or not 0 <= gain < 1:
        raise ValueError("epsilon >= 0 and 0 <= kappa < 1 required")
    return error / (1 - gain)


def check_gain(matrix, weights, kappa):
    """Check Av <= kappa*v exactly; do not infer bounds from model weights."""
    rows = tuple(tuple(map(rational, row)) for row in matrix)
    scales, gain = tuple(map(rational, weights)), rational(kappa)
    n = len(scales)
    if not n or len(rows) != n or any(len(row) != n for row in rows):
        raise ValueError("a nonempty square matrix and matching weights required")
    if min(scales) <= 0 or any(value < 0 for row in rows for value in row):
        raise ValueError("weights must be positive and gains nonnegative")
    if not 0 <= gain < 1:
        raise ValueError("kappa must be in [0, 1)")
    product = matvec(rows, scales)
    margins = tuple(gain * v - av for v, av in zip(scales, product))
    return {
        "scope": "external_gain_inequality_only",
        "passed": min(margins) >= 0,
        "kappa": str(gain),
        "weights": list(map(str, scales)),
        "weighted_row_gains": [str(av / v) for av, v in zip(product, scales)],
        "row_margins": list(map(str, margins)),
        "not_checked": ["component_Lipschitz_bounds", "closed_invariant_domain",
                        "fixed_input_and_version", "production_execution"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="JSON path, or - for stdin; use rational strings")
    args = parser.parse_args()
    try:
        raw = sys.stdin.read() if args.input == "-" else Path(args.input).read_text()
        data = json.loads(raw)
        result = check_gain(data["matrix"], data["weights"], data["kappa"])
        if "epsilon" in data:
            bound = perturbation_bound(data["epsilon"], data["kappa"])
            result["conditional_perturbation_bound"] = str(bound) if result["passed"] else None
        print(json.dumps(result, indent=2))
        return 0 if result["passed"] else 1
    except (ValueError, TypeError, KeyError, ZeroDivisionError, OSError) as error:
        print(json.dumps({"input_error": str(error)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
