#!/usr/bin/env python3
"""Exact finite algebra witnesses for transfer contracts; no models or fitting."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def matrix(rows):
    result = [[F(value) for value in row] for row in rows]
    if not result or not result[0] or any(len(row) != len(result[0]) for row in result):
        raise ValueError("nonempty rectangular matrix required")
    return result


def transpose(a):
    return [list(row) for row in zip(*a)]


def multiply(a, b):
    if len(a[0]) != len(b):
        raise ValueError("inner dimensions disagree")
    return [[sum((x*y for x, y in zip(row, column)), F(0))
             for column in transpose(b)] for row in a]


def identity(n):
    return [[F(i == j) for j in range(n)] for i in range(n)]


def norm_squared(a):
    return sum((x*x for row in a for x in row), F(0))


def serial(a):
    return [[str(x) for x in row] for row in a]


def task_transfer(delta, t_in, t_out):
    # Row feature convention: H_B ~= H_A T, weights are [output,input].
    return multiply(multiply(transpose(t_out), delta), t_in)


def tftv_from_svd_basis(v, singular, steering, mean):
    # The paper/code explicitly use sign(0)=+1.
    cols = transpose(v)
    signs = [1 if sum((x*y for x, y in zip(c, mean)), F(0)) >= 0 else -1 for c in cols]
    q = [sum((F(s)*sigma*c[j] for s, sigma, c in zip(signs, singular, cols)), F(0))
         for j in range(len(v))]
    return [[s*x for x in q] for s in steering], q


def main():
    checks = []
    delta = matrix([[3], [4]])
    t_in = matrix([[F(3, 5), F(4, 5)]])
    t_out = matrix([[1, 0, 0], [0, F(3, 5), F(4, 5)]])
    assert multiply(t_in, transpose(t_in)) == identity(1)
    assert multiply(t_out, transpose(t_out)) == identity(2)
    transported = task_transfer(delta, t_in, t_out)
    assert (len(transported), len(transported[0])) == (3, 2)
    assert norm_squared(transported) == norm_squared(delta) == 25
    recovered = multiply(multiply(t_out, transported), transpose(t_in))
    assert recovered == delta
    checks.append({"name": "rectangular_row_isometry_preserves_and_recovers_update", "passed": True,
                   "delta": serial(delta), "t_in": serial(t_in), "t_out": serial(t_out),
                   "transported": serial(transported), "norm_squared": "25"})

    refused = False
    try:
        multiply(multiply(t_out, delta), transpose(t_in))
    except ValueError:
        refused = True
    assert refused
    checks.append({"name": "opposite_transposes_do_not_typecheck_under_declared_row_dimensions", "passed": True,
                   "source_weight_shape": [2, 1], "input_map_shape": [1, 2], "output_map_shape": [2, 3]})

    projection = matrix([[1, 0], [0, 1], [0, 0]])
    discarded = matrix([[0, 0, 0], [0, 0, 0], [0, 0, 1]])
    narrowed = task_transfer(discarded, projection, projection)
    assert norm_squared(discarded) == 1 and norm_squared(narrowed) == 0
    assert multiply(projection, transpose(projection)) != identity(3)
    checks.append({"name": "wide_to_narrow_can_discard_the_complete_task_direction", "passed": True,
                   "source_norm_squared": "1", "target_norm_squared": "0",
                   "source_update": serial(discarded), "projection": serial(projection)})

    v1 = identity(2)
    v2 = matrix([[F(3, 5), -F(4, 5)], [F(4, 5), F(3, 5)]])
    # Both U=V choices are exact SVDs of W=I with singular values [1,1].
    assert multiply(v1, transpose(v1)) == multiply(v2, transpose(v2)) == identity(2)
    edit1, q1 = tftv_from_svd_basis(v1, [F(1), F(1)], [F(1), F(0)], [F(1), F(0)])
    edit2, q2 = tftv_from_svd_basis(v2, [F(1), F(1)], [F(1), F(0)], [F(1), F(0)])
    assert edit1 != edit2 and norm_squared(edit1) == norm_squared(edit2) == 2
    assert q1[0] > 0 and q2[0] > 0
    checks.append({"name": "repeated_singular_values_allow_distinct_valid_tftv_updates", "passed": True,
                   "weight": serial(identity(2)), "mean": ["1", "0"], "steering": ["1", "0"],
                   "basis_1": serial(v1), "basis_2": serial(v2),
                   "edit_1": serial(edit1), "edit_2": serial(edit2), "both_norm_squared": "2",
                   "mean_response_coefficients": [str(q1[0]), str(q2[0])]})

    negative_input = matrix([[-1], [0]])
    response = multiply(edit1, negative_input)
    assert response == matrix([[-1], [0]])
    checks.append({"name": "positive_mean_steering_does_not_mean_positive_for_every_input", "passed": True,
                   "input": serial(negative_input), "response": serial(response),
                   "scope": "algebraic input, not a measured language-model output"})

    # Finite calibration does not identify the orthogonal complement.
    calibration = matrix([[1, 0]])
    update_a, update_b = matrix([[0, 0]]), matrix([[0, 100]])
    assert multiply(calibration, transpose(update_a)) == multiply(calibration, transpose(update_b))
    off_panel = matrix([[0, 1]])
    assert multiply(off_panel, transpose(update_a)) != multiply(off_panel, transpose(update_b))
    checks.append({"name": "calibration_equivalence_does_not_identify_unobserved_directions", "passed": True,
                   "calibration": serial(calibration), "update_a": serial(update_a), "update_b": serial(update_b),
                   "off_panel_input": serial(off_panel), "off_panel_responses": ["0", "100"]})

    result = {"schema": "hepta-transfer-contract-exact-algebra-v1", "arithmetic": "Python Fraction, exact rationals",
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "checks": checks, "all_passed": all(x["passed"] for x in checks),
              "model_calls": 0, "native_calls": 0, "training_calls": 0,
              "measured_benchmark_or_generalization_claim": False}
    out = Path(__file__).with_name("EXACT_ALGEBRA_WITNESSES.json")
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"checks": len(checks), "all_passed": result["all_passed"], "output": str(out)}))


if __name__ == "__main__":
    main()
