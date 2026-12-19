"""Finite expected-gradient control witness; no random SGD, GPU or model training."""
import argparse
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
import hashlib
import itertools
import json
import os
from pathlib import Path
import platform
import time
import traceback

for thread_name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[thread_name] = "1"
import numpy as np
import polynomial_moments as kernel

M, STEPS, PRECISION, LR = 4, 200, 80, 0.2
STARTS = (0.1, 0.7)
METHODS = ("same_batch", "cross_fit", "distinct_index")
COEFFICIENTS = {"same_batch": (F(67, 160), F(-293, 160), F(9, 80)),
                "cross_fit": (F(2, 5), F(-77, 40), F(9, 40)),
                "distinct_index": (F(2, 5), F(-2), F(3, 10))}
WORLDS = tuple(itertools.product((0, 1), repeat=M))
KERNEL_SHA256 = "595bf4a3f6d09cef24ec295e36cfeb5197b1177453630bfd537ec04fc26a29aa"
TOLERANCE = D("5e-13")


def decimal_fraction(value):
    return D(value.numerator)/D(value.denominator)


def closed_gradient(theta, method):
    a, b, c = map(decimal_fraction, COEFFICIENTS[method])
    return a+b*theta+c*theta*theta


def objective(theta):
    return D(".4")*theta+D(".1")*theta**3-theta**2


def exact_formula_checks():
    rows = []
    for theta in (F(1, 10), F(1, 4), F(2, 5), F(7, 10), F(9, 10)):
        same, slope, child, distinct = F(0), F(0), F(0), F(0)
        for xs in WORLDS:
            count, mean = sum(xs), F(sum(xs), M)
            probability = theta**count*(1-theta)**(M-count)
            outer = F(2, 5)+F(3, 10)*mean**2
            same += probability*outer*mean/theta
            slope += probability*outer
            child += probability*mean/theta
            u3 = F(count*(count-1)*(count-2), M*(M-1)*(M-2))
            distinct += probability*(F(2, 5)*mean+F(3, 10)*u3)/theta
        values = {"same_batch": same-2*theta, "cross_fit": slope*child-2*theta,
                  "distinct_index": distinct-2*theta}
        for method, coefficients in COEFFICIENTS.items():
            assert values[method] == sum(c*theta**k for k, c in enumerate(coefficients))
        rows.append({"theta_exact": str(theta), "gradients_exact": {k: str(v) for k, v in values.items()}})
    return rows


def stationary_root(method):
    a, b, c = map(decimal_fraction, COEFFICIENTS[method])
    assert a > 0 and a+b+c < 0 and b < 0 and b+2*c < 0
    root = 2*a/(-b+(b*b-4*c*a).sqrt())
    low, high = D(0), D(1)
    for _ in range(300):
        middle = (low+high)/2
        if closed_gradient(middle, method) > 0:
            low = middle
        else:
            high = middle
    assert abs(root-(low+high)/2) < D("1e-75") and 0 < root < 1
    return root


def enumerated_gradient(theta_float, method):
    """Use all 16 worlds; distinct_index actually invokes the frozen F64 kernel."""
    theta = D.from_float(theta_float)
    assert 0 < theta < 1
    total, outer_mean, child_mean, mass = D(0), D(0), D(0), D(0)
    for xs in WORLDS:
        count, mean = sum(xs), D(sum(xs))/M
        probability = theta**count*(1-theta)**(M-count)
        mass += probability
        if method == "distinct_index":
            result = kernel.polynomial_mean_estimate(
                list(map(float, xs)), [x/theta_float for x in xs], [0., .4, 0., .1])
            total += probability*D.from_float(float(result["gradient"][0]))
        else:
            outer, child = D(".4")+D(".3")*mean**2, mean/theta
            total += probability*outer*child
            outer_mean += probability*outer
            child_mean += probability*child
    assert abs(mass-1) < D("1e-75")
    if method == "cross_fit":
        total = outer_mean*child_mean  # Independent batches: product of expectations.
    return total-2*theta


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    report = {"status": "failed", "scope": "finite-control expected-estimator-gradient mechanism",
              "scientific_trial": False, "neural_training": False, "random_draws": 0,
              "cohort_fixed_before_execution": True, "samples_per_child_batch": M,
              "methods": METHODS, "initial_values": STARTS, "learning_rate": LR,
              "learning_rate_float_hex": LR.hex(), "updates_per_trajectory": STEPS,
              "decimal_precision": PRECISION, "python": platform.python_version(),
              "numpy": np.__version__, "threads": 1, "trajectories": []}
    paths = [Path(__file__), Path(kernel.__file__)]
    report["source_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    try:
        assert report["source_sha256"]["polynomial_moments.py"] == KERNEL_SHA256
        with localcontext() as context:
            context.prec = PRECISION
            report["exact_formula_checks"] = exact_formula_checks()
            roots = {method: stationary_root(method) for method in METHODS}
            truth, maximum = roots["distinct_index"], objective(roots["distinct_index"])
            report["roots"] = {method: {"theta": str(root), "true_J": str(objective(root)),
                "true_J_regret": str(maximum-objective(root))} for method, root in roots.items()}
            report["true_J_second_derivative_range"] = ["-2", "-1.4"]
            for method in METHODS:
                for initial in STARTS:
                    theta, trace, max_error, decreases = initial, [], D(0), 0
                    run = {"method": method, "initial": initial, "trajectory": trace}
                    report["trajectories"].append(run)
                    previous = None
                    for step in range(STEPS+1):
                        exact_theta = D.from_float(theta)
                        gradient = enumerated_gradient(theta, method)
                        formula = closed_gradient(exact_theta, method)
                        error, value = abs(gradient-formula), objective(exact_theta)
                        max_error = max(max_error, error)
                        assert error < TOLERANCE
                        decreases += int(previous is not None and value < previous)
                        trace.append({"step": step, "theta_float_hex": theta.hex(), "theta": str(exact_theta),
                            "true_J": str(value), "expected_gradient": str(gradient),
                            "closed_gradient": str(formula), "formula_abs_error": str(error)})
                        previous = value
                        if step < STEPS:
                            theta = theta+LR*float(gradient)
                            assert 0 < theta < 1  # No clipping or best-iterate selection.
                    final = D.from_float(theta)
                    regret = maximum-objective(final)
                    assert regret >= 0 and abs(final-roots[method]) < TOLERANCE
                    if method == "distinct_index":
                        assert abs(final-truth) < TOLERANCE and regret < D("1e-24")
                    else:
                        assert abs(final-truth) > D("1e-4") and regret > 0
                    run.update(final_theta=str(final), final_true_J=str(objective(final)),
                        final_true_J_regret=str(regret), distance_to_true_optimum=str(abs(final-truth)),
                        distance_to_method_root=str(abs(final-roots[method])),
                        max_formula_abs_error=str(max_error), true_J_decrease_steps=decreases)
            report["status"] = "passed"
    except Exception:
        report["failure"] = traceback.format_exc()
    report["wall_seconds"] = time.perf_counter()-started
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "trajectories"}, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
