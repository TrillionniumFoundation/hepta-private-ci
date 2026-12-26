"""Deterministic finite-task and optimizer-residual diagnostics; no model access."""

import argparse
import hashlib
import itertools
import json
import math
import time
from fractions import Fraction
from pathlib import Path

import numpy as np
import scipy
from scipy.integrate import solve_ivp
from scipy.special import logsumexp


def probabilities(z):
    return np.exp(z - logsumexp(z, axis=1, keepdims=True))


def evaluate(b, data, mu, hessian=False):
    phi, base, target, weight, constant = data
    z = base + phi @ b.T
    loss = logsumexp(z, axis=1) - (target * z).sum(axis=1) + constant
    p = probabilities(z)
    gradient = ((p - target) * weight[:, None]).T @ phi + mu * b
    value = float(weight @ loss + 0.5 * mu * np.sum(b * b))
    if not hessian:
        return value, gradient, loss
    h = mu * np.eye(b.size)
    for x, q, w in zip(phi, p, weight):
        h += w * np.kron(np.diag(q) - np.outer(q, q), np.outer(x, x))
    return value, gradient, loss, h


def solve(data, mu):
    b = np.zeros((data[1].shape[1], data[0].shape[1]))
    for iteration in range(80):
        value, grad, _, h = evaluate(b, data, mu, True)
        residual = float(np.linalg.norm(grad))
        if residual <= 2e-12:
            return b, residual, iteration
        step = np.linalg.solve(h, grad.ravel()).reshape(b.shape)
        decrement = float(np.sum(grad * step))
        scale = 1.0
        for _ in range(35):
            trial = b - scale * step
            if evaluate(trial, data, mu)[0] <= value - 1e-4 * scale * decrement + 1e-15:
                b = trial
                break
            scale *= 0.5
        else:
            raise RuntimeError("Frozen Newton line search exhausted")
    raise RuntimeError("Frozen Newton iteration limit exhausted")


def compositions(n, k=4):
    if k == 1:
        yield (n,)
        return
    for first in range(n + 1):
        for tail in compositions(n - first, k - 1):
            yield (first,) + tail


def fixture(counts):
    a = math.sqrt(0.5)
    phi = np.array([[1., 0.], [0., 1.], [-a, a], [-a, -a], [a, a], [-1., 0.]])
    base = np.array([[.2, -.1, 0.], [-.3, .15, .1], [.1, .2, -.2],
                     [0., -.1, .3], [.1, 0., -.1], [.2, -.2, .1]])
    target = np.concatenate((np.eye(3)[[0, 1, 2, 0]], probabilities(base[4:])))
    weight = np.r_[np.asarray(counts) / sum(counts), [.35 / 2, .35 / 2]]
    constant = np.r_[np.zeros(4), (target[4:] * np.log(target[4:])).sum(axis=1)]
    return phi, base, target, weight, constant


class Checks:
    def __init__(self):
        self.counts = {}
        self.failures = []

    def require(self, group, ok, detail=None):
        self.counts[group] = self.counts.get(group, 0) + 1
        if not bool(ok):
            self.failures.append({"group": group, "detail": detail})

    def bound(self, group, actual, upper, detail=None):
        self.require(group, actual <= upper * (1 + 1e-9) + 1e-10, detail)


def finite_tasks(checks):
    mu, lip = 1.3, math.sqrt(2.)
    reports = []
    for n in (2, 4, 8):
        models, data_by_key = {}, {}
        for counts in compositions(n):
            data = fixture(counts)
            b, residual, iterations = solve(data, mu)
            value, _, losses, h = evaluate(b, data, mu, True)
            checks.require("solver_residual", residual <= 2e-12, [n, counts])
            checks.bound("optimizer_norm", float(np.linalg.norm(b)), lip / mu)
            spectrum = np.linalg.eigvalsh(h)
            checks.bound("hessian_lower", mu, float(spectrum.min()))
            checks.bound("hessian_upper", float(spectrum.max()), mu + 1.35 / 2)
            models[counts] = (b, losses[:4], residual, iterations, value)
            data_by_key[counts] = data
        mass, expected_gap = Fraction(0), 0.0
        max_param, max_loss, neighbor_pairs = 0., 0., 0
        for counts, model in models.items():
            b, losses, _, _, _ = model
            multiplicity = math.factorial(n)
            for c in counts:
                multiplicity //= math.factorial(c)
            probability = Fraction(multiplicity, 4 ** n)
            mass += probability
            expected_gap += float(probability) * (float(losses.mean()) - np.dot(counts, losses) / n)
            for i, j in itertools.permutations(range(4), 2):
                if counts[i] == 0:
                    continue
                other = list(counts)
                other[i] -= 1
                other[j] += 1
                bp, lp, *_ = models[tuple(other)]
                dp, dl = float(np.linalg.norm(bp - b)), float(np.max(np.abs(lp - losses)))
                max_param, max_loss = max(max_param, dp), max(max_loss, dl)
                neighbor_pairs += 1
                checks.bound("replace_task_parameter", dp, 2 * lip / (mu * n))
                checks.bound("replace_task_loss", dl, 2 * lip * lip / (mu * n))
        beta = 4 / (mu * n)
        checks.require("exact_dataset_mass", mass == 1)
        checks.bound("expected_generalization", abs(expected_gap), beta)
        reports.append({"tasks": n, "distinct_training_compositions": len(models),
                        "ordered_dataset_count": 4 ** n, "adjacent_pairs_checked": neighbor_pairs,
                        "max_parameter_change": max_param, "max_finite_population_loss_change": max_loss,
                        "exact_expectation_float_evaluation": expected_gap, "stability_bound": beta,
                        "max_solver_residual": max(v[2] for v in models.values())})
    return reports


def perturbations(checks):
    mu = 1.3
    data = fixture((1, 3, 2, 2))
    b, _, _ = solve(data, mu)
    bhat = b + .02 * np.array([[1., -2.], [.5, 1.], [-1., .25]])
    value, grad, _ = evaluate(bhat, data, mu)
    residual = float(np.linalg.norm(grad))
    optimum = evaluate(b, data, mu)[0]
    checks.bound("residual_parameter", float(np.linalg.norm(bhat - b)), residual / mu)
    checks.bound("residual_objective", value - optimum, residual * residual / (2 * mu))
    phi, base, target, weight, constant = data
    shift = .012 * np.array([[1., 2.], [-1., 1.], [2., -.5], [-1., -1.], [.2, .7], [-.2, .4]])
    phip = phi + shift
    phip /= np.maximum(1., np.linalg.norm(phip, axis=1))[:, None]
    basep = base + .015 * np.array([[1., -.5, .2], [0., 1., -1.], [-1., .2, .7],
                                   [.3, -.8, .4], [.4, -.2, .8], [-.2, .1, -.5]])
    changed = (phip, basep, target, weight, constant)
    bp, _, _ = solve(changed, mu)
    dphi, dz = np.linalg.norm(phip - phi, axis=1), np.linalg.norm(basep - base, axis=1)
    row_bounds = math.sqrt(2) * dphi + .5 * (dz + np.linalg.norm(bhat) * dphi)
    drift_bound = float(weight @ row_bounds)
    gradient_delta = float(np.linalg.norm(evaluate(bhat, changed, mu)[1] - grad))
    old_losses = evaluate(bhat, data, mu)[2]
    new_losses = evaluate(bhat, changed, mu)[2]
    loss_bounds = math.sqrt(2) * (dz + np.linalg.norm(bhat) * dphi)
    checks.bound("drift_gradient", gradient_delta, drift_bound)
    checks.bound("drift_refit_parameter", float(np.linalg.norm(bhat - bp)), (residual + drift_bound) / mu)
    for actual, upper in zip(np.abs(new_losses - old_losses), loss_bounds):
        checks.bound("drift_fixed_parameter_loss", float(actual), float(upper))
    simple = (np.ones((1, 1)), np.zeros((1, 2)), np.array([[1., 0.]]), np.ones(1), np.zeros(1))
    binary, _, _ = solve(simple, 1.)
    flipped = (-simple[0],) + simple[1:]
    refit, _, _ = solve(flipped, 1.)
    correct_loss = evaluate(binary, simple, 0.)[0]
    stale_loss = evaluate(binary, flipped, 0.)[0]
    checks.require("stale_feature_counterexample", correct_loss < math.log(2.) < stale_loss)
    checks.require("reflected_optimum", np.linalg.norm(refit + binary) < 1e-11)
    return {"observed_residual": residual, "objective_gap": value - optimum,
            "objective_gap_upper": residual ** 2 / (2 * mu), "gradient_drift": gradient_delta,
            "gradient_drift_upper": drift_bound, "refit_parameter_difference": float(np.linalg.norm(bhat - bp)),
            "refit_parameter_upper": (residual + drift_bound) / mu,
            "representation_flip": {"parent_loss": math.log(2.), "correct_version_loss": correct_loss,
                                     "stale_version_loss": stale_loss, "refit_loss": evaluate(refit, flipped, 0.)[0]}}


def optimizer_residuals(checks):
    lam, epsilon, horizon, kappa, y0 = 1.7, .3, 1.2, .8, .25
    reports = []
    for momentum, variance, gain in itertools.product((0., .6), (.0, .3), (.8, 1.)):
        def rhs(t, state):
            mean, var, *_ = state
            p = lam / (1 + lam * (horizon - t))
            hidden = momentum * math.exp(-kappa * t)
            second = mean * mean + var
            return [-gain * p * mean + hidden, -2 * gain * p * var + variance,
                    .5 * (gain * p) ** 2 * second, .5 * ((1 - gain) * p) ** 2 * second,
                    hidden * p * mean, .5 * (variance - epsilon) * p]
        integration = solve_ivp(rhs, (0., horizon), [y0, 0., 0., 0., 0., 0.],
                                method="DOP853", rtol=2e-12, atol=2e-14)
        mean, var, running, square, drift, covariance = integration.y[:, -1]
        actual = float(running + .5 * lam * (mean * mean + var))
        nominal = .5 * lam * y0 * y0 / (1 + lam * horizon) + .5 * epsilon * math.log1p(lam * horizon)
        residual = float(actual - nominal - square - drift - covariance)
        checks.require("ode_success", integration.success)
        checks.require("actual_law_cost_identity", abs(residual) <= 2e-10, [momentum, variance, gain, residual])
        reports.append({"initial_hidden_momentum": momentum, "actual_noise_variance": variance,
                        "feedback_gain_factor": gain, "actual_expected_cost": actual,
                        "nominal_value": nominal, "feedback_square_term": float(square),
                        "hidden_drift_term": float(drift), "covariance_term": float(covariance),
                        "identity_residual": residual, "terminal_mean": float(mean)})
    checks.require("nominal_value_not_universal_lower_bound",
                   any(r["actual_expected_cost"] < r["nominal_value"] - .01 for r in reports))
    closure = {"same_observation": 0., "hidden_states": [-.6, .6],
               "instantaneous_conditional_drifts_at_zero_action": [-.6, .6]}
    return {"cases": reports, "closure_counterexample": closure}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=False)
    checks = Checks()
    start, cpu = time.perf_counter(), time.process_time()
    result = {"schema": "pft.shared-field.mathematical-diagnostics.20261222.v1",
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "numpy": np.__version__, "scipy": scipy.__version__, "model_calls": 0,
              "stochastic_draws": 0, "finite_tasks": finite_tasks(checks),
              "perturbations": perturbations(checks), "optimizer_residual": optimizer_residuals(checks)}
    result.update({"completed": True, "checks_by_group": checks.counts,
                   "check_count": sum(checks.counts.values()), "failed_checks": checks.failures,
                   "all_checks_passed": not checks.failures, "wall_seconds": time.perf_counter() - start,
                   "cpu_seconds": time.process_time() - cpu,
                   "scope": "Deterministic low-dimensional numerical diagnostics, ordinary F64; not rigorous interval bounds or LLM transfer evidence."})
    (output / "RESULTS.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"all_checks_passed": result["all_checks_passed"], "checks": result["check_count"],
                      "failures": len(checks.failures), "output": str(output / "RESULTS.json")}))
    if checks.failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
