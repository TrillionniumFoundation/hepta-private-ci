"""Verify fixed-endpoint aggregate identities without rerunning any model."""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path


EXPECTED = "16af33ceaec7a54e52f9ade393596ea0a233b56219ef3f6e51e5e9b471d39bae"


def fraction(value):
    numerator, denominator = value
    return Fraction(int(numerator, 16), int(denominator, 16))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.input.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("SOURCE_SHA_MISMATCH")
    data = json.loads(raw)
    if data["status"] != "COMPLETED" or not data["all_input_pins_unchanged"]:
        raise ValueError("INCOMPLETE_OR_CHANGED")
    if data["new_actor_calls"] != 4 * data["complete_states"] or data["value_cost"]["fresh_value_updates"] != 8 * data["complete_states"]:
        raise ValueError("FORWARD_OR_VALUE_COUNTER_MISMATCH")
    if data["statistical_status"]["new_alpha_allocated"] != "0" or data["selection_or_weight_adjustment_on_holdout"]:
        raise ValueError("UNEXPECTED_SELECTION_OR_TEST")
    if data["accepted_world_slots"] != 128 or data["unique_new_physical_signatures"] != 128 or len(data["world_archives"]) != 128:
        raise ValueError("WORLD_COUNT")
    summary, checks, rows = data["summary"], 0, []
    for split, size in (("iid", 64), ("ood", 64), ("all", 128)):
        group = summary[split]
        if group["worlds"] != size or group["world_law_pairs"] != 2 * size:
            raise ValueError("SPLIT_SIZE")
        for label, pair in group["planned_pairwise"].items():
            for law, stats in pair["laws"].items():
                exact_mean = fraction(stats["mean_exact"])
                first = fraction(group["arms"][pair["first"]]["laws"][law]["absolute_root_mean_exact"])
                second = fraction(group["arms"][pair["second"]]["laws"][law]["absolute_root_mean_exact"])
                if exact_mean != first - second or float(exact_mean) != stats["mean"]:
                    raise ValueError("PAIRED_EXACT_MEAN")
                if sum(stats[k] for k in ("positive_roots", "negative_roots", "zero_roots")) != size or stats["n"] != size:
                    raise ValueError("ROOT_COUNTS")
                if stats["statistical_test"] or stats["confidence_or_simultaneous_coverage"] or stats["alpha_allocated"] != "0":
                    raise ValueError("UNEXPECTED_INFERENTIAL_CLAIM")
                if split == "all":
                    expected = sum(fraction(summary[d]["planned_pairwise"][label]["laws"][law]["mean_exact"]) for d in ("iid", "ood")) / 2
                    if exact_mean != expected:
                        raise ValueError("EXACT_DOMAIN_POOLING")
                    checks += 1
                checks += 3
                rows.append({"split": split, "comparison": label, "law": law, "mean": stats["mean"], "minimum": stats["minimum"], "maximum": stats["maximum"], "positive": stats["positive_roots"], "equal": stats["zero_roots"], "negative": stats["negative_roots"]})
    floor = {split: {arm: values["below_floor_any_law_worlds"] for arm, values in group["fixed_endpoint_root_floors"].items()} for split, group in summary.items()}
    for arm in ("direct_a3_f32", "matched_bp4_f32"):
        if floor["all"][arm] != floor["iid"][arm] + floor["ood"][arm]:
            raise ValueError("FLOOR_DOMAIN_POOLING")
        checks += 1
    result = {
        "schema": "hepta.saved-fresh128-reconciliation.v1",
        "scope": "Read-only recovery and aggregate consistency audit of an already-completed fixed-endpoint experiment.",
        "source_sha256": EXPECTED, "source_bytes": len(raw),
        "source_protocol_sha256": data["protocol_sha256"],
        "statistical_status": data["statistical_status"],
        "original_actor_calls": data["new_actor_calls"],
        "original_complete_states": data["complete_states"],
        "new_actor_calls_in_this_recovery": 0,
        "new_worlds_or_optimizer_steps_in_this_recovery": 0,
        "new_exact_aggregate_identity_checks": checks,
        "original_wall_seconds_including_import": data["wall_seconds_including_import"],
        "world_floor_violations": floor, "rows": rows,
        "limitations": [
            "Two laws on one world are paired evaluations, not two independent worlds.",
            "This checks saved exact aggregate arithmetic and counters; it does not independently rerun saved per-world graphs or Actor provenance.",
            "A3 and BP4 share 161 exposed design worlds but have different optimization paths, realized constraints, and compute budgets.",
            "The new 128 worlds are now exposed. No new candidate is selected or adjusted using them.",
            "Exploratory alpha zero: no significance, confidence-coverage, admission, or deployment claim.",
        ],
    }
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")


if __name__ == "__main__":
    main()
