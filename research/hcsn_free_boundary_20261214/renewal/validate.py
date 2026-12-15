"""Independent numerical checks of the first-passage/renewal increment.

Run from any directory: python validate.py --output /new/output/directory.
The output directory must not already exist. This is a finite numerical audit,
not a foundation-model, GPU, energy or out-of-distribution benchmark.
"""

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import time

import numpy as np
import scipy
from scipy.integrate import quad
from scipy.linalg import null_space
from scipy.optimize import least_squares

from first_passage import first_passage, discounted_first_passage, delayed_renewal


HERE = Path(__file__).resolve().parent


def density(t, x, mu, sigma):
    if t <= 0:
        return 0.0
    return math.exp(math.log(x) - math.log(sigma) - 0.5 * math.log(2 * math.pi)
                    - 1.5 * math.log(t) - (x + mu * t) ** 2 / (2 * sigma ** 2 * t))


def integrated_density(x, mu, sigma, horizon, discount=0.0):
    mode = 2 * x * x / (3 * sigma * sigma
                       + math.sqrt(9 * sigma ** 4 + 4 * mu * mu * x * x))
    points = [mode] if 0 < mode < horizon else None
    value, error = quad(lambda t: math.exp(-discount * t) * density(t, x, mu, sigma),
                        0, horizon, points=points, epsabs=2e-12, epsrel=2e-12)
    return value, error


def difference(function, values, coordinate):
    h = 2e-5 * max(abs(values[coordinate]), 0.01)
    direction = np.zeros_like(values)
    direction[coordinate] = h
    return (function(values - 2 * direction) - 8 * function(values - direction)
            + 8 * function(values + direction) - function(values + 2 * direction)) / (12 * h)


def check_first_passage(rng):
    records = []
    for _ in range(128):
        p = np.array((rng.uniform(.02, 1.5), rng.uniform(-.8, .8),
                      rng.uniform(.1, .8), rng.uniform(.05, 4.)))
        result = first_passage(*p)
        reference, bound = integrated_density(*p)
        fd = np.array([difference(lambda a: float(first_passage(*a).probability), p, j)
                       for j in range(4)])
        discount = float(rng.uniform(0, .5))
        g, _ = discounted_first_passage(*p, discount)
        g_reference, g_bound = integrated_density(*p, discount)
        records.append({"parameters": p.tolist(), "probability": float(result.probability),
                        "reference": reference, "quadrature_estimate": bound,
                        "jacobian": result.jacobian.tolist(), "finite_difference": fd.tolist(),
                        "value_error": abs(float(result.probability) - reference),
                        "scaled_gradient_error": float(np.max(np.abs(fd - result.jacobian)
                                                                  / (1 + np.abs(result.jacobian)))),
                        "discount": discount, "discounted_error": abs(float(g) - g_reference),
                        "discounted_quadrature_estimate": g_bound})
    return records


def evaluate_renewal(p):
    return delayed_renewal(*p[:6], velocity=p[6])


def check_renewal(rng):
    records = []
    for _ in range(96):
        p = np.array((rng.uniform(.05, .8), rng.uniform(.08, .7),
                      rng.uniform(-.8, .6), rng.uniform(.15, .6),
                      rng.uniform(.3, 3.), rng.uniform(.06, .3), rng.uniform(-.2, .2)))
        result = evaluate_renewal(p)
        fd = np.array([difference(lambda a: evaluate_renewal(a).expected_count, p, j)
                       for j in range(7)])
        homogeneity = float(p[[0, 1, 2, 3, 6]] @ result.jacobian[[0, 1, 2, 3, 6]])
        records.append({"parameters": p.tolist(), "expected_count": result.expected_count,
                        "second_moment": result.second_moment, "intensity": result.intensity,
                        "jacobian": result.jacobian.tolist(), "finite_difference": fd.tolist(),
                        "scaled_gradient_error": float(np.max(np.abs(fd - result.jacobian)
                                                                  / (1 + np.abs(result.jacobian)))),
                        "spatial_scale_null_direction": homogeneity,
                        "drift_velocity_null_direction": float(result.jacobian[2] + result.jacobian[6])})
    return records


def convolution_controls():
    records = []
    for drift in (-.5, 0., .35):
        x0, xr, sigma, horizon, delay = .3, .45, .4, 2., .12
        available = horizon - delay
        integral, error = quad(
            lambda s: density(s, x0, drift, sigma)
            * float(first_passage(xr, drift, sigma, available - s).probability),
            0, available, epsabs=2e-11, epsrel=2e-11)
        exact = delayed_renewal(x0, xr, drift, sigma, horizon, delay).arrival_probabilities[1]
        records.append({"drift": drift, "second_arrival": float(exact),
                        "independent_convolution": integral, "quadrature_estimate": error,
                        "absolute_error": abs(float(exact) - integral)})
    return records


def load_hx():
    path = HERE.parents[2] / "tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py"
    content = path.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
    if blob != "509a4811d9f6ac9b96ef8933e82bd8ad6045f040":
        raise ValueError("the pinned He-Xiong reference has changed")
    spec = importlib.util.spec_from_file_location("pinned_hx_reference", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, {"path": str(path.relative_to(HERE.parents[2])), "git_blob": blob,
                    "sha256": hashlib.sha256(content).hexdigest()}


def hx_composition(rng, hx):
    records = []
    for _ in range(48):
        theta = hx.BASE * rng.uniform(.9, 1.1, 9)
        b_values, b_jac = hx.evaluate(theta, .1, coordinate="log_distance")
        boundary = b_values[0]
        asset = boundary * math.exp(rng.uniform(.02, .8))
        old, old_jac = hx.evaluate(theta, asset, coordinate="asset")
        x = math.log(asset / boundary)
        mu = theta[0] - theta[1] - .5 * theta[2] ** 2
        result = first_passage(x, mu, theta[2], theta[6])
        fx, fm, fs, ft = result.jacobian
        new_jac = -fx * b_jac[0] / boundary
        new_jac[0] += fm
        new_jac[1] -= fm
        new_jac[2] += fs - theta[2] * fm
        new_jac[6] += ft
        new_jac[-1] = fx / asset
        g, _ = discounted_first_passage(x, mu, theta[2], theta[6], theta[0] + theta[5])
        renewal = delayed_renewal(x, .25, mu, theta[2], 1.2, .12, velocity=.03)
        mx, _, mm, ms, _, _, _ = renewal.jacobian
        composed = -mx * b_jac[0] / boundary
        composed[0] += mm
        composed[1] -= mm
        composed[2] += ms - theta[2] * mm
        composed[-1] = mx / asset

        def count_from_physical(p):
            b = hx.evaluate(p[:9], .1, coordinate="log_distance")[0][0]
            drift = p[0] - p[1] - .5 * p[2] ** 2
            return delayed_renewal(math.log(p[9] / b), .25, drift, p[2], 1.2,
                                   .12, velocity=.03).expected_count

        physical = np.append(theta, asset)
        finite = np.array([difference(count_from_physical, physical, j) for j in range(10)])
        records.append({"theta": theta.tolist(), "asset": asset, "boundary": float(boundary),
                        "value_error": abs(float(result.probability) - old[2]),
                        "discounted_error": abs(float(g) - old[3]),
                        "scaled_gradient_error": float(np.max(np.abs(new_jac - old_jac[2])
                                                                  / (1 + np.abs(old_jac[2])))),
                        "renewal_chain_jacobian": composed.tolist(),
                        "renewal_chain_finite_difference": finite.tolist(),
                        "renewal_chain_scaled_error": float(np.max(np.abs(composed - finite)
                                                                   / (1 + np.abs(composed))))})
    return records


def moment_nonclosure(hx):
    """Equal mass, equity and risk moments need not imply equal future risk."""
    x = np.array([.02, .06, .12, .22, .4, .65, .9, 1.3])
    values = np.stack([hx.evaluate(hx.BASE, z, coordinate="log_distance")[0] for z in x])
    mu = hx.BASE[0] - hx.BASE[1] - .5 * hx.BASE[2] ** 2
    future = first_passage(x, mu, hx.BASE[2], 2 * hx.BASE[6]).probability
    moments = np.stack((np.ones(len(x)), values[:, 1] / values[0, 0], values[:, 2]))
    null = null_space(moments)
    direction = null @ (null.T @ future)
    direction /= np.max(np.abs(direction))
    plus = np.ones(len(x)) / len(x) + .9 / len(x) * direction
    minus = np.ones(len(x)) / len(x) - .9 / len(x) * direction
    return {"log_margins": x.tolist(), "law_plus": plus.tolist(), "law_minus": minus.tolist(),
            "moments_plus": (moments @ plus).tolist(), "moments_minus": (moments @ minus).tolist(),
            "max_current_moment_difference": float(np.max(np.abs(moments @ (plus - minus)))),
            "future_risk_plus": float(plus @ future), "future_risk_minus": float(minus @ future),
            "future_risk_difference": float((plus - minus) @ future),
            "minimum_mass": float(min(plus.min(), minus.min())),
            "scope": "A distributional two-moment closure counterexample, not a defect in full-law QVI."}


def sample_counts(rng, x0, xr, mu, sigma, horizon, delay, size):
    """Sample independent hitting times, with exact deterministic dead time.

    For mu>0 the hitting distribution is defective. Its mass is exp(-2mu*x/
    sigma²) and the conditional time is inverse Gaussian with speed |mu|.
    Zero drift uses the Levy representation x²/(sigma² Z²).
    """
    elapsed = np.zeros(size)
    counts = np.zeros(size, dtype=np.int64)
    indices = np.arange(size)
    distance = x0
    while indices.size:
        if mu > 0:
            indices = indices[rng.random(indices.size) < math.exp(-2 * mu * distance / sigma ** 2)]
        if not indices.size:
            break
        if mu == 0:
            hitting = (distance / (sigma * rng.standard_normal(indices.size))) ** 2
        else:
            hitting = rng.wald(distance / abs(mu), distance * distance / sigma ** 2, indices.size)
        elapsed[indices] += hitting
        indices = indices[elapsed[indices] <= horizon]
        counts[indices] += 1
        elapsed[indices] += delay
        indices = indices[elapsed[indices] < horizon]
        distance = xr
    return counts


def sampled_controls():
    records = []
    for i, mu in enumerate((-.5, 0., .35)):
        counts = sample_counts(np.random.default_rng(6121400 + i), .3, .45, mu, .4, 2., .12, 30_000)
        reference = delayed_renewal(.3, .45, mu, .4, 2., .12)
        se = float(counts.std(ddof=1) / math.sqrt(len(counts)))
        records.append({"drift": mu, "sample_size": len(counts), "seed": 6121400 + i,
                        "count_histogram": np.bincount(counts).tolist(),
                        "sample_mean": float(counts.mean()), "mean_standard_error": se,
                        "exact_mean": reference.expected_count,
                        "standardized_difference": float((counts.mean() - reference.expected_count) / se),
                        "sample_second_moment": float(np.mean(counts.astype(float) ** 2)),
                        "exact_second_moment": reference.second_moment})
    return records


def calibration_experiment():
    """Fit drift and dead time to independent sampled event-count observations.

    This identifies two parameters of a specified renewal model with fixed
    distances/noise. It is not representation learning or a BP replacement.
    Analytic and finite-difference solvers see identical observations and start.
    """
    all_runs = []
    for seed in (6121450, 6121451, 6121452):
        rng = np.random.default_rng(seed)
        train_t = np.linspace(.3, 3., 15)
        test_t = np.linspace(.4, 2.9, 10)
        panels = []
        for times, size in ((train_t, 3000), (test_t, 5000)):
            panel = []
            for horizon in times:
                sample = sample_counts(rng, .4, .3, -.45, .35, horizon, .12, size)
                panel.append({"horizon": float(horizon), "sample_size": size,
                              "count_histogram": np.bincount(sample).tolist(),
                              "mean": float(sample.mean())})
            panels.append(panel)
        y = np.array([r["mean"] for r in panels[0]])
        fits = []
        for mode in ("analytic", "2-point"):
            calls = [0, 0]

            def loss(theta):
                calls[0] += 1
                speed, delay = np.exp(theta)
                return np.array([delayed_renewal(.4, .3, -speed, .35, t, delay).expected_count
                                 for t in train_t]) - y

            def jacobian(theta):
                calls[1] += 1
                speed, delay = np.exp(theta)
                gradients = np.stack([delayed_renewal(.4, .3, -speed, .35, t, delay).jacobian
                                      for t in train_t])
                return gradients[:, [2, 5]] * [-speed, delay]

            cpu_start, wall_start = time.process_time(), time.perf_counter()
            fit = least_squares(loss, np.log([.25, .22]),
                                jac=jacobian if mode == "analytic" else mode,
                                bounds=(np.log([.05, .02]), np.log([2., .5])),
                                max_nfev=80, ftol=1e-10, xtol=1e-10, gtol=1e-10)
            cpu, wall = time.process_time() - cpu_start, time.perf_counter() - wall_start
            speed, delay = np.exp(fit.x)
            predictions = np.array([delayed_renewal(.4, .3, -speed, .35, t, delay).expected_count
                                    for t in test_t])
            test_means = np.array([r["mean"] for r in panels[1]])
            fits.append({"jacobian_mode": mode, "speed": float(speed), "delay": float(delay),
                         "success": bool(fit.success), "solver_status": int(fit.status),
                         "function_calls": calls[0], "jacobian_calls": calls[1],
                         "training_renewal_kernel_calls": len(train_t) * sum(calls),
                         "timing_scope": "Both loss paths compute analytic derivatives; not an optimized value-only baseline.",
                         "cpu_seconds": cpu, "wall_seconds": wall,
                         "training_cost": float(fit.cost), "test_predictions": predictions.tolist(),
                         "test_mean_rmse": float(np.sqrt(np.mean((predictions - test_means) ** 2)))})
        all_runs.append({"seed": seed, "train": panels[0], "test": panels[1], "fits": fits})
    return {"scope": "Two-parameter synthetic calibration; same model, data and initialization.",
            "truth_for_evaluation_only": {"speed": .45, "delay": .12}, "runs": all_runs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    start_cpu, start_wall = time.process_time(), time.perf_counter()
    hx, reference = load_hx()
    sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
               for p in (HERE / "first_passage.py", HERE / "validate.py")}
    freeze = {"schema": "hcsn-renewal-source-freeze-v1", "sources": sources,
              "hx_reference": reference, "seed": 61214123,
              "before_execution": True, "remotely_preregistered": False,
              "finite_numeric_limits": {"value": 2e-10, "gradient": 2e-7,
                                        "hx_gradient": 2e-10, "convolution": 2e-10}}
    (args.output / "SOURCE_FREEZE.json").write_text(json.dumps(freeze, indent=2) + "\n")
    rng = np.random.default_rng(freeze["seed"])
    records = {"first_passage": check_first_passage(rng), "renewal": check_renewal(rng),
               "convolution": convolution_controls(), "hx_composition": hx_composition(rng, hx),
               "moment_nonclosure": moment_nonclosure(hx), "sampled_controls": sampled_controls(),
               "calibration": calibration_experiment()}
    maxima = {
        "first_passage_value": max(x["value_error"] for x in records["first_passage"]),
        "discounted_value": max(x["discounted_error"] for x in records["first_passage"]),
        "first_passage_gradient": max(x["scaled_gradient_error"] for x in records["first_passage"]),
        "renewal_gradient": max(x["scaled_gradient_error"] for x in records["renewal"]),
        "hx_composition_gradient": max(x["scaled_gradient_error"] for x in records["hx_composition"]),
        "hx_renewal_chain_gradient": max(x["renewal_chain_scaled_error"] for x in records["hx_composition"]),
        "convolution_value": max(x["absolute_error"] for x in records["convolution"]),
    }
    passed = (maxima["first_passage_value"] < 2e-10 and maxima["discounted_value"] < 2e-10
              and maxima["first_passage_gradient"] < 2e-7 and maxima["renewal_gradient"] < 2e-7
              and maxima["hx_composition_gradient"] < 2e-10
              and maxima["hx_renewal_chain_gradient"] < 2e-7 and maxima["convolution_value"] < 2e-10)
    result = {"schema": "hcsn-renewal-audit-v1", "sources": sources, "hx_reference": reference,
              "versions": {"python": platform.python_version(), "numpy": np.__version__,
                           "scipy": scipy.__version__, "platform": platform.platform()},
              "maxima": maxima, "finite_numeric_checks_passed": bool(passed), "records": records,
              "execution": {"cpu_seconds_inside_main": time.process_time() - start_cpu,
                            "wall_seconds_inside_main": time.perf_counter() - start_wall,
                            "scope": "Excludes interpreter/import, development and source transport."},
              "general_feedback_network_qualified": False, "bp_replacement": False,
              "multimodal_foundation_advantage": False, "all_blockers_closed": False}
    (args.output / "RESULTS.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"maxima": maxima, "finite_numeric_checks_passed": bool(passed)}, indent=2))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
