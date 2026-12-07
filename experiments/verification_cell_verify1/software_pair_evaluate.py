"""Execute fresh, sealed pairs; forecast and select before observing outcomes.

This is a fixed-readout calibration study. It neither fits confirmation data nor
authorizes execution. A candidate-mixture calibration cannot be substituted for
the mapping conditional on the exact frozen selection rule.
"""

import argparse
import copy
import json
from pathlib import Path
import time
import traceback

from .model_protocol import Journal, canonical, digest, file_sha
from .software_backend import SoftwareBackend
from .software_pair_protocol import pair_cases, raw_score, selected_index, selector_identity
from .software_readouts import calibrate
from .software_service import read_pinned, validate_bundle
from .software_tasks import execute


def verify_source(protocol, bundle, checkpoint_sha):
    if protocol["schema"] != "hepta.selected-software-calibration-protocol.v1":
        raise ValueError("registered frozen selected-pair protocol required")
    if protocol["checkpoint_sha256"] != checkpoint_sha:
        raise ValueError("original prediction checkpoint changed")
    selector = selector_identity(bundle, checkpoint_sha)
    if protocol["selector"] != selector or protocol["selector_sha256"] != digest(selector):
        raise ValueError("fixed raw selector identity changed")
    if protocol["calibration_sha256"] != digest(protocol["calibration"]):
        raise ValueError("development-fitted mappings changed")
    for name, sha in protocol["source_sha256"].items():
        if Path(name).name != name or file_sha(Path(__file__).with_name(name)) != sha:
            raise ValueError("pre-confirmation source changed: "+name)
    for mapping in protocol["calibration"].values():
        calibrate(mapping, 0.5)


def export_selected_bundle(bundle, protocol, output):
    exported = copy.deepcopy(bundle)
    exported["calibration"] = protocol["calibration"]["selected_pair"]
    validate_bundle(exported)
    with Path(output).open("x") as stream:
        stream.write(canonical(exported)+"\n")
    return dict(checkpoint_sha256=file_sha(output),
        origin_checkpoint_sha256=protocol["checkpoint_sha256"],
        exported_readout_parameter_sha256=[head["parameters_sha256"] for head in exported["heads"]],
        exported_calibration_mapping_sha256=exported["calibration"]["sha256"],
        scope="only the winner of the exact frozen raw pair selector; no qualification for an unselected or adopted-policy candidate")


def run(args):
    import torch
    torch.set_num_threads(4)
    protocol = read_pinned(args.protocol, args.protocol_sha)
    bundle = validate_bundle(read_pinned(args.checkpoint, args.checkpoint_sha))
    verify_source(protocol, bundle, args.checkpoint_sha)
    populations = protocol["confirmation_populations"]
    count = sum(item["groups_per_family"]*6 for item in populations)
    limits = dict(assessments=2*count, forward_passes=2*count, input_tokens=1024*count,
                  prompt_tokens=512, elapsed_seconds=1800)
    plan = dict(schema="hepta.selected-software-confirmation-plan.v1", protocol_sha256=args.protocol_sha,
        origin_checkpoint_sha256=args.checkpoint_sha, calibration_sha256=protocol["calibration_sha256"],
        selector_sha256=protocol["selector_sha256"], assets_sha256=args.assets_sha, limits=limits,
        source_sha256={p.name: file_sha(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
        fitting_permitted=False, selection_rule_changes_permitted=False,
        planned_pairs=count, planned_actual_feature_forwards=2*count,
        planned_independent_program_executions=2*count)
    journal = Journal(args.output, plan, limits=limits)
    journal.write("PROTOCOL.json", protocol)
    exported = export_selected_bundle(bundle, protocol, journal.directory/"selected_checkpoint.json")
    began, rows = time.perf_counter(), []
    result = dict(schema="hepta.selected-software-confirmation-result.v1", status="STARTED",
        protocol_sha256=args.protocol_sha, selector_sha256=protocol["selector_sha256"],
        planned_pairs=count, attempted_pairs=0, completed_pairs=0,
        attempted_programs=0, completed_programs=0, exported_checkpoint=exported)
    try:
        backend = SoftwareBackend(journal, args.assets, args.assets_sha, device="cpu")
        if backend.encoder_identity() != bundle["encoder_identity"]:
            raise ValueError("actual encoder contract differs from the sealed readout basis")
        for population in populations:
            name = "pair-confirmation/"+str(population["seed"])
            pairs = pair_cases(population["seed"], population["groups_per_family"], population["slot_base"], name)
            for pair in pairs:
                result["attempted_pairs"] += 1
                features = [backend.features(case["public"], dict(population=name, source_group=case["source_group"],
                    case_id=case["task_id"], stage="pre-outcome")) for case in pair]
                scores = [raw_score(bundle, feature["values"]) for feature in features]
                winner = selected_index(pair, scores)
                decision = dict(population=name, source_group=pair[0]["source_group"],
                    task_ids=[case["task_id"] for case in pair], raw_scores=scores, selected_index=winner,
                    selected_task_id=pair[winner]["task_id"], selector_sha256=protocol["selector_sha256"],
                    feature_operations=[feature["operation_id"] for feature in features],
                    recorded_unix_ns=time.time_ns())
                decision_sha = digest(decision)
                journal.append("pair_decisions.jsonl", decision)
                for index, (case, feature, score) in enumerate(zip(pair, features, scores)):
                    result["attempted_programs"] += 1
                    with journal.operation("independent_software_execution", dict(population=name,
                            source_group=case["source_group"], case_id=case["task_id"], decision_sha256=decision_sha)) as operation:
                        outcome = execute(case)
                        operation["outcome"] = outcome
                    row = dict(population=name, source_group=case["source_group"], candidate_index=index,
                        case=case, task_id=case["task_id"], evidence_sha256=digest(case["public"]),
                        encoder_identity=backend.encoder_identity(), features=feature["values"],
                        feature_operation_id=feature["operation_id"], outcome_operation_id=operation["operation_id"],
                        decision_sha256=decision_sha, target=float(outcome["goal_error"]), raw_score=score,
                        candidate_pair_score=calibrate(protocol["calibration"]["candidate_pair"], score),
                        original_mixture_score=calibrate(bundle["calibration"], score), selected=index == winner,
                        selected_pair_score=calibrate(protocol["calibration"]["selected_pair"], score) if index == winner else None)
                    journal.append("observations.jsonl", row)
                    rows.append(row)
                    result["completed_programs"] += 1
                result["completed_pairs"] += 1
                if result["completed_pairs"] % 10 == 0:
                    print(canonical(dict(phase="fresh_pair_confirmation", completed_pairs=result["completed_pairs"],
                        completed_programs=len(rows), counters=journal.counters)), flush=True)
        from .software_pair_audit import qualify
        qualification = qualify(journal.directory, args.checkpoint, args.checkpoint_sha)
        result.update(status="COMPLETED", measurement_status=qualification["measurement_status"],
                      qualification_sha256=file_sha(journal.directory/"QUALIFICATION.json"),
                      populations=qualification["populations"], audit_gates=qualification["audit_gates"])
    except BaseException as error:
        result.update(status="FAILED", error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        result.update(counters=dict(journal.counters), wall_seconds=time.perf_counter()-began,
            failed_pairs=result["attempted_pairs"]-result["completed_pairs"], not_run_pairs=count-result["attempted_pairs"],
            failed_programs=result["attempted_programs"]-result["completed_programs"],
            not_run_programs=2*count-result["attempted_programs"], fitting_steps=0)
        journal.write("RESULT.json", result)
        print(canonical(dict(phase="pair_study_finished", status=result["status"],
            measurement_status=result.get("measurement_status"), error=result.get("error"),
            completed_pairs=result["completed_pairs"], wall_seconds=result["wall_seconds"])), flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("protocol", "protocol-sha", "checkpoint", "checkpoint-sha", "assets", "assets-sha", "output"):
        parser.add_argument("--"+name, required=True)
    run(parser.parse_args())
