"""Exact finite-data ridge review with an unpenalized intercept; no model calls."""

import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import struct


def bits(value):
    return struct.pack(">d", float(value)).hex()


def value(text):
    if not isinstance(text, str) or len(text) != 16 or any(c not in "0123456789abcdef" for c in text):
        raise ValueError("expected canonical big-endian IEEE binary64 hex")
    number = struct.unpack(">d", bytes.fromhex(text))[0]
    if not math.isfinite(number):
        raise ValueError("nonfinite binary64")
    return F(number)


def fraction_text(number):
    return {"numerator_hex": ("-" if number < 0 else "") + format(abs(number.numerator), "x"),
            "denominator_hex": format(number.denominator, "x"), "approximation": float(number)}


def solve(matrix, right):
    n, columns = len(matrix), len(right[0])
    augmented = [list(a) + list(b) for a, b in zip(matrix, right)]
    for column in range(n):
        pivot = next((row for row in range(column, n) if augmented[row][column]), None)
        if pivot is None:
            raise ValueError("singular exact normal matrix")
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        divisor = augmented[column][column]
        augmented[column] = [v / divisor for v in augmented[column]]
        for row in range(n):
            if row != column:
                factor = augmented[row][column]
                augmented[row] = [a - factor * b for a, b in zip(augmented[row], augmented[column])]
    return [row[n:n + columns] for row in augmented]


def objective(rows, theta, ridge):
    width, outputs = len(theta) - 1, len(theta[0])
    error = sum((sum(z[k] * theta[k][out] for k in range(width + 1)) - y[out]) ** 2
                for z, y in rows for out in range(outputs))
    return error + ridge * sum(v * v for row in theta[:-1] for v in row)


def review(document):
    if document["schema"] != "hepta-streaming-ridge-fp64-cases-v1":
        raise ValueError("unexpected schema")
    names, raw_rows = document["feature_names"], document["rows"]
    if not 1 <= len(names) <= 8 or len(set(names)) != len(names) or not 1 <= len(raw_rows) <= 128:
        raise ValueError("bounded feature/row geometry")
    if len({row["row_id"] for row in raw_rows}) != len(raw_rows):
        raise ValueError("duplicate declared row identity")
    ridge, width = value(document["ridge_bits_hex"]), len(names)
    if ridge <= 0:
        raise ValueError("positive ridge required")
    outputs = len(raw_rows[0]["targets_bits_hex"])
    if not 1 <= outputs <= 8 or not 1 <= len(document["proposals"]) <= 8:
        raise ValueError("bounded output/candidate geometry")
    rows = []
    for row in raw_rows:
        if len(row["features_bits_hex"]) != width or len(row["targets_bits_hex"]) != outputs:
            raise ValueError("row shape")
        rows.append(([value(x) for x in row["features_bits_hex"]] + [F(1)],
                     [value(y) for y in row["targets_bits_hex"]]))
    n, dimension = len(rows), width + 1
    normal = [[sum(z[i] * z[j] for z, _ in rows) + (ridge if i == j < width else 0)
               for j in range(dimension)] for i in range(dimension)]
    cross = [[sum(z[i] * y[j] for z, y in rows) for j in range(outputs)] for i in range(dimension)]
    optimum = solve(normal, cross)
    optimum_objective = objective(rows, optimum, ridge)
    mean = [sum(z[i] for z, _ in rows) / n for i in range(width)]
    centered = [[sum((z[i] - mean[i]) * (z[j] - mean[j]) for z, _ in rows) +
                 (ridge if i == j else 0) for j in range(width)] for i in range(width)]
    reviews = {}
    for name, proposal in document["proposals"].items():
        weights, bias = proposal["weights_bits_hex"], proposal["bias_bits_hex"]
        if len(weights) != outputs or len(bias) != outputs or any(len(row) != width for row in weights):
            raise ValueError("candidate shape")
        theta = [[value(weights[j][i]) for j in range(outputs)] for i in range(width)]
        theta.append([value(x) for x in bias])
        residual = [[sum(normal[i][k] * theta[k][j] for k in range(dimension)) - cross[i][j]
                     for j in range(outputs)] for i in range(dimension)]
        transformed = [[residual[i][j] - mean[i] * residual[-1][j]
                        for j in range(outputs)] for i in range(width)]
        solution = solve(centered, transformed)
        intercept_term = sum(x * x for x in residual[-1]) / n
        identity = sum(a * b for row_a, row_b in zip(transformed, solution)
                       for a, b in zip(row_a, row_b)) + intercept_term
        bound = sum(x * x for row in transformed for x in row) / ridge + intercept_term
        candidate_objective = objective(rows, theta, ridge)
        excess = candidate_objective - optimum_objective
        if not 0 <= excess == identity <= bound:
            raise ArithmeticError("centered exact identity or upper bound failed")
        reviews[name] = {"objective": fraction_text(candidate_objective),
                         "excess_objective": fraction_text(excess),
                         "centered_identity": fraction_text(identity), "upper_bound": fraction_text(bound),
                         "maximum_normal_residual": fraction_text(max(abs(x) for row in residual for x in row)),
                         "exact_identity_and_upper_bound_passed": True}
    return {"schema": "hepta-exact-ridge-finite-data-review-v1", "passed": True,
            "rows": n, "features": width, "outputs": outputs,
            "optimum_objective": fraction_text(optimum_objective),
            "optimum_parameters": [[fraction_text(x) for x in row] for row in optimum],
            "proposals": reviews, "new_model_calls": 0, "new_teacher_calls": 0,
            "new_task_episodes": 0, "floating_solver_calls": 0,
            "source_authorization_or_production_adoption_claimed": False}


def controls():
    def example(xs, ys, proposals):
        return {"schema": "hepta-streaming-ridge-fp64-cases-v1", "feature_names": ["x"],
                "ridge_bits_hex": bits(2), "rows": [{"row_id": str(i),
                "features_bits_hex": [bits(x)], "targets_bits_hex": [bits(y)]}
                for i, (x, y) in enumerate(zip(xs, ys))],
                "proposals": {name: {"weights_bits_hex": [[bits(w)]], "bias_bits_hex": [bits(b)]}
                              for name, (w, b) in proposals.items()}}
    first = review(example([-1, 1], [-1, 1], {"candidate": (.75, .25)}))
    assert first["optimum_objective"] == fraction_text(F(1))
    assert first["proposals"]["candidate"]["excess_objective"] == fraction_text(F(3, 8))
    assert first["proposals"]["candidate"]["upper_bound"] == fraction_text(F(5, 8))
    second = review(example([1, 1], [2, 2], {"bias_only": (0, 2)}))
    assert second["optimum_objective"] == fraction_text(F(0))
    assert second["optimum_parameters"] == [[fraction_text(F(0))], [fraction_text(F(2))]]
    return {"passed": True, "analytically_known_controls": 2, "new_model_calls": 0}


def no_duplicate_keys(pairs):
    result = {}
    for key, data in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = data
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input")
    parser.add_argument("--controls", action="store_true")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    if bool(args.input) == args.controls:
        raise ValueError("choose exactly one of input or controls")
    if args.controls:
        result = controls()
    else:
        raw = Path(args.input).read_bytes()
        if len(raw) > 4 * 1024 * 1024:
            raise ValueError("input size bound")
        document = json.loads(raw, object_pairs_hook=no_duplicate_keys)
        result = review(document)
        result["input_sha256"] = hashlib.sha256(raw).hexdigest()
    result["source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    with Path(args.out).open("x") as stream:
        json.dump(result, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
    print(json.dumps({k: result.get(k) for k in
                      ("passed", "rows", "features", "outputs", "analytically_known_controls", "input_sha256")}))


if __name__ == "__main__":
    main()
