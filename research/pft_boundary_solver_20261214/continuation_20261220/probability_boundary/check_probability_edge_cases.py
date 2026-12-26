"""Independent scalar, gauge, rank and numerical-refusal checks.

No model or provider is used. Scalar references use Decimal arithmetic rather
than the implementation's floating SVD gains or multiplier search.
"""
from __future__ import annotations

import argparse
from decimal import Decimal, localcontext
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import warnings

import numpy as np


def load_source(path):
    spec = importlib.util.spec_from_file_location("review_probability_boundary", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def close_relative(actual, expected, tolerance=2e-11):
    if expected == 0:
        assert actual == 0, (actual, expected)
        return 0.0
    relative = abs((actual - expected) / expected)
    assert relative <= tolerance, (actual, expected, relative)
    return relative


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parent / "probability_boundary.py")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "PROBABILITY_EDGE_REVIEW.json")
    args = parser.parse_args()
    started = time.perf_counter()
    module = load_source(args.source)
    records = []
    with localcontext() as ctx:
        ctx.prec = 100
        for h, r, lam in [(1e155, 1e155, 1.), (1e-200, 1., 1e-200), (1e-320, 1e-320, 0.), (3., 7., .125)]:
            expected = float(Decimal.from_float(h) * Decimal.from_float(r) /
                             (Decimal.from_float(h) ** 2 + Decimal.from_float(lam)))
            value = module.decompose_protected([[h]], np.zeros((0, 1))).solve([[r]], lam)
            actual = float(value["increment"][0, 0])
            error = close_relative(actual, expected)
            records.append({"case": "scalar_ridge_decimal", "h": h, "r": r,
                            "lambda": lam, "actual": actual, "oracle": expected,
                            "relative_error": error, "energy": value["energy"]})

        for h, r, budget, metric in [(1e100, 1., 1e-201, 1.), (1e-100, 1e-100, .1, 1.),
                                     (1., 1., .1, 1.), (2., 3., .2, 9.)]:
            radius = (2 * Decimal.from_float(budget) / Decimal.from_float(metric)).sqrt()
            expected = float(min(Decimal.from_float(r) / Decimal.from_float(h), radius))
            value = module.decompose_protected([[h]], np.zeros((0, 1)), [[metric]]).solve_budget([[r]], budget)
            actual = float(value["increment"][0, 0])
            error = close_relative(actual, expected)
            assert value["energy"] <= budget
            assert value["budget_search_converged"]
            records.append({"case": "scalar_budget_decimal", "h": h, "r": r,
                            "budget": budget, "metric": metric, "actual": actual,
                            "oracle": expected, "relative_error": error,
                            "energy": value["energy"], "energy_scope": value["energy_scope"],
                            "lambda": value["regularization"]})

    for gauge in [0., 1e16, -1e16]:
        z = np.full((1, 4), gauge)
        # This perturbation previously passed the normalization gate but broke
        # the KL identity. Admitted target values now denote their normalization.
        q = np.full((1, 4), -np.log(4.) + 1e-12)
        boundary = module.distribution_boundary(z, q, [0, 1])
        diagnostic = boundary.diagnostics(boundary.logit_target)
        np.testing.assert_allclose(boundary.logit_target, 0, atol=1e-15)
        np.testing.assert_allclose(diagnostic["full_forward_kl"], 0, atol=1e-15)
        assert np.all(diagnostic["full_forward_kl"] <= diagnostic["full_kl_upper_bound"] + 1e-15)
        records.append({"case": "large_common_gauge_and_near_normalization", "gauge": gauge,
                        "logit_boundary": boundary.logit_target.tolist(),
                        "full_kl": diagnostic["full_forward_kl"].tolist(),
                        "bound": diagnostic["full_kl_upper_bound"].tolist()})

    target = np.array([[1., 2.], [3., 4.], [5., 6.]])
    value = module.decompose_protected(np.eye(3), np.zeros((0, 3))).solve(target)
    np.testing.assert_allclose(value["increment"], target, atol=0)
    records.append({"case": "empty_preservation", "update_equal_target": True})
    value = module.decompose_protected(np.eye(3), np.eye(3)).solve(target)
    assert not np.any(value["increment"])
    np.testing.assert_array_equal(value["target_residual"], -target)
    records.append({"case": "full_preservation", "zero_update": True})
    value = module.decompose_protected(np.zeros((3, 3)), np.zeros((0, 3))).solve(target)
    assert value["numerical_target_rank"] == 0 and not np.any(value["increment"])
    records.append({"case": "zero_hidden_rank", "zero_update": True})
    p = np.tile([[1., 0., 0.], [0., 1., 0.]], (500, 1))
    value = module.decompose_protected(np.eye(3), p).solve(target)
    np.testing.assert_allclose(value["increment"], [[0., 0.], [0., 0.], [5., 6.]], atol=1e-13)
    assert value["numerical_preservation_rank"] == 2
    records.append({"case": "tall_redundant_preservation", "rows": 1000,
                    "dimension": 3, "preservation_rank": 2})
    value = module.decompose_protected(np.eye(2), np.diag([1., 1e-10]),
                                      relative_rank_cutoff=1e-5).solve([[0.], [1.]])
    assert value["numerical_preservation_rank"] == 1
    np.testing.assert_allclose(value["preservation_residual"], [[0.], [1e-10]], atol=1e-24)
    records.append({"case": "declared_rank_truncation_retains_original_residual",
                    "nonzero_original_keep_residual": value["preservation_residual"].tolist()})

    zero = module.decompose_protected([[1e-200]], np.zeros((0, 1))).solve_budget([[1.]], 0.)
    assert zero["energy"] == 0 and not np.any(zero["increment"])
    records.append({"case": "zero_budget_without_unbounded_hard_solution", "passed": True})
    limited = module.decompose_protected([[1.]], np.zeros((0, 1))).solve_budget([[1.]], .1, max_steps=1)
    assert limited["energy"] <= .1 and not limited["budget_search_converged"]
    assert limited["budget_status"] == "spectral_bisection_iteration_limit"
    records.append({"case": "budget_iteration_limit_disclosed", "status": limited["budget_status"],
                    "energy": limited["energy"]})

    z = np.zeros((1, 4)); logq = np.full((1, 4), -np.log(4.))
    rejections = [
        ("empty_writable", lambda: module.distribution_boundary(z, logq, np.array([], dtype=int))),
        ("all_writable", lambda: module.distribution_boundary(z, logq, [0, 1, 2, 3])),
        ("probability_one", lambda: module.token_probability_boundary(z, [0], [0, 1], [1.])),
        ("unnormalized_target", lambda: module.distribution_boundary(z, logq + 1e-3, [0, 1])),
        ("nonfinite_diagnostic", lambda: module.distribution_boundary(z, logq, [0, 1]).diagnostics([[1e308, -1e308]])),
        # These extreme-domain refusals remain explicit limitations.
        ("unrepresentable_unconstrained_energy", lambda: module.decompose_protected([[1e-200]], np.zeros((0, 1))).solve_budget([[1.]], .5)),
        ("unrepresentable_required_multiplier", lambda: module.decompose_protected([[1e155]], np.zeros((0, 1))).solve_budget([[1e155]], .1)),
    ]
    for name, call in rejections:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            try:
                call()
            except (ValueError, FloatingPointError, np.linalg.LinAlgError) as error:
                records.append({"case": name, "rejected": True, "error_type": type(error).__name__, "message": str(error)})
            else:
                raise AssertionError("expected rejection: " + name)

    result = {"schema": "pft.probability-independent-edge-review.v1", "passed": True,
              "client_date": "2026-12-20", "numpy_version": np.__version__,
              "source": {"filename": args.source.name, "sha256": hashlib.sha256(args.source.read_bytes()).hexdigest()},
              "reviewer": {"filename": Path(__file__).name, "sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
              "scope": {"synthetic_only": True, "model_runs": 0, "cloud_jobs": 0, "interval_arithmetic": False},
              "records": records, "record_count": len(records), "wall_seconds": time.perf_counter() - started}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": True, "record_count": len(records), "source_sha256": result["source"]["sha256"]}))


if __name__ == "__main__":
    main()
