#!/usr/bin/env python3
"""Exact counterexamples delimiting Cell adaptation; no model/host execution.

These are new, reproducible derivations, not a recovery of lost commit bytes.
Fractions avoid tolerance choices and floating-point solver assumptions.
"""

import json
from fractions import Fraction as F
from pathlib import Path
from time import perf_counter_ns


def matrix_sum(rows):
    width = len(rows[0])
    return [
        [sum(F(row[i]) * F(row[j]) for row in rows) for j in range(width)]
        for i in range(width)
    ]


def solve(matrix, rhs):
    """Exact elimination, used only to display the distinct optima."""
    width = len(rhs)
    augmented = [list(map(F, row)) + [F(y)] for row, y in zip(matrix, rhs)]
    for column in range(width):
        pivot = next(i for i in range(column, width) if augmented[i][column])
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        scale = augmented[column][column]
        augmented[column] = [value / scale for value in augmented[column]]
        for row in range(width):
            if row == column:
                continue
            scale = augmented[row][column]
            augmented[row] = [
                a - scale * b
                for a, b in zip(augmented[row], augmented[column])
            ]
    result = [row[-1] for row in augmented]
    assert all(
        sum(F(a) * b for a, b in zip(row, result)) == y
        for row, y in zip(matrix, rhs)
    )
    return result


def ridge(rows):
    gram = matrix_sum(rows)
    normal = [
        [value + (i == j) for j, value in enumerate(row)]
        for i, row in enumerate(gram)
    ]
    rhs = [sum(F(row[j]) for row in rows) for j in range(len(rows[0]))]
    return gram, rhs, solve(normal, rhs)


def truncate_half(value):
    return (1 if value >= 0 else -1) * (abs(value) // 2)


def encode(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    return value


def controls():
    result = {}

    # One observation, original parent zero, ridge coefficient one.
    parent = F(0)
    updated = []
    for _ in range(4):
        parent = (1 + parent) / 2
        updated.append(parent)
    old_objective = [(weight - 1) ** 2 + weight ** 2 for weight in updated]
    assert updated == [F(1, 2), F(3, 4), F(7, 8), F(15, 16)]
    assert old_objective[0] == F(1, 2)
    assert old_objective[1] == F(5, 8) > old_objective[0]
    result["reusing_one_event_with_new_prior"] = {
        "parents_after_each_fit": updated,
        "original_fixed_objective": old_objective,
        "conclusion": "A changed parent changes the objective, not the evidence.",
    }

    # Different IDs permit multiplicity; identical information need not grow.
    one_copy = F(1, 2)
    three_copies = F(3, 4)
    assert 2 * one_copy - 1 == 0
    assert 4 * three_copies - 3 == 0
    result["new_row_ids_do_not_prove_new_information"] = {
        "one_copy_optimum": one_copy,
        "three_copies_optimum": three_copies,
        "normal_residuals": [F(0), F(0)],
        "conclusion": "Both certificates may be exact for different multiplicities.",
    }

    left = [-2, -2, 1, 3]
    right = [-3, -1, 2, 2]
    left_old = ridge([(x, 1) for x in left])
    right_old = ridge([(x, 1) for x in right])
    assert left_old == right_old
    left_new = ridge([(x, 1, max(x, 0)) for x in left])
    right_new = ridge([(x, 1, max(x, 0)) for x in right])
    assert left_new[0] != right_new[0]
    assert left_new[2] != right_new[2]
    assert left_new[0][2][2] == 10
    assert right_new[0][2][2] == 8
    result["new_relu_column_not_recoverable_from_old_moments"] = {
        "left_inputs": left,
        "right_inputs": right,
        "shared_old_gram_rhs_optimum": left_old,
        "left_new_gram_rhs_optimum": left_new,
        "right_new_gram_rhs_optimum": right_new,
        "equality_scope": "Numeric Gram/RHS only; row, source and input commitments may differ.",
        "conclusion": "The same old moments require different expanded moments.",
    }

    # Actual raw Q24 arithmetic, including truncation toward zero and Q bias.
    q = 1 << 24
    left_old_q24 = matrix_sum([(x, q) for x in left])
    right_old_q24 = matrix_sum([(x, q) for x in right])
    assert left_old_q24 == right_old_q24
    left_new_q24 = matrix_sum([(truncate_half(x), q) for x in left])
    right_new_q24 = matrix_sum([(truncate_half(x), q) for x in right])
    assert left_new_q24[0][1] == -q
    assert right_new_q24[0][1] == q
    result["quantized_linear_transform_not_exact_moment_transport"] = {
        "raw_q24_inputs_left": left,
        "raw_q24_inputs_right": right,
        "shared_old_gram": left_old_q24,
        "left_new_gram": left_new_q24,
        "right_new_gram": right_new_q24,
        "scope": "This counterexample does not exclude lattice-preserving special cases.",
        "conclusion": "Real linear coordinate transport does not include truncation.",
    }

    # A second identical constant column changes the norm penalty, not its span.
    old_weight = F(1, 2)
    new_weights = [F(1, 3), F(1, 3)]
    old_value = (old_weight - 1) ** 2 + old_weight ** 2
    new_value = (sum(new_weights) - 1) ** 2 + sum(w * w for w in new_weights)
    assert old_value - new_value == F(1, 6)
    result["redundant_feature_objective_gain"] = {
        "old_objective": old_value,
        "expanded_objective": new_value,
        "apparent_gain_without_new_function_space": old_value - new_value,
        "conclusion": "Topology selection must distinguish a changed induced regularizer from new function space.",
        "scope": "No claim that the changed model cannot improve held-out performance.",
    }

    # Deleting the only newly accumulated row leaves the already-trained prior.
    original_prior = F(0)
    trained_prior = F(1, 2)
    after_subtracting_all_current_data = trained_prior
    assert after_subtracting_all_current_data != original_prior
    result["subtracting_current_moments_does_not_unlearn_parent"] = {
        "counterfactual_original_prior": original_prior,
        "previously_trained_parent": trained_prior,
        "empty_current_dataset_optimum": after_subtracting_all_current_data,
        "current_hepta_empty_fit_executed": False,
        "scope": "Mathematical limit example; the current Hepta API rejects empty samples.",
        "conclusion": "Deletion of ancestor influence needs an ancestry-aware policy.",
    }
    return result


def main():
    started = perf_counter_ns()
    result = controls()
    payload = {
        "profile": "cell-exact-obstruction-derivations-v1",
        "control_count": len(result),
        "all_exact_controls_passed": True,
        "production_runtime_qualified": False,
        "model_training_executed": False,
        "claims_new_empirical_model_performance": False,
        "elapsed_nanos": perf_counter_ns() - started,
        "controls": encode(result),
    }
    output = Path(__file__).with_name("EXACT_OBSTRUCTIONS.json")
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: value for key, value in payload.items() if key != "controls"}))


if __name__ == "__main__":
    main()
