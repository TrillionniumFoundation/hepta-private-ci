"""Frozen source-memory decisions followed by original and alpha executions."""

import argparse
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback

from .model_protocol import Journal, canonical, digest, file_sha
from .software_alpha import alpha_public, observation_contract
from .software_memory_policy import exact_observation, select
from .software_mixed_cases import mixed_cases, mixed_edges
from .software_tasks import execute
from .source_key_memory import REPRESENTATIONS
from .source_memory_cold import load_checkpoint, probes
from .source_memory_exposure import exposure_record, read_registry


def read_frozen(frozen, expected_protocol):
    frozen = Path(frozen)
    if file_sha(frozen/"PROTOCOL.json") != expected_protocol:
        raise ValueError("exact frozen source-memory protocol required")
    protocol = json.loads((frozen/"PROTOCOL.json").read_text())
    if protocol["schema"] != "hepta.alpha-memory-confirmation-protocol.v1":
        raise ValueError("registered source-memory protocol required")
    for name, expected in {**protocol["frozen_sha256"], "CHECKPOINT.json": protocol["checkpoint_sha256"]}.items():
        if Path(name).name != name or file_sha(frozen/name) != expected:
            raise ValueError("frozen source-memory input changed: "+name)
    for name, expected in protocol["source_sha256"].items():
        if Path(name).name != name or file_sha(Path(__file__).with_name(name)) != expected:
            raise ValueError("frozen source-memory implementation changed: "+name)
    checkpoint, memories = load_checkpoint(frozen/"CHECKPOINT.json", protocol["checkpoint_sha256"])
    parent = json.loads((frozen/"PARENT_CHECKPOINT.json").read_text())
    if (file_sha(frozen/"PARENT_CHECKPOINT.json") != checkpoint["parent_checkpoint_sha256"]
            or checkpoint["calibration"] != parent["calibration"]["binding_guarded"]
            or checkpoint["prior"] != parent["calibration_receipts"]["binding_guarded"]["prior"]):
        raise ValueError("original selected calibration source differs")
    return protocol, checkpoint, memories


def source_groups(protocol):
    populations = [(item["name"], mixed_cases(item["seed"], item["groups_per_family"], item["slot_base"],
                    item["name"], renamed=item["renamed"])) for item in protocol["populations"]]
    if protocol["include_declared_edges"]:
        populations.append(("declared_edges", mixed_edges()))
    result = []
    for population, pairs in populations:
        groups = {}
        for pair in pairs:
            groups.setdefault(pair["source_group"], []).append(pair)
        for group, members in groups.items():
            cases = {case["task_id"]: case for item in members for case in item["cases"]}
            if len(members) != 3 or len(cases) != 4:
                raise ValueError("exact three-composition four-program source group required")
            result.append(dict(population=population, source_group=group, pairs=members,
                               cases=[cases[key] for key in sorted(cases)]))
    return result


def run(frozen, protocol_sha, output):
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    frozen = Path(frozen)
    protocol, checkpoint, memories = read_frozen(frozen, protocol_sha)
    initial_snapshots = {mode: digest(memory.snapshot()) for mode, memory in memories.items()}
    limits = dict(assessments=1, forward_passes=1, input_tokens=1, prompt_tokens=512,
                  elapsed_seconds=protocol["maximum_study_seconds"])
    plan = dict(schema="hepta.alpha-memory-execution-plan.v1", protocol_sha256=protocol_sha,
        checkpoint_sha256=protocol["checkpoint_sha256"], planned=protocol["planned"], limits=limits,
        source_sha256={path.name: file_sha(path) for path in sorted(Path(__file__).parent.glob("*.py"))},
        frozen_parameter_snapshots=initial_snapshots, fitting_permitted=False, planned_neural_forwards=0,
        runtime=dict(python=platform.python_version(), platform=platform.platform(), pid=os.getpid()))
    journal = Journal(output, plan, limits)
    result = dict(schema="hepta.alpha-memory-execution-result.v1", status="STARTED",
        attempted_programs=0, completed_programs=0, completed_groups=0, completed_pairs=0,
        actual_neural_forwards=0, actual_training_updates=0, cold_workers=[])
    try:
        request = json.loads((frozen/"COLD_REQUEST.json").read_text())
        for mode, memory in memories.items():
            with journal.operation("actual_cold_source_memory", dict(mode=mode)) as operation:
                process = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).with_name("source_memory_cold.py")),
                    "--checkpoint", str(frozen/"CHECKPOINT.json"), "--expected-sha", protocol["checkpoint_sha256"],
                    "--request", str(frozen/"COLD_REQUEST.json"), "--mode", mode],
                    capture_output=True, text=True, timeout=30)
                operation.update(returncode=process.returncode, stdout=process.stdout, stderr=process.stderr)
                if process.returncode:
                    raise RuntimeError("source-memory cold process failed")
                receipt = json.loads(process.stdout)
                expected = {name: select(memory, items, checkpoint["calibration"])
                            for name, items in probes(checkpoint, request, mode).items()}
                if (receipt["pid"] == os.getpid() or receipt["probe_predictions"] != expected
                        or receipt["restored_snapshot_sha256"] != initial_snapshots[mode]):
                    raise ValueError("complete cold source-memory state or forecasts differ")
                result["cold_workers"].append(receipt)
        groups = source_groups(protocol)
        if (len(groups) != protocol["planned"]["source_groups"]
                or sum(len(group["cases"]) for group in groups) != protocol["planned"]["original_programs"]):
            raise ValueError("planned source roster differs")
        for group in groups:
            for case in group["cases"]:
                if (type(case["inputs"]) is not list or not case["inputs"]
                        or any(type(arguments) is not list for arguments in case["inputs"])):
                    raise ValueError("nonempty positional JSON input rows required")
                canonical(case["inputs"])
        journal.write("SOURCE_ROSTER.json", dict(schema="hepta.first-source-memory-roster.v1",
            protocol_sha256=protocol_sha, generated_unix_ns=time.time_ns(), groups=groups,
            groups_sha256=digest(groups), prior_observations_in_roster=0,
            oracle_inputs_visible_to_selector=False))
        result["source_roster_sha256"] = file_sha(journal.directory/"SOURCE_ROSTER.json")
        journal.write("SOURCE_EXPOSURE.json", exposure_record(groups, read_registry(frozen/"PRIOR_PUBLIC_IDS.json")))
        for group in groups:
            decisions = []
            # Every composition in a group is selected before any group outcome.
            for item in group["pairs"]:
                public_pair = [dict(public=case["public"], task_id=case["task_id"]) for case in item["cases"]]
                selections, identifiers = {}, {}
                order = REPRESENTATIONS if result["completed_pairs"] % 2 == 0 else tuple(reversed(REPRESENTATIONS))
                for mode in order:
                    with journal.operation("ordinary_source_memory_selection", dict(population=group["population"],
                            pair_id=item["pair_id"], source_group=group["source_group"], mode=mode)) as operation:
                        selections[mode] = select(memories[mode], public_pair, checkpoint["calibration"])
                        operation["selection"] = selections[mode]
                    identifiers[mode] = operation["operation_id"]
                decision = dict(population=group["population"], source_group=group["source_group"],
                    pair_id=item["pair_id"], composition=item["composition"], task_ids=[case["task_id"] for case in item["cases"]],
                    selections=selections, selection_operations=identifiers, recorded_unix_ns=time.time_ns())
                journal.append("decisions.jsonl", decision)
                decisions.append(decision)
                result["completed_pairs"] += 1
            decision_digest = digest(decisions)
            for case in group["cases"]:
                journal.consume()
                with journal.operation("alpha_source_reconstruction", dict(task_id=case["task_id"],
                        group_decisions_sha256=decision_digest)) as operation:
                    public, witness = alpha_public(case["public"])
                    projected = dict(case, public=public, task_id=digest(public))
                    operation.update(projected_public=public, alpha_witness=witness)
                transform_id = operation["operation_id"]
                outcomes = {}
                for representation, candidate in (("original", case), ("alpha", projected)):
                    result["attempted_programs"] += 1
                    with journal.operation("actual_program_execution", dict(population=group["population"],
                            source_group=group["source_group"], original_task_id=case["task_id"],
                            representation=representation, group_decisions_sha256=decision_digest)) as operation:
                        outcome = execute(candidate)
                        exact_observation(candidate, outcome)
                        operation["outcome"] = outcome
                    row = dict(population=group["population"], source_group=group["source_group"],
                        original_task_id=case["task_id"], representation=representation, case=candidate,
                        outcome=outcome, outcome_operation_id=operation["operation_id"],
                        group_decisions_sha256=decision_digest, observation_contract=observation_contract(outcome))
                    journal.append("observations.jsonl", row)
                    outcomes[representation] = row
                    result["completed_programs"] += 1
                equivalence = dict(original_task_id=case["task_id"], source_group=group["source_group"],
                    transform_operation_id=transform_id, alpha_witness=witness,
                    original_outcome_id=outcomes["original"]["outcome_operation_id"],
                    alpha_outcome_id=outcomes["alpha"]["outcome_operation_id"],
                    both_observed_in_contract=all(row["observation_contract"]["status"] == "OBSERVED_IN_CONTRACT"
                                                  for row in outcomes.values()),
                    values_equal=outcomes["original"]["outcome"]["observed"] == outcomes["alpha"]["outcome"]["observed"],
                    goal_errors_equal=outcomes["original"]["outcome"]["goal_error"] == outcomes["alpha"]["outcome"]["goal_error"])
                journal.append("equivalence.jsonl", equivalence)
            result["completed_groups"] += 1
            if result["completed_groups"] % 20 == 0:
                print(canonical(dict(phase="source_memory_actual_execution", completed_groups=result["completed_groups"],
                    completed_programs=result["completed_programs"])), flush=True)
        if {mode: digest(memory.snapshot()) for mode, memory in memories.items()} != initial_snapshots:
            raise ValueError("confirmation altered frozen source-memory parameters")
        from .source_memory_audit import qualify
        qualification = qualify(journal.directory, frozen, protocol_sha)
        result.update(status="COMPLETED", measurement_status=qualification["measurement_status"],
                      qualification_sha256=file_sha(journal.directory/"QUALIFICATION.json"))
    except BaseException as error:
        result.update(status="FAILED", error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        child_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(wall_ns=time.perf_counter_ns()-began, parent_cpu_ns=time.process_time_ns()-cpu,
            child_cpu_seconds=child_after.ru_utime+child_after.ru_stime-child_before.ru_utime-child_before.ru_stime,
            counters=journal.counters, not_run_programs=protocol["planned"]["program_executions"]-result["attempted_programs"],
            failed_programs=result["attempted_programs"]-result["completed_programs"], adoption_status="NO_ADOPTION")
        journal.write("RESULT.json", result)
        print(canonical(dict(phase="source_memory_finished", status=result["status"],
            measurement_status=result.get("measurement_status"), completed_programs=result["completed_programs"],
            error=result.get("error"))), flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("frozen", "protocol-sha", "output"):
        parser.add_argument("--"+name, required=True)
    arguments = parser.parse_args()
    run(arguments.frozen, arguments.protocol_sha, arguments.output)
