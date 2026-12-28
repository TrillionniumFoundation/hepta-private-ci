#!/usr/bin/env python3
"""Summarize all original observations; only jointly accepted pairs get ratios."""

import argparse
from collections import Counter
import json
from pathlib import Path
import statistics

from execution_support_v1 import checked_file
from execution_support_v1 import file_record
from execution_support_v1 import write_json_new


def distribution(values):
    if not values:
        return None
    return {"count": len(values), "minimum": min(values),
            "median": statistics.median(values), "maximum": max(values)}


def ratio(numerator, denominator):
    if denominator <= 0:
        return None
    return numerator / denominator


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    finish_path = args.campaign / "CAMPAIGN_FINISH.json"
    finish = json.loads(finish_path.read_bytes())
    if not finish["all_96_complete"] or len(finish["completed_observations"]) != 96:
        raise ValueError("incomplete campaign: retain it without a successful-only summary")
    records = {}
    for observation in finish["completed_observations"]:
        report = json.loads(checked_file(observation["report"]["path"], observation["report"]))
        command = json.loads(checked_file(
            observation["command_receipt"]["path"], observation["command_receipt"]
        ))
        key = (observation["case_id"], observation["repetition"], observation["arm"])
        if key in records:
            raise ValueError("duplicate observation identity")
        records[key] = {"report": report, "command": command,
                        "publication": observation["publication"]}
    quality = []
    matched = []
    costs = []
    for case_id in [f"C{index:02}" for index in range(1, 9)]:
        for arm in ("Q", "G"):
            selected = [records[(case_id, repetition, arm)] for repetition in range(6)]
            reports = [row["report"] for row in selected]
            failures = Counter(
                (row.get("failure_stage"), row.get("failure"))
                for row in reports if not row["accepted"]
            )
            quality.append({
                "case_id": case_id, "arm": arm,
                "accepted": sum(row["accepted"] for row in reports),
                "refused": sum(not row["accepted"] for row in reports),
                "failure_groups": [
                    {"stage": stage, "error": error, "count": count}
                    for (stage, error), count in sorted(failures.items())
                ],
            })
            costs.append({
                "case_id": case_id, "arm": arm,
                "all_six_outcomes_included": True,
                "computation_through_full_model_audit_wall_ns": distribution(
                    [row["report"]["method_to_outcome_wall_ns"] for row in selected]
                ),
                "harness_through_durable_report_wall_ns": distribution(
                    [row["publication"]["invocation_to_durable_report_wall_ns"] for row in selected]
                ),
                "complete_owned_command_wall_ns": distribution(
                    [row["command"]["elapsed_wall_ns"] for row in selected]
                ),
                "complete_owned_command_cpu_seconds": distribution(
                    [row["command"]["child_user_cpu_seconds"]
                     + row["command"]["child_system_cpu_seconds"] for row in selected]
                ),
                "interpretation": "refusal cost is not successful training latency",
            })
        pairs = []
        for repetition in range(6):
            q = records[(case_id, repetition, "Q")]
            g = records[(case_id, repetition, "G")]
            both = q["report"]["accepted"] and g["report"]["accepted"]
            pair = {"repetition": repetition, "both_accepted": both}
            if both:
                pair.update({
                    "g_over_q_computation_wall": ratio(
                        g["report"]["method_to_outcome_wall_ns"],
                        q["report"]["method_to_outcome_wall_ns"],
                    ),
                    "g_over_q_durable_harness_wall": ratio(
                        g["publication"]["invocation_to_durable_report_wall_ns"],
                        q["publication"]["invocation_to_durable_report_wall_ns"],
                    ),
                    "g_over_q_complete_command_wall": ratio(
                        g["command"]["elapsed_wall_ns"], q["command"]["elapsed_wall_ns"]
                    ),
                    "g_over_q_complete_command_cpu": ratio(
                        g["command"]["child_user_cpu_seconds"] + g["command"]["child_system_cpu_seconds"],
                        q["command"]["child_user_cpu_seconds"] + q["command"]["child_system_cpu_seconds"],
                    ),
                })
            else:
                pair["ratio"] = None
                pair["reason"] = "acceptance mismatch or refusal; no training-speed ratio"
            pairs.append(pair)
        matched.append({"case_id": case_id, "pairs": pairs,
                        "matched_acceptance_count": sum(pair["both_accepted"] for pair in pairs)})
    gradient = [row["report"]["optimizer"] for key, row in records.items() if key[2] == "G"]
    total_updates = sum(item.get("completed_updates", 0) for item in gradient if item)
    if total_updates > 196608:
        raise ValueError("observed update count exceeds fixed campaign budget")
    result = {
        "schema": "hepta.memory-head-fixed-feature-comparison.analysis.v1",
        "campaign_finish": file_record(finish_path),
        "source_freeze_sha256": finish["source_freeze_sha256"],
        "quality_first": quality,
        "costs_all_outcomes": costs,
        "matched_accepted_pairs_only": matched,
        "actual_completed_gradient_updates": total_updates,
        "actual_full_source_predict_attempts": sum(
            row["report"]["full_source_predict_attempts"] for row in records.values()
        ),
        "actual_full_candidate_predict_attempts": sum(
            row["report"]["full_candidate_predict_attempts"] for row in records.values()
        ),
        "inference_scope": "eight synthetic fixed-feature problems; six technical repetitions each",
        "excluded_claims": [
            "best gradient optimizer comparison", "full-network BP replacement",
            "representation learning", "real-user utility", "provider adoption",
            "learned neural circuit", "foundation model",
        ],
        "cost_rules": "no phase wall sums called CPU; no failure discarded; no infinite ratios",
    }
    write_json_new(args.output, result)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
