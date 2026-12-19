"""Exact finite-L2 variance oracle with Gaussian moments integrated analytically."""
import argparse
from fractions import Fraction as F
import hashlib
import importlib.util
import itertools
import json
import math
import os
from pathlib import Path
import platform
import time
import traceback

import numpy as np

HERE = Path(__file__).resolve().parent
REFERENCE_SHA = "eea2320de43bd5ec3307e4e55f47b58c99e847d28005bf70d8d1da299e53d4af"
ETA, RADIUS = F(7, 10), F(1, 3)
SCALE = RADIUS / 2
PROBABILITIES, SAMPLE_COUNTS, SIGMAS = (F(1, 4), F(2, 5)), (1, 2, 4, 6), (F(0), F(2))
CORE = None


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def exact(value):
    return {"fraction": str(value), "decimal": float(value)}


def oracle(outcomes, theta, degree):
    samples = len(outcomes)
    y = [SCALE*(1-2*x) for x in outcomes]
    coefficients = [F(0)] + [F((-1)**k)/(ETA*k) for k in range(1, degree+1)]
    moments = [sum((math.prod(y[j] for j in indices)
                   for indices in itertools.combinations(range(samples), k)), F(0))/math.comb(samples, k)
               for k in range(degree+1)]
    weights = []
    for i in range(samples):
        others = [j for j in range(samples) if j != i]
        weights.append(sum((coefficients[k]*sum((math.prod(y[j] for j in indices)
            for indices in itertools.combinations(others, k-1)), F(0))/math.comb(samples, k)
            for k in range(1, degree+1)), F(0)))
    score_g = [yi*(F(x)-theta)/(theta*(1-theta)) for yi, x in zip(y, outcomes)]
    return {"y": y, "weights": weights, "value": sum(a*b for a, b in zip(coefficients, moments)),
            "first": sum(w*g for w, g in zip(weights, score_g)), "second_mean": sum(weights)}


def evaluate(theta, samples, degree, sigma):
    law = {}
    max_numeric = 0.
    for outcomes in itertools.product((0, 1), repeat=samples):
        count = sum(outcomes)
        row = oracle(outcomes, theta, degree)
        row["probability"] = theta**count*(1-theta)**(samples-count)
        actual = CORE.polynomial_mean_cotangents(
            list(map(float, row["y"])), [0.] + [float(F((-1)**k)/(ETA*k)) for k in range(1, degree+1)])
        want = np.array(list(map(float, row["weights"])))
        error = max(float(np.max(np.abs(actual["weights"]-want))), abs(actual["value"]-float(row["value"])))
        require(error <= 3e-13, "frozen cotangent versus independent combinatorial oracle")
        max_numeric = max(max_numeric, error)
        law[outcomes] = row
    require(sum(row["probability"] for row in law.values()) == 1, "exact probability normalization")
    mean = [sum(row["probability"]*row[key] for row in law.values()) for key in ("first", "second_mean")]
    second = sum(row["probability"]*(row["first"]**2+row["second_mean"]**2
                 +sigma**2*sum(w*w for w in row["weights"])) for row in law.values())
    variance = second-sum(x*x for x in mean)
    mu, mu_prime = SCALE*(1-2*theta), (-2*SCALE, F(1))
    derivative = sum((F((-1)**k)*mu**(k-1)/ETA for k in range(1, degree+1)), F(0))
    population = [derivative*g for g in mu_prime]
    require(mean == population, "exact expected gradient of fixed polynomial")
    k2_squared = SCALE**2/(theta*(1-theta)) + 1 + sigma**2
    a = sum(RADIUS**j for j in range(degree))
    b = sum((j*RADIUS**(j-1) for j in range(1, degree)), F(0))
    c = a+RADIUS*b
    require(c == sum((j+1)*RADIUS**j for j in range(degree)), "A+rB=C")
    replacements = [F(0)]*samples
    for outcomes, old in law.items():
        for j in range(samples):
            for replacement in (0, 1):
                changed = list(outcomes)
                changed[j] = replacement
                new = law[tuple(changed)]
                probability = old["probability"]*(theta if replacement else 1-theta)
                w, v = old["weights"], new["weights"]
                gaussian = sigma**2*(w[j]**2+v[j]**2+sum((w[i]-v[i])**2 for i in range(samples) if i != j))
                squared_difference = (old["first"]-new["first"])**2 + (old["second_mean"]-new["second_mean"])**2 + gaussian
                replacements[j] += probability*squared_difference
    replacement_bound = 4*c*c*k2_squared/(ETA**2*samples**2)
    efron_stein = sum(replacements)/2
    variance_bound = 2*c*c*k2_squared/(ETA**2*samples)
    require(variance >= 0 and variance <= efron_stein <= variance_bound, "vector Efron-Stein sandwich")
    require(all(x <= replacement_bound for x in replacements), "pair replacement L2 constant")
    if samples == 1:
        require(degree == 1 and b == 0 and variance == efron_stein, "M=d=1 boundary")
    truth = [-g/(ETA*(1+mu)) for g in mu_prime]
    bias_squared = sum((x-y)**2 for x, y in zip(mean, truth))
    bias_bound = (RADIUS**degree/(ETA*(1-RADIUS)))**2*sum(g*g for g in mu_prime)
    require(bias_squared <= bias_bound, "population gradient truncation bound")
    mse, mse_bound = variance+bias_squared, variance_bound+bias_bound
    require(mse <= mse_bound, "total CE gradient mean-square bound")
    return {"theta_exact": str(theta), "samples": samples, "degree": degree, "sigma_exact": str(sigma),
        "G_is_unbounded": sigma != 0, "worlds": len(law), "mean_gradient": list(map(exact, mean)),
        "true_log_mean_gradient": list(map(exact, truth)), "K2_squared": exact(k2_squared),
        "A": exact(a), "B": exact(b), "C": exact(c), "variance": exact(variance),
        "replacement_l2_squared": list(map(exact, replacements)), "replacement_bound": exact(replacement_bound),
        "actual_efron_stein_bound": exact(efron_stein), "analytic_variance_bound": exact(variance_bound),
        "gradient_bias_squared": exact(bias_squared), "gradient_bias_bound": exact(bias_bound),
        "total_gradient_mse": exact(mse), "total_gradient_mse_bound": exact(mse_bound),
        "max_core_vs_fraction_error": max_numeric,
        "gaussian_moments": {"E_W": "0", "E_W_squared": "1", "integrated_analytically": True, "draws": 0}}


def main():
    global CORE
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reference-core", type=Path, default=HERE.parent/"polynomial_cotangent"/"polynomial_cotangent.py")
    args = parser.parse_args()
    started, cases, failure = time.perf_counter(), [], None
    try:
        require(hashlib.sha256(args.reference_core.read_bytes()).hexdigest() == REFERENCE_SHA, "frozen cotangent SHA")
        spec = importlib.util.spec_from_file_location("_frozen_cotangent_variance_reference", args.reference_core)
        CORE = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(CORE)
        for theta in PROBABILITIES:
            for samples in SAMPLE_COUNTS:
                for degree in sorted({1, min(2, samples), min(4, samples)}):
                    for sigma in SIGMAS:
                        try:
                            cases.append({"status": "passed", "result": evaluate(theta, samples, degree, sigma)})
                        except Exception:
                            cases.append({"status": "failed", "theta_exact": str(theta), "samples": samples,
                                          "degree": degree, "sigma_exact": str(sigma), "traceback": traceback.format_exc()})
    except Exception:
        failure = traceback.format_exc()
    ok = failure is None and len(cases) == 36 and all(row["status"] == "passed" for row in cases)
    report = {"status": "passed" if ok else "failed", "scope": "finite-L2 polynomial gradient variance engineering",
        "scientific_trial": False, "training_updates": 0, "random_draws": 0, "torch_executed": False,
        "cohort": {"eta": str(ETA), "radius": str(RADIUS), "sample_amplitude": str(SCALE),
            "theta_exact": list(map(str, PROBABILITIES)), "samples": SAMPLE_COUNTS,
            "degree_rule": "unique{1,min(2,M),min(4,M)}", "sigma": list(map(str, SIGMAS)), "total_worlds": 1000},
        "python": platform.python_version(), "numpy": np.__version__,
        "thread_environment": {key: os.environ.get(key) for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
        "source_sha256": {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (Path(__file__), args.reference_core) if p.is_file()},
        "wall_seconds": time.perf_counter()-started, "failure": failure, "cases": cases,
        "limitations": ["Gaussian first two moments are integrated analytically; no Gaussian or Monte Carlo sample was drawn.",
                       "This does not establish finite Fisher information for every physical reset-law parameter.",
                       "Conditional IID, a correct first moment of G, and a fixed uniform radius remain requirements.",
                       "It does not prove unbiased arbitrary outer composition or global neural optimization."]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "cases": len(cases), "output": str(args.output),
                      "wall_seconds": report["wall_seconds"]}))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
