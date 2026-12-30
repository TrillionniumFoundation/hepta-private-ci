#!/usr/bin/env python3
"""Exact rational checks of the common lower-triangular cascade comparison.

These are comparison matrices, not measured HCSN weights or model executions.
The continuous-domain theorem is proved in HCSN_FLOW_GAIN_DERIVATION.md.
"""
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import platform
import random
import time


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def mv(matrix, vector):
    return [sum((value * vector[j] for j, value in enumerate(row)), F(0))
            for row in matrix]


def mm(left, right):
    size = len(left)
    return [[sum((left[i][k] * right[k][j] for k in range(size)), F(0))
             for j in range(size)] for i in range(size)]


def norm_inf(matrix):
    return max(sum(map(abs, row), F(0)) for row in matrix)


def weights(matrix, r):
    size = len(matrix)
    if not size or any(len(row) != size for row in matrix):
        raise ValueError("square nonempty matrix required")
    if any(value < 0 for row in matrix for value in row):
        raise ValueError("nonnegative comparison required")
    if any(matrix[i][j] != 0 for i in range(size) for j in range(i + 1, size)):
        raise ValueError("fixed lower-triangular order required")
    if not max(matrix[i][i] for i in range(size)) < r < 1:
        raise ValueError("require max(diagonal) < r < 1")
    result = []
    for i in range(size):
        earlier = sum((matrix[i][j] * result[j] for j in range(i)), F(0))
        result.append(1 + earlier / (r - matrix[i][i]))
    return result


def encode(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, list):
        return [encode(v) for v in value]
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    return value


def validate(matrix, label):
    size = len(matrix)
    qmax = max(matrix[i][i] for i in range(size))
    r = (1 + qmax) / 2
    v = weights(matrix, r)
    tv = mv(matrix, v)
    residual = [r * v[i] - tv[i] for i in range(size)]
    require(residual == [r - matrix[i][i] for i in range(size)], "exact recursive residual")
    require(all(x > 0 for x in residual), "strict positive residual")
    require(all(x >= 1 for x in v), "positive fixed weights")
    gamma = max(tv[i] / v[i] for i in range(size))
    require(gamma < r < 1, "weighted induced infinity norm")
    constant = max(v) / min(v)
    power = [[F(int(i == j)) for j in range(size)] for i in range(size)]
    steps = []
    for n in range(1, 33):
        power = mm(matrix, power)
        actual = norm_inf(power)
        bound = constant * r ** n
        require(actual <= bound, "physical infinity norm power bound")
        if n in [1, 2, 4, 8, 16, 32]:
            steps.append(dict(n=n, physical_norm=actual, physical_bound=bound))
    return encode(dict(label=label, size=size, matrix=matrix, qmax=qmax, r=r, v=v,
                       residual=residual, weighted_norm=gamma, transient_constant=constant,
                       physical_single_step_norm=norm_inf(matrix), powers=steps))


def cascade_matrix(q, gain, residual, state_to_output):
    size = len(q)
    matrix = [[F(0) for unused in range(size)] for unused in range(size)]
    for i in range(size):
        matrix[i][i] = q[i]
        for j in range(i):
            product = F(1)
            for k in range(j + 1, i):
                product *= residual[k]
            matrix[i][j] = gain[i] * state_to_output[j] * product
    for column in range(size):
        old = [F(int(i == column)) for i in range(size)]
        incoming = F(0)
        new = []
        for i in range(size):
            new.append(q[i] * old[i] + gain[i] * incoming)
            incoming = residual[i] * incoming + state_to_output[i] * old[i]
        require(new == mv(matrix, old), "independent layer elimination on every basis vector")
    return matrix


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    rng = random.Random(20261230)
    cases = [
        ([[F(0)]], "zero_one_layer"),
        ([[F(1, 2), F(0)], [F(4), F(1, 2)]], "physical_one_step_gain_4.5"),
        ([[F(40, 41), F(0), F(0)], [F(10**6), F(40, 41), F(0)],
          [F(10**6), F(10**6), F(40, 41)]], "large_transient_constant"),
        ([[F(1, 4), F(0)], [F(0), F(40, 41)]], "decoupled_unequal_diagonal"),
    ]
    diagonals = [F(0), F(1, 4), F(1, 2), F(3, 4), F(40, 41)]
    cross = [F(0), F(1, 4), F(1), F(4), F(20)]
    for size in [1, 2, 3, 4, 6, 8]:
        for case in range(16):
            matrix = [[F(0) for unused in range(size)] for unused in range(size)]
            for i in range(size):
                matrix[i][i] = rng.choice(diagonals)
                for j in range(i):
                    matrix[i][j] = rng.choice(cross)
            cases.append((matrix, "generic_" + str(size) + "_" + str(case)))
    constructed = 0
    for size in [1, 2, 3, 5, 8]:
        for case in range(10):
            q = [rng.choice(diagonals) for unused in range(size)]
            gain = [rng.choice(cross) for unused in range(size)]
            residual = [1 + rng.choice(cross) for unused in range(size)]
            state_to_output = [rng.choice(cross) for unused in range(size)]
            matrix = cascade_matrix(q, gain, residual, state_to_output)
            cases.append((matrix, "layer_elimination_" + str(size) + "_" + str(case)))
            constructed += 1
    rows = [validate(matrix, label) for matrix, label in cases]

    rejections = [
        ([[F(1)]], F(1), "unit diagonal"),
        ([[F(1, 2), F(1)], [F(0), F(1, 2)]], F(3, 4), "reverse dependency"),
        ([[F(1, 2), F(0)], [F(-1), F(1, 2)]], F(3, 4), "negative comparison"),
        ([[F(1, 2)]], F(1, 2), "no spectral gap"),
    ]
    refused = []
    for matrix, r, name in rejections:
        try:
            weights(matrix, r)
        except ValueError as error:
            refused.append(dict(case=name, error=str(error)))
        else:
            raise AssertionError("expected rejection: " + name)

    raw = b"".join((json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()
                   for row in rows)
    artifact = args.output / "EXACT_CASES.jsonl.gz"
    artifact.write_bytes(gzip.compress(raw, mtime=0))
    result = dict(
        schema="hepta.hcsn.cascade-comparison.fraction-validation.v1", passed=True,
        source_commit="2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b",
        scope="exact rational comparison algebra; no measured HCSN weights or model/native execution",
        seed=20261230, python=platform.python_version(), comparison_matrices=len(rows),
        independently_eliminated_layer_systems=constructed, exact_power_steps_per_matrix=32,
        residual_identity="r*v - T*v = r - diag(T)",
        matrices_with_physical_single_step_gain_above_one=sum(norm_inf(m) > 1 for m, unused in cases),
        rejected_outside_hypothesis=refused, illustrative_examples=rows[:4],
        records=dict(path=artifact.name, rows=len(rows), uncompressed_bytes=len(raw),
                     sha256=hashlib.sha256(artifact.read_bytes()).hexdigest()),
        implementation_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        actual_execution=dict(model_forwards=0, native_calls=0, optimizer_steps=0,
                              actual_weight_matrices_read=0, production_changes=0),
        elapsed_seconds=time.perf_counter() - start)
    output = args.output / "RESULT.json"
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: result[k] for k in ["passed", "comparison_matrices",
          "independently_eliminated_layer_systems", "matrices_with_physical_single_step_gain_above_one",
          "exact_power_steps_per_matrix", "elapsed_seconds"]}, sort_keys=True))


if __name__ == "__main__":
    main()
