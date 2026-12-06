"""Independent high-precision Kronecker reference for the retained negative.

This follow-up was chosen after observing the exploratory disagreement. It is
not a pre-registered benchmark, interval certificate or universal stability claim.
The input binary64 F/W/R values are converted exactly before forming normal
matrices. The old observations and candidate arrays are never overwritten.
"""

import hashlib
import json
from pathlib import Path
import sys

import mpmath as mp
import numpy as np


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "recorded_repeat/exact_matrices.npz"


def convert(array):
    return mp.matrix([[mp.mpf(float(value)) for value in row] for row in array])


def norm(matrix):
    return mp.sqrt(mp.fsum(matrix[i, j] ** 2 for i in range(matrix.rows) for j in range(matrix.cols)))


def solve(arrays, precision):
    with mp.workdps(precision):
        prefix = "tiny_gamma_rank_deficient_"
        f, w, residual = (convert(arrays[prefix + name]) for name in ("F", "W", "R"))
        gamma = mp.mpf(float(arrays[prefix + "gamma"]))
        a, c, d = f.T * f, w * w.T, f.T * residual * w.T
        h, width = d.rows, d.cols
        normal = mp.matrix(h * width)
        for j in range(width):
            for i in range(h):
                for other_j in range(width):
                    for other_i in range(h):
                        normal[i + j * h, other_i + other_j * h] = (
                            a[i, other_i] * c[other_j, j]
                            + (gamma if i == other_i and j == other_j else 0))
        rhs = mp.matrix([d[i, j] for j in range(width) for i in range(h)])
        vector = mp.lu_solve(normal, rhs)
        optimum = mp.matrix([[vector[i + j * h] for j in range(width)] for i in range(h)])
        candidates = {}
        for label in ("full", "reduced", "kronecker"):
            omega = convert(arrays["negative_omega_" + label])
            # Original unscaled normal residual, equal to half the gradient.
            error = f.T * (f * omega * w - residual) * w.T + gamma * omega
            absolute_error = norm(omega - optimum)
            normal_error = norm(error)
            bound = normal_error / gamma
            candidates[label] = {
                "forward_absolute_error": mp.nstr(absolute_error, 40),
                "forward_relative_to_reference_norm": mp.nstr(absolute_error / norm(optimum), 40),
                "normal_residual_absolute": mp.nstr(normal_error, 40),
                "normal_residual_relative_to_D": mp.nstr(normal_error / norm(d), 40),
                "strong_convexity_absolute_bound_numerical": mp.nstr(bound, 40),
                "residual_over_gamma_candidate_norm": mp.nstr(bound / norm(omega), 40),
                "direct_objective": mp.nstr(norm(residual - f * omega * w) ** 2 + gamma * norm(omega) ** 2, 40),
            }
        reference_residual = f.T * (f * optimum * w - residual) * w.T + gamma * optimum
        return optimum, {
            "decimal_precision": precision,
            "reference_norm": mp.nstr(norm(optimum), 40),
            "reference_original_normal_residual_absolute": mp.nstr(norm(reference_residual), 40),
            "candidates": candidates,
            "reference_matrix_decimal": [[mp.nstr(optimum[i, j], precision - 10)
                                           for j in range(width)] for i in range(h)],
        }


def main():
    output = ROOT / "high_precision_result.json"
    if output.exists():
        raise FileExistsError(output)
    with np.load(SOURCE, allow_pickle=False) as archive:
        arrays = {key: archive[key].copy() for key in archive.files}
    low, low_result = solve(arrays, 80)
    high, high_result = solve(arrays, 120)
    with mp.workdps(130):
        agreement = mp.nstr(norm(low - high) / norm(high), 40)
    report = {
        "schema": "hepta.deepafl-rank-independent-high-precision-v1",
        "scope": "Post-observation numerical reference for one retained ill-conditioned exploratory case",
        "input_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "input_semantics": "Exact binary64 F/W/R/gamma values converted to arbitrary precision; normal matrices then formed anew",
        "python": sys.version, "mpmath": mp.__version__, "numpy": np.__version__,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "reference_80_vs_120_relative": agreement,
        "observations": [low_result, high_result],
        "interval_arithmetic_certificate": False,
        "numerical_equivalence_promoted_by_loose_tolerance": False,
        "speed_benchmark": False,
        "universal_solver_stability_claim": False,
    }
    with output.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"reference_80_vs_120_relative": agreement,
                      "candidates_120_digits": high_result["candidates"]}, indent=2))


if __name__ == "__main__":
    main()
