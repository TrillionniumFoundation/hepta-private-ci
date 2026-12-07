"""Actual new software executions under frozen mixed-memory selectors."""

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
from .software_memory_policy import MODES, BoundMemory, exact_observation, select
from .software_memory_cold import cold_probes
from .software_mixed_cases import mixed_cases, mixed_edges
from .software_tasks import execute


def read_frozen(directory, protocol_sha):
    root = Path(directory)
    if file_sha(root/"PROTOCOL.json") != protocol_sha:
        raise ValueError("mixed population protocol changed")
    protocol = json.loads((root/"PROTOCOL.json").read_text())
    if protocol["schema"] != "hepta.mixed-memory-policy-protocol.v1":
        raise ValueError("registered mixed-memory protocol required")
    for name, sha in {**protocol["frozen_sha256"], "CHECKPOINT.json": protocol["checkpoint_sha256"]}.items():
        if Path(name).name != name or file_sha(root/name) != sha:
            raise ValueError("frozen input changed: "+name)
    for name, sha in protocol["source_sha256"].items():
        if Path(name).name != name or file_sha(Path(__file__).with_name(name)) != sha:
            raise ValueError("frozen mechanism source changed: "+name)
    checkpoint = json.loads((root/"CHECKPOINT.json").read_text())
    memories = {mode: BoundMemory.restore(checkpoint["memories"][mode]) for mode in MODES}
    return protocol, checkpoint, memories


def populations(protocol):
    result = []
    for item in protocol["primary_populations"]:
        result.append((item["name"], mixed_cases(item["seed"], item["groups_per_family"],
            item["slot_base"], item["name"])))
    item = protocol["renamed_population"]
    result.append((item["name"], mixed_cases(item["seed"], item["groups_per_family"],
        item["slot_base"], item["name"], renamed=True)))
    result.append(("declared_edges", mixed_edges()))
    return result


def run(frozen, protocol_sha, output):
    frozen = Path(frozen)
    protocol, checkpoint, memories = read_frozen(frozen, protocol_sha)
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    # Journal uses strictly positive generic upper bounds; this study requires
    # exactly zero actual neural counters and never calls an inference backend.
    limits = dict(assessments=1, forward_passes=1, input_tokens=1, prompt_tokens=512, elapsed_seconds=240)
    plan = dict(schema="hepta.mixed-memory-execution-plan.v1", protocol_sha256=protocol_sha,
        checkpoint_sha256=protocol["checkpoint_sha256"], limits=limits,
        source_sha256={path.name: file_sha(path) for path in sorted(Path(__file__).parent.glob("*.py"))},
        planned_pairs=protocol["planned_pairs"], planned_actual_program_executions=protocol["planned_actual_program_executions"],
        planned_actual_neural_forwards=0, fitting_permitted=False,
        runtime=dict(python=platform.python_version(), platform=platform.platform(), pid=os.getpid()))
    journal = Journal(output, plan, limits)
    result = dict(schema="hepta.mixed-memory-execution-result.v1", status="STARTED",
        protocol_sha256=protocol_sha, checkpoint_sha256=protocol["checkpoint_sha256"],
        attempted_pairs=0, completed_pairs=0, attempted_programs=0, completed_programs=0,
        actual_neural_forwards=0, online_updates=0, cold_workers=[])
    try:
        request = json.loads((frozen/"COLD_REQUEST.json").read_text())
        for mode, memory in memories.items():
            with journal.operation("actual_cold_memory_process", dict(mode=mode)) as operation:
                process = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).with_name("software_memory_cold.py")),
                    "--checkpoint", str(frozen/"CHECKPOINT.json"), "--expected-sha", protocol["checkpoint_sha256"],
                    "--request", str(frozen/"COLD_REQUEST.json"), "--mode", mode],
                    capture_output=True, text=True, timeout=30)
                operation.update(returncode=process.returncode, stdout=process.stdout, stderr=process.stderr)
                if process.returncode:
                    raise RuntimeError("new cold memory process failed")
                receipt = json.loads(process.stdout)
                if receipt["pid"] == os.getpid() or receipt["prediction"] != select(memory, request, checkpoint["calibration"][mode]):
                    raise ValueError("cold selected forecast differs from parent forecast")
                expected_probes = {name: select(memory, items, checkpoint["calibration"][mode])
                                   for name, items in cold_probes(checkpoint, request, mode).items()}
                if receipt["probe_predictions"] != expected_probes or not all(expected_probes[name]["eligible"]
                        for name in ("known_training_good_bad", "known_training_bad_bad")):
                    raise ValueError("cold qualified numerical forecasts differ or are not exercised")
                result["cold_workers"].append(receipt)
        roster = populations(protocol)
        if sum(len(items) for _, items in roster) != protocol["planned_pairs"]:
            raise ValueError("declared source roster count changed")
        for population, pairs in roster:
            for item in pairs:
                journal.consume()
                result["attempted_pairs"] += 1
                selections = {}
                selection_operations = {}
                public_pair = [dict(task_id=case["task_id"], public=case["public"]) for case in item["cases"]]
                for mode, memory in memories.items():
                    with journal.operation("ordinary_memory_selection", dict(population=population,
                            pair_id=item["pair_id"], mode=mode)) as operation:
                        selections[mode] = select(memory, public_pair, checkpoint["calibration"][mode])
                        operation["selection"] = selections[mode]
                    selection_operations[mode] = operation["operation_id"]
                decision = dict(population=population, pair_id=item["pair_id"], source_group=item["source_group"],
                    composition=item["composition"], task_ids=[case["task_id"] for case in item["cases"]],
                    selections=selections, selection_operations=selection_operations, recorded_unix_ns=time.time_ns())
                journal.append("decisions.jsonl", decision)
                for index, case in enumerate(item["cases"]):
                    result["attempted_programs"] += 1
                    with journal.operation("independent_software_execution", dict(population=population,
                            pair_id=item["pair_id"], case_id=case["task_id"], decision_sha256=digest(decision))) as operation:
                        outcome = execute(case)
                        exact_observation(case, outcome)
                        operation["outcome"] = outcome
                    journal.append("observations.jsonl", dict(population=population, pair_id=item["pair_id"],
                        candidate_index=index, case=case, decision_sha256=digest(decision),
                        goal_error=outcome["goal_error"], outcome=outcome, outcome_operation_id=operation["operation_id"]))
                    result["completed_programs"] += 1
                result["completed_pairs"] += 1
                if result["completed_pairs"] % 60 == 0:
                    print(canonical(dict(phase="actual_mixed_memory_execution", completed_pairs=result["completed_pairs"],
                        actual_programs=result["completed_programs"], actual_neural_forwards=0)), flush=True)
        from .software_memory_audit import qualify
        qualification = qualify(journal.directory, frozen, protocol_sha)
        result.update(status="COMPLETED", measurement_status=qualification["measurement_status"],
                      qualification_sha256=file_sha(journal.directory/"QUALIFICATION.json"))
    except BaseException as error:
        result.update(status="FAILED", error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        child_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(wall_ns=time.perf_counter_ns()-began, parent_cpu_ns=time.process_time_ns()-cpu,
            child_cpu_seconds=(child_after.ru_utime+child_after.ru_stime)-(child_before.ru_utime+child_before.ru_stime),
            counters=journal.counters, adoption_status="NO_ADOPTION",
            not_run_programs=protocol["planned_actual_program_executions"]-result["attempted_programs"],
            failed_programs=result["attempted_programs"]-result["completed_programs"])
        journal.write("RESULT.json", result)
        print(canonical(dict(phase="mixed_memory_study_finished", status=result["status"],
            measurement_status=result.get("measurement_status"), actual_programs=result["completed_programs"],
            error=result.get("error"), wall_ns=result["wall_ns"])), flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("frozen", "protocol-sha", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    run(args.frozen, args.protocol_sha, args.output)
