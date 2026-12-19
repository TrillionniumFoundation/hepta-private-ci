"""Deterministic CPU engineering checks; exact finite probability enumeration."""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import platform
import time
import traceback

for thread_name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[thread_name] = "1"
import numpy as np
import polynomial_moments as kernel


def close(actual, expected):
    np.testing.assert_allclose(actual, np.asarray(expected, dtype=np.float64),
                               atol=3e-13, rtol=3e-13)


def rejects(fn, kind):
    try:
        fn()
    except kind:
        return
    raise AssertionError("expected " + kind.__name__)


def polynomial(coefficients, x):
    return sum((c*x**k for k, c in enumerate(coefficients)), F(0))


def slope(coefficients, x):
    return sum((k*c*x**(k-1) for k, c in enumerate(coefficients) if k), F(0))


def bernoulli_expectations():
    rows = []
    for theta in (F(1, 4), F(2, 5)):
        for c in ((F(1, 7), F(1, 2), F(1, 5)),
                  (F(1, 7), F(2, 5), F(0), F(1, 10))):
            degree = len(c)-1
            for m in (degree, degree+2):
                value, gradient, naive = F(0), F(0), F(0)
                for xs in itertools.product((0, 1), repeat=m):
                    probability = theta**sum(xs)*(1-theta)**(m-sum(xs))
                    y = np.asarray(xs, dtype=np.float64)
                    result = kernel.polynomial_mean_estimate(y, y/float(theta), list(map(float, c)))
                    value += probability*F.from_float(result["value"])
                    gradient += probability*F.from_float(float(result["gradient"][0]))
                    mean = F(sum(xs), m)
                    naive += probability*slope(c, mean)*mean/theta
                truth, true_gradient = polynomial(c, theta), slope(c, theta)
                close(float(value), float(truth))
                close(float(gradient), float(true_gradient))
                assert naive != true_gradient, "negative control must retain nested bias"
                rows.append({"theta": str(theta), "degree": degree, "samples": m,
                             "enumerated_worlds": 2**m,
                             "value_abs_error": float(abs(value-truth)),
                             "gradient_abs_error": float(abs(gradient-true_gradient)),
                             "naive_gradient_bias_exact": str(naive-true_gradient)})
    return {"cases": rows, "same_index_Y_G_dependent": True}


def ordered_reference(y, g, degree):
    """Independent factorial-cost oracle; no symmetric-polynomial recurrence."""
    moments, gradients = [], []
    for k in range(degree+1):
        tuples = list(itertools.permutations(range(len(y)), k))
        u, d = F(0), [F(0)]*len(g[0])
        for indices in tuples:
            u += math.prod((y[j] for j in indices), start=F(1))
            for selected in indices:
                other = math.prod((y[j] for j in indices if j != selected), start=F(1))
                for parameter in range(len(d)):
                    d[parameter] += g[selected][parameter]*other
        moments.append(u/len(tuples))
        gradients.append([x/len(tuples) for x in d])
    return moments, gradients


def permutation_reference():
    y = list(map(F, (-2, 0, 1, 3))) + [F(1, 2)]
    g = [[F(i-2), F(2*i+1, 3), F((-1)**i, 5)] for i in range(len(y))]
    c = [F(2, 7), F(-1, 3), F(1, 5), F(2, 9)]
    want_u, want_d = ordered_reference(y, g, 3)
    expected_value = sum(c[k]*want_u[k] for k in range(4))
    expected_gradient = [sum(c[k]*want_d[k][p] for k in range(4)) for p in range(3)]
    for order in (list(range(5)), [4, 2, 0, 3, 1]):
        result = kernel.polynomial_mean_estimate(
            list(map(float, (y[i] for i in order))),
            [[float(x) for x in g[i]] for i in order], list(map(float, c)))
        close(result["moments"], want_u)
        close(result["moment_gradients"], want_d)
        close(result["value"], expected_value)
        close(result["gradient"], expected_gradient)
    return {"samples": 5, "parameters": 3, "orders": 2,
            "ordered_distinct_tuples": sum(math.perm(5, k) for k in range(4))}


def multi_parameter_expectations():
    theta, scale, shift, m = F(1, 4), F(3, 2), F(-1, 5), 4
    c = (F(1, 7), F(-2, 3), F(3, 8), F(1, 5))
    expected_value, expected_gradient = F(0), [F(0)]*3
    for xs in itertools.product((0, 1), repeat=m):
        probability = theta**sum(xs)*(1-theta)**(m-sum(xs))
        y = [shift+scale*x for x in xs]
        g = [[scale*x/theta, F(x), F(1)] for x in xs]
        result = kernel.polynomial_mean_estimate(list(map(float, y)),
            [[float(v) for v in row] for row in g], list(map(float, c)))
        expected_value += probability*F.from_float(result["value"])
        for p in range(3):
            expected_gradient[p] += probability*F.from_float(float(result["gradient"][p]))
    mean = shift+scale*theta
    truth = polynomial(c, mean)
    true_gradient = [slope(c, mean)*x for x in (scale, theta, F(1))]
    close(float(expected_value), truth)
    close(list(map(float, expected_gradient)), true_gradient)
    return {"parameters": ["theta", "scale", "shift"], "enumerated_worlds": 2**m,
            "true_gradient_exact": list(map(str, true_gradient)),
            "max_gradient_abs_error": max(float(abs(a-b)) for a, b in zip(expected_gradient, true_gradient))}


def constant_and_affine():
    y, g = [1., -2., 4.], [[2., 3.], [0., -1.], [4., 5.]]
    constant = kernel.polynomial_mean_estimate(y, g, [2.75])
    close(constant["value"], 2.75)
    close(constant["gradient"], [0., 0.])
    affine = kernel.polynomial_mean_estimate(y, g, [2., 3.])
    close(affine["value"], 2.+3.*np.mean(y))
    close(affine["gradient"], 3.*np.mean(g, axis=0))
    single = kernel.polynomial_mean_estimate([2.], [7.], [1., 3.])
    close(single["gradient"], [21.])
    return {"constant_gradient_zero": True, "scalar_gradient_axis_preserved": True}


def domain_rejections():
    cases = [([], [], [1.]), ([[1., 2.]], [1., 2.], [1.]),
             ([1., 2.], [1.], [1.]), ([1., 2.], [[], []], [1.]),
             ([1., 2.], [1., 2.], []), ([1., 2.], [1., 2.], [[1.]]),
             ([1., 2.], [1., 2.], [1., 2., 3., 4.]),
             ([np.nan, 1.], [1., 2.], [1.]), ([np.inf, 1.], [1., 2.], [1.]),
             ([1., 2.], [np.nan, 2.], [1.]), ([1., 2.], [1., 2.], [np.inf])]
    for args in cases:
        rejects(lambda args=args: kernel.polynomial_mean_estimate(*args), ValueError)
    for y in ([1j, 2j], ["1", "2"]):
        rejects(lambda y=y: kernel.polynomial_mean_estimate(y, [1., 2.], [1.]), TypeError)
    return {"invalid_inputs_rejected": len(cases)+2}


def arithmetic_rejections():
    for y in ([1e308, 1e308], [1e-200, 1e-200]):
        rejects(lambda y=y: kernel.polynomial_mean_estimate(y, [0., 0.], [0., 0., 1.]), ArithmeticError)
    return {"overflow_and_underflow_rejected": 2}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    start, checks = time.perf_counter(), []
    for fn in (bernoulli_expectations, permutation_reference, multi_parameter_expectations,
               constant_and_affine, domain_rejections, arithmetic_rejections):
        try:
            checks.append({"name": fn.__name__, "status": "passed", "metrics": fn()})
        except Exception:
            checks.append({"name": fn.__name__, "status": "failed", "traceback": traceback.format_exc()})
    ok = all(x["status"] == "passed" for x in checks)
    files = [Path(__file__), Path(kernel.__file__)]
    report = {"status": "passed" if ok else "failed", "scope": "CPU/F64 polynomial-mean estimator engineering",
              "scientific_trial": False, "training_updates": 0, "random_draws": 0,
              "python": platform.python_version(), "numpy": np.__version__, "threads": 1,
              "wall_seconds": time.perf_counter()-start,
              "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
              "checks": checks}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
