"""Generate a bounded exact-rational Reset parameter certificate.

All acceptance arithmetic is Fraction. Float is used only to serialize an
F32 candidate, display summaries, and measure runtime. Every candidate is
converted back from its actual four bytes before its objective is bounded.
"""

import argparse
from fractions import Fraction as F
import hashlib
import heapq
import json
import os
from pathlib import Path
import struct
import time


PROFILE = "hepta.reset-linear-reward.scalar-envelope.v1"
LOW, HIGH, BASE = F(1, 4), F(3), F(1, 2)
EPSILON, FEE = F(1, 100000000), F(1, 100)
ORDER, MAX_SPLITS, WORK_SECONDS = 32, 4096, 30
CONTRACT = {
    "drift": ["-1", "2"], "sigma": ["1", "1"], "discount": ["1", "1"],
    "running_reward": "x", "reset_cost_constant": ["1", "20"],
    "reset_cost_quadratic": ["1", "4"], "reset_delay": ["0", "1"],
    "domain": [["1", "4"], ["3", "1"]], "baseline": ["1", "2"],
    "prior": [{"x": ["1", "4"], "mass": ["1", "2"]},
              {"x": ["3", "4"], "mass": ["1", "2"]}],
    "edit_fee": ["1", "100"], "units": "declared_unitless_fixture_utility",
    "real_model_or_market_law_authenticated": False,
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def record(value):
    return [str(value.numerator), str(value.denominator)]


def exponential(x):
    require(F(0) <= x <= HIGH, "fixed nonnegative exponential domain")
    term = total = F(1)
    for k in range(1, ORDER + 1):
        term *= x / k
        total += term
    next_term = term * x / (ORDER + 1)
    upper = total + next_term / (1 - x / (ORDER + 2))
    return F(1) / upper, F(1) / total


def mul(a, b):
    values = [x * y for x in a for y in b]
    return min(values), max(values)


def sub(a, b):
    return a[0] - b[1], a[1] - b[0]


def divide(a, b):
    require(b[0] > 0, "strictly positive denominator interval")
    return mul(a, (F(1) / b[1], F(1) / b[0]))


def numerator(r):
    return r - F(1, 20) - r * r / 4


def point(r):
    require(LOW <= r <= HIGH, "admitted exact parameter")
    e = exponential(r)
    n = numerator(r)
    return divide((n, n), (1 - e[1], 1 - e[0]))


def leaf(l, u):
    require(LOW <= l < u <= HIGH, "strict admitted interval")
    el, eu = exponential(l), exponential(u)
    e = eu[0], el[1]
    d = 1 - e[1], 1 - e[0]
    extrema = [numerator(l), numerator(u)]
    if l <= 2 <= u:
        extrema.append(numerator(F(2)))
    n = min(numerator(l), numerator(u)), max(extrema)
    derivative_numerator = sub(mul((1 - u / 2, 1 - l / 2), d), mul(n, e))
    if derivative_numerator[0] >= 0:
        return point(u)[1], "increasing"
    if derivative_numerator[1] <= 0:
        return point(l)[1], "decreasing"
    return divide(n, d)[1], "interval"


def as_f32(r):
    raw = struct.pack("<f", float(r))
    actual = F.from_float(struct.unpack("<f", raw)[0])
    require(LOW <= actual <= HIGH, "serialized parameter domain")
    return actual, raw


def exclusive(path, raw):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def generate():
    start, cpu_start = time.perf_counter(), time.process_time()
    candidates = {}

    def consider(r):
        actual, raw = as_f32(r)
        if actual not in candidates:
            candidates[actual] = (point(actual), raw)
        return actual

    for r in (LOW, BASE, (LOW + HIGH) / 2, HIGH):
        consider(r)
    best = max(candidates, key=lambda r: (candidates[r][0][0], -r))
    upper, kind = leaf(LOW, HIGH)
    queue = [(-upper, 0, LOW, HIGH, kind)]
    serial = 0
    splits = 0
    while -queue[0][0] - candidates[best][0][0] > EPSILON:
        require(time.perf_counter() - start < WORK_SECONDS, "whole optimization work deadline")
        require(splits < MAX_SPLITS, "fixed maximum partition splits")
        _, _, l, u, _ = heapq.heappop(queue)
        middle = (l + u) / 2
        current = consider(middle)
        if candidates[current][0][0] > candidates[best][0][0]:
            best = current
        for left, right in ((l, middle), (middle, u)):
            ub, label = leaf(left, right)
            serial += 1
            heapq.heappush(queue, (-ub, serial, left, right, label))
        splits += 1

    partition = sorted(queue, key=lambda row: row[2])
    best_band, best_bytes = candidates[best]
    base_band, base_bytes = point(BASE), as_f32(BASE)[1]
    gain = sub(best_band, base_band)
    e1, e3 = exponential(F(1, 4)), exponential(F(3, 4))
    belief = (e1[0] + e3[0]) / 2, (e1[1] + e3[1]) / 2
    gross = mul(belief, gain)
    net = gross[0] - FEE, gross[1] - FEE
    global_upper = -queue[0][0]
    require(gain[0] > 0 and net[0] > 0, "fixture gross/net improvement is an observed gate")
    cert = {
        "schema": "hepta.reset-scalar-global-gap.certificate.v1",
        "profile": PROFILE,
        "contract": CONTRACT,
        "domain": [record(LOW), record(HIGH)],
        "taylor_order": ORDER,
        "epsilon": record(EPSILON),
        "candidate": {"r": record(best), "f32_le_hex": best_bytes.hex(),
                      "sha256": hashlib.sha256(best_bytes).hexdigest(),
                      "objective_band": list(map(record, best_band))},
        "baseline": {"r": record(BASE), "f32_le_hex": base_bytes.hex(),
                     "sha256": hashlib.sha256(base_bytes).hexdigest(),
                     "objective_band": list(map(record, base_band))},
        "leaves": [{"left": record(l), "right": record(u), "bound_kind": k,
                    "upper": record(-negative)} for negative, _, l, u, k in partition],
        "global_upper": record(global_upper),
        "global_gap_upper": record(global_upper - best_band[0]),
        "belief_h_band": list(map(record, belief)),
        "gross_value_gain_band": list(map(record, gross)),
        "assumed_edit_fee": record(FEE),
        "fixture_net_gain_band": list(map(record, net)),
        "all_state_gross_improvement": True,
        "all_unbounded_states_net_improvement_with_positive_fee": False,
        "fixture_cost_units": "declared_unitless_utility_not_measured_USD",
        "production_cost_priced": False,
        "production_adoption_eligible": False,
        "source_semantics_authenticated_by_this_arithmetic": False,
        "model_forward": 0, "backward": 0, "gradient_steps": 0,
        "statistics": {"partition_splits": splits, "leaves": len(partition),
                       "distinct_f32_candidates": len(candidates),
                       "wall_seconds_before_publication": time.perf_counter() - start,
                       "cpu_seconds_before_publication": time.process_time() - cpu_start},
    }
    return cert, best_bytes, base_bytes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    plan_raw = Path(args.plan).read_bytes()
    require(hashlib.sha256(plan_raw).hexdigest() == args.plan_sha256, "prospective plan digest")
    plan = json.loads(plan_raw)
    require(plan["profile"] == PROFILE and plan["contract"] == CONTRACT
            and plan["epsilon"] == record(EPSILON) and plan["taylor_order"] == ORDER
            and plan["maximum_splits"] == MAX_SPLITS and plan["work_seconds"] == WORK_SECONDS,
            "fixed plan interface")
    require(type(plan["sources"]) is list and len(plan["sources"]) == 2
            and {row["path"] for row in plan["sources"]} == {"generate.py", "THEOREM.md"},
            "exact two frozen source files")
    source_root = Path(__file__).resolve().parent
    for row in plan["sources"]:
        raw = (source_root / row["path"]).read_bytes()
        require(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"],
                "prospective source identity")
    output = Path(args.output)
    output.mkdir(mode=0o700, exist_ok=False)
    cert, candidate, baseline = generate()
    for row in plan["sources"]:
        raw = (source_root / row["path"]).read_bytes()
        require(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"],
                "unchanged source after arithmetic")
    cert["plan_sha256"] = args.plan_sha256
    cert["sources_unchanged"] = True
    exclusive(output / "baseline.f32", baseline)
    exclusive(output / "candidate.f32", candidate)
    raw = (json.dumps(cert, indent=2, allow_nan=False) + "\n").encode()
    require(len(raw) <= 4 * 1024 * 1024, "fixed certificate output cap")
    exclusive(output / "CERTIFICATE.json", raw)
    print(json.dumps({"passed": True, "certificate_bytes": len(raw),
                      "certificate_sha256": hashlib.sha256(raw).hexdigest(),
                      "candidate_r_display": float(F(*map(int, cert["candidate"]["r"]))),
                      "global_gap_upper_display": float(F(*map(int, cert["global_gap_upper"]))),
                      "fixture_net_gain_lower_display": float(F(*map(int, cert["fixture_net_gain_band"][0]))),
                      "statistics": cert["statistics"]}, allow_nan=False))


if __name__ == "__main__":
    main()
