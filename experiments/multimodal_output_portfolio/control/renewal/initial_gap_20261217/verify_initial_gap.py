"""Independent Decimal reflection-law and exact represented-input boundary checks.

Engineering verification only: no RNG cohort, training, normalization integral,
performance benchmark, continuous-real sampling claim, or second-order AD claim.
The reference density is a subtraction of reflected Gaussian terms; score
references are central differences of its Decimal log, not the kernel formula.
"""
import argparse
from decimal import Decimal as D, localcontext, ROUND_FLOOR
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import sys
import time

EXPECTED_SHA256 = "09195505f4d9d40155e1a52a5fff8b3ab5002c0b17ba14411269dbd9df4228ac"
EXPECTED_BYTES = 7663
MAX_COUNT = 2**52
PRECISIONS = (120, 180)
FLOAT_TOLERANCE = D("5e-11")
DIFFERENCE_TOLERANCE = D("1e-42")
PI_CACHE = {}


def pi_decimal(precision):
    if precision not in PI_CACHE:
        with localcontext() as ctx:
            ctx.prec = precision + 15
            def atan_inverse(n):
                x = D(1) / n
                term, total, k = x, x, 1
                while True:
                    term *= -x * x
                    addend = term / (2 * k + 1)
                    if abs(addend) < D(10) ** (-precision - 10):
                        return total
                    total += addend
                    k += 1
            PI_CACHE[precision] = +(16 * atan_inverse(5) - 4 * atan_inverse(239))
    return PI_CACHE[precision]


def reflection_log_density(n, u, theta, pi):
    g, mu, sigma, b, t = theta
    q, m = sigma * sigma * t, mu * t
    norm = (2 * pi * q).sqrt()
    def normal(x):
        return (-x * x / (2 * q)).exp() / norm
    def reflected(a, x):
        return (2 * m * a / q).exp() * normal(a + x + m)
    a = n * b + g
    if n == 0 or u <= b:
        density = normal(a - u - m) - reflected(a, u)
    else:
        h = (n - 1) * b + g
        density = reflected(h, u - b) - reflected(h + b, u)
    if density <= 0:
        raise ArithmeticError("Decimal reflection subtraction lost positivity")
    return density.ln()


def decimal_reference(n, u, theta, precision):
    with localcontext() as ctx:
        ctx.prec = precision
        u = D.from_float(u)
        theta = [D.from_float(x) for x in theta]
        pi = pi_decimal(precision)
        logp = reflection_log_density(n, u, theta, pi)
        derivatives, halved, convergence = [], [], []
        for j, value in enumerate(theta):
            step = (abs(value) if value else D(1)) * D("1e-24")
            def difference(width):
                plus, minus = theta.copy(), theta.copy()
                plus[j] += width
                minus[j] -= width
                return (reflection_log_density(n, u, plus, pi)
                        - reflection_log_density(n, u, minus, pi)) / (2 * width)
            first, second = difference(step), difference(step / 2)
            residual = abs(first - second) / max(D(1), abs(second))
            if residual > DIFFERENCE_TOLERANCE:
                raise AssertionError("Decimal finite-difference convergence failed")
            derivatives.append(str(first))
            halved.append(str(second))
            convergence.append(str(residual))
        return {"precision": precision, "log_density": str(logp),
                "score_h": derivatives, "score_h_over_2": halved,
                "step_halving_scaled_residual": convergence}


def compare_float(observed, reference):
    with localcontext() as ctx:
        ctx.prec = 200
        reference = D(reference)
        error = abs(D.from_float(float(observed)) - reference)
        scaled = error / max(D(1), abs(reference))
        return {"observed": float(observed), "absolute_error": str(error),
                "scaled_error": str(scaled), "passed": scaled <= FLOAT_TOLERANCE}


def represented_boundary(delta, q, exponential, g, b):
    """Independent radical/floor count plus exact rational boundary witness."""
    fd, fq, fe, fg, fb = map(F.from_float, (delta, q, exponential, g, b))
    with localcontext() as ctx:
        ctx.prec = 4096
        dd, dq, de, dg, db = map(D.from_float, (delta, q, exponential, g, b))
        radical = (dd * dd + 2 * dq * de).sqrt()
        maximum = (dd + radical) / 2
        n = max(0, int(((db - dg + maximum) / db).to_integral_value(
            rounding=ROUND_FLOOR)))
    def hit(k):
        if k == 0:
            return True
        h = fg + (k - 1) * fb
        return fd >= h or fq * fe >= 2 * h * (h - fd)
    if not hit(n) or hit(n + 1):
        raise AssertionError("Decimal radical count lacks exact boundary witness")
    exact_gap = n * fb + fg - fd
    return {"count": n, "crossed_n": True, "crossed_next": False,
            "exact_gap": str(exact_gap), "rounded_gap": float(exact_gap),
            "exact_q_times_exponential": str(fq * fe),
            "within_count_cap": n <= MAX_COUNT}


def hex_inputs(values):
    return {key: float(value).hex() for key, value in values.items()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kernel", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.kernel.read_bytes()
    actual_hash = hashlib.sha256(raw).hexdigest()
    if len(raw) != EXPECTED_BYTES or actual_hash != EXPECTED_SHA256:
        raise SystemExit("kernel identity mismatch")
    spec = importlib.util.spec_from_file_location("frozen_gap_candidate", args.kernel)
    kernel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kernel)
    report = {
        "schema": "hepta-initial-gap-independent-oracle-v1",
        "scope": "bounded engineering, not scientific cohort or law normalization",
        "kernel": {"sha256": actual_hash, "bytes": len(raw),
                   "parameters": list(kernel.PARAMETERS), "max_count": kernel.MAX_COUNT},
        "runtime": {"python": sys.version, "numpy": kernel.np.__version__,
                    "platform": platform.platform()},
        "prior_attempt": {"status": "wall_timeout_after_38_of_40_groups",
                          "source_blob": "88499b900141fb638d46c656fd473c582940e005",
                          "receipt_blob": "2e7fbcffb97ea17b2d10d0cd1f37d5660f16842e"},
        "predeclared": {"case_count": 40, "same_cases_and_tolerances_as_prior_attempt": True,
                        "progress_write_policy": "after each suite and on failure",
                        "decimal_precisions": list(PRECISIONS),
                        "count_radical_precision": 4096,
                        "relative_parameter_difference_step": "1e-24",
                        "float_scaled_tolerance": str(FLOAT_TOLERANCE),
                        "step_halving_scaled_tolerance": str(DIFFERENCE_TOLERANCE)},
        "density_cases": [], "sampling_cases": [], "rejection_cases": [],
        "failures": [], "complete": False, "passed": False,
    }
    def save():
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    def capture(kind, name, run):
        began, cpu_began = time.monotonic(), time.process_time()
        failure_count = len(report["failures"])
        try:
            record = run()
            report[kind].append({"name": name, **record})
            if not record["passed"]:
                report["failures"].append(name)
        except Exception as error:
            report[kind].append({"name": name, "passed": False,
                                 "exception_type": type(error).__name__, "message": str(error)})
            report["failures"].append(name)
        report[kind][-1]["wall_seconds"] = time.monotonic() - began
        report[kind][-1]["cpu_seconds"] = time.process_time() - cpu_began
        if len(report["failures"]) != failure_count:
            save()
    save()

    density_cases = [
        ("zero_positive_voltage", 0, .2, (.7, .3, 1.1, 1.4, .6)),
        ("zero_negative_voltage", 0, 2.1, (.7, -.2, .9, 1.4, .8)),
        ("zero_at_barrier", 0, 1.4, (.7, .3, 1.1, 1.4, .6)),
        ("zero_tiny_initial_gap", 0, .5, (2.0**-60, 0., 1., 1., 1.)),
        ("zero_tiny_gap_negative_voltage", 0, 2., (2.0**-60, -.2, 1., 1., .8)),
        ("one_positive_voltage", 1, .3, (.7, .3, 1.1, 1.4, .6)),
        ("one_negative_voltage", 1, 1.7, (.7, .3, 1.1, 1.4, .6)),
        ("three_negative_voltage", 3, 2.2, (1.3, -.4, .7, .9, .8)),
        ("four_positive_voltage", 4, .7, (.4, .8, 1.2, 1.25, 1.1)),
        ("initial_voltage_negative", 0, 1.2, (10., -.6, .7, .5, .3)),
        ("below_derivative_kink", 2, math.nextafter(1., 0.), (.7, -.1, 1.2, 1., .8)),
        ("above_derivative_kink", 2, math.nextafter(1., math.inf), (.7, -.1, 1.2, 1., .8)),
    ]
    def density_check(n, u, theta):
        references = [decimal_reference(n, u, theta, p) for p in PRECISIONS]
        actual = kernel.initial_gap_log_density_score(n, u, *theta)
        reference = references[-1]
        comparisons = [compare_float(actual["log_density"], reference["log_density"])]
        comparisons += [compare_float(a, r) for a, r in zip(
            actual["score"], reference["score_h_over_2"])]
        cross_precision = []
        with localcontext() as ctx:
            ctx.prec = 200
            for a, b in zip(references[0]["score_h_over_2"], reference["score_h_over_2"]):
                cross_precision.append(str(abs(D(a) - D(b)) / max(D(1), abs(D(b)))))
        zero_barrier_exact = n != 0 or float(actual["score"][3]) == 0.0
        return {"count": n, "terminal_gap": u,
                "parameter_hex": hex_inputs(dict(zip(kernel.PARAMETERS, theta))),
                "references": references, "comparisons": comparisons,
                "cross_precision_scaled_residual": cross_precision,
                "zero_count_barrier_score_exactly_zero": zero_barrier_exact,
                "passed": all(c["passed"] for c in comparisons) and zero_barrier_exact
                and all(D(x) <= D("1e-70") for x in cross_precision)}
    for name, n, u, theta in density_cases:
        capture("density_cases", name, lambda n=n, u=u, theta=theta: density_check(n, u, theta))
    save()

    small = math.ulp(0.)
    cap = MAX_COUNT
    sampling_cases = [
        ("tiny_gap_no_hit", 2.**-60, 1., 0., 1., 2.**-120, 0),
        ("tiny_gap_endpoint_hit", 2.**-60, 1., 2.**-60, 1., 2.**-120, 1),
        ("threshold_below", .25, .5, 0., 1., math.nextafter(3.125, 0.), 2),
        ("threshold_equal", .25, .5, 0., 1., 3.125, 3),
        ("threshold_above", .25, .5, 0., 1., math.nextafter(3.125, math.inf), 3),
        ("endpoint_equal_tiny_exponential", .25, .5, 1.25, 1., small, 3),
        ("product_underflow_no_hit", 2.**-540, 1., 0., 2.**-270, 2.**-540, 0),
        ("product_overflow_no_hit", 2.**550, 2.**550, 0., 2.**250, 2.**600, 0),
        ("product_overflow_equal", 2.**550, 2.**550, 0., 2.**250, 2.**601, 1),
        ("large_negative_increment", 1., 1., -2.**500, 1., 1., 0),
        ("initial_gap_exceeds_barrier", 2.5, .75, 0., 1., 1., 0),
        ("cap_one_rounding_witness", .5, 1., cap - .5, 1., 1., cap),
        ("cap_plus_one_below", 1., 1., float(cap), 1., float(2 * cap), cap),
        ("cap_plus_one_equal_reject", 1., 1., float(cap), 1., float(2 * (cap + 1)), cap + 1),
        ("cap_plus_one_above_reject", 1., 1., float(cap), 1., float(2 * (cap + 2)), cap + 1),
    ]
    def sampling_check(g, b, delta, sigma, exponential, expected):
        q = sigma * sigma
        reference = represented_boundary(delta, q, exponential, g, b)
        if reference["count"] != expected:
            raise AssertionError("predeclared count differs from independent radical")
        inputs = {"g": g, "b": b, "delta": delta, "sigma": sigma, "q": q, "e": exponential}
        if expected > cap:
            try:
                kernel.sample_from_base(0., exponential, g, delta, sigma, b, 1.)
            except ArithmeticError as error:
                return {"input_hex": hex_inputs(inputs), "reference": reference,
                        "rejection": str(error), "passed": "count exceeds" in str(error)}
            return {"reference": reference, "passed": False}
        actual = kernel.sample_from_base(0., exponential, g, delta, sigma, b, 1.)
        observed = {key: (int(value) if key == "count" else float(value))
                    for key, value in actual.items()}
        return {"input_hex": hex_inputs(inputs), "reference": reference,
                "observed": observed, "passed": observed["count"] == expected
                and observed["gap"].hex() == reference["rounded_gap"].hex()
                and observed["endpoint_increment"] == delta and observed["variance"] == q}
    for name, g, b, delta, sigma, exponential, expected in sampling_cases:
        capture("sampling_cases", name, lambda g=g, b=b, delta=delta, sigma=sigma,
                exponential=exponential, expected=expected:
                sampling_check(g, b, delta, sigma, exponential, expected))
    save()

    def broadcast_check():
        np = kernel.np
        normals = np.array([[-.25], [.5]])
        exps = np.array([[.25, 1., 3.]])
        initial = np.array([[.125, .5, 1.25]])
        actual = kernel.sample_from_base(normals, exps, initial, 0., 1., 1., 1.)
        cells = []
        for i in range(2):
            for j in range(3):
                reference = represented_boundary(float(normals[i, 0]), 1.,
                    float(exps[0, j]), float(initial[0, j]), 1.)
                cells.append({"index": [i, j], "reference": reference,
                    "count": int(actual["count"][i, j]), "gap": float(actual["gap"][i, j]),
                    "passed": int(actual["count"][i, j]) == reference["count"]
                    and float(actual["gap"][i, j]).hex() == reference["rounded_gap"].hex()})
        score = kernel.initial_gap_log_density_score(
            np.array([[0], [1]]), np.array([[.2, .4, 1.6]]), .7, -.1, 1.2, 1., .8)
        scalar_agreement = all(np.array_equal(score["score"][i, j],
            kernel.initial_gap_log_density_score(i, u, .7, -.1, 1.2, 1., .8)["score"])
            for i in range(2) for j, u in enumerate((.2, .4, 1.6)))
        return {"sampling_shape": list(actual["count"].shape),
                "score_shape": list(score["score"].shape), "cells": cells,
                "score_broadcast_scalar_bitwise_equal": scalar_agreement,
                "passed": all(c["passed"] for c in cells) and scalar_agreement
                and actual["count"].shape == (2, 3) and score["score"].shape == (2, 3, 5)}
    capture("sampling_cases", "broadcast_2_by_3", broadcast_check)
    save()

    reject = [
        ("sample_zero_initial_gap", "sample_from_base", (0., 1., 0., 0., 1., 1., 1.), ValueError),
        ("sample_zero_exponential", "sample_from_base", (0., 0., 1., 0., 1., 1., 1.), ValueError),
        ("sample_nonfinite_normal", "sample_from_base", (math.inf, 1., 1., 0., 1., 1., 1.), ValueError),
        ("sample_variance_underflow", "sample_from_base", (0., 1., 1., 0., small, 1., 1.), ArithmeticError),
        ("sample_variance_overflow", "sample_from_base", (0., 1., 1., 0., sys.float_info.max, 1., 1.), ArithmeticError),
        ("density_float_count", "initial_gap_log_density_score", (1., .5, .7, 0., 1., 1., 1.), ValueError),
        ("density_negative_count", "initial_gap_log_density_score", (-1, .5, .7, 0., 1., 1., 1.), ValueError),
        ("density_excess_count", "initial_gap_log_density_score", (cap + 1, .5, .7, 0., 1., 1., 1.), ValueError),
        ("density_nonpositive_terminal_gap", "initial_gap_log_density_score", (0, 0., .7, 0., 1., 1., 1.), ValueError),
        ("density_positive_count_kink", "initial_gap_log_density_score", (1, 1., .7, 0., 1., 1., 1.), ValueError),
        ("density_image_underflow", "initial_gap_log_density_score", (0, 2.**-540, 2.**-540, 0., 1., 1., 1.), ArithmeticError),
        ("sample_gap_overflow", "sample_from_base", (0., 1., sys.float_info.max, -sys.float_info.max, 1., 1., 1.), ArithmeticError),
    ]
    for name, function, arguments, expected_error in reject:
        def reject_check(function=function, arguments=arguments, expected_error=expected_error):
            try:
                getattr(kernel, function)(*arguments)
            except expected_error as error:
                return {"exception_type": type(error).__name__, "message": str(error), "passed": True}
            return {"passed": False}
        capture("rejection_cases", name, reject_check)
    save()
    report["cancellation_witnesses"] = {
        "tiny_gap": {"initial_gap": 2.**-60, "barrier_minus_rounded_voltage": 1. - (1. - 2.**-60)},
        "cap": {"exact_then_rounded_gap": 1., "naive_sequential_gap": (float(cap) + .5) - (cap - .5)},
    }
    report["complete"] = True
    report["passed"] = not report["failures"]
    report["totals"] = {key: len(report[key]) for key in (
        "density_cases", "sampling_cases", "rejection_cases")}
    report["kernel_identity_unchanged"] = hashlib.sha256(args.kernel.read_bytes()).hexdigest() == actual_hash
    report["passed"] &= report["kernel_identity_unchanged"]
    save()
    print(json.dumps({key: report[key] for key in ("complete", "passed", "totals", "failures")}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
