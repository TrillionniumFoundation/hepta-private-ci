"""Independent finite controls, without running an optimizer or native model."""

import argparse
from collections import defaultdict
from copy import deepcopy
from fractions import Fraction
import hashlib
from itertools import product
import json
import math
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    names = ["q24_policy_lp.py", "q24_feature_envelopes.py", "q24_robust_policy_lp.py",
             "gradient_feedback_baseline.py", "cell_head_identity.py"]
    pins = {name: hashlib.sha256((args.source_dir / name).read_bytes()).hexdigest() for name in names}
    sys.path.insert(0, str(args.source_dir.resolve()))
    import numpy as np
    import q24_policy_lp as lp
    import q24_robust_policy_lp as robust
    from cell_head_identity import load_identity_json, verify_cell_head_identity

    q, bound = lp.Q, lp.BOUND
    numerators = sorted({n * q + r for n in range(-3, 4) for r in (-q + 1, -1, 0, 1, q - 1)})
    pair_cases = 0
    for left, right in product(numerators, repeat=2):
        actual = math.trunc(Fraction(left, q)) - math.trunc(Fraction(right, q))
        lower = math.ceil(Fraction(left - right - 2 * (q - 1), q))
        upper_abs = math.floor(Fraction(abs(left - right) + 2 * (q - 1), q))
        assert lower <= actual and abs(actual) <= upper_abs
        pair_cases += 1
    assert (q - 1) - (-q + 1) >= q
    assert math.trunc(Fraction(q - 1, q)) == math.trunc(Fraction(-q + 1, q)) == 0

    parent = {"input_width": 2, "action_width": 2,
              "weights_q24": [q // 2, -q // 3, -q // 5, q // 7, 0, 0, 0, 0],
              "bias_q24": [q // 3, -q // 4, 0, q // 2], "abstain_threshold_q24": q}
    candidate = deepcopy(parent)
    candidate["weights_q24"][0] += 3
    candidate["weights_q24"][3] -= 5
    candidate["bias_q24"][0] -= 2
    candidate["bias_q24"][1] += 4
    grid_cases, grids = 0, []
    for center, radius in product(([0, 0], [-3, 4], [-bound + 2, bound - 2], [bound - 2, -bound + 2]), (0, 3)):
        reference = lp.native_integer_reference(parent, center)
        chosen = reference["unique_action"]
        assert chosen is not None
        row = {"request_id": "finite-grid", "features_q24": center,
               "maximum_logit_change_q24": 2 * bound}
        certificate = robust.box_check(parent, candidate, [("guard", row)], radius)[0]
        domains = [range(max(-bound, c - radius), min(bound, c + radius) + 1) for c in center]
        actual_margins = {"parent": [], "candidate": []}
        actual_drift = [[], []]
        for point in product(*domains):
            outputs = {name: lp.native_integer_reference(head, list(point))
                       for name, head in [("parent", parent), ("candidate", candidate)]}
            for name, result in outputs.items():
                scores = result["action_logits_q24"] + [result["value_q24"], result["uncertainty_q24"]]
                actual_margins[name].append(scores[chosen] - scores[1 - chosen])
                intervals = next(item["score_intervals"] for item in certificate["margin_bounds"] if item["head"] == name)
                assert all(low <= value <= high for (low, high), value in zip(intervals, scores))
            for action in range(2):
                actual_drift[action].append(abs(outputs["candidate"]["action_logits_q24"][action]
                                               - outputs["parent"]["action_logits_q24"][action]))
            grid_cases += 1
        for item in certificate["margin_bounds"]:
            assert item["minimum_integer_margin_lower_bound"] <= min(actual_margins[item["head"]])
        assert all(upper >= max(observed) for upper, observed in zip(
            certificate["guard_logit_change_upper_bounds_q24"], actual_drift))
        assert certificate["passed"]
        grids.append({"center": center, "radius": radius,
                      "actual_minimum_margin": {key: min(values) for key, values in actual_margins.items()},
                      "actual_maximum_drift": [max(values) for values in actual_drift],
                      "certificate": certificate})

    request = load_identity_json(args.request)
    verify_cell_head_identity(request["parent"], request["encoder_digest"], request["generation"])
    point_problem = lp.build_problem(request["parent"], request["plan"]["mask"], request["guards"], request["targets"])
    zero_problem = robust.robust_problem(request, 0)
    assert np.array_equal(point_problem["objective"], zero_problem["objective"])
    assert np.array_equal(point_problem["bounds"], zero_problem["bounds"])

    def grouped(problem):
        result = defaultdict(list)
        for coefficients, rhs in zip(problem["a_ub"], problem["b_ub"]):
            result[tuple(float(value) for value in coefficients)].append(float(rhs))
        return {key: sorted(values) for key, values in result.items()}

    original, zero = grouped(point_problem), grouped(zero_problem)
    assert original.keys() == zero.keys()
    max_roundoff = 0.0
    for key, values in original.items():
        assert len(values) == len(zero[key])
        for left, right in zip(values, zero[key]):
            max_roundoff = max(max_roundoff, abs(left - right))
    assert max_roundoff <= 1e-14
    assert pins == {name: hashlib.sha256((args.source_dir / name).read_bytes()).hexdigest() for name in names}
    result = {"schema": "hepta.independent-q24-robust-controls.v1", "completed": True,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "dependency_sha256": pins,
              "request_sha256": hashlib.sha256(args.request.read_bytes()).hexdigest(),
              "truncation_pair_cases": pair_cases, "enumerated_feature_points": grid_cases, "grids": grids,
              "r0_constraints": len(point_problem["a_ub"]), "r0_variables": len(point_problem["objective"]),
              "r0_same_objective_bounds_coefficients_multiset": True,
              "r0_max_rhs_float_roundoff": max_roundoff, "r0_rhs_float_tolerance": 1e-14,
              "r0_semantics": "same mathematical constraint set; float subtraction association checked within explicit tolerance",
              "native_model_forwards": 0, "solver_calls": 0, "new_task_episodes": 0,
              "claim": "finite arithmetic controls plus independent derivation review, not a proof by enumeration over3072 dimensions"}
    with args.out.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in ["completed", "truncation_pair_cases", "enumerated_feature_points",
                                                  "r0_constraints", "r0_variables", "r0_max_rhs_float_roundoff"]}))


if __name__ == "__main__":
    main()
