"""Recompute actual checker outcomes and ranking from retained source bytes."""

import json
from pathlib import Path

from .model_protocol import digest
from .software_pair_protocol import raw_score
from .software_tasks import reference


def read_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def audit_worker(directory, cohort, bundle, strategy):
    root = Path(directory)
    result = json.loads((root/"result.json").read_text())
    operations_list = read_rows(root/"operations.jsonl")
    operations = {row["operation_id"]: row for row in operations_list}
    features = {(row["pair_index"], row["case_id"]): row for row in read_rows(root/"features.jsonl")}
    decisions = read_rows(root/"decisions.jsonl")
    pairs = read_rows(root/"pairs.jsonl")
    gates = dict(complete=result["status"] == "COMPLETED" and len(pairs) == len(decisions) == len(cohort) == 12,
        unique_operations=len(operations) == len(operations_list), public_ranking=True,
        actual_feature_linkage=True, actual_execution_linkage=True, stop_at_first_success=True,
        original_encoder_identity=True, no_old_feedback_or_cached_forward=True)
    expected_features = 24 if strategy == "model_raw_then_exact" else 0
    gates["actual_feature_roster"] = len(features) == expected_features
    gates["actual_forward_count"] = result["actual_inference_counters"]["forward_passes"] == expected_features
    if strategy == "model_raw_then_exact":
        gates["original_encoder_identity"] = result["model_load_cost"]["encoder_identity"] == bundle["encoder_identity"]
    calls = []
    for pair_index, (pair, measured, decision) in enumerate(zip(cohort, pairs, decisions)):
        ids = [digest(case["public"]) for case in pair]
        score, feature_ids = [None, None], []
        if strategy == "model_raw_then_exact":
            for index, case in enumerate(pair):
                row = features[(pair_index, ids[index])]
                operation = operations[row["feature_operation_id"]]
                feature_ids.append(operation["operation_id"])
                gates["actual_feature_linkage"] &= (operation["kind"] == "model_features"
                    and operation["status"] == "completed" and operation["view"] == case["public"]
                    and operation["feature_sha256"] == digest(row["values"])
                    and operation["context"]["case_id"] == ids[index]
                    and operation["context"]["pair_index"] == pair_index)
                score[index] = raw_score(bundle, row["values"])
            order = sorted(range(2), key=lambda i: (score[i], ids[i]))
        else:
            order = [0, 1]
        gates["public_ranking"] &= (decision["order"] == order and decision["raw_scores"] == score
            and decision["candidate_ids"] == ids and decision["feature_operations"] == feature_ids
            and decision["outcomes_visible_before_ranking"] == 0 and measured["decision"] == decision
            and measured["decision_sha256"] == digest(decision))
        for position, feedback in enumerate(measured["feedback"]):
            index, outcome = feedback["candidate_index"], feedback["outcome"]
            case = pair[index]
            expected = [{"value": reference(case["family"], case["parameters"], args)} for args in case["inputs"]]
            gates["actual_execution_linkage"] &= (outcome["goal_error"] is (outcome["observed"] != expected)
                and outcome["tests_sha256"] == digest(case["inputs"])
                and outcome["expected_sha256"] == digest(expected) and outcome["task_id"] == ids[index]
                and outcome["evidence_sha256"] == digest(case["public"])
                and outcome["operation_id"] == digest({k: v for k, v in outcome.items() if k != "operation_id"}))
            matches = [row for row in operations_list if row["kind"] == "independent_software_execution"
                and row["context"].get("decision_sha256") == digest(decision)
                and row["context"].get("candidate_index") == index]
            gates["actual_execution_linkage"] &= len(matches) == 1 and matches[0].get("outcome") == outcome
            if matches and feature_ids:
                serial = lambda name: int(name.removeprefix("op/"))
                gates["no_old_feedback_or_cached_forward"] &= max(map(serial, feature_ids)) < serial(matches[0]["operation_id"])
            gates["stop_at_first_success"] &= index == order[position]
            gates["stop_at_first_success"] &= position == len(measured["feedback"])-1 or outcome["goal_error"]
            calls.append(outcome["operation_id"])
        gates["stop_at_first_success"] &= (1 <= len(measured["feedback"]) <= 2
            and measured["success"] is (not measured["feedback"][-1]["outcome"]["goal_error"]))
    gates["distinct_fresh_outcomes"] = len(set(calls)) == len(calls) == result["completed_feedback"] == result["oracle_attempts"]
    gates["all_pass"] = all(gates.values())
    return dict(schema="hepta.exact-checker-source-audit.v1", gates=gates,
                actual_program_executions=len(calls), actual_model_forwards=expected_features)
