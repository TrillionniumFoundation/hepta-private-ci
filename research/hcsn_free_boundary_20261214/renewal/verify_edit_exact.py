"""Reproduce 48 exact-reference edit checks and retain every input in JSON."""

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import platform

import numpy as np
import sympy as sy

import edit_geometry


def as_float(matrix):
    return np.array(matrix.tolist(), dtype=float).reshape(matrix.shape)


def integer_rows(matrix):
    assert all(value.q == 1 for value in matrix)
    return [[int(value) for value in row] for row in matrix.tolist()]


def run():
    rng = np.random.default_rng(20261215)
    cases, statuses = [], Counter()
    max_entry_error = max_norm_error = 0.0
    for case in range(48):
        d, m, q = 2 + case % 4, 1 + case % 3, 1 + case % 2
        n0 = case % d
        while True:
            k0 = (sy.Matrix(rng.integers(-3, 4, size=(d, n0)).tolist())
                  if n0 else sy.zeros(d, 0))
            if k0.rank() == n0:
                break
        basis = []
        for vector in k0.T.nullspace():
            scale = sy.ilcm(*[value.q for value in vector])
            basis.append(vector * scale)
        null = sy.Matrix.hstack(*basis)
        coefficients = sy.Matrix(rng.integers(-2, 3, size=(null.shape[1], q)).tolist())
        generating_update = (null * coefficients).T
        ke = sy.Matrix(rng.integers(-3, 4, size=(d, m)).tolist())
        residual = generating_update * ke
        actual = edit_geometry.exact_edit(as_float(k0), as_float(ke), as_float(residual))
        assert actual["algebraically_feasible"]
        assert actual["status"] in ("candidate", "zero_update")
        statuses[actual["status"]] += 1
        joint = k0.row_join(ke)
        rhs = sy.zeros(q, n0).row_join(residual)
        expected = rhs * joint.pinv()
        delta, reference = np.asarray(actual["update"]), as_float(expected)
        reference_norm = math.hypot(*reference.ravel())
        entry_error = float(np.max(np.abs(delta - reference))) / (1 + reference_norm)
        norm_error = abs(math.hypot(*delta.ravel()) - reference_norm) / (1 + reference_norm)
        max_entry_error, max_norm_error = max(max_entry_error, entry_error), max(max_norm_error, norm_error)
        cases.append({
            "case": case, "shapes": {"K0": list(k0.shape), "Ke": list(ke.shape), "R": list(residual.shape)},
            "K0": integer_rows(k0), "Ke": integer_rows(ke), "R": integer_rows(residual),
            "exact_update_rationals": [[str(value) for value in row] for row in expected.tolist()],
            "exact_squared_minimum_norm": str(sum(value * value for value in expected)),
            "actual": actual, "scaled_entry_error": entry_error, "scaled_norm_error": norm_error,
        })
    assert max_entry_error < 1e-12 and max_norm_error < 1e-12
    source = Path(edit_geometry.__file__)
    return {
        "schema": "hcsn-exact-edit-reference-v1", "seed": 20261215, "case_count": len(cases),
        "reference": "Exact rational Moore-Penrose inverse of the full augmented system, via SymPy.",
        "scope": "Frozen integer features; exact compatibility and small-system minimum norm only.",
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "sympy": sy.__version__},
        "source_sha256": {"edit_geometry.py": hashlib.sha256(source.read_bytes()).hexdigest(),
                          "verify_edit_exact.py": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        "statuses": dict(statuses), "max_scaled_update_error": max_entry_error,
        "max_scaled_norm_error": max_norm_error, "cases": cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run()
    payload = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload)
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
