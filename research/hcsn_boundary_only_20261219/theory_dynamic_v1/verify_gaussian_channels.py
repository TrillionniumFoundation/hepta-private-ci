"""Development verification of Gaussian Call/Risk and fixed-H history identities.

The formulas are mathematical identities, not a fitted feedback solver. Every
case and failed comparison is retained. No optimizer or learning is called.
The binary64 history helper is only exercised on the stated moderate grid;
the point formulas use a separate 80-digit mpmath evaluation as reference.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import shutil
import time

import mpmath as mp
import numpy as np
import scipy
from scipy.integrate import quad
from scipy.special import ndtr


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reference(m, v, lam, gain):
    with mp.workdps(80):
        m, v, lam, gain = map(mp.mpf, (m, v, lam, gain))
        cdf = lambda z: mp.erfc(-z / mp.sqrt(2)) / 2
        phi = lambda z: mp.exp(-z * z / 2) / mp.sqrt(2 * mp.pi)
        alpha = m / v
        a0 = cdf(alpha)
        a1 = m * a0 + v * phi(alpha)
        tilted = mp.exp(-lam * m + lam * lam * v * v / 2) * cdf(alpha - lam * v)
        tilted_first = (m - lam * v * v) * tilted + v * phi(alpha)
        values = {
            "call": gain / lam * (tilted - a0 + lam * a1),
            "risk": tilted + lam * tilted_first,
            "call_mean_derivative": gain * (a0 - tilted),
            "risk_mean_derivative": phi(alpha) / v - lam * lam * tilted_first,
            "risk_derivative_if_boundary_term_omitted": -lam * lam * tilted_first,
            "boundary_term": phi(alpha) / v,
        }
        return {key: {"decimal": mp.nstr(value, 70), "float": float(value)}
                for key, value in values.items()}


def numerical_integrals(m, v, lam, gain):
    def integrand(s, channel, derivative):
        density = math.exp(-.5 * ((s - m) / v) ** 2) / (v * math.sqrt(2 * math.pi))
        if channel == "call":
            z = lam * s
            feature = gain / lam * (math.expm1(-z) + z)
        else:
            feature = (1 + lam * s) * math.exp(-lam * s)
        return feature * density * ((s - m) / (v * v) if derivative else 1.)

    result = {}
    for channel, derivative in itertools.product(("call", "risk"), (False, True)):
        value, estimate = quad(integrand, 0., np.inf, args=(channel, derivative),
                               epsabs=2e-12, epsrel=2e-12, limit=200)
        key = channel + ("_mean_derivative" if derivative else "")
        result[key] = {"value": value, "quadrature_error_estimate": estimate}
    return result


def weak(channel, m, variance_scale, lam, gain):
    if variance_scale == 0.:
        if m <= 0:
            return 0.
        if channel == "mass":
            return 1.
        if channel == "risk":
            return (1 + lam * m) * math.exp(-lam * m)
        return gain / lam * (math.expm1(-lam * m) + lam * m)
    v = variance_scale
    alpha = m / v
    a0 = ndtr(alpha)
    if channel == "mass":
        return float(a0)
    phi = math.exp(-alpha * alpha / 2) / math.sqrt(2 * math.pi)
    e = math.exp(-lam * m + .5 * lam * lam * v * v) * ndtr(alpha - lam * v)
    if channel == "risk":
        return float(e + lam * ((m - lam * v * v) * e + v * phi))
    return float(gain / lam * (e - a0 + lam * (m * a0 + v * phi)))


def integrate(function, lower, upper, refractory):
    if upper <= lower:
        return 0., 0.
    knots = [lower] + [k * refractory for k in range(1, math.ceil(upper / refractory) + 1)
                       if lower < k * refractory < upper] + [upper]
    parts = [quad(function, left, right, epsabs=2e-11, epsrel=2e-11, limit=160)
             for left, right in zip(knots[:-1], knots[1:])]
    return sum(value for value, _ in parts), sum(error for _, error in parts)


def history_case(mu, terminal, channel):
    sigma, initial, reset, refractory, lam, gain = .65, .55, .4, .22, .9, .8

    def hitting(t, gap):
        if t <= 0:
            return 0.
        return gap / (sigma * math.sqrt(2 * math.pi * t ** 3)) * math.exp(
            -(gap + mu * t) ** 2 / (2 * sigma * sigma * t))

    def flux(t):
        if t <= 0:
            return 0.
        return sum(hitting(t - k * refractory, initial + k * reset)
                   for k in range(math.floor(t / refractory) + 1))

    def psi(t, gap):
        if t <= 0:
            # At the absorption endpoint m=mu*t, sd=sigma*sqrt(t):
            # the one-sided limit is half mass/risk, not psi(0,0)=0.
            if gap == 0.:
                return 0. if channel == "call" else .5
            return weak(channel, gap, 0., lam, gain)
        return weak(channel, gap + mu * t, sigma * math.sqrt(t), lam, gain)

    def killed(t, gap):
        if t <= 0:
            return weak(channel, gap, 0., lam, gain)
        return psi(t, gap) - math.exp(-2 * mu * gap / (sigma * sigma)) * psi(t, -gap)

    absorption, error_a = integrate(lambda s: flux(s) * psi(terminal - s, 0.),
                                    0., terminal, refractory)
    released, error_r = integrate(lambda s: flux(s) * psi(terminal - s - refractory, reset),
                                  0., max(terminal - refractory, 0.), refractory)
    cohort_release, error_k = integrate(lambda s: flux(s) * killed(terminal - s - refractory, reset),
                                        0., max(terminal - refractory, 0.), refractory)
    free_history = psi(terminal, initial) - absorption + released
    cohort_history = killed(terminal, initial) + cohort_release
    in_refractory, error_q = integrate(flux, max(0., terminal - refractory), terminal, refractory)
    return {"drift": mu, "terminal": terminal, "channel": channel,
            "physics": {"sigma": sigma, "initial_gap": initial, "reset_gap": reset,
                        "refractory": refractory, "lambda": lam, "gain": gain},
            "free_history": free_history, "killed_cohort_history": cohort_history,
            "absolute_difference": abs(free_history - cohort_history),
            "refractory_mass": in_refractory,
            "mass_residual": free_history + in_refractory - 1. if channel == "mass" else None,
            "quadrature_estimate_sum": error_a + error_r + error_k + error_q,
            "pass": bool(abs(free_history - cohort_history) <= 2e-9
                         and (channel != "mass" or abs(free_history + in_refractory - 1.) <= 2e-9))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output")
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve()
    shutil.copy2(source, output / "source_snapshot.py")
    freeze = {"source_sha256": sha(source), "utc_start": datetime.now(timezone.utc).isoformat(),
              "scope": "Deterministic algebra development check; no feedback solver, optimization or training",
              "point_grid": {"mean": [-1.2, -.1, .4, 2.], "sd": [.2, .8, 1.6],
                             "lambda": [.7, 1.8], "gain": [.6, 1.3]},
              "point_tolerance": {"absolute": 1e-10, "relative": 1e-9},
              "history_tolerance_absolute": 2e-9,
              "history_grid": {"drift": [-.3, .2], "terminal": [.07, .22, .43, .7, 1.1]},
              "versions": {"python": platform.python_version(), "numpy": np.__version__,
                           "scipy": scipy.__version__, "mpmath": mp.__version__}}
    (output / "freeze.json").write_text(json.dumps(freeze, indent=2) + "\n")
    started = time.perf_counter()
    points = []
    for m, v, lam, gain in itertools.product(*freeze["point_grid"].values()):
        ref = reference(m, v, lam, gain)
        integrals = numerical_integrals(m, v, lam, gain)
        comparisons = {}
        for key, value in integrals.items():
            error = abs(value["value"] - ref[key]["float"])
            tolerance = 1e-10 + 1e-9 * abs(ref[key]["float"])
            comparisons[key] = {"error": error, "tolerance": tolerance, "pass": error <= tolerance}
        points.append({"mean": m, "sd": v, "lambda": lam, "gain": gain,
                       "reference": ref, "quadrature": integrals, "comparison": comparisons})
    histories = [history_case(mu, terminal, channel)
                 for mu, terminal, channel in itertools.product(
                     freeze["history_grid"]["drift"], freeze["history_grid"]["terminal"],
                     ("call", "risk", "mass"))]
    endpoint_limits = []
    for mu, channel in itertools.product((-.3, .2), ("call", "risk", "mass")):
        small = 1e-12
        actual = weak(channel, mu * small, .65 * math.sqrt(small), .9, .8)
        expected = 0. if channel == "call" else .5
        endpoint_limits.append({"drift": mu, "channel": channel, "time": small,
                                "evaluated": actual, "endpoint_limit": expected,
                                "error": abs(actual - expected),
                                "tolerance": 3e-7, "pass": abs(actual - expected) <= 3e-7})
    failures = [(i, key) for i, p in enumerate(points) for key, item in p["comparison"].items()
                if not item["pass"]]
    history_failures = [i for i, row in enumerate(histories) if not row["pass"]]
    summary = {"points": len(points), "point_comparisons": 4 * len(points),
               "point_failures": failures, "history_comparisons": len(histories),
               "history_failures": history_failures,
               "endpoint_comparisons": len(endpoint_limits),
               "endpoint_failures": [i for i, p in enumerate(endpoint_limits) if not p["pass"]],
               "point_max_absolute_error": max(item["error"] for p in points for item in p["comparison"].values()),
               "history_max_absolute_error": max(h["absolute_difference"] for h in histories),
               "mass_max_absolute_residual": max(abs(h["mass_residual"]) for h in histories if h["mass_residual"] is not None),
               "omitted_risk_boundary_term_max_error": max(p["reference"]["boundary_term"]["float"] for p in points),
               "science_seconds": time.perf_counter() - started,
               "passed": not failures and not history_failures and all(p["pass"] for p in endpoint_limits),
               "optimizer_steps": 0, "training_examples": 0, "feedback_solver_calls": 0}
    for name, value in (("points.json", points), ("histories.json", histories),
                        ("endpoint_limits.json", endpoint_limits), ("summary.json", summary)):
        (output / name).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    manifest = {path.name: {"bytes": path.stat().st_size, "sha256": sha(path)}
                for path in sorted(output.iterdir()) if path.is_file()}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
