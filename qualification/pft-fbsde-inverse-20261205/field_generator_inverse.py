"""Pointwise generator-field inverse from two observed value functions.

Research qualification only. Independent fine-grid Dirichlet BVP generates
observations; inverse derivatives are computed on distinct coarse grids.
The data are complete value-function samples, not prompt/answer endpoints.
"""

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np
import scipy
from scipy.linalg import solve_banded
from scipy.signal import savgol_filter


def true_coefficients(x):
    return 0.35 + 0.18 * np.sin(np.pi * x) + 0.12 * x**2, 0.55 + 0.15 * np.cos(np.pi * x)


def forward_bvp(x, mu, variance, discount):
    """E[e^-lambda*tau 1{upper exit}], killed at either end of [-1,1]."""
    h = x[1] - x[0]
    m, s = mu[1:-1], variance[1:-1]
    lower = 0.5 * s / h**2 - m / (2 * h)
    diagonal = -s / h**2 - discount
    upper = 0.5 * s / h**2 + m / (2 * h)
    bands = np.zeros((3, len(m)))
    bands[0, 1:] = upper[:-1]
    bands[1] = diagonal
    bands[2, :-1] = lower[1:]
    rhs = np.zeros(len(m))
    rhs[-1] = -upper[-1]
    q = np.empty_like(x)
    q[0], q[-1] = 0.0, 1.0
    q[1:-1] = solve_banded((1, 1), bands, rhs)
    return q


def derivatives(q, h, method):
    if method == "central":
        return (q[2:] - q[:-2]) / (2 * h), (q[2:] - 2 * q[1:-1] + q[:-2]) / h**2
    if method == "smooth":
        window = int(round(0.25 / h)) + 1
        window += 1 - window % 2
        window = max(window, 7)
        return (
            savgol_filter(q, window, 5, deriv=1, delta=h, mode="interp")[1:-1],
            savgol_filter(q, window, 5, deriv=2, delta=h, mode="interp")[1:-1],
        )
    raise ValueError(method)


def invert_fields(x, qs, discounts, method):
    h = x[1] - x[0]
    p, pp = zip(*(derivatives(q, h, method) for q in qs))
    matrix = np.stack([np.stack([p[i], 0.5 * pp[i]], axis=-1) for i in range(2)], axis=-2)
    rhs = np.stack([discounts[i] * qs[i][1:-1] for i in range(2)], axis=-1)
    singular_values = np.linalg.svd(matrix, compute_uv=False)
    determinant = matrix[:, 0, 0] * matrix[:, 1, 1] - matrix[:, 0, 1] * matrix[:, 1, 0]
    with np.errstate(divide="ignore", invalid="ignore"):
        mu = (rhs[:, 0] * matrix[:, 1, 1] - matrix[:, 0, 1] * rhs[:, 1]) / determinant
        variance = (matrix[:, 0, 0] * rhs[:, 1] - rhs[:, 0] * matrix[:, 1, 0]) / determinant
        condition = singular_values[:, 0] / singular_values[:, 1]
    return mu, variance, singular_values[:, 1], condition


def metric(x, mu, variance, smallest_sv, condition, validation):
    inner = x[1:-1]
    mask = (inner >= -0.6 - 1e-12) & (inner <= 0.6 + 1e-12)
    mt, st = true_coefficients(inner)
    vq, vp, vpp, vdiscount = validation
    residual = mu * vp + 0.5 * variance * vpp - vdiscount * vq
    selected_mu, selected_s = mu[mask], variance[mask]
    if not np.isfinite(selected_mu).all() or not np.isfinite(selected_s).all():
        return {"finite": False, "nonfinite_points": int(np.count_nonzero(~np.isfinite(selected_mu) | ~np.isfinite(selected_s)))}
    return {
        "finite": True,
        "evaluation_points": int(mask.sum()),
        "mu_rmse": float(np.sqrt(np.mean((selected_mu - mt[mask]) ** 2))),
        "variance_rmse": float(np.sqrt(np.mean((selected_s - st[mask]) ** 2))),
        "mu_max_absolute_error": float(np.max(np.abs(selected_mu - mt[mask]))),
        "variance_max_absolute_error": float(np.max(np.abs(selected_s - st[mask]))),
        "minimum_variance": float(np.min(selected_s)),
        "nonpositive_variance_fraction": float(np.mean(selected_s <= 0)),
        "minimum_operator_singular_value": float(np.min(smallest_sv[mask])),
        "maximum_operator_condition": float(np.max(condition[mask])),
        "unseen_discount_generator_relative_residual": float(np.linalg.norm(residual[mask]) / np.linalg.norm(vdiscount * vq[mask])),
    }


def summary(rows):
    good = [r for r in rows if r.get("finite", False)]
    keys = ["mu_rmse", "variance_rmse", "nonpositive_variance_fraction", "minimum_operator_singular_value", "maximum_operator_condition", "unseen_discount_generator_relative_residual"]
    return {"finite_runs": len(good), "total_runs": len(rows), "metrics": {
        k: {"mean": float(np.mean([r[k] for r in good])), "median": float(np.median([r[k] for r in good])), "min": float(np.min([r[k] for r in good])), "max": float(np.max([r[k] for r in good]))}
        for k in keys
    }}


def run(seeds):
    started = time.perf_counter()
    fine = np.linspace(-1.0, 1.0, 8001)
    finer = np.linspace(-1.0, 1.0, 16001)
    h = fine[1] - fine[0]
    mu, variance = true_coefficients(fine)
    mu2, variance2 = true_coefficients(finer)
    discounts = [0.5, 1.5]
    qs = [forward_bvp(fine, mu, variance, lam) for lam in discounts]
    qs2 = [forward_bvp(finer, mu2, variance2, lam) for lam in discounts]
    vdiscount = 0.9
    qv = forward_bvp(fine, mu, variance, vdiscount)
    qvp, qvpp = derivatives(qv, h, "central")

    def validation_on(coarse):
        inner = coarse[1:-1]
        return np.interp(inner, fine, qv), np.interp(inner, fine[1:-1], qvp), np.interp(inner, fine[1:-1], qvpp), vdiscount

    convergence = []
    for n in [41, 81, 161]:
        coarse = np.linspace(-1.0, 1.0, n)
        observed = [np.interp(coarse, fine, q) for q in qs]
        estimates = invert_fields(coarse, observed, discounts, "central")
        convergence.append({"grid_points": n, "inverse_step": float(coarse[1] - coarse[0]), **metric(coarse, *estimates, validation_on(coarse))})

    coarse = np.linspace(-1.0, 1.0, 161)
    base = np.stack([np.interp(coarse, fine, q) for q in qs])
    noise_results = []
    for noise_sd in [0.0, 1e-6, 1e-5, 1e-4]:
        records = {"central": [], "smooth": []}
        for seed in range(seeds):
            rng = np.random.default_rng(720000 + seed)
            noise = rng.normal(0, noise_sd, base.shape)
            noise[:, [0, -1]] = 0.0
            observed = base + noise
            for method in records:
                estimates = invert_fields(coarse, observed, discounts, method)
                records[method].append({"seed": seed, **metric(coarse, *estimates, validation_on(coarse))})
        noise_results.append({"noise_standard_deviation": noise_sd, "methods": {k: {"summary": summary(v), "runs": v} for k, v in records.items()}})

    # Exact discrete one-response ambiguity: perturb diffusion and compensate drift.
    # The same-grid construction is deliberate for the ambiguity counterexample;
    # it is not used to claim accuracy of the independently coarsened inverse.
    qp, qpp = derivatives(qs[0], h, "central")
    delta_s = 0.08 * np.sin(2 * np.pi * fine) * (1 - fine**2)
    alternative_s = variance + delta_s
    alternative_mu = mu.copy()
    alternative_mu[1:-1] -= 0.5 * delta_s[1:-1] * qpp / qp
    alternative_qs = [forward_bvp(fine, alternative_mu, alternative_s, lam) for lam in discounts]
    single_response_ambiguity = {
        "max_mu_change": float(np.max(np.abs(alternative_mu - mu))),
        "max_variance_change": float(np.max(np.abs(alternative_s - variance))),
        "minimum_alternative_variance": float(np.min(alternative_s)),
        "first_discount_response_max_difference": float(np.max(np.abs(qs[0] - alternative_qs[0]))),
        "second_discount_response_max_difference": float(np.max(np.abs(qs[1] - alternative_qs[1]))),
        "construction": "Compensating drift uses derivatives on the generating fine grid; equality is a discrete nonidentifiability construction, not independent accuracy validation.",
    }
    result = {
        "schema": "pft-generator-field-inverse-v1",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
        "seeds": seeds,
        "scope": "One-dimensional generator coefficient functions from two spatially resolved discounted exit-value functions; not endpoint-only LLM recovery.",
        "boundary": {"lower": -1.0, "lower_payoff": 0.0, "upper": 1.0, "upper_payoff": 1.0, "killed_at_both_ends": True},
        "observation_discounts": discounts, "unseen_validation_discount": vdiscount,
        "forward_grid_points": len(fine), "forward_step": float(h),
        "fine_vs_finer_value_max_difference": max(float(np.max(np.abs(q - q2[::2]))) for q, q2 in zip(qs, qs2)),
        "coarse_inverse_convergence": convergence,
        "noise_experiments": noise_results,
        "single_response_ambiguity": single_response_ambiguity,
        "notes": [
            "All spatial coordinates, time units, boundary conditions and discounts are known.",
            "Central inverse derivatives use grids 50 to 200 times coarser than the independent forward grid.",
            "Smooth derivatives use degree-5 local polynomials with fixed physical window approximately 0.25, not tuned on evaluation error.",
            "No noisy q clipping, negative-variance repair, candidate rejection or failed-run deletion is used.",
            "Evaluation is restricted to [-0.6,0.6]; degeneracy near absorbing boundaries is not claimed solved.",
            "The held-out discount generator residual is an operator diagnostic, not a new forward prediction from repaired coefficients.",
            "Noise experiments use local CPU only; no Kaggle reproduction is claimed for this script.",
        ],
        "wall_seconds": time.perf_counter() - started,
    }
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--output", type=Path, default=Path("field_generator_results.json"))
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("seeds must be positive")
    result = run(args.seeds)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"output": str(args.output), "wall_seconds": result["wall_seconds"], "source_sha256": result["source_sha256"], "fine_grid_value_difference": result["fine_vs_finer_value_max_difference"], "convergence": result["coarse_inverse_convergence"], "ambiguity": result["single_response_ambiguity"], "noise": [{"sd": r["noise_standard_deviation"], "methods": {k: v["summary"] for k, v in r["methods"].items()}} for r in result["noise_experiments"]]}, indent=2))


if __name__ == "__main__":
    main()
