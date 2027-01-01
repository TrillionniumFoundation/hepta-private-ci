#!/usr/bin/env python3
"""Exact, bounded audit of binary hidden-state lag moments; no sampled data.

The 28,672 paths are the complete finite probability spaces declared below.
This program does not import Hepta, execute HIA, call a model, or change weights.
Acceptance requires this process to exit 0, RESULT to exist, and FAILURE absent.
"""
from __future__ import annotations

import argparse
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from math import isqrt
import os
from pathlib import Path
import resource
import signal
import sys
import time

PARAMETERS = (
    (F(4, 5), F(1, 8)),
    (F(4, 5), F(1, 4)),
    (F(3, 4), F(0)),
    (F(1), F(1, 8)),
    (F(1, 2), F(1, 8)),
    (F(4, 5), F(1, 2)),
    (F(3, 5), F(3, 10)),
)
DISTANCES = {1: (1, 2), 2: (1, 2, 3)}
SIGNS = (-1, 1)
LENGTH = 6
OUTPUT_LIMIT = 262_144
WALL_SECONDS = 10
SPEC = {
    "schema": "hepta.pred_moment_math.execution.v1",
    "length": LENGTH,
    "parameters_p_h": [[str(p), str(h)] for p, h in PARAMETERS],
    "initial_signs": list(SIGNS),
    "flip_positions": 5,
    "emission_positions": 6,
    "paths_per_parameter": 4096,
    "total_paths": 28672,
    "joint_distances": {"1": [1, 2], "2": [1, 2, 3]},
    "observations_per_seed_for_design": 64,
    "families": 2,
    "seed_designs": [64, 296],
    "delta": "1/20",
    "color_groups": 10,
    "atanh_terms": 24,
    "dyadic_square_root_bits": 64,
    "conditional_signal_lower_bounds": {"R1": "9/50", "R2": "9/100"},
    "wall_trigger_seconds": WALL_SECONDS,
    "cpu_soft_seconds": 10,
    "cpu_hard_seconds": 11,
    "address_space_bytes": 536_870_912,
    "max_json_bytes_per_file": OUTPUT_LIMIT,
    "random_trajectories": 0,
    "model_calls": 0,
    "weight_changes": 0,
    "HIA_calls": 0,
    "native_calls": 0,
}


class CheckFailure(Exception):
    pass


class BudgetStop(Exception):
    pass


class Checks:
    def __init__(self):
        self.count = 0

    def equal(self, label, actual, expected):
        self.count += 1
        if actual != expected:
            raise CheckFailure(label)

    def true(self, label, condition):
        self.count += 1
        if not condition:
            raise CheckFailure(label)


def moment(a, s, k):
    if k == 0:
        return F(1)
    return s * s * a ** k


def covariance(a, s, k, d):
    if d == 0:
        return F(1) - s ** 4 * a ** (2 * k)
    if d < k:
        return s ** 4 * (a ** (2 * d) - a ** (2 * k))
    if d == k:
        return s * s * (1 - s * s) * a ** (2 * k)
    return F(0)


def joint_product(a, s, k, d):
    if d == 0:
        return F(1)
    if d < k:
        return s ** 4 * a ** (2 * d)
    if d == k:
        return s * s * a ** (2 * k)
    return s ** 4 * a ** (2 * k)


def lag_mean_variance(a, s, k, length):
    n = length - k
    numerator = n * covariance(a, s, k, 0)
    numerator += 2 * sum(
        ((n - d) * covariance(a, s, k, d) for d in range(1, n)),
        F(0),
    )
    return numerator / (n * n)


def new_statistics():
    return {
        "mass": 0,
        "paths": 0,
        "time_sums": {k: [0] * (LENGTH - k) for k in DISTANCES},
        "sum_y": {k: 0 for k in DISTANCES},
        "square_sum_y": {k: 0 for k in DISTANCES},
        "joints": {
            (k, d, t): [0, 0, 0, 0]
            for k, ds in DISTANCES.items()
            for d in ds
            for t in range(LENGTH - k - d)
        },
    }


def append_statistics(stats, ys, weight):
    stats["mass"] += weight
    stats["paths"] += 1
    for k, values in ys.items():
        for t, value in enumerate(values):
            stats["time_sums"][k][t] += weight * value
        total = sum(values)
        stats["sum_y"][k] += weight * total
        stats["square_sum_y"][k] += weight * total * total
        for d in DISTANCES[k]:
            for t in range(len(values) - d):
                u, v = values[t], values[t + d]
                index = (2 if u == 1 else 0) + (1 if v == 1 else 0)
                stats["joints"][(k, d, t)][index] += weight


def exact_parameter_space(p, h, checks):
    a, s = 1 - 2 * h, 2 * p - 1
    denominator = h.denominator ** 5 * p.denominator ** 6
    statistics = {z0: new_statistics() for z0 in SIGNS}
    mirror_pairs = 0
    for flips in product(SIGNS, repeat=5):
        negatives = flips.count(-1)
        flip_weight = (
            h.numerator ** negatives
            * (h.denominator - h.numerator) ** (5 - negatives)
        )
        hidden = {}
        for z0 in SIGNS:
            states = [z0]
            for flip in flips:
                states.append(states[-1] * flip)
            hidden[z0] = tuple(states)
        for emissions in product(SIGNS, repeat=6):
            positives = emissions.count(1)
            emission_weight = (
                p.numerator ** positives
                * (p.denominator - p.numerator) ** (6 - positives)
            )
            weight = flip_weight * emission_weight
            observed, products = {}, {}
            for z0 in SIGNS:
                xs = tuple(z * e for z, e in zip(hidden[z0], emissions))
                ys = {
                    k: tuple(xs[t] * xs[t + k] for t in range(LENGTH - k))
                    for k in DISTANCES
                }
                observed[z0], products[z0] = xs, ys
                append_statistics(statistics[z0], ys, weight)
            checks.equal("mirror changes every X sign", observed[-1],
                         tuple(-x for x in observed[1]))
            checks.equal("mirror reuses exactly the same lag products",
                         products[-1], products[1])
            mirror_pairs += 1

    fixed_reports = []
    for z0 in SIGNS:
        stats = statistics[z0]
        checks.equal("fixed initial sign probability mass", stats["mass"],
                     denominator)
        checks.equal("fixed initial sign path count", stats["paths"], 2048)
        lag_reports = {}
        for k, ds in DISTANCES.items():
            n = LENGTH - k
            r = moment(a, s, k)
            for t, total in enumerate(stats["time_sums"][k]):
                checks.equal("each time-origin R_k", F(total, denominator), r)
            mean = F(stats["sum_y"][k], denominator * n)
            second = F(stats["square_sum_y"][k], denominator * n * n)
            variance = second - mean * mean
            checks.equal("exact lag-average expectation", mean, r)
            checks.equal("exact lag-average variance", variance,
                         lag_mean_variance(a, s, k, LENGTH))
            joints = []
            for d in ds:
                j = joint_product(a, s, k, d)
                expected_cells = [
                    (1 + (u + v) * r + u * v * j) / 4
                    for u in SIGNS for v in SIGNS
                ]
                for t in range(n - d):
                    cells = [
                        F(value, denominator)
                        for value in stats["joints"][(k, d, t)]
                    ]
                    checks.equal("full joint probability table", cells,
                                 expected_cells)
                    checks.equal("joint probability normalization",
                                 sum(cells, F(0)), F(1))
                    observed_j = sum(
                        (u * v * cells[i] for i, (u, v)
                         in enumerate(product(SIGNS, repeat=2))),
                        F(0),
                    )
                    checks.equal("joint product and covariance",
                                 observed_j - r * r,
                                 covariance(a, s, k, d))
                joints.append({
                    "distance": d,
                    "all_time_origins_checked": n - d,
                    "cell_order": ["--", "-+", "+-", "++"],
                    "probabilities": [str(x) for x in expected_cells],
                    "joint_product": str(j),
                    "covariance": str(covariance(a, s, k, d)),
                })
            lag_reports[str(k)] = {
                "mean": str(mean),
                "variance_of_length_6_lag_average": str(variance),
                "variance_of_one_Y": str(covariance(a, s, k, 0)),
                "joints": joints,
            }
        fixed_reports.append({
            "initial_sign": z0,
            "paths": stats["paths"],
            "probability_mass": "1",
            "lags": lag_reports,
        })

    r1, r2 = moment(a, s, 1), moment(a, s, 2)
    checks.true("population moment domain", r1 * r1 <= r2 <= r1)
    checks.equal("R_0 is one, including degenerate boundaries",
                 moment(a, s, 0), F(1))
    inverse = {"status": "nonidentifiable_zero_moment_boundary"}
    if a > 0 and s > 0:
        checks.equal("identified a", r2 / r1, a)
        checks.equal("identified s squared", r1 * r1 / r2, s * s)
        inverse = {"status": "identified", "a": str(a),
                   "s_squared": str(s * s)}
    else:
        checks.equal("zero moments on declared nonidentifiable boundary",
                     (r1, r2), (F(0), F(0)))
    for k in DISTANCES:
        n = LENGTH - k
        pooled_mean = F(
            sum(statistics[z]["sum_y"][k] for z in SIGNS),
            2 * denominator * n,
        )
        pooled_second = F(
            sum(statistics[z]["square_sum_y"][k] for z in SIGNS),
            2 * denominator * n * n,
        )
        checks.equal("uniform initial-sign mixture mean",
                     pooled_mean, moment(a, s, k))
        checks.equal("uniform initial-sign mixture variance",
                     pooled_second - pooled_mean * pooled_mean,
                     lag_mean_variance(a, s, k, LENGTH))
    checks.equal("mirror pair count", mirror_pairs, 2048)
    return {
        "p": str(p), "h": str(h), "a": str(a), "s": str(s),
        "paths": sum(x["paths"] for x in fixed_reports),
        "zero_probability_paths_are_included": True,
        "mirror_pairs": mirror_pairs,
        "R1": str(r1), "R2": str(r2),
        "inverse": inverse,
        "fixed_initial_sign_reports": fixed_reports,
    }


def positive_log_series_bounds(x, terms):
    if not (1 <= x <= 2 and terms > 0):
        raise CheckFailure("log-series declared domain")
    v = (x - 1) / (x + 1)
    lower = 2 * sum(
        (v ** (2 * j + 1) / (2 * j + 1) for j in range(terms)), F(0)
    )
    tail_upper = (
        2 * v ** (2 * terms + 1)
        / ((2 * terms + 1) * (1 - v * v))
    )
    return lower, lower + tail_upper


def log400_bounds(checks):
    power, normalized = 0, F(400)
    while normalized >= 2:
        normalized /= 2
        power += 1
    checks.equal("log normalization exponent", power, 8)
    checks.equal("log normalization factor", normalized, F(25, 16))
    checks.equal("normalization identity", normalized * 2 ** power, F(400))
    l2, u2 = positive_log_series_bounds(F(2), 24)
    lx, ux = positive_log_series_bounds(normalized, 24)
    lower, upper = power * l2 + lx, power * u2 + ux
    checks.true("positive strict log enclosure", 0 < lower < upper < 6)
    return lower, upper


def sqrt_up_dyadic(value, bits, checks):
    if value < 0 or bits < 1:
        raise CheckFailure("square-root declared domain")
    scaled_numerator = value.numerator << (2 * bits)
    root = isqrt(scaled_numerator // value.denominator)
    if root * root * value.denominator < scaled_numerator:
        root += 1
    checks.true("dyadic root is an upper bound",
                root * root * value.denominator >= scaled_numerator)
    checks.true("dyadic upper root is the least grid point",
                root == 0
                or (root - 1) ** 2 * value.denominator < scaled_numerator)
    return F(root, 1 << bits)


def decimal_up(value, digits=12):
    scale = 10 ** digits
    integer = (value.numerator * scale + value.denominator - 1) // value.denominator
    return f"{integer // scale}.{integer % scale:0{digits}d}"


def color_design(seed_count, log_upper, checks):
    family_rows = []
    weighted = {}
    expected_per_seed = {1: [32, 31], 2: [21, 21, 20]}
    for family in range(2):
        for k in (1, 2):
            per_seed = [
                len(range(color, 64 - k, k + 1))
                for color in range(k + 1)
            ]
            checks.equal("fixed 64-observation color sizes",
                         per_seed, expected_per_seed[k])
            group_radii = []
            for color, per_seed_count in enumerate(per_seed):
                n = per_seed_count * seed_count
                radius = sqrt_up_dyadic(2 * log_upper / n, 64, checks)
                checks.true("two-sided Hoeffding exponent is conservative",
                            n * radius * radius / 2 >= log_upper)
                group_radii.append(radius)
                family_rows.append({
                    "family": family, "lag": k, "color": color,
                    "products_per_original_seed": per_seed_count,
                    "independent_original_seeds": seed_count,
                    "n": n, "radius": str(radius),
                    "radius_decimal_upper": decimal_up(radius),
                })
            radius = sum(
                (count * eps for count, eps in zip(per_seed, group_radii)),
                F(0),
            ) / sum(per_seed)
            if k in weighted:
                checks.equal("identical fixed design for both families",
                             weighted[k], radius)
            weighted[k] = radius
    checks.equal("two families have ten color groups", len(family_rows), 10)
    checks.equal("fixed global union bound", 10 * F(2, 400), F(1, 20))
    minimums = {1: F(18, 100), 2: F(9, 100)}
    conditional = {}
    for k in (1, 2):
        margin = minimums[k] - 2 * weighted[k]
        conditional[str(k)] = {
            "assumed_true_R_lower_bound": str(minimums[k]),
            "two_radii_less_than_signal": 2 * weighted[k] < minimums[k],
            "guaranteed_hat_R_minus_radius_lower_bound_on_coverage_event":
                str(margin),
        }
    if seed_count == 296:
        checks.true("conditional S296 design has positive R1 lower endpoint",
                    conditional["1"]["two_radii_less_than_signal"])
        checks.true("conditional S296 design has positive R2 lower endpoint",
                    conditional["2"]["two_radii_less_than_signal"])
    return {
        "S_independent_original_seeds_per_family": seed_count,
        "families": 2,
        "global_delta": "1/20",
        "group_rows": family_rows,
        "weighted_lag_radii": {
            str(k): {"exact": str(radius),
                     "decimal_upper": decimal_up(radius)}
            for k, radius in weighted.items()
        },
        "conditional_design_not_an_observed_data_guarantee": conditional,
        "mirrored_trajectories_add_zero_independent_products": True,
        "intergroup_independence_is_not_required": True,
    }


def mixture_a_counterexample(checks):
    values = (F(4, 5), F(1, 5))
    r = {k: sum((a ** k for a in values), F(0)) / 2
         for k in (1, 2, 3, 4)}
    fitted_a, fitted_s2 = r[2] / r[1], r[1] ** 2 / r[2]
    fitted_r3 = fitted_s2 * fitted_a ** 3
    checks.equal("mixture R1/R2/R3",
                 (r[1], r[2], r[3]), (F(1, 2), F(17, 50), F(13, 50)))
    checks.true("mixture passes the two-moment domain",
                r[1] ** 2 <= r[2] <= r[1])
    checks.equal("mixture two-moment fitted parameters",
                 (fitted_a, fitted_s2), (F(17, 25), F(25, 34)))
    checks.equal("fitted first moment", fitted_s2 * fitted_a, r[1])
    checks.equal("fitted second moment", fitted_s2 * fitted_a ** 2, r[2])
    checks.equal("fitted third moment", fitted_r3, F(289, 1250))
    checks.equal("third moment separates this mixture",
                 r[3] - fitted_r3, F(18, 625))
    disjoint_covariances = {}
    for k in (1, 2):
        value = r[2 * k] - r[k] ** 2
        checks.equal("shared per-trajectory A breaks within-color independence",
                     value, F(9, 100))
        disjoint_covariances[str(k)] = str(value)
    return {
        "definition": "Choose A once per trajectory, equiprobably 4/5 or 1/5; "
                      "conditional on A use iid flips of mean A and E=+1.",
        "R1": str(r[1]), "R2": str(r[2]), "R3": str(r[3]),
        "two_moment_fit_a": str(fitted_a),
        "two_moment_fit_s_squared": str(fitted_s2),
        "fitted_R3": str(fitted_r3),
        "R3_difference": str(r[3] - fitted_r3),
        "disjoint_Y_covariance": disjoint_covariances,
        "meaning": "Two moments and their domain do not validate the model; "
                   "the third moment can refute this mixture, but matching "
                   "additional pair moments is not a general model certificate.",
        "additional_enumerated_paths": 0,
    }


def mathematical_report():
    checks = Checks()
    parameters = [exact_parameter_space(p, h, checks) for p, h in PARAMETERS]
    total_paths = sum(x["paths"] for x in parameters)
    checks.equal("total exact probability-space paths", total_paths, 28672)
    lower_log, upper_log = log400_bounds(checks)
    designs = [color_design(s, upper_log, checks) for s in (64, 296)]
    mixture = mixture_a_counterexample(checks)
    return {
        "schema": "hepta.pred_moment_math.result.v1",
        "status": "passed",
        "scope": "Exact finite probability-space enumeration and rational "
                 "bounds under the stated iid binary model; no sampled data.",
        "exact_checks_passed": checks.count,
        "enumerated_paths": total_paths,
        "primitive_flip_emission_pairs": total_paths // 2,
        "random_trajectories": 0,
        "model_calls": 0, "weight_changes": 0, "HIA_calls": 0, "native_calls": 0,
        "parameters": parameters,
        "log400_enclosure": {
            "normalization": "400 = 2^8 * (25/16)",
            "atanh_terms_per_log": 24,
            "lower": str(lower_log), "upper": str(upper_log),
            "upper_decimal": decimal_up(upper_log),
            "no_binary_float_log_or_sqrt_used": True,
        },
        "color_designs": designs,
        "mixture_A": mixture,
        "limits": [
            "All spins are in {-1,+1}; flip and emission innovations are iid, "
            "mutually independent, and share fixed parameters within a family.",
            "R_k=s^2*a^k is for k>=1; R_0=1. The covariance first branch is "
            "0<d<k; the d=0 variance is separate.",
            "Identifiability requires a>0 and s>0. Zero moments are "
            "nonidentifiable; the sign of s is otherwise label-ambiguous.",
            "Ten groups are fixed in advance. Only within-group independence "
            "is claimed. No lag product crosses an original-seed boundary.",
            "The simultaneous bounds do not justify adaptive selection, "
            "unaccounted repeated analyses, or heterogeneous/non-Markov data.",
            "A feasible moment confidence set must be intersected with the "
            "population domain before inversion; a ratio of noisy estimates "
            "is not itself a certified parameter estimate.",
            "S296 positivity is conditional on the explicitly stated true "
            "signal lower bounds and the simultaneous coverage event.",
            "This mathematical qualification is independent of the unresolved "
            "HIA numerical request and provides no native execution evidence.",
        ],
    }


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def write_json_exclusive(path, value):
    payload = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if len(payload) > OUTPUT_LIMIT:
        raise CheckFailure("output JSON exceeds its frozen byte budget")
    with path.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--execute", required=True,
                        help="SHA256 of the exact frozen protocol bytes")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    protocol_bytes = Path(args.protocol).read_bytes()
    if sha256(protocol_bytes) != args.execute:
        raise CheckFailure("protocol SHA256 mismatch")
    protocol = json.loads(protocol_bytes)
    source_bytes = Path(__file__).read_bytes()
    if protocol["source_sha256"] != sha256(source_bytes):
        raise CheckFailure("source SHA256 mismatch")
    if protocol["source_bytes"] != len(source_bytes):
        raise CheckFailure("source byte count mismatch")
    if protocol["execution_spec"] != SPEC:
        raise CheckFailure("execution specification mismatch")
    output = Path(args.out)
    intent = output.with_name(output.name + ".INTENT.json")
    failure = output.with_name(output.name + ".FAILURE.json")
    if any(path.exists() for path in (output, intent, failure)):
        raise CheckFailure("this output identity already has an attempt")
    output.parent.mkdir(parents=True, exist_ok=True)
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    resource.setrlimit(resource.RLIMIT_AS, (536_870_912, 536_870_912))
    started = time.monotonic()
    cpu_started = time.process_time()

    def deadline(_signum, _frame):
        raise BudgetStop("ten-second termination trigger")

    def monitor():
        if time.monotonic() - started >= WALL_SECONDS:
            raise BudgetStop("publication exceeded the ten-second trigger")

    original_handler = signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, WALL_SECONDS)
    try:
        write_json_exclusive(intent, {
            "schema": "hepta.pred_moment_math.intent.v1",
            "protocol_sha256": args.execute,
            "source_sha256": sha256(source_bytes),
            "python_version": sys.version.split()[0],
            "attempt": 1,
            "random_trajectories": 0, "model_calls": 0, "HIA_calls": 0,
        })
        result = mathematical_report()
        result["protocol_sha256"] = args.execute
        result["source_sha256"] = sha256(source_bytes)
        result["python_version"] = sys.version.split()[0]
        result["elapsed_seconds_before_publication"] = time.monotonic() - started
        result["cpu_seconds_before_publication"] = time.process_time() - cpu_started
        monitor()
        write_json_exclusive(output, result)
        monitor()
        print(json.dumps({
            "status": "passed",
            "enumerated_paths": result["enumerated_paths"],
            "exact_checks_passed": result["exact_checks_passed"],
            "protocol_sha256": args.execute,
            "source_sha256": result["source_sha256"],
            "elapsed_seconds_after_result_fsync": time.monotonic() - started,
            "random_trajectories": 0, "model_calls": 0,
            "HIA_calls": 0, "native_calls": 0,
        }, sort_keys=True), flush=True)
        monitor()
        signal.setitimer(signal.ITIMER_REAL, 0)
        return 0
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        diagnostic = {
            "schema": "hepta.pred_moment_math.failure.v1",
            "status": "failed",
            "exception_type": type(error).__name__,
            "message": str(error) if isinstance(error, (CheckFailure, BudgetStop))
                       else "runtime failure; see the original outer receipt",
            "protocol_sha256": args.execute,
            "elapsed_seconds": time.monotonic() - started,
            "random_trajectories": 0, "model_calls": 0,
            "HIA_calls": 0, "native_calls": 0,
        }
        try:
            write_json_exclusive(failure, diagnostic)
        except BaseException:
            pass
        print(json.dumps(diagnostic, sort_keys=True), file=sys.stderr, flush=True)
        return 1
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, original_handler)


if __name__ == "__main__":
    raise SystemExit(main())
