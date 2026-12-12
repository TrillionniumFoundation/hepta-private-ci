"""Exact, reproducible counterexamples for protected Q24 cell-head edits.

This is a numerical deployment probe, not a foundation-model benchmark.
The integer evaluation mirrors CellHeadV1::evaluate's accumulator / Q rule.
All preservation assertions use Python integers or Fraction; no floating
rank tolerance is used to decide exact feasibility.
"""
from __future__ import annotations

import hashlib
import json
from fractions import Fraction
from pathlib import Path

Q = 1 << 24


def trunc_div(a: int, b: int) -> int:
    return (1 if a >= 0 else -1) * (abs(a) // b)


def nearest_away(x: Fraction) -> int:
    sign = 1 if x >= 0 else -1
    x = abs(x)
    return sign * ((2 * x.numerator + x.denominator) // (2 * x.denominator))


def evaluate(weights: list[list[int]], bias: list[int], x: list[int]) -> list[int]:
    out = []
    for w, b in zip(weights, bias, strict=True):
        accumulator = b * Q + sum(a * f for a, f in zip(w, x, strict=True))
        out.append(trunc_div(accumulator, Q))
    return out


def winner(scores: list[int]) -> int:
    # All declared examples have a strict winner, so tie conventions are irrelevant.
    best = max(scores)
    assert scores.count(best) == 1
    return scores.index(best)


def exact_score(w: list[Fraction], x: list[int]) -> Fraction:
    return sum((a * Fraction(f, Q) for a, f in zip(w, x, strict=True)), Fraction(0))


def quantization_breaks_protection() -> dict:
    # A semantic one-hot action head with two outputs and an 8-dimensional key.
    # Parent's action 1 wins by exactly one Q24 integer unit on both keys.
    old_key = [Q, Q // 2] * 4
    new_key = [Q, 0] * 4
    parent = [[0] * 8, [0] * 8]
    bias = [0, 1]
    continuous_delta = [Fraction(3, 5 * Q), Fraction(-6, 5 * Q)] * 4
    assert exact_score(continuous_delta, old_key) == 0
    rounded_delta = [nearest_away(v * Q) for v in continuous_delta]
    rounded = [rounded_delta, [0] * 8]
    # The integer repair preserves the new-key output of the rounded edit.
    # Among integer vectors with sum(a_i)=4 and sum(b_i)=-8, equal allocation
    # uniquely minimizes the squared distance to the specified continuous edit.
    repaired = [[1, -2] * 4, [0] * 8]
    base_old = evaluate(parent, bias, old_key)
    rounded_old = evaluate(rounded, bias, old_key)
    repair_old = evaluate(repaired, bias, old_key)
    rounded_new = evaluate(rounded, bias, new_key)
    repair_new = evaluate(repaired, bias, new_key)
    assert base_old == [0, 1]
    assert rounded_old == [2, 1]
    assert repair_old == base_old
    assert rounded_new == repair_new == [4, 1]
    assert winner(base_old) == 1 and winner(rounded_old) == 0
    assert winner(repair_old) == 1 and winner(repair_new) == 0
    return {
        "name": "rounding_an_exact_real_nullspace_edit_changes_deployed_action",
        "feature_width": 8,
        "old_feature_q24": old_key,
        "new_feature_q24": new_key,
        "parent_bias_q24": bias,
        "continuous_delta": [str(v) for v in continuous_delta],
        "continuous_old_score_delta": "0",
        "continuous_new_score_delta": str(exact_score(continuous_delta, new_key)),
        "independently_rounded_delta_q24": rounded_delta,
        "repaired_delta_q24": repaired[0],
        "old_logits": {"parent": base_old, "rounded": rounded_old, "repair": repair_old},
        "new_logits": {"rounded": rounded_new, "repair": repair_new},
        "old_action": {"parent": 1, "rounded": 0, "repair": 1},
        "new_action": {"rounded": 0, "repair": 0},
        "repair_preserves_exact_accumulator": True,
        "repair_preserves_requested_deployed_new_logits": True,
    }


def numerical_nullspace_is_not_exact() -> dict:
    # Real protected matrix diag(1, 1/Q) is exactly full rank. A tolerance
    # 1e-6 SVD truncation removes its second singular direction incorrectly
    # if interpreted as an EXACT, rather than approximate, nullspace.
    old_keys = [[Q, 0], [0, 1]]
    new_key = [0, Q]
    parent = [[0, 0], [0, 0]]
    bias = [0, 1]
    proposed = [[0, 2 * Q], [0, 0]]
    base = [evaluate(parent, bias, x) for x in old_keys]
    candidate = [evaluate(proposed, bias, x) for x in old_keys]
    assert Q * 1 - 0 * 0 == Q  # Exact determinant of the integer matrix.
    assert base == [[0, 1], [0, 1]]
    assert candidate == [[0, 1], [2, 1]]
    assert winner(base[1]) != winner(candidate[1])
    # Requested new logit 2 is impossible while preserving exactly the old
    # second deployed logit: old=trunc(delta_q24/Q)=0 implies |delta_q24|<Q,
    # whereas new=delta_q24=2Q.
    return {
        "name": "small_singular_value_is_not_an_exact_null_direction",
        "protected_feature_q24": old_keys,
        "protected_matrix_integer_determinant": Q,
        "protected_matrix_exact_real_rank": 2,
        "singular_values_real": [1.0, 1.0 / Q],
        "illustrative_absolute_svd_cutoff": 1e-6,
        "cutoff_would_report_rank": 1,
        "proposed_action0_delta_q24": proposed[0],
        "old_logits_parent": base,
        "old_logits_candidate": candidate,
        "maximum_real_protected_score_drift": str(Fraction(2, Q)),
        "requested_new_logits": evaluate(proposed, bias, new_key),
        "exact_preservation_and_requested_new_logit_jointly_feasible": False,
        "guard_outcome": "reject_or_relax_explicit_requirement; do_not_claim_exact_preservation",
    }


def supervision_and_population() -> dict:
    # Truth varies by domain, but both teachers are deterministic constants.
    # Without the domain in the representation, every student output is shared.
    labels = [0, 1]
    teacher_a = [0, 0]
    teacher_b = [1, 1]
    uniform_probability_of_one = [Fraction(1, 2)] * 2
    oracle = [teacher_a[0], teacher_b[1]]
    assert oracle == labels
    # Brier risk is minimized by 1/2 at constant features, irrespective of
    # how many times the same balanced trajectories are duplicated.
    brier = sum((p - y) ** 2 for p, y in zip(uniform_probability_of_one, labels)) / 2
    eps, horizon = Fraction(1, 100), 100
    failure = 1 - (1 - eps) ** horizon
    expected_cost = sum((1 - (1 - eps) ** t for t in range(1, horizon + 1)), Fraction(0))
    return {
        "name": "population_and_passive_imitation_do_not_supply_missing_information",
        "teacher_accuracy": {"a": 0.5, "b": 0.5},
        "feature_aware_router_accuracy": 1.0,
        "constant_feature_best_randomized_accuracy": 0.5,
        "constant_feature_optimal_brier": str(brier),
        "duplicating_identical_users_changes_information": False,
        "passive_trace_example": {
            "per_teacher_state_error": float(eps),
            "horizon": horizon,
            "student_failure_probability": float(failure),
            "expected_absorbing_failure_steps": float(expected_cost),
            "teacher_state_distribution": "only the safe path",
            "student_error_state": "absorbing failure, never labeled in teacher-only traces",
        },
    }


def main() -> None:
    here = Path(__file__).resolve().parent
    source = Path("/workspace/scratch/b611a3297530/hepta-private-ci/codex-rs/hepta-neuron/src/cell_head.rs")
    results = {
        "protocol": "q24-protection-probe-v1",
        "created_utc_date": "2026-12-07",
        "numeric_scale": Q,
        "arithmetic": "integer/Fraction; float only when formatting illustrative rates",
        "source": {
            "path": str(source),
            "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "reproduced_semantics": "score=trunc_toward_zero((bias_q24*Q+sum(w_q24*x_q24))/Q)",
            "scope": "independent reproduction of the documented integer formula, not a full production integration test",
        },
        "cases": [quantization_breaks_protection(), numerical_nullspace_is_not_exact(), supervision_and_population()],
    }
    out = here / "q24_protection_results.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
