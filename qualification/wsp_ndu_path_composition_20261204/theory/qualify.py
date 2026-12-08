"""Bounded exact synthetic counterexamples for the policy/NDU composition note.

This is not a native integration test, learned-model benchmark, or market trial.
No third-party numerical package or existing proof implementation is imported.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time


SCALE = 1 << 32


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def inner(a, b):
    assert len(a) == len(b)
    return sum((x * y for x, y in zip(a, b)), F(0))


def values(p, rewards):
    n = len(rewards)
    assert len(p) == n and all(len(row) == n for row in p)
    assert all(x >= 0 for row in p for x in row)
    assert all(p[i][j] == 0 for i in range(n) for j in range(i + 1))
    v = [F(0)] * n
    for i in reversed(range(n)):
        v[i] = rewards[i] + inner(p[i], v)
    return v


def occupancy(p, initial):
    d = list(initial)
    for i, row in enumerate(p):
        for j in range(i + 1, len(row)):
            d[j] += d[i] * row[j]
    return d


def policy_pair(p0, r0, p1, r1, mu):
    v0, v1 = values(p0, r0), values(p1, r1)
    difference = [b - a for a, b in zip(v0, v1)]
    advantage = [r + inner(row, v0) - old for r, row, old in zip(r1, p1, v0)]
    assert values(p1, advantage) == difference
    d0, d1 = occupancy(p0, mu), occupancy(p1, mu)
    gain = inner(mu, difference)
    assert gain == inner(d1, advantage)
    return {"baseline_value": v0, "candidate_value": v1, "difference": difference,
            "one_step_advantage": advantage, "baseline_occupancy": d0,
            "candidate_occupancy": d1, "root_gain": gain,
            "old_occupancy_surrogate": inner(d0, advantage)}


def clip(x, lo, hi):
    return min(hi, max(lo, x))


def nearest_integer_even(x):
    # Floor/remainder formulation also handles negative ties without a separate
    # absolute-value branch. All calculations use arbitrary-precision integers.
    q, r = divmod(x.numerator, x.denominator)
    twice = 2 * r
    if twice > x.denominator or (twice == x.denominator and q % 2):
        q += 1
    return q


def event_map(raw, instant, discount, lower=-SCALE, upper=SCALE):
    assert lower <= raw <= upper and lower <= instant <= upper
    assert 0 <= discount <= SCALE
    return clip(instant + nearest_integer_even(F(discount * raw, SCALE)), lower, upper)


def push(distribution, instant, discount):
    assert sum(distribution.values(), F(0)) == 1
    result = {}
    for raw, probability in distribution.items():
        assert probability >= 0
        mapped = event_map(raw, instant, discount)
        result[mapped] = result.get(mapped, F(0)) + probability
    assert sum(result.values(), F(0)) == 1
    return result


def expected(distribution):
    return sum((F(raw, SCALE) * p for raw, p in distribution.items()), F(0))


def rational_json(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {str(k): rational_json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [rational_json(v) for v in value]
    return value


def main():
    root = Path(sys.argv[1]).resolve()
    plan_raw = (root / "PLAN.json").read_bytes()
    assert sha(plan_raw) == sys.argv[2]
    plan = json.loads(plan_raw)
    for name, pin in plan["sources"].items():
        raw = (root / name).read_bytes()
        assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"]
    for alias, pin in plan["native_source_snapshots"].items():
        raw = Path(pin["path"]).read_bytes()
        assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], alias
    start, cpu = time.perf_counter(), time.process_time()
    cases = []

    z, one = F(0), F(1)
    c = policy_pair([[z, one, z], [z, z, z], [z, z, z]], [z, z, z],
                    [[z, z, one], [z, z, z], [z, z, z]], [z, -one, F(2)],
                    [one, z, z])
    assert c["difference"] == [F(2), F(-1), F(2)]
    assert c["root_gain"] == 2 and c["old_occupancy_surrogate"] == -1
    assert c["baseline_occupancy"] == [one, one, z]
    assert c["candidate_occupancy"] == [one, z, one]
    cases.append({"id": "root_gain_does_not_prove_all_state_retention", **c,
                  "existing_all_state_gate_must_reject": True})

    c = policy_pair([[z, z], [z, z]], [one, z],
                    [[z, one], [z, z]], [z, F(2)], [one, z])
    assert c["one_step_advantage"] == [F(-1), F(2)]
    assert c["difference"] == [one, F(2)]
    cases.append({"id": "negative_advantage_compensated_by_continuation", **c,
                  "all_state_value_noninferiority": True})

    c = policy_pair([[z, z], [z, z]], [z, z],
                    [[z, z], [z, z]], [z, F(1, 10)], [F(1, 2), F(1, 2)])
    cost = F(1, 100)
    net = c["root_gain"] - cost
    root_net = [x - cost for x in c["difference"]]
    assert net == F(1, 25) and root_net == [F(-1, 100), F(9, 100)]
    cases.append({"id": "positive_mean_net_not_every_root_net", **c,
                  "declared_unitless_one_time_cost": cost, "mean_net": net,
                  "individual_root_net": root_net})

    raw_p, branch_values, fee = [F(3, 5), F(3, 5)], [F(3), z], one
    correct = sum((p * (v - fee) for p, v in zip(raw_p, branch_values)), z)
    wrong = inner(raw_p, branch_values) - fee
    normalized = inner([F(1, 2), F(1, 2)], [v - fee for v in branch_values])
    assert (correct, wrong, normalized) == (F(3, 5), F(4, 5), F(1, 2))
    cases.append({"id": "raw_law_fee_and_renormalization_change_value",
                  "raw_row_mass": sum(raw_p), "correct_raw_branch_fee_value": correct,
                  "incorrect_fee_outside_sum": wrong, "different_normalized_law_value": normalized})

    lower, upper, negative = F(1, 4), F(3, 4), F(-2)
    endpoint_products = [lower * negative, upper * negative]
    assert min(endpoint_products) == F(-3, 2) < lower * negative
    cases.append({"id": "signed_interval_product_uses_opposite_endpoint",
                  "correct_lower": min(endpoint_products),
                  "incorrect_lower_times_lower": lower * negative})

    symmetric = {-SCALE: F(1, 2), SCALE: F(1, 2)}
    mapped = push(symmetric, SCALE // 2, SCALE)
    pathwise = expected(mapped)
    clipped_mean = clip(F(1, 2) + expected(symmetric), F(-1), one)
    assert pathwise == F(1, 4) and clipped_mean == F(1, 2)
    # A larger child mean can give a worse parent pathwise expected utility.
    action_a = {-SCALE: F(1, 4), SCALE: F(3, 4)}
    action_b = {SCALE // 4: one}
    parent_a = expected(push(action_a, SCALE // 2, SCALE))
    parent_b = expected(push(action_b, SCALE // 2, SCALE))
    assert expected(action_a) == F(1, 2) > expected(action_b) == F(1, 4)
    assert parent_a == F(5, 8) < parent_b == F(3, 4)
    cases.append({"id": "clipped_path_distribution_not_scalar_mean_bellman",
                  "exact_q32_pushforward": mapped, "expected_path_utility": pathwise,
                  "clip_of_expected_utility": clipped_mean,
                  "child_action_a_mean": expected(action_a), "child_action_b_mean": expected(action_b),
                  "parent_action_a_expected_utility": parent_a,
                  "parent_action_b_expected_utility": parent_b,
                  "greedy_child_mean_can_reverse_root_ranking": True})

    assert nearest_integer_even(F(3, 2)) == 2 and nearest_integer_even(F(1, 2)) == 0
    assert nearest_integer_even(F(-3, 2)) == -2 and nearest_integer_even(F(-1, 2)) == 0
    rounding_paths = []
    paths = [("positive_half_tie", [(0, SCALE // 2)], 3),
             ("negative_half_tie", [(0, SCALE // 2)], -3),
             ("long_geometric_roundoff", [(0, SCALE // 2)] * 512, 3),
             ("mixed_projection", [(SCALE // 2, SCALE), (-SCALE // 4, 3 * SCALE // 4),
                                    (SCALE // 2, SCALE // 2)], SCALE)]
    for name, events, terminal in paths:
        q, ideal, epsilon = terminal, F(terminal, SCALE), z
        for instant, discount in reversed(events):
            q = event_map(q, instant, discount)
            ideal = clip(F(instant, SCALE) + F(discount, SCALE) * ideal, F(-1), one)
            epsilon = F(discount, SCALE) * epsilon + F(1, 2 * SCALE)
            assert abs(F(q, SCALE) - ideal) <= epsilon
        error = abs(F(q, SCALE) - ideal)
        assert epsilon <= F(len(events), 2 * SCALE)
        if "half_tie" in name:
            assert error == F(1, 2 * SCALE)
        rounding_paths.append({"path": name, "events": len(events), "q32_raw": q,
                               "ideal_clipped": ideal, "actual_error": error,
                               "discount_refined_error_bound": epsilon,
                               "horizon_only_error_bound": F(len(events), 2 * SCALE)})
    cases.append({"id": "q32_roundoff_bound_preserves_clipped_semantics", "paths": rounding_paths})

    margin = F(1, 2 ** 20)
    # Identical scalar features cannot realize opposite strictly separated
    # binary decisions. The certificate uses A^T y=0 and b^T y<0.
    a, b, y = [[F(-1)], [one]], [-margin, -margin], [one, one]
    aty = [sum((row[j] * multiplier for row, multiplier in zip(a, y)), z) for j in range(1)]
    bty = inner(b, y)
    assert aty == [z] and bty == -2 * margin < 0
    cases.append({"id": "shared_head_can_exclude_an_unconstrained_action_program",
                  "identical_features": [[one], [one]], "requested_logit_signs": [1, -1],
                  "nonnegative_farkas_multiplier": y, "A_transpose_y": aty,
                  "b_transpose_y": bty, "positive_margin": margin,
                  "affine_action_assignment_infeasible": True})

    assert [case["id"] for case in cases] == plan["case_ids"]
    result = {"schema": "hepta.policy-ndu-composition-exact-synthetic.v1", "passed": True,
              "plan_sha256": sha(plan_raw), "source_sha256": sha(Path(__file__).read_bytes()),
              "case_count": len(cases), "cases": rational_json(cases),
              "arithmetic": "Python arbitrary-precision integers and Fraction; no floating acceptance",
              "native_source_pins_checked": True, "native_binary_executed": False,
              "actual_model_or_market_data_read": False, "optimizer_calls": 0,
              "weight_edits": 0, "authority": "DENY_ALL",
              "scope": "exact finite synthetic counterexamples and arithmetic bridges; not an NDU production integration or market qualification",
              "wall_seconds": time.perf_counter() - start, "cpu_seconds": time.process_time() - cpu,
              "python": sys.version}
    with (root / "RESULT.json").open("xb") as stream:
        stream.write(encode(result))
    print(json.dumps({k: result[k] for k in ["passed", "case_count", "wall_seconds", "cpu_seconds"]}))
    print(json.dumps({"result_sha256": sha((root / "RESULT.json").read_bytes())}))


if __name__ == "__main__":
    main()
