"""Finite integer correctness of a five-action randomized 16-ticket interface.
No entropy, model, optimizer, network or child process is called.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import sys
import time
from fractions import Fraction as F

START = time.monotonic()
CHECKS = 0
WORD_CASES = 0
WEIGHT_CASES = 0


def need(ok, reason):
    global CHECKS
    CHECKS += 1
    if time.monotonic() - START > 12 or time.process_time() > 10:
        raise RuntimeError("fixed_work_budget")
    if not ok:
        raise AssertionError(reason)


def compositions(n, parts=5):
    if parts == 1:
        yield (n,)
    else:
        for first in range(n + 1):
            for suffix in compositions(n - first, parts - 1):
                yield (first,) + suffix


def counts(weights, u, b):
    n = 1 << b
    need(len(weights) == 5 and sum(weights) == n and min(weights) >= 0
         and 0 <= u < n and 0 <= b <= 60, "integer_domain")
    before = total = 0
    result = []
    for weight in weights:
        total += weight
        numerator = 11 * total + u
        need(numerator < 1 << 64, "no_u64_overflow")
        after = numerator >> b
        result.append(1 + after - before)
        before = after
    need(sum(result) == 16 and min(result) >= 1 and max(result) <= 12, "legal_16_tickets")
    return result


def select(row, ticket):
    cumulative = 0
    for action, value in enumerate(row):
        cumulative += value
        if ticket < cumulative:
            return action
    raise AssertionError("ticket_not_consumed")


def interval_mass(weights, b):
    n = 1 << b
    cumulative = 0
    cuts = {0, n}
    for w in weights:
        cumulative += w
        remainder = (11 * cumulative) % n
        if remainder:
            cuts.add(n - remainder)
    cuts = sorted(cuts)
    mass = [0] * 5
    for left, right in zip(cuts, cuts[1:]):
        row = counts(weights, left, b)
        need(row == counts(weights, right - 1, b), "constant_complete_integer_interval")
        for i in range(5):
            mass[i] += (right - left) * row[i]
    need(mass == [n + 11 * w for w in weights]
         and sum(mass) == 16 * n, "exact_all_word_marginal_by_intervals")
    return mass, cuts


def project(probabilities, n):
    quota = [n * p for p in probabilities]
    base = [q.numerator // q.denominator for q in quota]
    k = n - sum(base)
    order = sorted(range(5), key=lambda j: (-(quota[j] - base[j]), j))
    result = list(base)
    for j in order[:k]:
        result[j] += 1
    need(sum(result) == n and min(result) >= 0, "largest_remainder_projection")
    distance = sum(abs(probabilities[j] - F(result[j], n)) for j in range(5)) / 2
    need(distance <= F(k * (5 - k), 5 * n) <= F(6, 5 * n), "TV_bound")
    return distance


def main():
    global WORD_CASES, WEIGHT_CASES
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.alarm(15)
    for kind, soft, hard in ((resource.RLIMIT_CPU, 11, 12),
                             (resource.RLIMIT_AS, 256 << 20, 256 << 20),
                             (resource.RLIMIT_FSIZE, 1 << 20, 1 << 20),
                             (resource.RLIMIT_NOFILE, 32, 32),
                             (resource.RLIMIT_CORE, 0, 0)):
        old_soft, old_hard = resource.getrlimit(kind)
        hard = hard if old_hard == resource.RLIM_INFINITY else min(hard, old_hard)
        soft = min(soft, hard) if old_soft == resource.RLIM_INFINITY else min(soft, old_soft, hard)
        resource.setrlimit(kind, (soft, hard))
    rows = []
    for b in range(4):
        n = 1 << b
        before_weights, before_words = WEIGHT_CASES, WORD_CASES
        for weights in compositions(n):
            WEIGHT_CASES += 1
            frequencies = [0] * 5
            for x in range(16 * n):
                WORD_CASES += 1
                row = counts(weights, x >> 4, b)
                frequencies[select(row, x & 15)] += 1
            need(frequencies == [n + 11 * w for w in weights], "exhaustive_ticket_marginal")
            mass, cuts = interval_mass(weights, b)
            need(mass == frequencies, "interval_and_enumeration_independent_agreement")
        rows.append({"B": b, "N": n, "weight_vectors": WEIGHT_CASES - before_weights,
                     "all_input_words": WORD_CASES - before_words})
    need(WEIGHT_CASES == 585 and WORD_CASES == 68400, "complete_frozen_small_menu")
    n = 1 << 60
    uniform = tuple(n // 5 + (i < n % 5) for i in range(5))
    examples = ((n, 0, 0, 0, 0), (0, n, 0, 0, 0), uniform,
                (1, 2, 3, 4, n - 10), (n // 2, n // 2, 0, 0, 0), (1, n - 1, 0, 0, 0))
    big_rows = []
    for weights in examples:
        mass, cuts = interval_mass(weights, 60)
        big_rows.append({"weights": list(weights), "complete_U_interval_boundaries": cuts,
                         "action_word_counts": mass, "denominator": 1 << 64,
                         "full_u64_enumeration_performed": False})
    maximum, projection_cases = F(0), 0
    for numerator in compositions(7):
        p = [F(v, 7) for v in numerator]
        for b in range(5):
            projection_cases += 1
            maximum = max(maximum, project(p, 1 << b))
    need(projection_cases == 1650, "complete_projection_menu")
    m0, m1 = F(6, 16), F(7, 16)
    average = (m0 + m1) / 2
    persistent_joint = (m0 * m0 + m1 * m1) / 2
    independent_joint = average ** 2
    need(average == F(13, 32) and persistent_joint == F(85, 512)
         and independent_joint == F(169, 1024)
         and persistent_joint - independent_joint == F(1, 1024), "persistent_seed_counterexample")
    conditional_mv = sum(m - F(1, 4) * m * (1 - m) for m in (m0, m1)) / 2
    marginal_mv = average - F(1, 4) * average * (1 - average)
    need(conditional_mv - marginal_mv == F(1, 4096), "information_timing_counterexample")
    delta = F(33, 40 * (1 << 60))
    source = Path(__file__).read_bytes()
    result = {"schema": "hepta.randomized-16-ticket.correctness.v1", "complete": True,
              "small_complete_enumerations": rows, "large_complete_interval_integrals": big_rows,
              "projection_cases": projection_cases, "max_observed_projection_TV": str(maximum),
              "persistent_seed_joint_difference": "1/1024", "information_timing_difference": "1/4096",
              "law_error_bound": str(delta), "law_error_bound_float": float(delta),
              "H2_value_error_bounds": {"mean": str(2 * delta),
                  "recursive_mean_variance": str(F(5, 2) * delta),
                  "implicit": str(F(170, 81) * delta), "physical_quality": str(2 * delta)},
              "source_sha256": hashlib.sha256(source).hexdigest(), "source_bytes": len(source),
              "python": sys.version, "checks": CHECKS,
              "cpu_seconds": time.process_time(), "wall_seconds": time.monotonic() - START,
              "new_entropy_model_optimizer_remote_calls": 0, "HIA_actual_execution": False,
              "random_source_law_verified": False, "adopted": False}
    body = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    output = Path(__file__).with_name("RESULT.json")
    with output.open("xb") as handle:
        need(handle.write(body) == len(body), "whole_result_write")
    need(output.read_bytes() == body, "whole_result_readback")
    signal.alarm(0)
    print(json.dumps({"complete": True, "checks": CHECKS, "bytes": len(body),
                      "sha256": hashlib.sha256(body).hexdigest(),
                      "cpu_seconds": time.process_time(), "wall_seconds": time.monotonic() - START}))


if __name__ == "__main__":
    main()
