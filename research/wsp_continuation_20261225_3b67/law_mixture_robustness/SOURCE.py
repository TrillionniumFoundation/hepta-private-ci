"""Exact algebra for a whole-episode mixture of two already exposed laws.

Reads saved rational geometry only. No PMF/model/LP/DP/native/sampling/adoption.
"""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path
import resource
import signal
import struct
import time

HERE = Path(__file__).resolve().parent


def need(value, message):
    if not value:
        raise AssertionError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def identity(value):
    left, right = abs(value.numerator), value.denominator
    a = left.to_bytes(max(1, (left.bit_length() + 7) // 8), "big")
    b = right.to_bytes(max(1, (right.bit_length() + 7) // 8), "big")
    return sha256(struct.pack(">BII", int(value < 0), len(a), len(b)) + a + b).hexdigest()


def q64(value):
    n, d = value.numerator * (1 << 64), value.denominator
    return [n // d, -((-n) // d)]


def record(value):
    return {"fraction": str(value), "Q64": q64(value), "sha256": identity(value), "display_only": float(value)}


def main(args):
    start, cpu = time.monotonic(), time.process_time()
    protocol_raw = args.protocol.read_bytes()
    protocol = json.loads(protocol_raw)
    need(pin(Path(__file__).read_bytes()) == protocol["source"], "frozen source differs")
    need(pin((HERE / "DERIVATION.zh.md").read_bytes()) == protocol["derivation"], "reviewed derivation differs")
    signal.alarm(protocol["compute"]["wall_seconds"])
    resource.setrlimit(resource.RLIMIT_CPU, (protocol["compute"]["CPU_soft_seconds"], protocol["compute"]["CPU_hard_seconds"]))
    data = {}
    for name, expected in protocol["inputs"].items():
        path = args.input_dir / name
        need(path.is_file() and not path.is_symlink(), "input must be a regular file")
        need(path.stat().st_size <= 2 * 1024**2, "bounded input")
        raw = path.read_bytes()
        need(pin(raw) == expected, "input pin differs: " + name)
        data[name] = json.loads(raw) if name.endswith(".json") else raw
    source = data["results/RESULT.json"]
    exact_records = data["results/FRACTIONS.private.json"]["fractions"]
    source_protocol = data["PROTOCOL.json"]
    need(source["source"] == pin(data["SOURCE.py"]), "saved geometry source provenance differs")
    need(source["protocol"] == protocol["inputs"]["PROTOCOL.json"], "saved geometry protocol differs")
    checked = set()

    def exact(value):
        key = value["sha256"]
        row = exact_records[key]
        n, d = int(row["numerator_hex"], 16), int(row["denominator_hex"], 16)
        need(type(row["negative"]) is bool and d > 0 and math.gcd(n, d) == 1, "canonical source rational")
        need(n != 0 or not row["negative"], "negative zero rational")
        result = F(-n if row["negative"] else n, d)
        need(identity(result) == key and q64(result) == value["Q64"], "rational digest or outward interval differs")
        checked.add(key)
        return result

    cap = F(source_protocol["baseline_CVaR"])
    K = source["native_K32"]
    need(type(K) is int and K == 427465620, "inherited K changed")
    native_q = F(K, 1 << 32)
    laws = {}
    for name in ("primary", "secondary"):
        law = source["laws"][name]
        geometry = law["risk_geometry"]
        need(len(geometry["exact_risk_feasible_intervals"]) == 1, "source risk interval not single")
        left, right = map(exact, geometry["exact_risk_feasible_intervals"][0])
        segment = geometry["segments"][0]
        need(left == exact(segment["left"]) == 0 < right <= exact(segment["right"]), "feasible range crosses a quantile change")
        eta, intercept, risk_slope = exact(segment["eta"]), exact(segment["intercept"]), exact(segment["slope"])
        need(eta == intercept == 1 and risk_slope > 0, "no inherited common eta=1 minimizer")
        need(intercept + risk_slope * right == cap, "source endpoint does not meet exact risk cap")
        stop, continuation = law["stop_metrics"], law["conditional_WAIT_metrics"]
        mean0, calls0 = exact(stop["mean"]), exact(stop["calls"])
        mean_slope, call_slope = exact(law["mean_slope"]), exact(law["calls_slope"])
        need(mean_slope == exact(continuation["mean"]) - mean0, "source mean coefficient differs")
        need(calls0 == 1 and call_slope == exact(continuation["calls"]) - calls0 == 6, "extra logical call coefficient differs")
        need(exact(stop["CVaR"]) == 1 and exact(law["risk_slope_on_selected_segment"]) == risk_slope, "source risk coefficients differ")
        J0 = mean0 - F(1, 4) - calls0 / 100
        slope = mean_slope - risk_slope / 4 - call_slope / 100
        need(J0 == exact(stop["J"]) and slope == exact(law["J_slope_on_selected_segment"]), "NDU identity differs")
        need(law["endpoint_budget_checks"] == {"calls_all_q": True, "mean_all_q": True}, "source other budget facts differ")
        need(source["native_boundary"][name]["risk_feasible_u32_threshold_intervals"] == [[0, K]], "inherited integer interval differs")
        need(native_q <= right < F(K + 1, 1 << 32), "source integer interval boundary differs")
        current = source["native_K_assessment"][name]
        excessive = source["native_K_plus_one_assessment"][name]
        need(intercept + native_q * risk_slope == exact(current["metrics"]["CVaR"]), "native q saved risk differs")
        need(exact(current["CVaR_excess"]) <= 0 < exact(excessive["CVaR_excess"]), "inherited K/K+1 rejection differs")
        laws[name] = dict(right=right, eta=eta, risk_slope=risk_slope, mean0=mean0,
                         mean_slope=mean_slope, calls0=calls0, call_slope=call_slope, J0=J0, J_slope=slope)

    primary, secondary = laws["primary"], laws["secondary"]
    qmax = min(primary["right"], secondary["right"])
    a, b = primary["J_slope"], secondary["J_slope"]
    need(a > 0 > b, "strict opposite law slopes absent")
    theta_star = a / (a - b)
    need(0 < theta_star < 1 and a - theta_star * (a - b) == 0, "critical mixture identity")
    lo64, hi64 = q64(theta_star)
    need(hi64 - lo64 == 1, "critical mixture lacks two distinct adjacent Q64 bounds")
    theta_lo, theta_hi = F(lo64, 1 << 64), F(hi64, 1 << 64)
    need(theta_lo < theta_star < theta_hi, "strict critical bracket")
    need(a - theta_lo * (a - b) > 0 > a - theta_hi * (a - b), "adjacent Q64 sign boundary")
    qs = (F(0), native_q / 2, native_q, qmax / 2, qmax)
    thetas = (F(0), theta_star / 2, theta_star, (theta_star + 1) / 2, F(1), theta_lo, theta_hi)
    deltas = (F(0), a / 12, a / 6, a / 3)
    mixture_checks = penalty_checks = 0
    for q in qs:
        need(0 <= q <= qmax, "algebra fixture outside common eta range")
        for theta in thetas:
            risk = (1 - theta) * (1 + q * primary["risk_slope"]) + theta * (1 + q * secondary["risk_slope"])
            need(risk == 1 + q * ((1 - theta) * primary["risk_slope"] + theta * secondary["risk_slope"]) <= cap,
                 "common-minimizer risk identity or inherited budget")
            mean = (1 - theta) * (primary["mean0"] + q * primary["mean_slope"]) + theta * (secondary["mean0"] + q * secondary["mean_slope"])
            calls = 1 + 6 * q
            J = mean - risk / 4 - calls / 100
            J0 = (1 - theta) * primary["J0"] + theta * secondary["J0"]
            coefficient = a - theta * (a - b)
            need(J - J0 == q * coefficient, "law-mixture utility identity")
            mixture_checks += 1
            for delta in deltas:
                need((J - delta * calls) - (J0 - delta) == q * (coefficient - 6 * delta), "extra logical cost identity")
                penalty_checks += 1

    # Algebra fixtures for the universal rectangle theorem; no new model candidate.
    boxes = (("primary", F(0), F(0), F(0), "Kmax"),
             ("half_cliff", F(0), theta_star / 2, F(0), "Kmax"),
             ("cliff", F(0), theta_star, F(0), "all"),
             ("past_cliff", F(0), (theta_star + 1) / 2, F(0), "zero"),
             ("both_laws", F(0), F(1), F(0), "zero"),
             ("cost_cliff", F(0), F(0), a / 6, "all"),
             ("past_cost_cliff", F(0), F(0), a / 3, "zero"),
             ("joint_positive", theta_star / 4, theta_star / 2, a / 24, "Kmax"),
             ("joint_tie", theta_star / 4, theta_star / 2, a / 12, "all"),
             ("joint_negative", theta_star / 4, theta_star / 2, a / 6, "zero"))
    box_results, rectangle_checks, gap_checks = [], 0, 0
    for name, low, high, dhi, expected_rule in boxes:
        need(0 <= low <= high <= 1 and dhi >= 0, "invalid algebra rectangle")
        coefficient = a - high * (a - b) - 6 * dhi
        rule = "Kmax" if coefficient > 0 else "zero" if coefficient < 0 else "all"
        need(rule == expected_rule, "boundary rule sign")
        for q in qs:
            corner_values = [q * (a - t * (a - b) - 6 * d) for t in (low, high) for d in (F(0), dhi)]
            need(min(corner_values) == q * coefficient, "rectangle minimum identity")
            rectangle_checks += 1
        for k in (0, 1, K // 2, K - 1, K):
            need(0 <= k <= K, "integer algebra fixture")
            value = F(k, 1 << 32) * coefficient
            optimum = native_q * coefficient if coefficient > 0 else F(0)
            gap = F(K - k, 1 << 32) * coefficient if coefficient > 0 else -F(k, 1 << 32) * coefficient
            need(optimum - value == gap >= 0, "all-K endpoint difference identity")
            gap_checks += 1
        box_results.append({"name": name, "theta_interval": [record(low), record(high)],
                            "delta_interval": [record(F(0)), record(dhi)], "coefficient": record(coefficient),
                            "boundary_rule": rule, "worst_gain_at_retained_K": record(native_q * coefficient),
                            "policy_adopted": False})

    need((mixture_checks, penalty_checks, rectangle_checks, gap_checks) == (35, 140, 50, 50), "frozen algebra matrix count")
    output = {"schema": "hepta.episode-law-mixture-algebra.v1", "status": "passed", "source": protocol["source"],
              "protocol": pin(protocol_raw), "inputs": protocol["inputs"],
              "common_eta": {"eta": "1", "q_interval": ["0", str(qmax)],
                  "basis": "inherited exact risk geometry on both source laws; common-minimizer theorem in DERIVATION.zh.md",
                  "new_PMF_rebuild": False},
              "laws": {name: {key: record(value) for key, value in row.items()} for name, row in laws.items()},
              "risk_cap": record(cap), "retained_K": K, "retained_q": record(native_q),
              "theta_star": record(theta_star),
              "Q64_adjacent_coefficients": [record(a - t * (a - b)) for t in (theta_lo, theta_hi)],
              "primary_extra_logical_price_cliff": record(a / 6), "rectangles": box_results,
              "universal_identities": {
                  "risk": "R_theta(q)=1+q*((1-theta)*r_primary+theta*r_secondary)",
                  "J_increment": "q*(a-theta*(a-b))",
                  "rectangle_worst_increment": "q*(a-hi*(a-b)-6*dhi)",
                  "integer_boundary_rule": "positive coefficient: unique Kmax; negative: unique zero; zero: every K in inherited interval ties",
                  "risk_budget": "common eta gives candidate mixture risk equal to weighted endpoint risks, hence at most weighted endpoint budgets",
                  "reference_E6": "conditional theorem only: reference CVaR of distribution mixture is at least weighted reference CVaRs (infimum of affine functions); equality is not assumed"},
              "counts": {"source_rational_records_checked": len(checked), "mixture_risk_J_checks": mixture_checks,
                  "extra_price_checks": penalty_checks, "rectangle_min_checks": rectangle_checks, "integer_gap_checks": gap_checks,
                  "model_forward": 0, "backward": 0, "PMF_rebuild": 0, "LP": 0, "DP": 0,
                  "native": 0, "random_draw": 0, "new_policy_selection": 0},
              "limits": protocol["limits"], "original_K_parameters_and_continuation_changed": False,
              "source_laws_previously_exposed": True, "new_worlds": 0,
              "wall_seconds": time.monotonic() - start, "CPU_seconds_self": time.process_time() - cpu}
    raw = json.dumps(output, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
    with args.output.open("xb") as stream:
        stream.write(raw)
    signal.alarm(0)
    print(json.dumps({"status": "passed", "result": pin(raw), "theta_star": record(theta_star), "counts": output["counts"]}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=HERE.parent / "coin_qualification_v1")
    parser.add_argument("--protocol", type=Path, default=HERE / "PROTOCOL.json")
    parser.add_argument("--output", type=Path, default=HERE / "RESULT.json")
    main(parser.parse_args())
