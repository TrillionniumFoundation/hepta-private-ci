#!/usr/bin/env python3
"""Recompute exported OpenWSP scores. This does not run or edit any model."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import sys
import time

UPSTREAM_COMMIT = "e2e6ba0828730b006d80764fe922c226f7729013"
INPUT_GIT_BLOB = "0c8fbe1249463e31297579fb94992d70943fa2fa"
MAIN_SETTINGS = (
    "gpt-6.1-sol", "claude-opus-5-5-high", "claude-sonnet-5-5-high",
    "gpt-6.1-terra", "claude-haiku-5-5-high", "gpt-6-luna",
    "qwen3.8-27b", "minimax-m2.7", "deepseek-v4-flash",
    "inkling-2-mini", "qwen3.8-27b-nothink",
)
GROUP_COUNTS = {"read": 43, "edit": 31, "skill": 94}
SKILLS = ("sql", "tool", "if_q3", "ttt")
VARIANTS = ("hand", "onestep", "open", "search")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    answer = {}
    for key, value in pairs:
        require(key not in answer, "duplicate JSON member")
        answer[key] = value
    return answer


def invalid_constant(value):
    raise ValueError("nonfinite JSON constant")


def mean(values):
    if not values:
        return None
    exact = sum((Fraction.from_float(float(x)) for x in values), Fraction()) / len(values)
    return {"count": len(values), "value": float(exact),
            "binary64_input_exact_mean": {
                "numerator": str(exact.numerator), "denominator": str(exact.denominator)}}


def agree(actual, reported):
    require(type(reported) in (int, float) and math.isfinite(reported), "reported index type")
    error = abs(actual - reported)
    require(error <= 1e-9, "reported index disagrees with recomputed present first pass")
    return error


def audit(raw):
    require(len(raw) <= 300000, "input extent")
    header = b"blob " + str(len(raw)).encode("ascii") + b"\0"
    require(hashlib.sha1(header + raw).hexdigest() == INPUT_GIT_BLOB, "input Git blob identity")
    data = json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    cells, models = data["cells"], data["models"]
    require(data["version"] == "v8" and data["core_cells"] == 168
            and data["items"] == 152, "frozen export identity")
    require(type(cells) is list and len(cells) == 168, "cell count")
    require(type(models) is list and len(models) == 15, "setting count")
    keys = [cell["item"] + "|" + cell["level"] for cell in cells]
    require(len(set(keys)) == 168 and len({c["item"] for c in cells}) == 145,
            "unique scored cells and tasks")
    require({g: sum(c["group"] == g for c in cells) for g in GROUP_COUNTS} == GROUP_COUNTS,
            "family counts")
    require(len({m["id"] for m in models}) == 15, "unique model setting IDs")
    by_model = {m["id"]: m for m in models}
    require(set(MAIN_SETTINGS) <= set(by_model), "paper main settings")
    settings, errors = [], []
    for model in models:
        scores = model["scores"]
        require(type(scores) is dict and set(scores) <= set(keys), "unregistered score cell")
        present = {}
        second_count = 0
        for key, passes in scores.items():
            require(type(passes) is list and len(passes) == 2, "two exported pass slots")
            for value in passes:
                require(value is None or (type(value) in (int, float)
                        and math.isfinite(value) and 0 <= value <= 100), "score domain")
            if passes[0] is not None:
                present[key] = passes[0]
            second_count += passes[1] is not None
        require(type(model["coverage"]) is int and model["coverage"] == len(present), "coverage")
        require(type(model["complete"]) is bool and model["complete"] == (len(present) == 168),
                "completeness flag")
        overall = mean(list(present.values()))
        require(overall is not None, "empty published setting")
        error = agree(overall["value"], model["index"])
        errors.append(error)
        family = {}
        for group, count in GROUP_COUNTS.items():
            selected = [present[k] for c, k in zip(cells, keys)
                        if c["group"] == group and k in present]
            family[group] = {"expected_cells": count, "mean_over_present": mean(selected)}
            if selected:
                errors.append(agree(family[group]["mean_over_present"]["value"],
                                    model["sub"][group]["index"]))
        settings.append({
            "id": model["id"], "setting": model["setting"],
            "paper_main_setting": model["id"] in MAIN_SETTINGS,
            "present_first_pass": len(present), "missing_first_pass": 168 - len(present),
            "second_pass_present_but_not_used": second_count,
            "reported_index": model["index"], "mean_over_present_first_pass": overall,
            "comparable_full_168_cell_index": overall["value"] if len(present) == 168 else None,
            "absolute_aggregation_error": error, "family": family,
        })
    pairs = []
    for item in sorted({c["item"] for c in cells if c["group"] == "edit"}):
        if item + "|weights" in keys and item + "|full" in keys:
            pairs.append(item)
    require(len(pairs) == 14, "paired edit task count")
    paired_settings = []
    for model in models:
        if not model["complete"]:
            continue
        rows = [{"item": item, "weights": model["scores"][item + "|weights"][0],
                 "full": model["scores"][item + "|full"][0]} for item in pairs]
        paired_settings.append({
            "id": model["id"], "rows": rows,
            "weights_mean": mean([r["weights"] for r in rows]),
            "full_mean": mean([r["full"] for r in rows]),
            "positive_differences": sum(r["full"] > r["weights"] for r in rows),
            "negative_differences": sum(r["full"] < r["weights"] for r in rows),
            "equal_differences": sum(r["full"] == r["weights"] for r in rows),
        })
    model = by_model["gpt-6.1-sol"]
    variant_rows = [
        {"skill": skill, **{v: model["scores"]["K_" + skill + "__" + v + "|full"][0]
                           for v in VARIANTS}} for skill in SKILLS
    ]
    return {
        "schema": "hepta.openwsp.published-score-arithmetic-audit.v1",
        "status": "PASS_PUBLISHED_ARITHMETIC_ONLY",
        "upstream_commit": UPSTREAM_COMMIT, "input_git_blob": INPUT_GIT_BLOB,
        "input_bytes": len(raw), "input_sha256": hashlib.sha256(raw).hexdigest(),
        "input_built": data["built"],
        "declared_tasks": 152, "scored_tasks": 145, "practice_tasks_excluded": 7,
        "scored_cells": 168, "family_counts": GROUP_COUNTS,
        "published_settings": 15, "complete_settings": sum(m["complete"] for m in models),
        "paper_main_settings": list(MAIN_SETTINGS),
        "first_pass_scores_audited": sum(s["present_first_pass"] for s in settings),
        "largest_absolute_aggregation_error": max(errors),
        "settings": settings, "paired_edit_settings": paired_settings,
        "gpt_four_skill_variant_rows": variant_rows,
        "gpt_four_skill_variant_means": {
            v: mean([row[v] for row in variant_rows]) for v in VARIANTS},
        "not_claimed": [
            "A new model, task, agent, or weight-edit reproduction.",
            "An independent rescore from raw responses, keys, or edited checkpoints.",
            "Reproduction of bootstrap confidence intervals or model seed variance.",
            "An accuracy interpretation of a normalized improvement index.",
            "An all-cell ranking for an incomplete setting.",
            "A matched-compute or independent-seed causal comparison of the four variants.",
            "Preservation of unscored abilities, inference speed, or end-to-end lifecycle savings.",
        ],
        "work": {"new_model_runs": 0, "new_forward_passes": 0,
                 "new_weight_edits": 0, "new_training": 0, "new_resampling": 0},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    start = time.perf_counter()
    with args.input.open("rb") as stream:
        raw = stream.read(300001)
    result = audit(raw)
    result["audit_wall_seconds"] = time.perf_counter() - start
    result["process_cpu_seconds_through_audit"] = time.process_time()
    payload = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with args.output.open("xb") as stream:
        stream.write(payload)
    print(json.dumps({"status": result["status"], "bytes": len(payload),
                      "sha256": hashlib.sha256(payload).hexdigest(),
                      "scores_audited": result["first_pass_scores_audited"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
