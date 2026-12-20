#!/usr/bin/env python3
"""Exact, predeclared numerical-margin power designs; no model execution."""

import argparse
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, localcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import sys
import time
import traceback

Q = 4096


def require(ok, reason):
    if not ok:
        raise AssertionError(reason)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ceiling(value):
    return (value.numerator + value.denominator - 1) // value.denominator


def log_upper(value):
    require(value > 1, "positive log domain")
    exponent, power = 0, value.denominator
    while power < value.numerator:
        exponent += 1
        power *= 2
    return F(7 * exponent, 10)


def root_sum_at_most(a, b, limit):
    if limit < 0:
        return False
    remainder = limit**2 - a - b
    return remainder >= 0 and remainder**2 >= 4 * a * b


def budgets(upper_alpha, upper_beta, g, margin, paired_error, eta):
    gap = g - margin - 2 * paired_error - eta
    if gap <= 0:
        return gap, None, None
    closed = ceiling(4 * (upper_alpha + upper_beta) / gap**2)
    lo, hi = 0, closed
    while hi - lo > 1:
        middle = (lo + hi) // 2
        if root_sum_at_most(2 * upper_alpha / middle, 2 * upper_beta / middle, gap):
            hi = middle
        else:
            lo = middle
    require(
        root_sum_at_most(2 * upper_alpha / hi, 2 * upper_beta / hi, gap),
        "integer feasible budget",
    )
    require(
        hi == 1
        or not root_sum_at_most(
            2 * upper_alpha / (hi - 1), 2 * upper_beta / (hi - 1), gap
        ),
        "least integer radius budget",
    )
    return gap, hi, closed


def cutoff(n, amplitude, paired_error, margin, eta, upper_alpha):
    radius_squared = 2 * upper_alpha / n

    def accepted(positives):
        mean = amplitude * F(2 * positives - n, n)
        room = -margin - paired_error - eta - mean
        return room >= 0 and room**2 >= radius_squared

    lo, hi = -1, n + 1
    while hi - lo > 1:
        middle = (lo + hi) // 2
        if accepted(middle):
            lo = middle
        else:
            hi = middle
    require(
        (lo == -1 or accepted(lo)) and (lo == n or not accepted(lo + 1)),
        "exact gate cutoff",
    )
    return lo, radius_squared


def cdf(n, maximum, probability):
    a, b = probability.numerator, probability.denominator
    require(0 < a < b and -1 <= maximum <= n, "binomial parameters")
    term, total = (b - a) ** n, 0
    for k in range(maximum + 1):
        total += term
        if k < maximum:
            term, remainder = divmod(term * (n - k) * a, (k + 1) * (b - a))
            require(remainder == 0, "integer CDF recurrence")
    return F(total, b**n)


def outward(value):
    answer = []
    for direction in (ROUND_FLOOR, ROUND_CEILING):
        with localcontext() as ctx:
            ctx.prec, ctx.rounding = 20, direction
            answer.append(str(Decimal(value.numerator) / Decimal(value.denominator)))
    return answer


def artifact_norm(path, expected):
    raw = path.read_bytes()
    require(sha(path) == expected and len(raw) >= 24, "frozen artifact")
    magic, version, n, h, bits, scale, count = struct.unpack("<8sHHHHII", raw[:24])
    require(magic == b"HMCELL3\0" and version == 1 and scale == Q, "artifact profile")
    require(1 <= n <= 512 and 1 <= h <= 1024 and 1 <= bits <= 32, "artifact shape")
    require(
        count == (n + 1) * h + (h + 1) * bits and len(raw) == 24 + 2 * count,
        "artifact length",
    )
    weights = struct.unpack("<" + "h" * count, raw[24:])
    first_norms = [
        sum((F(abs(weights[i * h + j]), Q) for i in range(n)), F(0)) for j in range(h)
    ]
    second = (n + 1) * h
    answer = {
        "sha256": expected,
        "shape": [n, h, bits],
        "model_trained_or_executed": False,
    }
    for mode in ("q12", "q24"):
        hidden = [
            F(1, 2 * Q) if mode == "q12" else min(F(2), (1 + norm) / (2 * Q))
            for norm in first_norms
        ]
        raw_bounds = [
            sum(
                (
                    F(abs(weights[second + j * bits + k]), Q) * hidden[j]
                    for j in range(h)
                ),
                F(0),
            )
            for k in range(bits)
        ]
        normalized = (
            sum((min(F(9), min(F(16), error)) / 9 for error in raw_bounds), F(0)) / bits
        )
        answer[mode] = {
            "raw_logit_upper": [str(v) for v in raw_bounds],
            "normalized_loss_upper": str(normalized),
        }
    return answer


def fixture(paired_error, g):
    require(0 <= paired_error < 1, "paired uncertainty domain")
    amplitude = 1 - paired_error
    power_p = (1 - g) / (2 * amplitude)
    null_p = (1 - 2 * paired_error) / (2 * amplitude)
    require(0 < power_p < 1 and 0 < null_p < 1, "fixed probability domain")
    for difference in (-amplitude, amplitude):
        old, new = (1 - difference) / 2, (1 + difference) / 2
        for direction in (-1, 1):
            target_old = old - direction * paired_error / 2
            target_new = new + direction * paired_error / 2
            require(
                all(0 <= value <= 1 for value in (old, new, target_old, target_new)),
                "both implementations have bounded losses",
            )
            require(
                abs(target_old - old) == abs(target_new - new) == paired_error / 2,
                "two endpoint deviations",
            )
            require(
                target_new - target_old == difference + direction * paired_error,
                "paired transfer",
            )
    require(
        (2 * power_p - 1) * amplitude - paired_error == -g, "true target improvement"
    )
    require((2 * null_p - 1) * amplitude + paired_error == 0, "true target null")
    return amplitude, power_p, null_p


def calculate(plan, evidence, exact_stream):
    alpha, beta = F(plan["alpha_total"]), F(plan["beta"])
    g, margin, eta = (
        F(plan["target_improvement_g"]),
        F(plan["margin_m"]),
        F(plan["evaluation_upper_slack_eta"]),
    )
    sample_cost = F(plan["paired_sample_cost"])
    require(
        F(plan["score_bound_B"]) == 1 and eta == margin == 0,
        "predeclared exact fixture",
    )
    require(
        0 < alpha < 1 and 0 < beta < 1 and g > 0 and sample_cost > 0,
        "risk, effect and cost design",
    )
    norms = {
        name: artifact_norm(evidence / "inputs/artifacts" / name, info["sha256"])
        for name, info in plan["artifacts"].items()
    }
    rows, probabilities = [], {}

    def exact_probability(n, maximum, probability):
        key = (n, maximum, probability)
        if key not in probabilities:
            value = cdf(n, maximum, probability)
            identity = hashlib.sha256(
                f"{n}:{maximum}:{probability}".encode()
            ).hexdigest()
            exact_stream.write(
                json.dumps(
                    {
                        "id": identity,
                        "n": n,
                        "maximum_positive_outcomes": maximum,
                        "positive_probability": str(probability),
                        "numerator_hex": hex(value.numerator),
                        "denominator_hex": hex(value.denominator),
                    },
                    sort_keys=True,
                )
                + "\n"
            )
            exact_stream.flush()
            probabilities[key] = (identity, value)
        return probabilities[key]

    for case in plan["cases"]:
        paired = F(case["expected_paired_E"])
        if case["family"] is not None:
            bound = F(0)
            for name in plan["family_files"][case["family"]].values():
                if case["reference"] != "deployment":
                    bound += F(norms[name][case["reference"]]["normalized_loss_upper"])
            require(bound == paired, "artifact-derived paired bound")
        amplitude, power_p, null_p = fixture(paired, g)
        for round_number in plan["rounds"]:
            require(type(round_number) is int and round_number >= 1, "round")
            allocation = alpha / (round_number * (round_number + 1))
            ua, ub = log_upper(1 / allocation), log_upper(1 / beta)
            legacy_n = ceiling(4 * (ua + ub) / (g - margin) ** 2)
            gap, minimum, closed = budgets(ua, ub, g, margin, paired, eta)

            def measure(n):
                maximum, radius_squared = cutoff(n, amplitude, paired, margin, eta, ua)
                power_id, power = exact_probability(n, maximum, power_p)
                null_id, null = exact_probability(n, maximum, null_p)
                guarantee = root_sum_at_most(2 * ua / n, 2 * ub / n, gap)
                require(null <= allocation, "exact target-null safety")
                if guarantee:
                    require(power >= 1 - beta, "exact target-power guarantee")
                return {
                    "n": n,
                    "maximum_positive_outcomes": maximum,
                    "radius_squared": str(radius_squared),
                    "radius_power_condition": guarantee,
                    "exact_power_at_least_95_percent": power >= 1 - beta,
                    "power_interval": outward(power),
                    "power_exact_id": power_id,
                    "null_interval": outward(null),
                    "null_exact_id": null_id,
                    "target_null_at_most_alpha": True,
                }

            old = measure(legacy_n)
            revised = measure(max(legacy_n, minimum)) if minimum is not None else None
            if gap == 0:
                require(power_p == null_p, "indistinguishable boundary worlds")
                require(
                    old["power_exact_id"] == old["null_exact_id"],
                    "boundary power equals null acceptance",
                )
            rows.append(
                {
                    "type": "design_case",
                    "case": case["name"],
                    "round": round_number,
                    "paired_E": str(paired),
                    "target_g": str(g),
                    "amplitude_s": str(amplitude),
                    "power_positive_probability": str(power_p),
                    "null_positive_probability": str(null_p),
                    "alpha": str(allocation),
                    "gap_g_minus_2E_minus_eta": str(gap),
                    "least_integer_for_radius_condition": minimum,
                    "closed_sufficient_n": closed,
                    "legacy": old,
                    "revised": revised,
                    "legacy_paired_cost": str(sample_cost * legacy_n),
                    "revised_paired_cost": str(sample_cost * revised["n"])
                    if revised
                    else None,
                    "paired_episode_cost_ratio": str(F(revised["n"], legacy_n))
                    if revised
                    else None,
                    "actual_hepta_power_claim": False,
                }
            )
    return norms, rows, len(probabilities)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--exact-result", type=Path, required=True)
    args = parser.parse_args()
    require(
        not args.result.exists() and not args.exact_result.exists(),
        "retain earlier attempts",
    )
    start, wall, cpu = (
        datetime.now(timezone.utc).isoformat(),
        time.perf_counter(),
        time.process_time(),
    )
    summary = {
        "schema": "hepta.hia-gate-numeric-power.v1",
        "started_utc": start,
        "passed": False,
        "failures": [],
        "checker_sha256": sha(__file__),
        "freeze_sha256": sha(args.evidence / "freeze-v1.json"),
        "model_execution_or_training": False,
        "native_calls": 0,
        "confirmation_data_read": False,
        "actual_hepta_power_estimate": False,
        "evaluation_upper_slack_eta": "0",
        "all_decisions_exact_rational": True,
    }
    norms, rows = {}, []
    try:
        frozen = json.loads((args.evidence / "freeze-v1.json").read_text())
        for name, expected in frozen["files"].items():
            require(
                sha(Path(frozen["workspace"]) / name) == expected,
                "frozen input drift: " + name,
            )
        plan = json.loads((args.evidence / "plan-v1.json").read_text())
        with args.exact_result.open("x") as stream:
            norms, rows, probability_count = calculate(plan, args.evidence, stream)
        for name, expected in frozen["files"].items():
            require(
                sha(Path(frozen["workspace"]) / name) == expected,
                "post-run input drift: " + name,
            )
        summary.update(
            passed=True,
            cases=len(rows),
            exact_probability_records=probability_count,
            exact_probabilities_sha256=sha(args.exact_result),
        )
    except Exception:
        summary["failures"].append(traceback.format_exc())
    summary.update(
        finished_utc=datetime.now(timezone.utc).isoformat(),
        wall_seconds=time.perf_counter() - wall,
        process_cpu_seconds=time.process_time() - cpu,
    )
    with args.result.open("x") as stream:
        for row in [summary, {"type": "artifact_norms", "artifacts": norms}, *rows]:
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(summary, sort_keys=True, allow_nan=False), flush=True)
    for row in rows:
        print(
            json.dumps(
                {
                    k: v
                    for k, v in row.items()
                    if k
                    in (
                        "case",
                        "round",
                        "paired_E",
                        "least_integer_for_radius_condition",
                        "paired_episode_cost_ratio",
                        "legacy",
                        "revised",
                    )
                },
                sort_keys=True,
            ),
            flush=True,
        )
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
