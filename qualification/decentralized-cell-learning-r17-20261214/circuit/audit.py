"""Audit saved result accounts; independently recompute twelve fixed aggregates."""

import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

import retry
from verify import direct_score

COHORTS = {
    "owner_task_weighted": (("airline", "retail"), "task"),
    "owner_equal": (("airline", "retail"), "group"),
    "airline_owner_equal": (("airline",), "group"),
    "retail_owner_equal": (("retail",), "group"),
    "telecom_task_holdout_only": (("telecom",), "task"),
    "all_task_weighted": (("airline", "retail", "telecom"), "task"),
}


def number(value):
    exact = F(value["exact"])
    assert float(exact) == value["value"]
    return exact


def brute_aggregate(tasks, choices, weights, method, rho, gate):
    lo = hi = ind = identity = F(0)
    common = [F(0)] * 24
    for tid, weight in weights.items():
        task = tasks[tid]
        p = choices[retry.group_key(tid, task)][method].split(">")
        a = task["results"][p[0]]
        if len(p) == 1:
            scores = [sum(F(y) - F(min(t, 64), 256) for y, t in a) / 4] * 24
        else:
            b = task["results"][p[1]]
            scores = [direct_score(a, b, perm, rho) - F(gate, 256) for perm in retry.PERMS]
        lo += weight * min(scores)
        hi += weight * max(scores)
        ind += weight * sum(scores) / 24
        identity += weight * scores[0]
        common = [x + weight * y for x, y in zip(common, scores)]
    return {"lo": lo, "hi": hi, "ind": ind, "id": identity,
            "shared_lo": min(common), "shared_hi": max(common)}


def main():
    if not __debug__:
        raise SystemExit("Run without -O: assertions enforce the result audit.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--results", type=Path, default=Path(__file__).with_name("results.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    panel = retry.load_panel(args.panel)
    tasks, groups = panel["tasks"], retry.build_groups(panel["tasks"])
    result = json.loads(args.results.read_text())
    assert result["input_sha256"] == retry.PANEL_SHA
    assert result["protocol_sha256"] == retry.PROTOCOL_SHA
    assert result["source_sha256"] == panel["source_sha256"]
    assert result["permutation_order"] == [list(p) for p in retry.PERMS]
    assert set(result["settings"]) == {f"rho_{r}_gate_{v}" for r in retry.RHO for v in retry.GATE}
    accounting = recomputed = 0
    for name, setting in result["settings"].items():
        rho, gate = int(name.split("_")[1]), int(name.split("_")[3])
        assert number(setting["rho"]) == F(rho, 256)
        assert number(setting["gate_cost"]) == F(gate, 256)
        choices = setting["choices"]
        assert set(choices) == set(groups)
        for selected in choices.values():
            assert set(selected) == set(retry.METHODS)
            for method, p in selected.items():
                assert tuple(p.split(">")) in retry.METHODS[method][0]
        assert set(setting["cohorts"]) == set(COHORTS)
        for cohort, (domains, weighting) in COHORTS.items():
            weights = retry.cohort_weights(tasks, groups, domains, weighting)
            assert set(setting["cohorts"][cohort]) == set(retry.METHODS)
            for method, saved in setting["cohorts"][cohort].items():
                m = {k: number(v) for k, v in saved["metrics"].items()}
                common = list(map(number, saved["common_permutation_scores"]))
                assert m["lo"] <= m["shared_lo"] <= m["shared_hi"] <= m["hi"]
                assert m["lo"] <= m["ind"] <= m["hi"]
                assert m["lo"] <= m["id"] <= m["hi"]
                assert m["shared_lo"] == min(common) and m["shared_hi"] == max(common)
                assert m["delta_lo"] == m["lo"] - m["baseline"]
                assert m["delta_hi"] == m["hi"] - m["baseline"]
                frequency, selected_groups = Counter(), set()
                pair_fraction = calls = F(0)
                for tid, weight in weights.items():
                    g = retry.group_key(tid, tasks[tid])
                    selected_groups.add(g)
                    policy = choices[g][method]
                    frequency[policy] += 1
                    paired = ">" in policy
                    pair_fraction += weight * paired
                    failed = sum(1 - y for y, _ in tasks[tid]["results"][policy[0]])
                    calls += weight * (1 + F(failed, 4) * paired)
                assert dict(frequency) == saved["task_policy_counts"]
                assert len(weights) == saved["tasks"] and len(selected_groups) == saved["groups"]
                assert sum(saved["group_lower_difference_signs"].values()) == len(selected_groups)
                assert pair_fraction == m["pair_fraction"] and calls == m["calls"]
                coefficient = pair_fraction * (F(5, 4) + F(rho, 256))
                assert coefficient == m["gate_error_coefficient"]
                if pair_fraction:
                    assert m["extra_gate_cost_allowance"] == m["delta_lo"] / pair_fraction
                    assert m["conditional_gate_error_allowance"] == m["delta_lo"] / coefficient
                accounting += 1
                if (name in ("rho_0_gate_0", "rho_16_gate_16")
                        and cohort in ("owner_equal", "telecom_task_holdout_only")
                        and method in ("single", "robust", "identity")):
                    independent = brute_aggregate(tasks, choices, weights, method, rho, gate)
                    assert all(m[k] == v for k, v in independent.items())
                    recomputed += 1
    assert accounting == 360 and recomputed == 12
    output = {"passed": True, "all_saved_accounts_checked": accounting,
              "independently_recomputed_aggregates": recomputed,
              "input_sha256": retry.PANEL_SHA, "protocol_sha256": retry.PROTOCOL_SHA,
              "results_sha256": hashlib.sha256(args.results.read_bytes()).hexdigest()}
    args.output.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps(output))


if __name__ == "__main__":
    main()
