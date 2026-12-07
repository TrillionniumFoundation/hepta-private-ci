"""Re-execute a frozen confirmation panel on its intended CPU host.

Parameters and inputs stay fixed. These are repeated original tasks, never new
independent evidence or a new fitting split. Actual host programs are executed
after their forecasts, and both model drift and target consistency are retained.
"""

import argparse
import copy
import json
import math
from pathlib import Path
import platform
import time
import traceback

import numpy as np

from .model_heads import head_score
from .model_protocol import Journal, digest, file_sha
from .software_audit import audit, check_record, read_rows
from .software_backend import SoftwareBackend
from .software_qualification import reliability
from .software_readiness import assess
from .software_readouts import binary_metrics, calibrate
from .software_service import read_pinned, validate_bundle
from .software_tasks import cases, execute


def cpu_description():
    path = Path("/proc/cpuinfo")
    names = sorted({line.split(":", 1)[1].strip() for line in path.read_text().splitlines()
                    if line.startswith("model name")}) if path.exists() else []
    return dict(python=platform.python_version(), platform=platform.platform(), machine=platform.machine(), cpu_names=names)


def forecast(bundle, features):
    return calibrate(bundle["calibration"], sum(head_score(h, features, bundle["base_sha256"]) for h in bundle["heads"])/2)


def host_qualification(original_report, rows, original_rows, operations, journal, bundle, policy):
    replay_plan = json.loads((journal.directory/"plan.json").read_text())
    scores, targets = [row["estimated_goal_error"] for row in rows], [row["target"][0] for row in rows]
    groups = sorted({row["source_group"] for row in rows})
    result = copy.deepcopy(original_report)
    result["calibration"] = dict(panel="same original sealed confirmation inputs, frozen parameters, actual host forwards and program executions; zero new independent cases",
                                  **reliability(scores, targets), metrics=binary_metrics(scores, targets))
    result["heldout_rows"], result["source_groups"] = len(rows), len(groups)
    result["source_groups_per_context"] = {context: len({r["source_group"] for r in rows if r["context"] == context})
                                           for context in ("numeric", "sequence", "text")}
    result["observation_status"] = dict(planned_cases=len(original_rows), attempted_cases=len(rows), observed_cases=len(rows), failed_cases=0, not_run_cases=len(original_rows)-len(rows))
    result["training_prior_baseline"]["confirmation_metrics"] = binary_metrics([result["training_prior_baseline"]["score"]]*len(rows), targets)
    result["observations_sha256"] = digest(rows)
    result["original_operations_sha256"] = file_sha(journal.directory/"operations.jsonl")
    result["per_source_group"], result["actual_ranked_choices"] = [], []
    for group in groups:
        indices = [i for i, row in enumerate(rows) if row["source_group"] == group]
        winner = min(indices, key=lambda i: (scores[i], rows[i]["task_id"]))
        result["per_source_group"].append(dict(source_group=group, n=len(indices),
            brier=sum((scores[i]-targets[i])**2 for i in indices)/len(indices),
            mean_signed_error=sum(scores[i]-targets[i] for i in indices)/len(indices)))
        result["actual_ranked_choices"].append(dict(source_group=group, task_id=rows[winner]["task_id"],
            estimated_success=1-scores[winner], actual_success=not bool(targets[winner])))
    group_brier = sum(row["brier"] for row in result["per_source_group"])/len(groups)
    result["uncertainty"]["conditional_hoeffding_brier_upper_95"] = min(1., group_brier+math.sqrt(math.log(20)/(2*len(groups))))
    head = bundle["heads"][0]
    features = np.asarray([row["features"] for row in rows])
    scale = np.asarray(head["scale"])/math.sqrt(head["feature_count"])
    distance = np.sqrt(np.mean(((features-np.asarray(head["mean"]))/scale)**2, axis=1))
    result["domain_distance"]["heldout_valid_exceedances"] = int((distance>result["domain_distance"]["threshold"]).sum())
    result["domain_distance"]["heldout_rows"] = len(rows)
    result["host_replay"] = dict(schema="hepta.frozen-software-host-replay.v1", new_independent_cases=0,
        original_qualification_sha256=replay_plan["original_qualification_sha256"],
        original_observations_sha256=digest(original_rows), checkpoint_sha256=replay_plan["checkpoint_sha256"],
        source_plan_sha256=bundle["source_plan_sha256"], actual_operations_sha256=result["original_operations_sha256"],
        numerical_profile=cpu_description(), actual_counters=dict(journal.counters),
        maximum_absolute_feature_difference=max(row["drift"]["feature_max_abs"] for row in rows),
        maximum_absolute_risk_difference=max(row["drift"]["risk_abs"] for row in rows),
        all_targets_reproduced=all(row["drift"]["target_reproduced"] for row in rows),
        actual_feature_and_outcome_linkage=all(check_record(row, operations, row["case"]) for row in rows),
        original_source_audit_scope="original cloud fitting, calibration and complete 180-row source evidence; host replay evidence is listed separately")
    journal.write("HOST_QUALIFICATION.json", result)
    measured = assess(policy, result)
    measured["gates"]["host_actual_linkage"] = result["host_replay"]["actual_feature_and_outcome_linkage"]
    measured["gates"]["host_targets_reproduced"] = result["host_replay"]["all_targets_reproduced"]
    measured["status"] = "MEASUREMENTS_PASS" if all(measured["gates"].values()) else "HOLD"
    journal.write("HOST_READINESS_MEASUREMENTS.json", measured)
    return measured


def run(args):
    import torch
    torch.set_num_threads(4)
    root = Path(args.pilot)
    original_report = read_pinned(args.qualification, args.qualification_sha)
    policy = read_pinned(args.policy, args.policy_sha)
    bundle = validate_bundle(read_pinned(args.checkpoint, args.checkpoint_sha))
    checked = audit(root)
    if not checked["all_gates_pass"] or original_report["original_audit"] != checked:
        raise ValueError("original independent source audit failed")
    plan = json.loads((root/"plan.json").read_text())
    heads, mappings = json.loads((root/"trained_heads.json").read_text()), json.loads((root/"calibration.json").read_text())
    if (bundle["source_plan_sha256"] != digest(plan) or bundle["heads"] != heads[:2]
            or bundle["calibration"] != mappings["heads_two"] or bundle["encoder_identity"] != original_report["checkpoint_bindings"]["encoder_identity"]):
        raise ValueError("frozen exported parameters differ from the original qualification")
    held = [row for row in read_rows(root, "observations.jsonl") if row["split"] == "confirmation"]
    if len(held) != 60 or digest(held) != original_report["observations_sha256"]:
        raise ValueError("exact original confirmation panel required")
    roster = {case["task_id"]: case for case in cases("confirmation", plan["groups"])}
    limits = dict(assessments=60, forward_passes=60, input_tokens=30720, prompt_tokens=512, elapsed_seconds=900)
    replay_plan = dict(schema="hepta.frozen-software-host-replay-plan.v1", checkpoint_sha256=args.checkpoint_sha,
        assets_sha256=args.assets_sha, original_qualification_sha256=args.qualification_sha, policy_sha256=args.policy_sha,
        original_confirmation_sha256=digest(held), numerical_profile=cpu_description(), limits=limits,
        source_sha256={p.name: file_sha(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
        fitting_permitted=False, selection_permitted=False, new_independent_cases=0)
    journal = Journal(args.output, replay_plan, limits=limits)
    began, rows = time.perf_counter(), []
    result = dict(status="STARTED", planned_cases=60, attempted_cases=0, new_independent_cases=0)
    try:
        backend = SoftwareBackend(journal, args.assets, args.assets_sha, device="cpu")
        if backend.encoder_identity() != bundle["encoder_identity"]:
            raise ValueError("actual host encoder contract differs; do not silently migrate the trained readout")
        for original in held:
            case = roster[original["task_id"]]
            context = dict(case_id=case["task_id"], split="confirmation", source_group=case["source_group"])
            result["attempted_cases"] += 1
            feature = backend.features(case["public"], context)
            risk, old_risk = forecast(bundle, feature["values"]), forecast(bundle, original["features"])
            with journal.operation("independent_software_execution", context) as operation:
                outcome = execute(case)
                operation["outcome"] = outcome
            row = dict(schema="hepta.software-feature.v1", task_id=case["task_id"], source_group=case["source_group"],
                split="confirmation", context=case["public"]["context"], encoder_identity=backend.encoder_identity(),
                feature_operation_id=feature["operation_id"], evidence_sha256=digest(case["public"]),
                features=feature["values"], target=[float(outcome["goal_error"])], outcome_operation_id=operation["operation_id"],
                estimated_goal_error=risk, case=case, drift=dict(
                    feature_max_abs=max(abs(a-b) for a, b in zip(feature["values"], original["features"])),
                    risk_abs=abs(risk-old_risk), target_reproduced=outcome["goal_error"] == bool(original["target"][0])),
                original_feature_operation_id=original["feature_operation_id"], original_outcome_operation_id=original["outcome_operation_id"])
            journal.append("observations.jsonl", row)
            rows.append(row)
            if len(rows) % 10 == 0:
                print(json.dumps(dict(phase="frozen_host_confirmation", completed=len(rows), counters=journal.counters)), flush=True)
        operations = {row["operation_id"]: row for row in read_rows(journal.directory, "operations.jsonl")}
        qualification = host_qualification(original_report, rows, held, operations, journal, bundle, policy)
        result.update(status="COMPLETED", readiness=qualification["status"], gates=qualification["gates"], measured=qualification["measured"])
    except BaseException as error:
        result.update(status="FAILED", error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        result.update(completed_cases=len(rows), failed_cases=result["attempted_cases"]-len(rows),
                      not_run_cases=60-result["attempted_cases"], counters=journal.counters, wall_seconds=time.perf_counter()-began)
        journal.write("PORTABILITY_RESULT.json", result)
        print(json.dumps(result, sort_keys=True), flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("pilot", "qualification", "qualification-sha", "policy", "policy-sha", "checkpoint", "checkpoint-sha", "assets", "assets-sha", "output"):
        parser.add_argument("--"+name, required=True)
    run(parser.parse_args())
