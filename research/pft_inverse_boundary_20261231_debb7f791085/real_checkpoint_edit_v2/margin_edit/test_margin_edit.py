"""Small analytic correctness cases, not model-quality or speed experiments."""

import json
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np

from margin_edit import NumericalPolicy, choice_constraints, solve_minimum_norm, verify_candidate


def run():
    started = time.perf_counter()
    policy = NumericalPolicy()
    cases = []
    # delta_0=0 is protected. The two inequalities force delta_1>=2, delta_2>=3.
    k = np.array([[1.0], [0.0], [0.0]])
    d = np.array([[7.0, 1.0, 0.0], [-9.0, 0.0, 1.0]])
    result = solve_minimum_norm(d, np.array([2.0, 3.0]), k, 4.0, policy)
    assert result["status"] == "NUMERICALLY_VERIFIED_CANDIDATE", result
    assert np.max(np.abs(result["delta"] - [0.0, 2.0, 3.0])) < 1e-10
    assert abs(result["primal_objective"] - 6.5) < 1e-10
    cases.append({"name": "analytic_protected_minimum", "passed": True,
                  "delta": result["delta"].tolist(), "dual_gap": result["dual_gap"]})
    capped = solve_minimum_norm(d, np.array([2.0, 3.0]), k, 3.0, policy)
    assert capped["status"] == "REJECTED_OR_UNRESOLVED"
    assert not capped["verification"]["within_norm_cap"]
    cases.append({"name": "actual_norm_cap_rejects", "passed": True})
    impossible = solve_minimum_norm(np.array([[1.0], [-1.0]]), np.ones(2),
                                    np.empty((1, 0)), 10.0, policy)
    assert impossible["status"] == "NO_NUMERICALLY_FEASIBLE_START"
    # Exact independent contradiction: adding the constraints gives 0 >= 2.
    cases.append({"name": "opposite_required_margins", "passed": True,
                  "exact_combined_left": 0, "exact_combined_right": 2})
    full = solve_minimum_norm(np.eye(2), np.ones(2), np.eye(2), 10.0, policy)
    assert full["status"] == "NO_DIRECTION_IN_DECLARED_NUMERICAL_SUBSPACE"
    satisfied = solve_minimum_norm(np.eye(2), -np.ones(2), np.eye(2), 0.0, policy)
    assert satisfied["status"] == "ALREADY_SATISFIED"
    assert np.array_equal(satisfied["delta"], np.zeros(2))
    cases.append({"name": "full_protection_zero_and_nonzero_targets", "passed": True})
    loose_rank = NumericalPolicy(rank_relative=1e-3, protection_absolute=1e-9)
    truncated = solve_minimum_norm(np.array([[0.0, 1.0]]), np.ones(1),
                                   np.diag([1.0, 1e-4]), 2.0, loose_rank)
    assert truncated["status"] == "REJECTED_OR_UNRESOLVED"
    assert truncated["verification"]["protection_residual_max_abs"] > 1e-5
    cases.append({"name": "original_protection_rejects_rank_truncation", "passed": True})
    features = np.array([[[0.0, 1.0], [1.0, 0.0], [0.0, 0.0]]])
    parent = np.array([1.0, 0.0])
    dc, bc, pairs = choice_constraints(features, np.array([0]), parent, 0.5)
    solved = solve_minimum_norm(dc, bc, np.empty((2, 0)), 2.0, policy)
    new_logits = features[0] @ (parent + solved["delta"])
    assert solved["status"] == "NUMERICALLY_VERIFIED_CANDIDATE"
    assert new_logits[0] - max(new_logits[1:]) >= 0.5 - 1e-10
    assert pairs == [(0, 0, 1), (0, 0, 2)]
    cases.append({"name": "labels_to_actual_choice_differences", "passed": True,
                  "logits": new_logits.tolist()})
    overflow = verify_candidate([2.0, 2.0], [[1e308, -1e308]], [1.0],
                                np.empty((2, 0)), 3.0, policy)
    assert not overflow["accepted_numeric_constraints"]
    assert not overflow["arithmetic_finite"]
    tiny = verify_candidate([1e-200], [[1.0]], [0.0], np.empty((1, 0)), 0.0, policy)
    assert tiny["delta_l2"] == 1e-200
    assert not tiny["accepted_numeric_constraints"]
    cases.append({"name": "peer_overflow_and_zero_budget_underflow", "passed": True})
    return {"schema": "pft.margin-analytic-correctness.v1",
            "scope": "small analytic numerical checks, no real checkpoint or encoder forward",
            "policy": asdict(policy), "cases": cases,
            "wall_seconds": time.perf_counter() - started}


if __name__ == "__main__":
    result = run()
    Path("analytic_checks.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
