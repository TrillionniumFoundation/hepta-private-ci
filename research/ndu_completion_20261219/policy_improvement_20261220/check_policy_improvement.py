"""Exact finite optional-controller bounds; synthetic inputs only."""

import argparse
import hashlib
import itertools
import json
from datetime import datetime, timezone
from fractions import Fraction as F
from pathlib import Path
from time import perf_counter


ROOT = Path(__file__).resolve().parent
SOURCE_NAMES = ("check_policy_improvement.py", "THEORY_ZH.md", "PROTOCOL.json")
BASELINE = F(3, 5)
ERROR, TV_ERROR = F(1, 100), F(1, 50)
TRUE_Q = (
    ((F(53, 100), F(43, 50)), (F(53, 100), F(4, 25))),
    ((F(53, 100), F(14, 25)), (F(53, 100), F(14, 25))),
)
POLICIES = tuple(itertools.product(range(2), repeat=2))


def expectation(probability, values):
    return probability * values[0] + (1 - probability) * values[1]


def chosen_values(table, policy):
    return tuple(table[o][policy[o]] for o in range(2))


def argmax(values):
    return max(range(len(values)), key=lambda a: values[a])


def source_hashes():
    return {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            for name in SOURCE_NAMES}


def calibrated_case(context, signs, probability_sign, baseline_sign):
    truth = TRUE_Q[context]
    estimate = tuple(tuple(truth[o][a] + ERROR * signs[2 * o + a]
                           for a in range(2)) for o in range(2))
    lower = tuple(tuple(max(F(0), q - ERROR) for q in row) for row in estimate)
    upper = tuple(tuple(min(F(1), q + ERROR) for q in row) for row in estimate)
    probability = F(1, 2) + probability_sign * TV_ERROR
    endpoints = (max(F(0), probability - TV_ERROR),
                 min(F(1), probability + TV_ERROR))
    baseline_hat = BASELINE + baseline_sign * ERROR
    policy = tuple(argmax(row) for row in lower)
    robust = min(expectation(p, chosen_values(lower, policy)) for p in endpoints)
    robust -= baseline_hat + ERROR
    optimistic = max(expectation(p, tuple(max(row) for row in upper))
                     for p in endpoints) - baseline_hat + ERROR
    vertex_policy_values = [[] for _ in POLICIES]
    vertices = 0
    for bits, p, vb in itertools.product(itertools.product(range(2), repeat=4),
                                        endpoints,
                                        (baseline_hat - ERROR, baseline_hat + ERROR)):
        table = tuple(tuple((lower, upper)[bits[2 * o + a]][o][a]
                            for a in range(2)) for o in range(2))
        for j, candidate in enumerate(POLICIES):
            vertex_policy_values[j].append(expectation(p, chosen_values(table, candidate)) - vb)
        vertices += 1
    assert robust == max(min(values) for values in vertex_policy_values)
    assert optimistic == max(max(values) for values in vertex_policy_values)
    assert min(vertex_policy_values[POLICIES.index(policy)]) == robust
    actual = expectation(F(1, 2), chosen_values(truth, policy)) - BASELINE
    optimum = expectation(F(1, 2), tuple(max(row) for row in truth)) - BASELINE
    assert robust <= actual <= optimum <= optimistic
    enter = robust > 0
    deployed = actual if enter else F(0)
    assert deployed >= max(F(0), robust)
    assert enter == (context == 0)
    if context == 1:
        assert optimistic <= 0
    return {"context": context, "q_error_signs": signs,
            "probability_error_sign": probability_sign, "baseline_error_sign": baseline_sign,
            "lower_policy": policy, "robust_gain": robust, "optimistic_gain": optimistic,
            "actual_option_gain": actual, "enter": enter, "deployed_gain": deployed,
            "ambiguity_vertices": vertices}


def alias_and_joint_feedback():
    hidden_returns = ((BASELINE, F(49, 50), F(9, 50)),
                      (BASELINE, F(9, 50), F(49, 50)))
    public_best = max(sum(row[a] for row in hidden_returns) / 2 for a in range(3))
    oracle_upper = sum(max(row) for row in hidden_returns) / 2
    assert public_best == BASELINE and oracle_upper == F(49, 50)
    hidden = tuple(itertools.product(range(2), repeat=2))
    xor_values = {}
    for observed in ((0,), (1,), (0, 1)):
        outputs = tuple(itertools.product(range(2), repeat=len(observed)))
        best = None
        for guesses in itertools.product(range(2), repeat=len(outputs)):
            policy = dict(zip(outputs, guesses))
            accuracy = sum(F(policy[tuple(x[i] for i in observed)] == (x[0] ^ x[1]))
                           for x in hidden) / 4
            net = accuracy - F(len(observed), 20) - F(1, 50)
            best = net if best is None else max(best, net)
        xor_values["".join(str(i) for i in observed)] = best
    assert xor_values == {"0": F(43, 100), "1": F(43, 100), "01": F(22, 25)}
    return {"aliased_public_best": public_best, "hidden_oracle_upper_only": oracle_upper,
            "aliased_oracle_gap": oracle_upper - public_best,
            "xor_baseline": F(1, 2), "xor_complete_plan_net_values": xor_values}


def encode(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise FileExistsError("Use a fresh output directory; do not overwrite a scientific run.")
    protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
    frozen = source_hashes()
    started = datetime.now(timezone.utc).isoformat()
    clock = perf_counter()
    cases = [calibrated_case(context, signs, ps, bs)
             for context in range(2)
             for signs in itertools.product((-1, 1), repeat=4)
             for ps, bs in itertools.product((-1, 1), repeat=2)]
    assert len(cases) == protocol["calibration_cases"] == 128
    assert sum(case["ambiguity_vertices"] for case in cases) == protocol["ambiguity_vertices"] == 8192
    robust_min = min(case["robust_gain"] for case in cases if case["context"] == 0)
    true_gain = expectation(F(1, 2), tuple(max(row) for row in TRUE_Q[0])) - BASELINE
    optional_gain = true_gain / 2
    low_guard, high_guard = F(1, 100), F(1, 20)
    assert robust_min / 2 - low_guard > 0
    assert optional_gain == F(19, 400)
    assert optional_gain - high_guard == -F(1, 400)
    best_lower = (F(31, 50), F(16, 25))
    exact_tv = min(expectation(p, best_lower) for p in (F(1, 4), F(3, 4))) - BASELINE
    crude_tv = expectation(F(1, 2), best_lower) - F(1, 4) - BASELINE
    assert exact_tv == F(1, 40) and crude_tv == -F(11, 50)
    summary = {"status": "PASS", "started_utc": started,
               "calibration_cases": len(cases), "ambiguity_vertices": 8192,
               "feedback_policies_per_case": len(POLICIES),
               "entered_cases": sum(case["enter"] for case in cases),
               "skipped_cases": sum(not case["enter"] for case in cases),
               "all_cases_nondegrading": True, "context_zero_min_robust_gain": robust_min,
               "true_optional_gain": optional_gain,
               "low_guard_certified_gain": robust_min / 2 - low_guard,
               "high_guard_unguarded_deployment_gain": optional_gain - high_guard,
               "high_guard_offline_fallback_gain": F(0),
               "tv_exact_gain": exact_tv, "tv_crude_range_bound_gain": crude_tv,
               **alias_and_joint_feedback(), "real_dataset_reads": [],
               "source_sha256_before": frozen, "source_sha256_after": source_hashes(),
               "elapsed_seconds": perf_counter() - clock}
    assert summary["source_sha256_before"] == summary["source_sha256_after"]
    args.output_dir.mkdir(parents=True)
    with (args.output_dir / "CASES.jsonl").open("w") as stream:
        for case in cases:
            stream.write(json.dumps(encode(case), sort_keys=True) + "\n")
    (args.output_dir / "SUMMARY.json").write_text(json.dumps(encode(summary), indent=2) + "\n")
    print(json.dumps(encode(summary), indent=2))


if __name__ == "__main__":
    main()
