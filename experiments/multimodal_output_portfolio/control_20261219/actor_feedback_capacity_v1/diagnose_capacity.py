"""Exact retrospective norm diagnosis of all saved distinct-history aliases."""

from collections import defaultdict
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import struct


ROOT = Path(__file__).resolve().parent
INPUT_SHA = "cc7a535b0d26027d4335ae69a5d43607b1b81a259411ad2d557b3e2ab81edbf2"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def ratio(value):
    return [value.numerator, value.denominator]


def main():
    raw = (ROOT.parent / "actor_feedback_state_v1/FEATURE_RECORDS.json").read_bytes()
    need(hashlib.sha256(raw).hexdigest() == INPUT_SHA, "fixed published training records")
    records = json.loads(raw)["rows"]
    need(len(records) == 72, "complete fixed train set")
    groups = defaultdict(list)
    for row in records:
        groups[row["actor_input_f32_hex"]].append(row)
    need(len(groups) == 40, "old input partition")
    observations = []
    for group in groups.values():
        if len(group) == 1:
            need(group[0]["node"] == 0, "singleton is a root")
            continue
        need(len(group) == 2, "every repeated input is a pair")
        first, second = group
        need(first["context"] == second["context"] and first["c_f32_hex"] == second["c_f32_hex"]
             and first["last_action"] == second["last_action"], "same base input and public action")
        if first["public_history_sha256"] == second["public_history_sha256"]:
            need(first["last_action"] == 0 and first["last_feedback_f32_hex"] == second["last_feedback_f32_hex"],
                 "same text history remains equal")
            continue
        floats = [struct.unpack("<16f", bytes.fromhex(row["last_feedback_f32_hex"])) for row in group]
        need(all(math.isfinite(x) for vector in floats for x in vector), "finite actual F32 features")
        left, right = ([F(x) for x in vector] for vector in floats)
        distance = sum((abs(x - y) for x, y in zip(left, right, strict=True)), F(0))
        probability_bound = 3 * distance
        count_bound = 33 * distance + F(8, 5)
        error_allowance = (2 - count_bound) / 22
        need(F(0) < distance < F(2, 165) and count_bound < 2, "strict ideal integer contrast bound")
        observations.append({
            "context": first["context"], "last_action": first["last_action"],
            "nodes": [first["node"], second["node"]],
            "public_histories": [first["public_history_sha256"], second["public_history_sha256"]],
            "feedback_l1_exact": ratio(distance), "feedback_l1_display": float(distance),
            "ideal_probability_linf_upper": ratio(probability_bound),
            "ideal_count_difference_real_upper": ratio(count_bound),
            "ideal_per_action_integer_contrast_at_most": 1,
            "sufficient_normalized_probability_error_strictly_less_than": ratio(error_allowance),
            "actual_backend_uniform_error_bound_verified": False,
        })
    need(len(observations) == 24, "all distinct-public-history aliases included")
    maximum = max(F(*row["feedback_l1_exact"]) for row in observations)
    allowance = min(F(*row["sufficient_normalized_probability_error_strictly_less_than"]) for row in observations)
    result = {
        "schema": "hepta.public-feedback-capacity.fixed-record-diagnosis.v1", "complete": True,
        "retrospective_diagnosis": True, "pre_registered_performance_experiment": False,
        "input_sha256": INPUT_SHA,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "all_distinct_history_aliases": observations,
        "maximum_feedback_l1": ratio(maximum), "maximum_feedback_l1_display": float(maximum),
        "uniform_sufficient_backend_error_strictly_less_than": ratio(allowance),
        "uniform_sufficient_backend_error_display": float(allowance),
        "actual_backend_uniform_error_bound_verified": False,
        "model_forwards": 0, "solver_calls": 0, "parameter_searches": 0, "parameter_updates": 0,
        "scope": "ideal arithmetic of the fixed shared 5x20 residual with entrywise box [-4,4]; exact F32 feature values; not an all-F32 backend theorem or shared-policy sufficiency",
    }
    with (ROOT / "RESULT.json").open("x") as stream:
        stream.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "all_distinct_history_aliases"}, sort_keys=True))


if __name__ == "__main__":
    main()
