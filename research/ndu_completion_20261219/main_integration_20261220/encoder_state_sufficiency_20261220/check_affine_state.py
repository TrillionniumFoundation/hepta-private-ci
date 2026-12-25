#!/usr/bin/env python3
"""Exact affine-state arithmetic; no scientific data, model, or random input."""
import argparse
import hashlib
import itertools
import json
import platform
import sys
import time
from fractions import Fraction
from pathlib import Path

F = Fraction


def measure(kernel):
    assert sum(p for p, beta, state in kernel) == 1
    result = {}
    for p, beta, state in kernel:
        assert p >= 0 and 0 <= beta <= 1
        result[state] = result.get(state, F(0)) + p * beta
    return result


def joint(kernel):
    result = {}
    for p, beta, state in kernel:
        key = (beta, state)
        result[key] = result.get(key, F(0)) + p
    return result


def l1(left, right):
    return sum((abs(left.get(k, F(0)) - right.get(k, F(0)))
                for k in left.keys() | right.keys()), F(0))


def tv(left, right):
    assert sum(left.values()) == sum(right.values()) == 1
    return l1(left, right) / 2


def continuation(kernel, values):
    return sum((p * beta * values[state] for p, beta, state in kernel), F(0))


def marginal(kernel, coordinate):
    result = {}
    for p, beta, state in kernel:
        key = beta if coordinate == "discount" else state
        result[key] = result.get(key, F(0)) + p
    return result


def exact_operator_check():
    left = [(F(1, 2), F(1, 2), "good"), (F(1, 2), F(1, 2), "bad")]
    right = [(F(1, 4), F(1), "good"), (F(3, 4), F(1, 3), "bad")]
    expected = {"good": F(1, 4), "bad": F(1, 4)}
    assert measure(left) == measure(right) == expected
    count = 0
    for good, bad in itertools.product([F(-1), F(0), F(1)], repeat=2):
        values = {"good": good, "bad": bad}
        closed = F(1, 8) + (good + bad) / 4
        assert F(1, 8) + continuation(left, values) == closed
        assert F(1, 8) + continuation(right, values) == closed
        count += 1
    value = F(1, 8) + continuation(left, {"good": F(1), "bad": F(0)})
    assert value == F(3, 8) > F(5, 16)
    assert tv(joint(left), joint(right)) == 1
    return {"discounted_pushforward": expected, "joint_probability_tv": F(1),
            "next_state_marginal_tv": tv(marginal(left, "state"), marginal(right, "state")),
            "continuation_vectors_checked": count, "refine_value": value,
            "stop_value": F(5, 16), "optimal_action_in_both_states": "refine"}


def joint_clock_check():
    left = [(F(1, 2), F(1, 2), "good"), (F(1, 2), F(1, 3), "bad")]
    right = [(F(1, 2), F(1, 3), "good"), (F(1, 2), F(1, 2), "bad")]
    values = {"good": F(1), "bad": F(0)}
    assert marginal(left, "state") == marginal(right, "state")
    assert marginal(left, "discount") == marginal(right, "discount")
    left_value, right_value = continuation(left, values), continuation(right, values)
    product_of_marginals = F(5, 12) * F(1, 2)
    assert (left_value, right_value, product_of_marginals) == (F(1, 4), F(1, 6), F(5, 24))
    assert left_value > product_of_marginals > right_value
    return {"discount_marginal_tv": F(0), "next_state_marginal_tv": F(0),
            "joint_probability_tv": tv(joint(left), joint(right)),
            "discounted_pushforward_l1": l1(measure(left), measure(right)),
            "left_refine_value": left_value, "right_refine_value": right_value,
            "stop_value": product_of_marginals,
            "incorrect_product_of_marginals": product_of_marginals,
            "opposite_optimal_actions": ["refine", "stop"], "exponential_discount_delta": F(1),
            "holding_time_labels_not_numerically_evaluated": ["ln(2)", "ln(3)"]}


def signed_tv_and_lift_check():
    gamma, bound, epsilon = F(3, 4), F(2), F(1, 8)
    reference = [(F(1, 2), gamma, "good"), (F(1, 2), gamma, "bad")]
    better = [(F(5, 8), gamma, "good"), (F(3, 8), gamma, "bad")]
    worse = [(F(3, 8), gamma, "good"), (F(5, 8), gamma, "bad")]
    values = {"good": bound, "bad": -bound}
    assert tv(joint(better), joint(reference)) == epsilon
    assert tv(joint(worse), joint(reference)) == epsilon
    predicted = continuation(reference, values)
    q_better, q_worse = continuation(better, values), continuation(worse, values)
    e = 2 * gamma * bound * epsilon
    assert predicted == 0 and q_better == e == F(3, 8) and q_worse == -e
    loss = q_better - q_worse
    assert loss == 2 * e == F(3, 4)
    return {"gamma": gamma, "absolute_terminal_bound": bound, "joint_tv": epsilon,
            "measure_l1": l1(measure(better), measure(reference)),
            "reference_action_values": {"better": predicted, "worse": predicted},
            "true_action_values": {"better": q_better, "worse": q_worse},
            "one_step_error": e, "chosen_exact_reference_tie_action": "worse",
            "lifted_policy_loss": loss, "two_e_bound": 2 * e,
            "signed_tv_constant_and_policy_factor_attained": True}


def unequal_mass_check():
    left, right = [(F(1), F(3, 4), "end")], [(F(1), F(1, 2), "end")]
    error = abs(continuation(left, {"end": F(1)}) - continuation(right, {"end": F(1)}))
    norm = l1(measure(left), measure(right))
    assert error == norm == F(1, 4) and norm / 2 == F(1, 8)
    return {"left_discounted_mass": F(3, 4), "right_discounted_mass": F(1, 2),
            "measure_l1": norm, "sup_event_measure_difference": norm,
            "half_l1_is_not_sup_event_for_unequal_masses": norm / 2,
            "constant_continuation_span": F(0), "actual_continuation_error": error}


def two_step_error_check():
    true_r, bar_r = F(3, 16), F(1, 8)
    true_beta, bar_beta = F(3, 4), F(1, 2)
    true_g, bar_g = F(17, 16), F(1)
    true_value = true_r * (1 + true_beta) + true_beta**2 * true_g
    bar_value = bar_r * (1 + bar_beta) + bar_beta**2 * bar_g
    eps_r, eps_beta, terminal_error = F(1, 16), F(1, 4), F(1, 16)
    bar_v1 = bar_r + bar_beta * bar_g
    e1 = eps_r + bar_g * eps_beta + true_beta * terminal_error
    e0_tight = eps_r + bar_v1 * eps_beta + true_beta * e1
    coarse_b1 = bar_r + true_beta * bar_g
    e0_coarse = eps_r + coarse_b1 * eps_beta + true_beta * e1
    assert (true_value, bar_value) == (F(237, 256), F(7, 16))
    assert abs(true_value - bar_value) == e0_tight == F(125, 256)
    assert e0_coarse == F(141, 256) >= e0_tight
    return {"true_value_by_closed_path_sum": true_value,
            "reference_value_by_closed_path_sum": bar_value,
            "reward_error": eps_r, "discount_error": eps_beta, "joint_tv": F(0),
            "terminal_error": terminal_error, "e1": e1,
            "true_value_error": abs(true_value - bar_value),
            "e0_with_exact_reference_value_bound": e0_tight,
            "e0_with_uniform_reward_geometric_bound": e0_coarse}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source = Path(__file__).read_bytes()
    wall_start, cpu_start = time.perf_counter(), time.process_time()
    cases = {
        "exact_affine_operator_under_different_joint_laws": exact_operator_check(),
        "same_marginals_different_clock_continuation_correlation": joint_clock_check(),
        "signed_tv_bound_and_lifted_policy_loss": signed_tv_and_lift_check(),
        "unequal_mass_measure_convention": unequal_mass_check(),
        "two_step_reward_discount_terminal_error": two_step_error_check(),
    }
    wall_seconds, cpu_seconds = time.perf_counter() - wall_start, time.process_time() - cpu_start
    assert Path(__file__).read_bytes() == source
    result = {
        "status": "PASS", "kind": "exact_Fraction_mathematical_check",
        "source_sha256": hashlib.sha256(source).hexdigest(), "source_bytes": len(source),
        "source_context_commit": "67a852a00fc7f1f20013af98e1e28895737d4ae0",
        "python": sys.version, "platform": platform.platform(), "case_groups": len(cases),
        "cases": cases, "math_check_wall_seconds": wall_seconds,
        "math_check_cpu_seconds": cpu_seconds,
        "timing_scope": "Five arithmetic groups only; excludes process startup and result serialization/write.",
        "model_calls": 0, "training_steps": 0, "gpu_or_cloud_jobs": 0,
        "scientific_dataset_or_checkpoint_reads": 0,
        "inputs": "Only rational constants embedded in this source; no random sampling.",
        "publication_scope": "Local source written before one execution; no prior external registration claimed.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, default=str)
        handle.write("\n")
    print(json.dumps({"status": result["status"], "case_groups": len(cases),
                      "wall_seconds": wall_seconds, "cpu_seconds": cpu_seconds,
                      "source_sha256": result["source_sha256"]}, indent=2))


if __name__ == "__main__":
    main()

