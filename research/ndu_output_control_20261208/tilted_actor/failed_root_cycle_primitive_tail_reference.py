"""Exact H2 root-phase cost and failed-root score-count tails, without sampling.

Marked renewal recursions and closed integer rational functions are compared
for all coefficients through the one registered primitive cap R=64.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

import fixed_half_primitive_tail_reference as series


CAP = 64
BASE_PIN = "79fed21015367230f6cbdd47cbead693341bd8dbd5094d6de487f546abe6df92"


def add(*vectors):
    return [sum(values, F(0)) for values in zip(*vectors, strict=True)]


def multiply(a, b):
    return series.multiply(a, b, CAP)


def marked_renewal():
    s = f = [F(0), F(1, 2)] + [F(0)] * (CAP - 1)
    ds = df = [F(0)] * (CAP + 1)
    for _ in range(2):
        w = [value / 2 for value in series.shift(f)]
        dw = [value / 2 for value in series.shift(add(f, df))]
        renewal = series.inverse_one_minus(w)
        d_renewal = multiply(dw, multiply(renewal, renewal))
        s, ds, f, df = (
            multiply(series.shift(s), renewal),
            add(multiply(series.shift(add(s, ds)), renewal), multiply(series.shift(s), d_renewal)),
            multiply(w, renewal), multiply(dw, multiply(renewal, renewal)))
    root_renewal = series.inverse_one_minus(series.shift(f))
    root = multiply(series.shift(s), root_renewal)
    failed_count = multiply(multiply(series.shift(s), series.shift(df)), multiply(root_renewal, root_renewal))
    all_count = add(failed_count, multiply(series.shift(ds), root_renewal))
    return root, failed_count, all_count


def rational_coefficients(numerator, denominator):
    coefficients = []
    for n in range(CAP + 1):
        coefficient = numerator[n] if n < len(numerator) else 0
        coefficient -= sum(denominator[j] * coefficients[n - j]
                           for j in range(1, min(n + 1, len(denominator))))
        coefficients.append(F(coefficient) / denominator[0])
    return coefficients


def rational_at_one(numerator, denominator):
    return F(sum(numerator), sum(denominator))


def rational_derivative_at_one(numerator, denominator):
    n, d = sum(numerator), sum(denominator)
    dn = sum(i * value for i, value in enumerate(numerator))
    dd = sum(i * value for i, value in enumerate(denominator))
    return F(dn * d - n * dd, d**2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    assert hashlib.sha256(Path(series.__file__).read_bytes()).hexdigest() == BASE_PIN
    recursive = marked_renewal()
    d = [8, 0, -2, -1]
    denominator = [8, 0, -2, -1, -1]
    squared = series.integer_polynomial_product(denominator, denominator)
    specifications = [
        ("root_cost_probability", [0, 0, 0, 0, 4], denominator, F(1), 4, F(1, 2)),
        ("failed_root_content_count", [0] * 8 + [64, 0, -8],
         series.integer_polynomial_product(d, squared), F(7, 10), 8, F(1, 8)),
        ("all_root_content_count", [0] * 4 + [64, 0, -8], squared, F(7, 2), 4, F(1))]
    results = {}
    for (name, numerator, divisor, total, first, first_value), recurrence in zip(specifications, recursive, strict=True):
        direct = rational_coefficients(numerator, divisor)
        assert recurrence == direct
        assert rational_at_one(numerator, divisor) == total
        assert all(value >= 0 for value in direct)
        assert all(value == 0 for value in direct[:first]) and direct[first] == first_value
        tail = total - sum(direct)
        assert 0 < tail < total
        results[name] = {"numerator_coefficients": numerator, "denominator_coefficients": divisor,
                         "total_mass_or_marked_mean": series.exact(total),
                         "coefficients": [series.exact(value) for value in direct],
                         "tail_beyond_64": series.exact(tail), "tail_decimal_display": float(tail)}
    assert all(failed <= total for failed, total in zip(recursive[1], recursive[2], strict=True))
    mean = rational_derivative_at_one(specifications[0][1], denominator)
    assert mean == F(27, 4) and F(65, 8)**2 > 66
    failed_tail = F(7, 10) - sum(recursive[1])
    all_tail = F(7, 2) - sum(recursive[2])
    result = {"schema": "hepta.failed-root-cycle.primitive-cap-tail.exact.v1", "status": "passed",
              "reference_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "scope": "One H2/R64 dominating marked PGF; no random, neural or provider calls",
              "horizon": 2, "primitive_cap": CAP, "coefficient_count_per_law": CAP + 1,
              "root_cost_mean": series.exact(mean), "three_marked_recurrences_equal_closed_rational_forms": True,
              "laws": results,
              "failed_cycle_bias_over_uniform_edge_score_bound": series.exact(failed_tail),
              "success_root_bias_over_uniform_edge_score_bound": series.exact(all_tail),
              "sqrt66_cycle_bias_rational_upper": series.exact(F(65, 8) * failed_tail),
              "sqrt66_cycle_bias_rational_upper_decimal_display": float(F(65, 8) * failed_tail),
              "sqrt66_success_bias_rational_upper": series.exact(F(65, 8) * all_tail),
              "sqrt66_success_bias_rational_upper_decimal_display": float(F(65, 8) * all_tail),
              "primitive_cap_covariance_dominance_or_scalar_potential_claimed": False,
              "actual_native_cost_distribution_or_floating_error_bound_claimed": False}
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True); stream.write("\n")
    print(json.dumps({"status": "passed", "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                      "cycle_bias_upper": result["sqrt66_cycle_bias_rational_upper_decimal_display"],
                      "success_bias_upper": result["sqrt66_success_bias_rational_upper_decimal_display"]}))


if __name__ == "__main__":
    main()
