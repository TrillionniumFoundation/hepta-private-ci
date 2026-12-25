"""Exact arithmetic checks for the declared frozen-feature merge proposition.

These small rational matrices are mathematical controls, not model training,
FedAlphaEdit benchmark replication, cross-user evaluation or consensus work.
Only Python's standard library is used. The output path must be new.
"""

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time


def transpose(a):
    return [list(row) for row in zip(*a)]


def add(*matrices):
    return [[sum(a[i][j] for a in matrices) for j in range(len(matrices[0][0]))]
            for i in range(len(matrices[0]))]


def multiply(a, b):
    return [[sum(x * y for x, y in zip(row, column))
             for column in zip(*b)] for row in a]


def inverse2(a):
    determinant = a[0][0] * a[1][1] - a[0][1] * a[1][0]
    if determinant == 0:
        raise ValueError("singular control matrix")
    return [[a[1][1] / determinant, -a[0][1] / determinant],
            [-a[1][0] / determinant, a[0][0] / determinant]]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rational_matrix(a):
    return [[str(value) for value in row] for row in a]


def control(projector, keys, residuals, regularization, protected):
    identity = [[regularization, F(0)], [F(0), regularization]]
    require(projector == transpose(projector) == multiply(projector, projector),
            "projector must be symmetric and idempotent")
    require(multiply(projector, protected) == [[0], [0]], "protected key is not annihilated")
    covariance = [multiply(key, transpose(key)) for key in keys]
    cross = [multiply(residual, transpose(key)) for residual, key in zip(residuals, keys)]
    grams = [multiply(multiply(projector, c), projector) for c in covariance]
    normals = [add(gram, identity) for gram in grams]
    local = [multiply(multiply(b, projector), inverse2(n)) for b, n in zip(cross, normals)]
    numerator = add(*(multiply(delta, normal) for delta, normal in zip(local, normals)))
    central = multiply(multiply(add(*cross), projector), inverse2(add(*grams, identity)))
    aligned = multiply(numerator, inverse2(add(*grams, identity)))
    wrong_normal = multiply(
        add(*(multiply(delta, add(c, identity)) for delta, c in zip(local, covariance))),
        inverse2(add(*covariance, identity)),
    )
    duplicate_prior = multiply(numerator, inverse2(add(*grams, *([identity] * len(local)))))
    average = [[value / len(local) for value in row] for row in add(*local)]
    require(aligned == central, "aligned merge differs from centralized objective")
    require(aligned == multiply(aligned, projector), "aligned update left permitted subspace")
    require(multiply(aligned, protected) == [[0]], "aligned update changed protected key")
    return {
        "projector": rational_matrix(projector),
        "regularization": str(regularization),
        "keys": [rational_matrix(key) for key in keys],
        "residuals": [rational_matrix(r) for r in residuals],
        "protected_key": rational_matrix(protected),
        "local_updates": [rational_matrix(delta) for delta in local],
        "central": rational_matrix(central),
        "aligned": rational_matrix(aligned),
        "wrong_unprojected_normalizer": rational_matrix(wrong_normal),
        "duplicated_prior": rational_matrix(duplicate_prior),
        "scalar_average": rational_matrix(average),
        "wrong_normalizer_protected_response": rational_matrix(multiply(wrong_normal, protected)),
        "average_protected_response": rational_matrix(multiply(average, protected)),
    }


def main():
    started_wall = time.perf_counter()
    started_cpu = time.process_time()
    first = control(
        [[F(1), F(0)], [F(0), F(0)]],
        [[[F(1)], [F(1)]], [[F(2)], [F(-1)]]],
        [[[F(1)]], [[F(2)]]], F(1), [[F(0)], [F(1)]],
    )
    require(first["central"] == [["5/6", "0"]], "central reference differs")
    require(first["wrong_unprojected_normalizer"] == [["139/170", "-8/85"]],
            "unprojected counterexample differs")
    require(first["duplicated_prior"] == [["5/7", "0"]], "prior counterexample differs")
    require(first["scalar_average"] == [["13/20", "0"]], "average counterexample differs")
    # A non-diagonal rational projection checks the basis-independent statement.
    second = control(
        [[F(9, 25), F(12, 25)], [F(12, 25), F(16, 25)]],
        [[[F(1)], [F(2)]], [[F(3)], [F(-1)]]],
        [[[F(1)]], [[F(-2)]]], F(3, 2), [[F(-4)], [F(3)]],
    )
    output = {
        "schema": "hepta.projected-merge-rational-controls.v1",
        "claim_scope": "finite exact-rational algebra controls; no model or user experiment",
        "python": sys.version,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "cases": [first, second],
        "wall_seconds": time.perf_counter() - started_wall,
        "process_cpu_seconds": time.process_time() - started_cpu,
        "model_executions": 0,
        "gpu_processes_started": 0,
    }
    text = json.dumps(output, indent=2, allow_nan=False) + "\n"
    if len(sys.argv) != 2:
        raise SystemExit("usage: check_projected_merge_exact.py NEW_RESULT.json")
    with Path(sys.argv[1]).open("x", encoding="utf-8") as handle:
        handle.write(text)
    print(text, end="")


if __name__ == "__main__":
    main()
