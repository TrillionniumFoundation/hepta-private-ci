"""Verify exact expansion of archived section-coordinate transitions.

This replays no model and changes no candidate. Binary64 coordinates are read
from the archived JSON; all squared-distance comparisons use exact Fraction.
"""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import time

SOURCE_SHA = "fcb775933a6baaa2a8aa6201c189c5a874f2d4828b541b0d448ccc8169984eb5"
ARM_THRESHOLDS = {"epsilon_1e-3__inverse": 3,
                  "epsilon_1e-2__inverse": 13,
                  "epsilon_5e-2__inverse": 2}


def vector(values):
    if len(values) != 2 or any(type(v) is not float or not math.isfinite(v) for v in values):
        raise ValueError("two finite recorded binary64 coordinates required")
    return [Fraction.from_float(v) for v in values]


def squared_distance(a, b):
    return sum((x-y)**2 for x, y in zip(a, b))


def rational(value):
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))


def verify(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError("immutable archived result hash differs")
    data = json.loads(raw)
    summary = data["summary"]
    if (data["schema"] != "pft.frozen-j-correction.execution-result.v1"
            or not data["protocol_completed"] or not data["parent_parameters_and_buffers_restored"]
            or summary["all_targets_solved"] or set(summary["arms"]) != set(ARM_THRESHOLDS)):
        raise ValueError("original execution identity or finite failed-arm scope differs")
    output = {}
    for name, threshold in ARM_THRESHOLDS.items():
        arm = summary["arms"][name]
        points = arm["points"]
        if (len(points) != 12 or arm["evaluated_points"] != 12 or arm["status"] != "point_limit"
                or arm["solved"] or not arm["parent_restored"]):
            raise ValueError("original twelve-point failed trajectory required")
        states = []
        for index, point in enumerate(points):
            if (point["index"] != index or not point["model_forward_completed"]
                    or not point["parent_restored"] or point["satisfies_fixed_threshold"]
                    or point["reason"] != "admitted" or point["threshold"] != 1e-6):
                raise ValueError("registered admitted observation changed")
            states.append(vector(point["section_z"]))
            if index+1 < len(points):
                next_z = [z+r for z, r in zip(point["section_z"], point["target_minus_actual"])]
                if next_z != points[index+1]["section_z"]:
                    raise ValueError("archived binary64 recurrence does not reproduce next point")
        comparisons = []
        for index in range(10):
            before = squared_distance(states[index], states[index+1])
            after = squared_distance(states[index+1], states[index+2])
            if before <= 0:
                raise ValueError("distinct adjacent inputs required for this ratio")
            ratio = after/before
            comparisons.append(dict(input_indices=[index, index+1],
                output_indices=[index+1, index+2], squared_lipschitz_ratio=rational(ratio),
                expansion_gt_one=ratio > 1))
        maximum_index = max(range(10), key=lambda i: Fraction(
            int(comparisons[i]["squared_lipschitz_ratio"]["numerator"]),
            int(comparisons[i]["squared_lipschitz_ratio"]["denominator"])))
        maximum = comparisons[maximum_index]
        square = Fraction(int(maximum["squared_lipschitz_ratio"]["numerator"]),
                          int(maximum["squared_lipschitz_ratio"]["denominator"]))
        if square <= threshold**2:
            raise ValueError("claimed exact expansion lower bound not established")
        output[name] = dict(epsilon=arm["epsilon"], comparisons=comparisons,
            maximum_pair=maximum["input_indices"],
            maximum_squared_lipschitz_ratio=rational(square),
            strict_lipschitz_lower_bound=threshold,
            strict_lower_bound_verified_by_integer_comparison=True,
            actual_observation_indices=list(range(12)),
            archived_binary64_recurrence_checks=11,
            fixed_original_residual_threshold=1e-6)
    return dict(schema="pft.frozen-j.exact-noncontraction-review.v1", verified=True,
        source_result_sha256=SOURCE_SHA, source_result_bytes=len(raw),
        source_commit="ed2970a1f59e9e55323c51a4b20930cdede86fd9", arms=output,
        scope="Any deterministic section-coordinate transition reproducing these archived consecutive states cannot be Euclidean nonexpansive on a set containing the exhibited pair.",
        squared_distance_arithmetic="Exact rational arithmetic on the binary64 values represented in the archived JSON; no square root used for acceptance.",
        model_calls=0, candidate_fits=0, new_candidates=0, original_quality_gates_changed=False,
        excludes_other_norms_or_smaller_neighborhoods=False,
        proves_target_unreachable=False, proves_full_network_inverse_impossible=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter_ns()
    result = verify(args.input)
    result["elapsed_nanoseconds"] = time.perf_counter_ns()-started
    result["verifier_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(verified=result["verified"], arms=len(result["arms"]),
                         model_calls=0, candidate_fits=0)))


if __name__ == "__main__":
    main()
