"""Finite rational checks, with no model, task data, RNG, or native execution."""

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def encoded(value):
    return {"numerator": value.numerator, "denominator": value.denominator}


def matvec(matrix, vector):
    return [sum((a * b for a, b in zip(row, vector)), F(0)) for row in matrix]


def main():
    # Newest to oldest: an abstract two-state linear trace, not a Hepta run.
    observation = [[F(1), F(1, 2), F(1, 4)], [F(1), F(1, 4), F(1, 16)]]
    history_a = [F(1, 8), F(0), F(1)]
    history_b = [F(0), F(3, 4), F(0)]
    difference = [a - b for a, b in zip(history_a, history_b)]
    assert matvec(observation, difference) == [F(0), F(0)]
    assert matvec(observation, history_a) == [F(3, 8), F(3, 16)]
    assert matvec(observation, history_a) == matvec(observation, history_b)
    assert history_a[-1] != history_b[-1]
    identity = [[F(int(i == j)) for j in range(3)] for i in range(3)]
    assert matvec(identity, history_a) == history_a
    assert matvec(identity, history_b) == history_b

    # Fixed-context bandit, action 1 reward 1, action 0 reward 0, logit parameter.
    behavior_p, target_p = F(3, 4), F(1, 2)
    correct_current_gradient = target_p * (1 - target_p)
    original_score_expectation = behavior_p * (1 - behavior_p)
    substituted_score_expectation = behavior_p * (1 - target_p)
    corrected_expectation = behavior_p * (target_p / behavior_p) * (1 - target_p)
    assert original_score_expectation == F(3, 16)
    assert substituted_score_expectation == F(3, 8)
    assert corrected_expectation == correct_current_gradient == F(1, 4)

    # Gamma moments use S/T with the response mode fixed at delay T.
    moments = []
    for order in (2, 6, 10):
        mean = F(order, order - 1)
        variance = F(order, (order - 1) ** 2)
        squared_error = variance + (mean - 1) ** 2
        assert squared_error == F(order + 1, (order - 1) ** 2)
        moments.append({"order": order, "mean_over_T": encoded(mean),
                        "variance_over_T_squared": encoded(variance),
                        "mse_about_T_over_T_squared": encoded(squared_error)})

    q = 1 << 24
    per_step = F(1, q)
    four_steps = sum((F(1, 2) ** k for k in range(4)), F(0)) * per_step
    assert four_steps == F(15, 8 * q)
    finite_bound = 1024 * per_step
    assert finite_bound == F(1, 16384)
    result = {
        "schema": "hepta.temporal-credit-exact-algebra.v1",
        "scope": "Finite rational checks of proof examples and moments; not a model or native experiment",
        "source_model_calls": 0, "source_forward_calls": 0, "task_data_generated": 0,
        "rng_calls": 0, "native_tests": 0,
        "two_state_trace": {
            "history_a": [encoded(x) for x in history_a],
            "history_b": [encoded(x) for x in history_b],
            "same_observation": [encoded(x) for x in matvec(observation, history_a)],
            "oldest_values": [encoded(history_a[-1]), encoded(history_b[-1])],
            "three_state_shift_register_recovers_both": True,
            "not_claimed_as_executed_hepta_sparse_histories": True,
        },
        "policy_version_example": {
            "behavior_probability": encoded(behavior_p), "target_probability": encoded(target_p),
            "old_score_expectation": encoded(original_score_expectation),
            "current_score_without_reweighting": encoded(substituted_score_expectation),
            "correct_target_gradient": encoded(correct_current_gradient),
            "importance_corrected_expectation": encoded(corrected_expectation),
            "scope": "One-step fixed-context bandit; not a general recurrent off-policy correction",
        },
        "gamma_mode_matched_moments": moments,
        "no_clipping_q24_error_bounds": {
            "per_step_bound": encoded(per_step), "half_decay_four_steps": encoded(four_steps),
            "at_most_1024_steps_any_decay_in_unit_interval": encoded(finite_bound),
            "requires_same_exact_drives_activations_coefficients_and_zero_initial_error": True,
            "does_not_cover_clipping_or_model_derivative_error": True,
        },
        "checker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    target = Path(__file__).with_name("EXACT_ALGEBRA.v1.json")
    with target.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"output": str(target), "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                      "all_assertions_passed": True, "model_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
