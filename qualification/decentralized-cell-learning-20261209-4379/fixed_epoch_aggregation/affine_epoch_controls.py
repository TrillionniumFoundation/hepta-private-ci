"""Exact analytic controls for the stated affine-moment migration theorem."""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

from exact_ridge_review import solve


def transpose(matrix):
    return [list(column) for column in zip(*matrix)]


def multiply(left, right):
    if not left or not right or len(left[0]) != len(right):
        raise ValueError("matrix product shape")
    return [[sum(a * b for a, b in zip(row, col)) for col in transpose(right)]
            for row in left]


def add(left, right):
    if len(left) != len(right) or any(len(a) != len(b) for a, b in zip(left, right)):
        raise ValueError("matrix sum shape")
    return [[a + b for a, b in zip(row_a, row_b)] for row_a, row_b in zip(left, right)]


def moments(xs, ys):
    if len(xs) != len(ys) or not xs:
        raise ValueError("nonempty common rows")
    design = [[F(x), F(1)] for x in xs]
    target = [[F(y)] for y in ys]
    return multiply(transpose(design), design), multiply(transpose(design), target)


def objective(xs, ys, theta, penalty):
    residual = sum((F(x) * theta[0][0] + theta[1][0] - F(y)) ** 2
                   for x, y in zip(xs, ys))
    return residual + multiply(transpose(theta), multiply(penalty, theta))[0][0]


def serialize(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {name: serialize(item) for name, item in value.items()}
    if isinstance(value, list):
        return [serialize(item) for item in value]
    return value


def controls():
    xs, ys = [-1, 1], [-1, 1]
    gram, cross = moments(xs, ys)
    penalty = [[F(2), F(0)], [F(0), F(0)]]
    old = solve(add(gram, penalty), cross)
    if old != [[F(1, 2)], [F(0)]] or objective(xs, ys, old, penalty) != F(1):
        raise ArithmeticError("old analytic optimum")

    transform = [[F(2), F(3)], [F(0), F(1)]]
    inverse_transpose = [[F(1, 2), F(0)], [F(-3, 2), F(1)]]
    transported_gram = multiply(transform, multiply(gram, transpose(transform)))
    transported_cross = multiply(transform, cross)
    transported_penalty = multiply(transform, multiply(penalty, transpose(transform)))
    new_xs = [2 * x + 3 for x in xs]
    if moments(new_xs, ys) != (transported_gram, transported_cross):
        raise ArithmeticError("affine transport identity")
    exact_new = solve(add(transported_gram, transported_penalty), transported_cross)
    if exact_new != multiply(inverse_transpose, old) or exact_new != [[F(1, 4)], [F(-3, 4)]]:
        raise ArithmeticError("transported optimum")
    if objective(new_xs, ys, exact_new, transported_penalty) != F(1):
        raise ArithmeticError("transported objective")
    naive = solve(add(transported_gram, penalty), transported_cross)
    naive_in_old = multiply(transpose(transform), naive)
    if naive != [[F(2, 5)], [F(-6, 5)]] or objective(xs, ys, naive_in_old, penalty) != F(34, 25):
        raise ArithmeticError("unchanged ridge changes target")

    reflection = [[F(-1), F(3)], [F(0), F(1)]]
    reflected_penalty = multiply(reflection, multiply(penalty, transpose(reflection)))
    reflected_xs = [3 - x for x in xs]
    reflected_gram, reflected_cross = moments(reflected_xs, ys)
    reflected = solve(add(reflected_gram, reflected_penalty), reflected_cross)
    if reflected_penalty != penalty or reflected != [[F(-1, 2)], [F(3, 2)]]:
        raise ArithmeticError("orthogonal affine control")
    if objective(reflected_xs, ys, reflected, penalty) != F(1):
        raise ArithmeticError("orthogonal objective invariance")

    left, right, ones = [-5, 0, 0, 5], [-4, -3, 3, 4], [1, 1, 1, 1]
    left_old, right_old = moments(left, ones), moments(right, ones)
    left_new = moments([x * x for x in left], ones)
    right_new = moments([x * x for x in right], ones)
    expected_old = ([[F(50), F(0)], [F(0), F(4)]], [[F(0)], [F(4)]])
    if left_old != right_old or left_old != expected_old:
        raise ArithmeticError("nonlinear counterexample shared old moments")
    if left_new[0][0][0] != F(1250) or right_new[0][0][0] != F(674) or left_new == right_new:
        raise ArithmeticError("nonlinear counterexample distinct new moments")

    return serialize({
        "schema": "hepta-affine-epoch-analytic-controls-v1", "passed": True,
        "analytically_fixed_cases": 3, "new_model_calls": 0, "new_task_episodes": 0,
        "floating_solver_calls": 0, "exact_linear_system_solves": 4,
        "affine": {"old_gram": gram, "old_cross": cross, "old_optimum": old,
                   "transform": transform, "new_gram": transported_gram,
                   "new_cross": transported_cross, "new_penalty": transported_penalty,
                   "transported_optimum": exact_new, "unchanged_penalty_optimum": naive,
                   "unchanged_penalty_old_objective": F(34, 25)},
        "orthogonal": {"transform": reflection, "penalty": reflected_penalty,
                       "optimum": reflected, "objective": F(1)},
        "nonlinear": {"left_xs": left, "right_xs": right, "old_gram": left_old[0],
                      "old_cross": left_old[1], "new_left_gram": left_new[0],
                      "new_right_gram": right_new[0], "new_left_cross": left_new[1],
                      "new_right_cross": right_new[1]},
        "claims_real_encoder_affine_relation": False, "claims_production_adoption": False})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    result = controls()
    result["source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    result["exact_solve_source_sha256"] = hashlib.sha256(
        Path(__file__).with_name("exact_ridge_review.py").read_bytes()).hexdigest()
    with Path(args.out).open("x") as stream:
        json.dump(result, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in
                      ("passed", "analytically_fixed_cases", "exact_linear_system_solves", "new_model_calls")}))


if __name__ == "__main__":
    main()
