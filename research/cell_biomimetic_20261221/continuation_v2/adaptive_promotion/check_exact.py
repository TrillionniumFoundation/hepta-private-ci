"""Frozen finite probability checks: no RNG, model, training or native calls."""

import argparse
from decimal import Decimal, localcontext
from fractions import Fraction as F
import gzip
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import sys
import time

from exact_gate import allocation, encode, log_interval, lower_gate, probability

HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def exact_null_tail(n, alpha):
    admitted, total = [], 0
    for positives in range(n + 1):
        scores = (1,) * positives + (-1,) * (n - positives)
        decision = lower_gate(scores, bound_q=1, threshold_q=0,
                              expected_count=n, alpha=alpha)
        if decision["passed"]:
            admitted.append(positives)
            total += math.comb(n, positives)
    return F(total, 1 << n), admitted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    files = ("ADAPTIVE_PROMOTION_ZH.md", "exact_gate.py", "check_exact.py")
    source = {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in files}
    trace = []
    # Decimal is an independent numerical cross-check, not the interval proof.
    # High precision resolves even the narrow interval near 1 + 1e-20.
    arguments = (F(1), F(2), F(3, 2), F(41, 40), F(2**63 - 1), F(10**12, 3),
                 F(2**160 + 1, 2**31 - 1), F(1) + F(1, 10**20))
    for value in arguments:
        low, high = log_interval(value)
        require(low <= high and high - low < F(1, 10**27), "tight rational interval")
        with localcontext() as context:
            context.prec = 1600
            observed = (Decimal(value.numerator) / Decimal(value.denominator)).ln()
            lo = Decimal(low.numerator) / Decimal(low.denominator)
            hi = Decimal(high.numerator) / Decimal(high.denominator)
            require(lo <= observed <= hi, "independent Decimal ln is in enclosure")
        trace.append(dict(kind="log_interval", argument=value, low=low, high=high))
    delta = F(1, 20)
    for horizon in (1, 2, 7, 64, 1000):
        spent = sum(allocation(delta, j, (F(1, 4), F(3, 4)))[g]
                    for j in range(1, horizon + 1) for g in (0, 1))
        require(spent == delta * F(horizon, horizon + 1), "telescoping global budget")
        trace.append(dict(kind="allocation", horizon=horizon, spent=spent))
    cases = 0
    for n, delta, attempt, weight in itertools.product((8, 16, 32, 64, 128),
                                                       (F(1, 10), F(1, 20), F(1, 100)),
                                                       (1, 2, 3, 7, 31), (F(1), F(1, 4))):
        alpha = allocation(delta, attempt, (weight,))[0]
        tail, admitted = exact_null_tail(n, alpha)
        require(tail <= alpha, "exact finite null tail respects assigned budget")
        trace.append(dict(kind="binomial_null", n=n, delta=delta, attempt=attempt,
                          weight=weight, alpha=alpha, exact_tail=tail,
                          first_admitted_positive_count=admitted[0] if admitted else None))
        cases += 1
    require(cases == 150, "full frozen grid")
    tail, admitted = exact_null_tail(16, F(1, 20))
    require(tail == F(697, 65536) and admitted == [13, 14, 15, 16], "fixed-n null tail")
    repeated = 1 - (1 - tail) ** 8
    allocated_tails = [exact_null_tail(16, allocation(F(1, 20), j, (F(1),))[0])[0]
                       for j in range(1, 9)]
    allocated_any = 1 - math.prod(1 - p for p in allocated_tails)
    require(repeated > F(1, 20) and allocated_any <= sum(allocated_tails) <= F(1, 20),
            "resetting local alpha defeats the intended global error rate")
    trace.append(dict(kind="eight_independent_attempts", repeated_fixed_alpha=repeated,
                      allocated_any=allocated_any, allocated_tails=allocated_tails))
    selected = 0
    for labels in itertools.product((-1, 1), repeat=8):
        # Intentionally invalid: choose the exact label pattern after reading
        # confirmation labels. Independent future fair labels still give mean
        # signed accuracy zero on the same eight contexts.
        prediction = labels
        score = tuple(a * b for a, b in zip(prediction, labels, strict=True))
        decision = lower_gate(score, bound_q=1, threshold_q=0,
                              expected_count=8, alpha=F(1, 20))
        require(decision["passed"], "post-selection accepts every label pattern")
        selected += 1
    require(selected == 256, "all label patterns")
    trace.append(dict(kind="post_selection_counterexample", label_patterns=selected,
                      false_pass_probability=F(1), future_mean=F(0),
                      violated_condition="candidate fixed before confirmation labels"))
    normal = dict(bound_q=1, threshold_q=0, expected_count=8, alpha=F(1, 20))
    bad = [((True,) * 8, {}), ((1,) * 7, {}), ((2,) * 8, {}),
           ((1,) * 8, {"expected_count": True}), ((1,) * 8, {"bound_q": 0}),
           ((1,) * 8, {"threshold_q": 2}), ((1,) * 8, {"alpha": 0.05}), ([1] * 8, {})]
    refusals = 0
    for scores, changes in bad:
        try:
            lower_gate(scores, **dict(normal, **changes))
        except ValueError:
            refusals += 1
        else:
            raise AssertionError("invalid batch accepted")
    for scores in ((0,) * 64, (-1,) * 64):
        require(not lower_gate(scores, bound_q=1, threshold_q=0, expected_count=64,
                               alpha=F(1, 20))["passed"], "nonpositive gap cannot pass")
    for params in ((1, 0), (0, 10), (10, 10), (True, 10)):
        try:
            probability(*params, "delta")
        except ValueError:
            refusals += 1
        else:
            raise AssertionError("improper probability accepted")
    for weights in ((F(3, 4), F(3, 4)), (F(0),), (0.5,), ()):
        try:
            allocation(F(1, 20), 1, weights)
        except ValueError:
            refusals += 1
        else:
            raise AssertionError("invalid metric weights accepted")
    require(refusals == 16, "all malformed cases")
    require(source == {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
                       for name in files}, "executed source unchanged")
    raw = (json.dumps(encode(trace), sort_keys=True, separators=(",", ":")) + "\n").encode()
    with (args.output / "TRACE.json.gz").open("xb") as target:
        with gzip.GzipFile(fileobj=target, mode="wb", mtime=0, filename="") as compressed:
            compressed.write(raw)
    result = dict(schema="hepta.adaptive-promotion.finite-exact-checks.v1", status="PASS",
                  source_sha256=source, log_enclosures=len(arguments), allocation_horizons=5,
                  binomial_null_cases=cases, post_selection_patterns=selected,
                  malformed_refusals=refusals, trace_rows=len(trace),
                  fixed_alpha_eight_attempt_false_probability=repeated,
                  allocated_eight_attempt_false_probability=allocated_any,
                  new_fits=0, new_rng_draws=0, native_calls=0, model_calls=0,
                  python=sys.version.split()[0], platform=platform.platform(),
                  wall_ns=time.perf_counter_ns() - started,
                  process_cpu_ns=time.process_time_ns() - cpu,
                  trace_sha256=hashlib.sha256((args.output / "TRACE.json.gz").read_bytes()).hexdigest(),
                  scope="constructed finite probability checks; no real task sampling or activation")
    (args.output / "RESULT.json").write_text(json.dumps(encode(result), indent=2) + "\n")
    print(json.dumps(encode(result), sort_keys=True))


if __name__ == "__main__":
    main()
