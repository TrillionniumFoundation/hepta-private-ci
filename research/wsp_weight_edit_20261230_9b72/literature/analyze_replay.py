"""Descriptive analysis of frozen replay output; never runs a model or tunes edits."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def wilson(successes, total):
    z = 1.959963984540054
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    radius = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return [centre - radius, centre + radius]


def paired(candidate, reference):
    if len(candidate) != len(reference):
        raise ValueError("Paired score lengths differ")
    fixed = sum(bool(c) and not bool(r) for c, r in zip(candidate, reference))
    broken = sum(bool(r) and not bool(c) for c, r in zip(candidate, reference))
    discordant = fixed + broken
    probability = (min(1.0, 2 * sum(math.comb(discordant, k) for k in range(min(fixed, broken) + 1)) / (2 ** discordant))
                   if discordant else 1.0)
    return {"fixed": fixed, "broken": broken, "discordant": discordant,
            "accuracy_difference": (fixed - broken) / len(candidate),
            "exact_mcnemar_two_sided_descriptive_p": probability}


def analyze(path):
    raw = path.read_bytes()
    report = json.loads(raw)
    conditions = report.get("conditions", {})
    output = {"schema": "hepta.wsp.replay_analysis.v1", "input_sha256": hashlib.sha256(raw).hexdigest(),
              "input_bytes": len(raw), "science_status": report.get("status"),
              "published_score_checks": report.get("published_score_checks"),
              "restore_generations_equal": report.get("restore_generations_equal"),
              "finally_restored": report.get("finally_restored"),
              "all_recorded_restoration_checks_pass": all(x["bitwise_equal_touched_tensors"] for x in report.get("restoration_checks", [])),
              "conditions": {}, "paired_comparisons": {},
              "inference_scope": "Fixed 114-example capital task only. Intervals and paired tests are descriptive; no claim of independent country sampling, universal capability, preservation, training comparison, Hepta NDU, or editor-search replication.",
              "random_direction_scope": "Three predetermined random directions are controls, not an estimate of the complete random-edit distribution."}
    for name, condition in conditions.items():
        scores = {}
        for field in ["correct", "strict_correct"]:
            flags = condition[field]
            if not flags or any(type(x) is not bool for x in flags):
                raise ValueError("Malformed per-example scores")
            successes = sum(flags)
            scores[field] = {"correct": successes, "n": len(flags), "accuracy": successes / len(flags),
                             "wilson95_descriptive": wilson(successes, len(flags))}
        scores["wall_seconds"] = condition["wall_seconds"]
        scores["forward_calls"] = condition["forward_calls"]
        scores["forward_input_slots"] = condition["forward_input_slots"]
        output["conditions"][name] = scores
    if "author_delta" in conditions:
        for name in ["base_zero_shot", "base_16_shot", "random_42", "random_137", "random_271"]:
            if name in conditions:
                output["paired_comparisons"]["author_vs_" + name] = {
                    field: paired(conditions["author_delta"][field], conditions[name][field])
                    for field in ["correct", "strict_correct"]}
    if "base_zero_shot" in conditions and "restored_zero_shot" in conditions:
        output["restore_raw_exact_count"] = sum(a == b for a, b in zip(
            conditions["base_zero_shot"]["raw_generations"], conditions["restored_zero_shot"]["raw_generations"]))
    for key in ["total_wall_seconds", "forward_totals", "cuda_peak_allocated_bytes", "cuda_peak_reserved_bytes",
                "max_rss_platform_units", "gpu_name", "backward_steps", "editor_api_calls"]:
        if key in report:
            output[key] = report[key]
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Preserve prior analysis; use a fresh path")
    value = analyze(args.result)
    args.output.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "science_status": value["science_status"],
                      "conditions": len(value["conditions"])}))
