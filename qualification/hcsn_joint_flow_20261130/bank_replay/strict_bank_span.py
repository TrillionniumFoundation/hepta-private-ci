"""Payoff identifiability on the original deployed twelve-node grid.

Primal witnesses are normalized nonnegative live-mass measures. The comparison
requires equal moments and, where named, the same other channel. The dual
Chebyshev approximation supplies a separately evaluated upper bound.
"""
import json
from pathlib import Path

import numpy as np
from scipy.optimize import linprog
from scipy.special import ndtr

HERE = Path(__file__).resolve().parent


def signature(grid, probability, equity, put):
    mean = float(probability @ grid)
    e = float(probability @ equity)
    loss = float(probability @ put)
    return {
        "mean": mean,
        "equity": e,
        "put": loss,
        "input_to_feedback_before_linear": .15 * e / (1 + e) - .25 * loss / (1 + loss),
        "price_term_in_drift": .08 * e / (1 + e) * (.45 - mean) - .12 * loss / (.1 + loss),
    }


def bound(f, conditioning, grid, equity, put):
    count = len(f)
    moments = np.asarray(conditioning, float)
    ones = np.ones((1, count))
    zeroes = np.zeros((1, count))
    eq = np.block([[ones, zeroes], [zeroes, ones], [moments, -moments]])
    rhs = np.r_[1., 1., np.zeros(len(moments))]
    primal = linprog(np.r_[-f, f], A_eq=eq, b_eq=rhs, method="highs")
    assert primal.success
    a, b = np.split(primal.x, 2)
    assert np.max(np.abs(eq @ primal.x - rhs)) < 1e-8
    features = np.vstack([ones, moments]).T
    lower = np.c_[features, -np.ones(count)]
    upper = np.c_[-features, -np.ones(count)]
    dual = linprog(np.r_[np.zeros(features.shape[1]), 1.],
                   A_ub=np.vstack([lower, upper]), b_ub=np.r_[f, -f],
                   bounds=[(None, None)] * features.shape[1] + [(0, None)], method="highs")
    assert dual.success
    upper_bound = 2 * np.max(np.abs(f - features @ dual.x[:-1]))
    optimum = float(f @ (a - b))
    assert abs(upper_bound - optimum) < 2e-8
    sig_a, sig_b = (signature(grid, p, equity, put) for p in (a, b))
    return {
        "max_difference": optimum, "fraction_of_full_range": optimum / np.ptp(f),
        "dual_upper_bound": float(upper_bound), "primal_dual_gap": float(upper_bound - optimum),
        "chebyshev_intercept_and_condition_coefficients": dual.x[:-1].tolist(),
        "uniform_per_atom_approximation_error": float(upper_bound / 2),
        "positive_witness": a.tolist(), "negative_witness": b.tolist(),
        "positive_state": sig_a, "negative_state": sig_b,
        "feedback_difference": sig_a["input_to_feedback_before_linear"] - sig_b["input_to_feedback_before_linear"],
        "drift_difference": sig_a["price_term_in_drift"] - sig_b["price_term_in_drift"],
    }


def main():
    data = json.loads((HERE / "strict-bank-curves.json").read_text())
    x, equity, put = (np.asarray(data[key]) for key in ("grid", "equity", "put"))
    # One-step conditional hitting probability from a population point. The
    # selected drift is the source's nominal no-drive, no-price contribution.
    drift, dt, sigma = -.025, .25, .25
    z = sigma * np.sqrt(dt)
    hit = ndtr((-x - drift * dt) / z) + np.exp(-2 * drift * x / sigma**2) * ndtr((-x + drift * dt) / z)
    centered = np.stack([x, equity, put], axis=1)
    standardized = (centered - centered.mean(0)) / centered.std(0)
    detrended = np.stack([equity, put], axis=1)
    affine = np.stack([np.ones(len(x)), x], axis=1)
    detrended = detrended - affine @ np.linalg.lstsq(affine, detrended, rcond=None)[0]
    u = detrended / np.linalg.norm(detrended, axis=0)
    result = {"bank_sha256": data["sha256"], "boundary": data["boundary"],
              "population_condition": "unit active mass, equal log-wall mark zero, zero refractory",
              "nuisance_hit_drift": drift, "channel_order": ["equity", "put"],
              "grid_centered_standardized_singular_values": np.linalg.svd(standardized, compute_uv=False).tolist(),
              "correlation_of_channel_residuals_after_linear_mean": float(u[:, 0] @ u[:, 1]),
              "cases": {}}
    for name, f, other in (("equity", equity, put), ("put", put, equity)):
        rows = {}
        for condition, measures in (
            ("mean", [x]),
            ("mean_and_other_channel", [x, other]),
            ("mean_other_and_variance", [x, other, x*x]),
            ("mean_other_and_nominal_hit", [x, other, hit]),
            ("mean_other_variance_and_nominal_hit", [x, other, x*x, hit]),
        ):
            rows[condition] = bound(f, measures, x, equity, put)
        # A projected affine reconstruction first matches mass, mean, and the
        # other payoff. Clipping its per-unit value to the true bank range is
        # non-expansive. The deployed channel multiplies by T=M*exp(last),
        # with 0<=M<=1 and |last|<=.085. For s_c(z)=z/(c+z),
        # c*T*epsilon/(c+T*f.min())**2 maximizes at min(Tmax,c/f.min()).
        epsilon = rows["mean_and_other_channel"]["uniform_per_atom_approximation_error"]
        lower = float(f.min())
        def saturation_error(c):
            mass_factor = min(np.exp(.085), c / lower)
            return float(c * mass_factor * epsilon / (c + mass_factor * lower)**2)
        if name == "equity":
            drive = .15 * saturation_error(1)
            drift_bound = .08 * max(abs(.45 - x.min()), abs(.45 - x.max())) * saturation_error(1)
        else:
            drive = .25 * saturation_error(1)
            drift_bound = .12 * saturation_error(.1)
        rows["affine_replacement_one_step_bounds"] = {
            "specification": "Propagate same live measure and bounded mark; replace only this one payoff with its clipped affine projection using mass, mean and opposite payoff.",
            "max_absolute_difference_before_feedback_linear_map": drive,
            "max_absolute_difference_direct_price_drift_term": float(drift_bound),
            "same_state_only": True,
        }
        result["cases"][name] = rows
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
