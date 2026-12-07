"""Recompute selected-pair evidence from actual operations and source records."""

import json
from pathlib import Path

from .model_protocol import canonical, digest, file_sha
from .software_pair_evaluate import verify_source
from .software_pair_protocol import pair_cases, raw_score, selected_index
from .software_qualification import reliability
from .software_readouts import binary_metrics, calibrate
from .software_service import read_pinned, validate_bundle
from .software_tasks import reference


def read_rows(root, name):
    return [json.loads(line) for line in (root/name).read_text().splitlines()]


def measured(rows, field, prior):
    scores, targets = [row[field] for row in rows], [row["target"] for row in rows]
    return dict(**reliability(scores, targets), metrics=binary_metrics(scores, targets),
                prior_metrics=binary_metrics([prior]*len(rows), targets),
                mean_predicted_error=sum(scores)/len(scores), observed_error_frequency=sum(targets)/len(targets))


def qualify(directory, checkpoint, checkpoint_sha, output_name="QUALIFICATION.json"):
    root = Path(directory)
    protocol = json.loads((root/"PROTOCOL.json").read_text())
    plan = json.loads((root/"plan.json").read_text())
    bundle = validate_bundle(read_pinned(checkpoint, checkpoint_sha))
    verify_source(protocol, bundle, checkpoint_sha)
    if file_sha(root/"PROTOCOL.json") != plan["protocol_sha256"]:
        raise ValueError("original frozen protocol differs from execution source")
    for name, sha in plan["source_sha256"].items():
        if Path(name).name != name or file_sha(Path(__file__).with_name(name)) != sha:
            raise ValueError("execution source changed: "+name)
    rows, operations, decisions = (read_rows(root, name) for name in
        ("observations.jsonl", "operations.jsonl", "pair_decisions.jsonl"))
    by_operation = {row["operation_id"]: row for row in operations}
    by_group = {row["source_group"]: row for row in decisions}
    by_case = {row["task_id"]: row for row in rows}
    gates = dict(unique_operations=len(by_operation) == len(operations),
        unique_groups=len(by_group) == len(decisions), unique_cases=len(by_case) == len(rows),
        all_operations_completed=all(row["status"] == "completed" for row in operations),
        exact_source_case_coverage=True, feature_origin=True, actual_outcome=True,
        prediction_reproduced=True, selection_before_outcomes=True, exact_frozen_selector=True)
    expected_ids = []
    for population in protocol["confirmation_populations"]:
        name = "pair-confirmation/"+str(population["seed"])
        for pair in pair_cases(population["seed"], population["groups_per_family"], population["slot_base"], name):
            expected_ids.extend(case["task_id"] for case in pair)
            if pair[0]["source_group"] not in by_group or any(case["task_id"] not in by_case for case in pair):
                gates["exact_source_case_coverage"] = False
                continue
            observed = [by_case[case["task_id"]] for case in pair]
            scores = [raw_score(bundle, row["features"]) for row in observed]
            winner = selected_index(pair, scores)
            decision = by_group[pair[0]["source_group"]]
            gates["exact_frozen_selector"] &= (decision["task_ids"] == [case["task_id"] for case in pair]
                and decision["raw_scores"] == scores and decision["selected_index"] == winner
                and decision["selected_task_id"] == pair[winner]["task_id"]
                and decision["selector_sha256"] == protocol["selector_sha256"]
                and decision["feature_operations"] == [row["feature_operation_id"] for row in observed])
            for index, (case, row, score) in enumerate(zip(pair, observed, scores)):
                feature = by_operation[row["feature_operation_id"]]
                operation = by_operation[row["outcome_operation_id"]]
                outcome = operation["outcome"]
                expected = [{"value": reference(case["family"], case["parameters"], args)} for args in case["inputs"]]
                actual_error = outcome["returncode"] != 0 or outcome["observed"] != expected
                gates["exact_source_case_coverage"] &= (row["case"] == case and row["population"] == name
                    and row["source_group"] == case["source_group"] and row["candidate_index"] == index)
                gates["feature_origin"] &= (row["encoder_identity"] == bundle["encoder_identity"]
                    and feature["kind"] == "model_features" and feature["model"] == "qwen"
                    and feature["view"] == case["public"] and feature["feature_sha256"] == digest(row["features"])
                    and feature["feature_dimension"] == len(row["features"]) == 1024
                    and row["evidence_sha256"] == feature["evidence_sha256"] == digest(case["public"]))
                gates["actual_outcome"] &= (operation["kind"] == "independent_software_execution"
                    and operation["context"]["decision_sha256"] == digest(decision)
                    and outcome["operation_id"] == digest({key: value for key, value in outcome.items() if key != "operation_id"})
                    and outcome["task_id"] == case["task_id"] and outcome["evidence_sha256"] == digest(case["public"])
                    and outcome["tests_sha256"] == digest(case["inputs"]) and outcome["expected_sha256"] == digest(expected)
                    and outcome["goal_error"] == actual_error and row["target"] == float(actual_error))
                gates["prediction_reproduced"] &= (row["raw_score"] == score
                    and row["candidate_pair_score"] == calibrate(protocol["calibration"]["candidate_pair"], score)
                    and row["original_mixture_score"] == calibrate(bundle["calibration"], score)
                    and row["selected"] == (index == winner)
                    and row["selected_pair_score"] == (calibrate(protocol["calibration"]["selected_pair"], score) if index == winner else None)
                    and row["decision_sha256"] == digest(decision))
                gates["selection_before_outcomes"] &= (feature["started_unix_ns"] < decision["recorded_unix_ns"]
                    < operation["started_unix_ns"] and int(feature["operation_id"].split("/")[1])
                    < int(operation["operation_id"].split("/")[1]))
    gates["exact_source_case_coverage"] &= (len(expected_ids) == len(set(expected_ids)) == len(rows)
        and set(expected_ids) == set(by_case) and len(decisions)*2 == len(rows) == plan["planned_actual_feature_forwards"])
    features = [row for row in operations if row["kind"] == "model_features"]
    effects = [row for row in operations if row["kind"] == "independent_software_execution"]
    last = operations[-1]["counters"]
    gates["complete_actual_costs"] = (len(features) == len(effects) == len(rows) == last["assessments"] == last["forward_passes"]
        and last["input_tokens"] == sum(row["prompt_tokens"] for row in features))
    exported = validate_bundle(json.loads((root/"selected_checkpoint.json").read_text()))
    gates["exact_exported_bundle"] = (exported["calibration"] == protocol["calibration"]["selected_pair"]
        and {k: v for k, v in exported.items() if k != "calibration"} == {k: v for k, v in bundle.items() if k != "calibration"})
    if not all(gates.values()):
        raise ValueError("source linkage failed before numerical qualification: "+", ".join(key for key, passed in gates.items() if not passed))
    populations = []
    for population in protocol["confirmation_populations"]:
        name = "pair-confirmation/"+str(population["seed"])
        cohort = [row for row in rows if row["population"] == name]
        chosen = [row for row in cohort if row["selected"]]
        if not chosen:
            raise ValueError("missing confirmation population")
        primary = measured(chosen, "selected_pair_score", protocol["selected_pair_prior"])
        per_context = {context: sum(row["case"]["public"]["context"] == context for row in chosen)
                       for context in ("numeric", "sequence", "text")}
        threshold = protocol["gates"]
        pass_gates = dict(minimum_pairs=len(chosen) >= threshold["minimum_pairs_per_population"],
            context_coverage=min(per_context.values()) >= threshold["minimum_pairs_per_context"],
            selected_ece=primary["ece"] <= threshold["maximum_ece"],
            selected_brier=primary["metrics"]["brier"] <= primary["prior_metrics"]["brier"]
                +threshold["maximum_brier_excess_over_development_selected_prior"])
        populations.append(dict(population=name, selected=primary, source_groups=len(chosen),
            selected_groups_per_context=per_context, gates=pass_gates,
            candidate_pair=measured(cohort, "candidate_pair_score", protocol["candidate_pair_prior"]),
            original_mixture_on_selected=measured(chosen, "original_mixture_score", protocol["selected_pair_prior"]),
            per_context={context: measured([row for row in chosen if row["case"]["public"]["context"] == context],
                "selected_pair_score", protocol["selected_pair_prior"]) for context in per_context},
            chosen_task_ids=[row["task_id"] for row in chosen]))
    result = dict(schema="hepta.selected-software-finite-qualification.v1",
        measurement_status="MEASUREMENTS_PASS" if all(gates.values()) and all(all(p["gates"].values()) for p in populations) else "HOLD",
        protocol_sha256=plan["protocol_sha256"], selector_sha256=protocol["selector_sha256"], selector=protocol["selector"],
        origin_checkpoint_sha256=checkpoint_sha, exported_checkpoint_sha256=file_sha(root/"selected_checkpoint.json"),
        exported_calibration_mapping_sha256=exported["calibration"]["sha256"], encoder_identity=bundle["encoder_identity"],
        source_plan_sha256=bundle["source_plan_sha256"], source_sha256=plan["source_sha256"],
        observations_sha256=file_sha(root/"observations.jsonl"), decisions_sha256=file_sha(root/"pair_decisions.jsonl"),
        operations_sha256=file_sha(root/"operations.jsonl"), audit_gates=gates, populations=populations,
        actual_counters=last, actual_program_executions=len(effects), fitting_steps=0,
        scope="controlled six-template family; calibration only for the frozen raw selector winner; no permissions or independent adoption",
        iid_claim=False, calibration_statistical_certificate=False, semantic_ood_false_acceptance=None)
    with (root/output_name).open("x") as stream:
        stream.write(canonical(result)+"\n")
    return result
