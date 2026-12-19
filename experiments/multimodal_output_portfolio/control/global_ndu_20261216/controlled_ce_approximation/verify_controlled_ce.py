"""Controlled entropic-CE approximation: fixed finite cohort, no RNG/training."""
import argparse
from decimal import Decimal as D, getcontext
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

getcontext().prec = 80
HERE = Path(__file__).resolve().parent
REFERENCE_SHA = "595bf4a3f6d09cef24ec295e36cfeb5197b1177453630bfd537ec04fc26a29aa"
THETAS = (F(1, 10), F(1, 4), F(1, 2), F(3, 4), F(9, 10))
DEGREES = tuple(range(1, 7))
ETA, LOWER, UPPER, BETA = D(".7"), D(0), D(1), D(".9")
TOL, REF_TOL = D("2e-12"), D("1e-65")
CORE = None


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def decimal_fraction(value):
    return D(value.numerator) / D(value.denominator)


def constants(degree):
    midpoint = (LOWER + UPPER) / 2
    t = ETA * (UPPER - LOWER) / 2
    a, b = (-t).exp(), t.exp()
    center, radius = (a + b) / 2, (b - a) / (b + a)
    coefficients = [midpoint - center.ln() / ETA]
    coefficients += [D((-1)**k) / (ETA*k) for k in range(1, degree+1)]
    return midpoint, center, radius, coefficients


def evaluate(theta, degree):
    midpoint, center, radius, coefficients = constants(degree)
    p, samples = decimal_fraction(theta), degree + 2
    mu, mu_prime = (1-2*p)*radius, -2*radius
    polynomial = coefficients[0] + sum(coefficients[k]*mu**k for k in range(1, degree+1))
    derivative = coefficients[1] + sum(k*coefficients[k]*mu**(k-1) for k in range(2, degree+1))
    polynomial_gradient = derivative*mu_prime
    q = (-ETA).exp()
    partition = 1-p+p*q
    truth, true_gradient = -partition.ln()/ETA, (1-q)/(ETA*partition)
    require(abs(truth-(midpoint-(center*(1+mu)).ln()/ETA)) < REF_TOL, "centered CE identity")
    value_bound = radius**(degree+1)/(ETA*(degree+1)*(1-radius))
    derivative_bound = radius**degree/(ETA*(1-radius))
    gradient_bound = derivative_bound*abs(mu_prime)
    truncation_value, truncation_gradient = abs(polynomial-truth), abs(polynomial_gradient-true_gradient)
    require(truncation_value <= value_bound+REF_TOL, "analytic value remainder")
    require(truncation_gradient <= gradient_bound+REF_TOL, "analytic gradient remainder")
    require(abs((-1/(ETA*(1+mu))-derivative) + (-mu)**degree/(ETA*(1+mu))) < REF_TOL,
            "exact derivative remainder identity")
    expected_value, expected_gradient, expected_mass, probability_sum = F(0), F(0), F(0), F(0)
    mass_min, mass_max = math.inf, -math.inf
    for outcomes in itertools.product((0, 1), repeat=samples):
        count = sum(outcomes)
        probability = theta**count*(1-theta)**(samples-count)
        z = np.array([float(radius) if x == 0 else -float(radius) for x in outcomes])
        scores = np.array([float((F(x)-theta)/(theta*(1-theta))) for x in outcomes])
        gradients = np.column_stack((z*scores, -float(ETA)*(1+z)))
        result = CORE.polynomial_mean_estimate(z, gradients, list(map(float, coefficients)))
        law_gradient, translation_mass = map(float, result["gradient"])
        expected_value += probability*F.from_float(result["value"])
        expected_gradient += probability*F.from_float(law_gradient)
        expected_mass += probability*F.from_float(translation_mass)
        probability_sum += probability
        mass_min, mass_max = min(mass_min, translation_mass), max(mass_max, translation_mass)
    require(probability_sum == 1, "exact finite probability normalization")
    ev, eg, em = map(decimal_fraction, (expected_value, expected_gradient, expected_mass))
    population_mass = 1-(-mu)**degree
    numeric_errors = (abs(ev-polynomial), abs(eg-polynomial_gradient), abs(em-population_mass))
    require(max(numeric_errors) <= TOL, "finite expectation versus analytic polynomial")
    require(abs(ev-truth) <= value_bound+TOL, "executed value bound with numerical allowance")
    require(abs(eg-true_gradient) <= gradient_bound+TOL, "executed gradient bound with numerical allowance")
    mass_upper = D(1) if degree % 2 == 0 else 1+radius**degree
    require(1-radius**degree <= population_mass <= mass_upper, "population stability interval")
    ratio_value, ratio_gradient = D(0), D(0)
    for count in range(samples+1):
        probability = decimal_fraction(F(math.comb(samples, count))*theta**count*(1-theta)**(samples-count))
        empirical_partition = 1-D(count)*(1-q)/samples
        ratio_value += probability*(-empirical_partition.ln()/ETA)
        ratio_gradient += probability*D(count)*(1-q)/(ETA*samples*p*empirical_partition)
    return {
        "theta_exact": str(theta), "degree": degree, "samples": samples, "worlds": 2**samples,
        "probability_sum_exact": str(probability_sum), "mu": str(mu), "mu_derivative": str(mu_prime),
        "true_ce": str(truth), "true_law_gradient": str(true_gradient),
        "polynomial_value": str(polynomial), "polynomial_law_gradient": str(polynomial_gradient),
        "expected_f64_estimate": {"value": str(ev), "law_gradient": str(eg), "translation_mass": str(em),
                                 "value_exact_fraction": str(expected_value), "gradient_exact_fraction": str(expected_gradient)},
        "finite_expectation_numeric_errors": list(map(str, numeric_errors)),
        "analytic_truncation_errors": {"value": str(truncation_value), "law_gradient": str(truncation_gradient)},
        "uniform_analytic_bounds": {"value": str(value_bound), "d_ce_d_mu": str(derivative_bound),
                                   "law_gradient": str(gradient_bound)},
        "population_stability": {"translation_mass": str(population_mass), "uniform_lipschitz": str(mass_upper),
                                 "discount": str(BETA), "discounted_lipschitz_bound": str(BETA*mass_upper),
                                 "contraction_certified_by_bound": BETA*mass_upper < 1},
        "sample_translation_mass_range": [mass_min, mass_max],
        "finite_ratio_formula_decimal": {"baseline": "0", "expected_empirical_ce": str(ratio_value),
            "expected_law_gradient": str(ratio_gradient), "value_bias": str(ratio_value-truth),
            "gradient_bias": str(ratio_gradient-true_gradient), "torch_executed": False}}


def sample_stability_counterexample():
    _, center, _, coefficients = constants(2)
    reward = np.array([.2, .8])
    def estimate(values):
        z = np.exp(-float(ETA)*(values-.5))/float(center)-1
        return CORE.polynomial_mean_estimate(z, -float(ETA)*(1+z), list(map(float, coefficients))), z
    result, z = estimate(reward)
    mass = float(result["gradient"][0])
    identity = 1-float(z[0]*z[1])
    epsilon = 1e-6
    plus, _ = estimate(reward+epsilon)
    minus, _ = estimate(reward-epsilon)
    difference = (plus["value"]-minus["value"])/(2*epsilon)
    require(min(reward-epsilon) > float(LOWER) and max(reward+epsilon) < float(UPPER), "perturbations remain in domain")
    require(abs(mass-identity) < 2e-13 and abs(mass-difference) < 2e-9, "sample translation derivative")
    require(mass > 1.01, "individual estimate need not be nonexpansive")
    return {"status": "passed", "degree": 2, "samples": 2, "reward": reward.tolist(),
            "z": z.tolist(), "translation_derivative": mass, "identity_one_minus_u2": identity,
            "finite_difference": difference, "epsilon": epsilon,
            "scope": "A single realization can expand even when the even-degree population operator is nonexpansive."}


def main():
    global CORE
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reference-kernel", type=Path, default=HERE.parent/"polynomial_moments"/"polynomial_moments.py")
    args = parser.parse_args()
    start, cases, failure = time.perf_counter(), [], None
    counterexample = None
    try:
        require(hashlib.sha256(args.reference_kernel.read_bytes()).hexdigest() == REFERENCE_SHA, "frozen reference SHA")
        spec = importlib.util.spec_from_file_location("_frozen_polynomial_moments", args.reference_kernel)
        CORE = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(CORE)
        for theta in THETAS:
            for degree in DEGREES:
                try:
                    cases.append({"status": "passed", "result": evaluate(theta, degree)})
                except Exception:
                    cases.append({"status": "failed", "theta_exact": str(theta), "degree": degree,
                                  "traceback": traceback.format_exc()})
        counterexample = sample_stability_counterexample()
    except Exception:
        failure = traceback.format_exc()
    ok = failure is None and len(cases) == 30 and all(x["status"] == "passed" for x in cases)
    _, center, radius, _ = constants(1)
    report = {"status": "passed" if ok else "failed", "scope": "finite controlled CE approximation engineering",
        "scientific_trial": False, "training_updates": 0, "random_draws": 0, "torch_executed": False,
        "cohort": {"theta_exact": list(map(str, THETAS)), "degrees": DEGREES, "sample_rule": "M=d+2",
                   "expected_worlds_total": 2520, "eta": str(ETA), "bounds": [str(LOWER), str(UPPER)],
                   "discount": str(BETA), "decimal_precision": 80, "numeric_tolerance": str(TOL),
                   "reference_arithmetic_tolerance": str(REF_TOL), "center_c": str(center), "radius_r": str(radius)},
        "python": platform.python_version(), "numpy": np.__version__,
        "thread_environment": {key: os.environ.get(key) for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
        "source_sha256": {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (Path(__file__), args.reference_kernel) if p.is_file()},
        "wall_seconds": time.perf_counter()-start, "failure": failure, "cases": cases,
        "sample_stability_counterexample": counterexample,
        "limitations": ["Unbiasedness concerns the fixed polynomial in exact arithmetic, not exact CE.",
                       "Bounds concern population truncation error, not sample variance or confidence.",
                       "The ratio comparison is a Decimal reproduction of its formula, not a Torch execution.",
                       "Changing eta or reward bounds requires additional derivatives.",
                       "No arbitrary nonlinear nesting, learned-model optimum, or GPU-science result is claimed."]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "cases": len(cases), "output": str(args.output),
                      "wall_seconds": report["wall_seconds"], "sample_stability": counterexample is not None}))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
