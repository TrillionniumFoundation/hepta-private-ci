"""Independent finite-event checks; no training and no test-driven tuning."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import time

import numpy as np
import scipy
from scipy.optimize import brentq

from .moment_risk import (Driver, evaluate, from_moments, probabilities,
                         global_monotonicity_factor, oscillation_monotonicity_factor,
                         estimated_moments, moment_error_bound, hoeffding_bounds)


def qualify():
    start = time.perf_counter()
    rng = np.random.default_rng(29471)
    rows = []
    for case in range(128):
        n = (3, 5, 8, 13)[case % 4]
        p = probabilities(0.25 / n + 0.75 * rng.dirichlet(np.ones(n)))
        dt = (0.05, 0.5, 1.0)[case % 3]
        beta = 0.7 / math.sqrt(dt * float(np.max((1.0 - p) / p)))
        driver = Driver(dt=dt, beta=beta)
        y = rng.uniform(-4, 0, n)
        reward = float(rng.uniform(-0.2, 0))
        result = evaluate(y, p, driver, reward)
        # Independent complete innovation construction from weighted eigenspaces.
        v = np.sqrt(p)
        eigenvalues, vectors = np.linalg.eigh(np.eye(n) - np.outer(v, v))
        xi = math.sqrt(dt) * vectors[:, eigenvalues > 0.5] / v[:, None]
        a = np.diag(np.linspace(0.5, 2.0, n - 1)) + np.diag(np.full(n - 2, 0.15), 1)
        transformed = xi @ a
        sigma = transformed.T @ (p[:, None] * transformed)
        cov = transformed.T @ (p * (y - float(p @ y)))
        z = np.linalg.solve(sigma, cov)
        intrinsic_norm_squared = float(z @ sigma @ z / dt)
        reference_rhs = float(p @ y) + dt * reward - beta * dt * (
            math.sqrt(1.0 + intrinsic_norm_squared) - 1.0)
        reference_u = brentq(lambda u: float(driver.h(u)) - reference_rhs,
                            -100.0, 100.0, xtol=5e-15, rtol=1e-14)
        eps = 1e-5
        fd = np.empty(n)
        for i in range(n):
            bump = np.zeros(n); bump[i] = eps
            fd[i] = (evaluate(y + bump, p, driver, reward)["value"]
                     - evaluate(y - bump, p, driver, reward)["value"]) / (2 * eps)
        mean = float(p @ y); second = float(p @ np.square(y))
        mean_hat, variance_hat = estimated_moments(
            mean + float(rng.uniform(-1e-3, 1e-3)),
            second + float(rng.uniform(-3e-3, 3e-3)), 4.0)
        # Nominal perturbation bounds remain valid after interval projection.
        estimate = from_moments(mean_hat, variance_hat, driver, reward)
        error_budget = moment_error_bound(driver, 4.0, 1e-3, 3e-3,
                                           implicit_residual=estimate["implicit_residual"])
        row = {
            "events": n, "dt": dt, "beta": beta,
            "global_monotonicity_factor": global_monotonicity_factor(p, driver),
            "matrix_root_difference": abs(result["value"] - reference_u),
            "variance_identity_error": abs(intrinsic_norm_squared - result["variance"] / dt),
            "complete_reconstruction_error": float(np.max(np.abs(y - mean - transformed @ z))),
            "gradient_error": float(np.max(np.abs(fd - result["gradient"]))),
            "minimum_gradient": float(np.min(result["gradient"])),
            "implicit_residual": result["implicit_residual"],
            "moment_estimate_value_error": abs(estimate["value"] - result["value"]),
            "moment_error_budget": error_budget,
        }
        row["passed"] = bool(row["matrix_root_difference"] < 1e-12
            and row["variance_identity_error"] < 1e-10
            and row["complete_reconstruction_error"] < 1e-12
            and row["gradient_error"] < 2e-9 and row["minimum_gradient"] >= -1e-14
            and row["implicit_residual"] < 1e-12
            and row["moment_estimate_value_error"] <= error_budget + 1e-12)
        rows.append(row)
    p = np.array([0.35 / 4] * 4 + [0.65 / 4] * 4)
    outside = Driver(beta=0.45)
    y = np.full(8, -20.0); y[0] = 0.0
    r = evaluate(y, p, outside)
    bump = y.copy(); bump[0] += 1e-4
    counterexample = {
        "global_factor": global_monotonicity_factor(p, outside),
        "range_four_factor": oscillation_monotonicity_factor(p, outside, 4.0),
        "rare_high_outcome_gradient": float(r["gradient"][0]),
        "increase_in_value_after_improving_that_outcome": evaluate(bump, p, outside)["value"] - r["value"],
        "scope": "Range twenty diagnoses failure of unrestricted monotonicity. It is outside the separately justified range-four HCSN successor domain.",
    }
    counterexample["passed"] = bool(counterexample["global_factor"] > 1
        and counterexample["range_four_factor"] < 1
        and counterexample["rare_high_outcome_gradient"] < 0
        and counterexample["increase_in_value_after_improving_that_outcome"] < 0)
    return {
        "schema": "hepta.complete-innovation-moment-risk.v1",
        "all_passed": bool(all(x["passed"] for x in rows) and counterexample["passed"]),
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__, "device": "cpu", "dtype": "float64"},
        "cases": rows, "unrestricted_monotonicity_counterexample": counterexample,
        "hoeffding_bound_example": hoeffding_bounds(4.0, 10000, 0.05, contexts=36),
        "elapsed_seconds": time.perf_counter() - start,
        "limitations": ["Algebraic moment replacement requires a complete innovation basis or an explicitly equivalent full residual-risk driver.",
                        "F64 observations do not provide a uniform roundoff bound.",
                        "Sampled critic residuals do not prove a uniform error over unseen states.",
                        "No foundation-model, natural-media, training or hardware-speedup claim."],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    target = Path(args.output_dir); target.mkdir(parents=True, exist_ok=False)
    report = qualify()
    report["source_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in Path(__file__).parent.glob("*.py")}
    (target / "QUALIFICATION.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"all_passed": report["all_passed"], "cases": len(report["cases"]),
                      "elapsed_seconds": report["elapsed_seconds"],
                      "maximum_root_difference": max(r["matrix_root_difference"] for r in report["cases"]),
                      "maximum_gradient_error": max(r["gradient_error"] for r in report["cases"]),
                      "counterexample": report["unrestricted_monotonicity_counterexample"]}))
    raise SystemExit(0 if report["all_passed"] else 1)
