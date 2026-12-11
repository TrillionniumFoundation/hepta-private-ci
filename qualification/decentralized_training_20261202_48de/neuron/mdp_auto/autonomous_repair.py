#!/usr/bin/env python3
"""Exact improvement-state selection in a known MDP, not unknown-world diagnosis."""

import argparse
import copy
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import reference_kernel as reference

PLAN_SHA256 = "b8f83fcd7f1db98a5d8e336029bbb3c7d932ae43cc2edfcde6494168e982045b"
STATES = range(17)
TARGET = 15
MINIMUM_MARGIN = 10
SELECTION_MODES = ("largest_bellman_gap", "discounted_occupancy_with_global_fallback")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def scores_and_policy(network):
    scores = [reference.logits(network, s) for s in STATES]
    policy = [max(range(4), key=row.__getitem__) for row in scores]
    return scores, policy


def margin(scores):
    ranked = sorted(scores, reverse=True)
    return ranked[0] - ranked[1]


def validate_integer_network(network):
    if len(network) != 2 or len(network[0]["W"]) != 16:
        raise ValueError("the declared two-layer lattice feature family is required")
    if any(row != [1.0] or network[0]["b"][j] != -float(j)
           for j, row in enumerate(network[0]["W"])):
        raise ValueError("hidden feature semantics differ from the fixed lattice family")
    maximum = F(0)
    for s in STATES:
        hidden = [F(s)]
        for i, layer in enumerate(network):
            if len(layer["W"]) != len(layer["b"]) or any(len(row) != len(hidden) for row in layer["W"]):
                raise ValueError("network shape")
            parameters = [F(str(x)) for row in layer["W"] for x in row] + list(map(lambda x: F(str(x)), layer["b"]))
            if any(x.denominator != 1 for x in parameters):
                raise ValueError("this execution profile requires integer coefficients")
            bounds = [sum(abs(F(str(w)) * x) for w, x in zip(row, hidden)) + abs(F(str(b)))
                      for row, b in zip(layer["W"], layer["b"])]
            maximum = max(maximum, *bounds)
            if maximum >= 2**24:
                raise ValueError("integer FP32 exactness envelope exceeded")
            hidden = [sum(F(str(w)) * x for w, x in zip(row, hidden)) + F(str(b))
                      for row, b in zip(layer["W"], layer["b"])]
            if i == 0:
                hidden = [max(F(0), value) for value in hidden]
        if len(hidden) != 4:
            raise ValueError("action ABI")
    return maximum


def add_local_bump(network, state, action, amplitude):
    """Private candidate mutation; the caller retains the prior artifact."""
    amplitude = F(amplitude)
    if state not in STATES or action not in range(4) or amplitude.denominator != 1:
        raise ValueError("finite state/action and integer amplitude required")
    before, _ = scores_and_policy(network)
    if state == 0:
        # 1 - relu(s) + relu(s-1), on integer s in [0,16].
        network[1]["b"][action] += int(amplitude)
        terms = ((0, -1), (1, 1))
    elif state == 15:
        terms = ((14, 1), (15, -2))
    elif state == 16:
        terms = ((15, 1),)
    else:
        terms = ((state - 1, 1), (state, -2), (state + 1, 1))
    for j, coefficient in terms:
        network[1]["W"][action][j] += int(amplitude * coefficient)
    bound = validate_integer_network(network)
    after, _ = scores_and_policy(network)
    if any(after[s][a] - before[s][a] != (amplitude if s == state and a == action else 0)
           for s in STATES for a in range(4)):
        raise ValueError("local edit changed an undeclared state/logit")
    return len(terms) + int(state == 0), bound


def discounted_occupancy(transitions, policy, discount=F(1, 2)):
    """Finite priority weights even for policies with closed recurrent classes.

    Goal/done visits terminate the occupation calculation. Discount changes
    only edit ordering; the certified reachability objective is undiscounted.
    """
    matrix = [[F(i == j) - (discount * transitions[j, policy[j]][i] if j not in (15, 16) else 0)
               for j in STATES] for i in STATES]
    result = reference.solve(matrix, [F(i == 0) for i in STATES])
    if any(value < 0 for value in result):
        raise ValueError("invalid occupation solution")
    return result


def repair_policy(network, transitions, mode, maximum_edits):
    """Inputs contain no original policy, fault state, or optimal-value oracle."""
    if type(mode) is not str or mode not in SELECTION_MODES:
        raise ValueError("unknown state-selection mode")
    if type(maximum_edits) is not int or not 0 <= maximum_edits <= 16:
        raise ValueError("the finite profile requires an integer edit budget in [0,16]")
    validate_integer_network(network)
    current = copy.deepcopy(network)
    trace = []
    for step in range(maximum_edits + 1):
        scores, policy = scores_and_policy(current)
        values = reference.reachability(transitions, policy)
        candidates = {}
        for state in STATES:
            if state == TARGET:
                continue
            q = [reference.action_value(transitions, state, action, values) for action in range(4)]
            action = max(range(4), key=q.__getitem__)
            advantage = q[action] - values[state]
            if advantage > 0:
                candidates[state] = (advantage, action)
        if not candidates:
            # Reachability of the actual policy + Bellman upper inequalities
            # proves equality with the maximum reachability for every state.
            assert all(values[s] >= reference.action_value(transitions, s, a, values)
                       for s in STATES if s != TARGET for a in range(4))
            return current, {"status": "all_state_optimal", "all_state_bellman_upper_bound": True,
                             "accepted_edits": trace, "policy": policy,
                             "values": list(map(str, values))}
        if step == maximum_edits:
            return current, {"status": "edit_budget_exhausted", "all_state_bellman_upper_bound": False,
                             "accepted_edits": trace, "policy": policy,
                             "values": list(map(str, values))}
        occupancy = discounted_occupancy(transitions, policy) if mode == "discounted_occupancy_with_global_fallback" else [F(1)] * 17
        priority = {s: occupancy[s] * pair[0] for s, pair in candidates.items()}
        fallback = max(priority.values()) == 0
        selected = max(candidates, key=lambda s: (candidates[s][0], -s)) if fallback else max(candidates, key=lambda s: (priority[s], candidates[s][0], -s))
        advantage, action = candidates[selected]
        required_margin = max(F(MINIMUM_MARGIN), margin(scores[selected]))
        amplitude = max(scores[selected]) - scores[selected][action] + required_margin
        candidate = copy.deepcopy(current)
        writes, exactness_bound = add_local_bump(candidate, selected, action, amplitude)
        new_scores, new_policy = scores_and_policy(candidate)
        new_values = reference.reachability(transitions, new_policy)
        # Verification precedes adoption, and checks the full finite domain.
        assert [s for s in STATES if policy[s] != new_policy[s]] == [selected]
        assert all(new_values[s] >= values[s] for s in STATES)
        assert new_values[selected] > values[selected]
        assert all(new_scores[s] == scores[s] for s in STATES if s != selected)
        assert margin(new_scores[selected]) >= required_margin
        trace.append({"selected_state": selected, "selected_action": action,
                      "bellman_advantage": str(advantage), "discounted_occupancy": str(occupancy[selected]),
                      "used_global_fallback": fallback, "parameter_writes": writes,
                      "amplitude": str(amplitude), "previous_margin": str(margin(scores[selected])),
                      "new_margin": str(margin(new_scores[selected])),
                      "previous_start_value": str(values[0]), "new_start_value": str(new_values[0]),
                      "all_state_values_nondecreasing": True, "other_logits_identical": True,
                      "fp32_integer_absolute_sum_bound": str(exactness_bound)})
        current = candidate
    raise AssertionError("unreachable bounded loop exit")


def forced_fault(original, injections, forced_margin):
    network = copy.deepcopy(original)
    for state, action in injections:
        scores = reference.logits(network, state)
        add_local_bump(network, state, action, max(scores) - scores[action] + forced_margin)
    return network


def negative_controls(original, transitions):
    invalid_configuration_cases = 0
    before_configuration = digest(original)
    for mode, cap in (("unknown", 16), (None, 16), ("largest_bellman_gap", -1),
                      ("largest_bellman_gap", True), ("largest_bellman_gap", "16"),
                      ("largest_bellman_gap", 17)):
        try:
            repair_policy(original, transitions, mode, cap)
        except ValueError:
            invalid_configuration_cases += 1
        else:
            raise AssertionError("invalid selection configuration accepted")
        assert digest(original) == before_configuration
    # Positive Bellman violation in an unreachable component: occupancy-only
    # selection would falsely stop. The global fallback must still repair it.
    toy = {(s, a): [F(t == s) for t in STATES] for s in STATES for a in range(4)}
    toy[1, 1] = [F(t == TARGET) for t in STATES]
    zero = copy.deepcopy(original)
    zero[1]["W"] = [[0.0] * 16 for _ in range(4)]
    zero[1]["b"] = [0.0] * 4
    _, result = repair_policy(zero, toy, "discounted_occupancy_with_global_fallback", 16)
    assert result["status"] == "all_state_optimal" and len(result["accepted_edits"]) == 1
    assert result["accepted_edits"][0]["used_global_fallback"]
    assert result["values"][0] == "0" and result["values"][1] == "1"
    damaged = forced_fault(original, [[8, 1]], 20)
    unchanged, exhausted = repair_policy(damaged, transitions, "largest_bellman_gap", 0)
    assert digest(unchanged) == digest(damaged)
    assert exhausted["status"] == "edit_budget_exhausted" and not exhausted["all_state_bellman_upper_bound"]
    incompatible = copy.deepcopy(original)
    incompatible[0]["W"][0][0] = 2.0
    before = digest(incompatible)
    try:
        repair_policy(incompatible, transitions, "largest_bellman_gap", 16)
    except ValueError:
        pass
    else:
        raise AssertionError("incompatible feature family accepted")
    assert before == digest(incompatible)
    outside = copy.deepcopy(original)
    add_local_bump(outside, 8, 3, 10)
    off_lattice_difference = reference.logits(outside, F(15, 2))[3] - reference.logits(original, F(15, 2))[3]
    assert off_lattice_difference == 5
    return {"unreachable_violation_repaired_by_global_fallback": result,
            "invalid_mode_or_budget_cases_rejected_without_mutation": invalid_configuration_cases,
            "zero_budget_preserves_input_and_does_not_claim_optimality": True,
            "incompatible_features_rejected_without_mutation": True,
            "off_lattice_counterexample": {"input": "15/2", "action3_logit_change": "5"}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, cpu_started = time.perf_counter_ns(), time.process_time_ns()
    plan_path = Path(__file__).with_name("PREREGISTERED_CASES.json")
    if hashlib.sha256(plan_path.read_bytes()).hexdigest() != PLAN_SHA256:
        raise ValueError("predeclared case plan changed")
    plan = json.loads(plan_path.read_bytes())
    kernel = Path(reference.__file__)
    if hashlib.sha256(kernel.read_bytes()).hexdigest() != plan["extracted_kernel_sha256"]:
        raise ValueError("reviewed reference kernel changed")
    transitions = reference.parse_transitions(reference.source_bytes(args.source_dir, "frozen_lake.prism").decode())
    assert transitions == reference.independent_grid_transitions()
    original = json.loads(reference.source_bytes(args.source_dir, "wsp_step1.json"))["layers"]
    original_scores, original_policy = scores_and_policy(original)
    original_values = reference.reachability(transitions, original_policy)
    records = []
    for mode in plan["selection_modes"]:
        for case in plan["cases"]:
            damaged = forced_fault(original, case["injections"], plan["forced_action_margin"])
            before_scores, before_policy = scores_and_policy(damaged)
            before_values = reference.reachability(transitions, before_policy)
            repaired, result = repair_policy(damaged, transitions, mode, plan["maximum_accepted_edits"])
            after_scores, after_policy = scores_and_policy(repaired)
            after_values = reference.reachability(transitions, after_policy)
            assert result["status"] == "all_state_optimal"
            # Original information is used only here, outside repair selection,
            # to check the finite experiment's ground-truth outcome.
            assert after_values == original_values
            assert all(margin(after_scores[s]) >= margin(before_scores[s]) for s in STATES)
            if case["id"] == "pristine" or case["id"].startswith("terminal-"):
                assert not result["accepted_edits"] and before_values == original_values
            injected_states = {s for s, _ in case["injections"]}
            edited_states = {row["selected_state"] for row in result["accepted_edits"]}
            records.append({"case_id": case["id"], "mode": mode, "injections": case["injections"],
                            "initial_policy": before_policy, "initial_start_value": str(before_values[0]),
                            "final_network_sha256": digest(repaired), "initial_network_sha256": digest(damaged),
                            "result": result, "all_values_equal_original": True,
                            "all_state_margins_nondecreasing_from_damaged": True,
                            "edited_states_outside_injected_support": sorted(edited_states - injected_states),
                            "final_policy_differs_from_original_at": [s for s in STATES if after_policy[s] != original_policy[s]]})
        print(f"finished {mode}: {len(plan['cases'])} frozen cases", flush=True)
    controls = negative_controls(original, transitions)
    summary = {}
    for mode in plan["selection_modes"]:
        rows = [row for row in records if row["mode"] == mode]
        summary[mode] = {"cases": len(rows), "optimal": len(rows),
                         "zero_edit_cases": sum(not row["result"]["accepted_edits"] for row in rows),
                         "total_edits": sum(len(row["result"]["accepted_edits"]) for row in rows),
                         "maximum_edits_per_case": max(len(row["result"]["accepted_edits"]) for row in rows),
                         "cases_editing_outside_injected_support": sum(bool(row["edited_states_outside_injected_support"]) for row in rows)}
    output = {"status": "finite preregistered-local-plan suite passed", "summary": summary,
              "plan_sha256": PLAN_SHA256, "public_preregistration": False,
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "reference_kernel_sha256": plan["extracted_kernel_sha256"], "records": records,
              "negative_controls": controls, "wall_ns": time.perf_counter_ns() - started,
              "cpu_ns": time.process_time_ns() - cpu_started, "python": sys.version, "platform": platform.platform(),
              "scope": {"known_finite_MDP_only": True, "fault_state_passed_to_repair": False,
                        "original_policy_or_optimal_values_passed_to_repair": False,
                        "automatic_physical_fault_cause_identification": False,
                        "all_finite_domain_values_verified_before_each_adoption": True,
                        "all_state_optimality_requires_no_positive_Bellman_advantage": True,
                        "fp32_integer_representability_envelope_checked": True,
                        "pytorch_or_storm_executed": False, "gradients": False, "gpu": False,
                        "unknown_environment_or_Hepta_production": False}}
    args.output.write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps({key: value for key, value in output.items() if key not in ("records", "negative_controls")}, indent=2))


if __name__ == "__main__":
    main()
