"""Balanced fresh-process cost study; no model calls, fits or old observations."""

import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback

from .model_protocol import canonical, digest, file_sha
from .software_source_checker_worker import CHECKPOINT_SHA, checked_roster, read_protocol


def cost_protocol():
    blocks = []
    for comparison in ("identity", "alpha"):
        for position, strategy in enumerate(("sha", comparison, comparison, "sha")):
            blocks.append(dict(id=f"{comparison}-{position}-{strategy}", comparison=comparison,
                position=position, strategy=strategy, reverse_roster=position in (1, 3)))
    return dict(schema="hepta.source-memory-checker-cost-protocol.v1", checkpoint_sha256=CHECKPOINT_SHA,
        blocks=blocks, planned_pairs=72, planned_source_groups=24, maximum_program_calls=1152,
        new_fits=0, new_model_forwards=0, online_updates=0, deadline_seconds=180, block_deadline_seconds=20,
        source_sha256={path.name: file_sha(path) for path in sorted(Path(__file__).parent.glob("*.py"))},
        subset=dict(seeds=[978003, 978009], groups_per_family=2, families=6,
            representations=["original", "renamed"], selection="first two declared groups; no observed-label selection"),
        policy="propose_candidate first, otherwise original-public-SHA order; new checks until success or exhaustion",
        independent_samples_added_by_timing=0, authority=False, adoption_status="NO_ADOPTION")


def write_new(path, value):
    with Path(path).open("x") as stream:
        stream.write(canonical(value)+"\n")
        stream.flush()
        os.fsync(stream.fileno())


def fresh_worker(command, timeout):
    began = time.perf_counter_ns()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    timed_out = False
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(process.pid, signal.SIGTERM)
        try:
            stdout, stderr = process.communicate(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            stdout, stderr = process.communicate()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(pid=process.pid, returncode=process.returncode, timed_out=timed_out,
        stdout=stdout, stderr=stderr, fresh_process_wall_ns=time.perf_counter_ns()-began,
        child_cpu_ns=round(((after.ru_utime+after.ru_stime)-(before.ru_utime+before.ru_stime))*1e9))


def run_cost_study(roster, checkpoint, output, protocol_file, protocol_sha):
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    protocol = read_protocol(protocol_file, protocol_sha)
    checked_roster(roster)
    root = Path(output).resolve()
    root.mkdir(parents=True, exist_ok=False)
    write_new(root/"COHORT.json", roster)
    write_new(root/"PROTOCOL.json", protocol)
    cohort_sha = file_sha(root/"COHORT.json")
    if file_sha(root/"PROTOCOL.json") != protocol_sha:
        raise ValueError("protocol must use the canonical newline serialization")
    result = dict(schema="hepta.source-memory-checker-cost-result.v1", status="STARTED", blocks=[],
        protocol_sha256=protocol_sha, checkpoint_sha256=CHECKPOINT_SHA, cohort_sha256=cohort_sha,
        source_groups=len({row["source_group"] for row in roster}), source_pairs=len(roster),
        new_fits=0, new_model_forwards=0, online_updates=0, independent_samples_added_by_timing=0)
    try:
        for block in protocol["blocks"]:
            remaining = protocol["deadline_seconds"]-(time.perf_counter_ns()-began)/1e9
            if remaining <= 1:
                raise RuntimeError("frozen total cost-study deadline exhausted")
            command = [sys.executable, "-I", "-B", str(Path(__file__).with_name("software_source_checker_worker.py")),
                "--protocol", str(root/"PROTOCOL.json"), "--protocol-sha", protocol_sha,
                "--cohort", str(root/"COHORT.json"), "--cohort-sha", cohort_sha,
                "--checkpoint", str(Path(checkpoint).resolve()), "--block", block["id"],
                "--strategy", block["strategy"], "--output", str(root/block["id"])]
            process = fresh_worker(command, min(remaining, protocol["block_deadline_seconds"]))
            record = dict(block=block, process=process)
            result["blocks"].append(record)
            write_new(root/(block["id"]+"-process.json"), record)
            path = root/block["id"]/"RESULT.json"
            if process["returncode"] or process["timed_out"] or not path.is_file():
                raise RuntimeError("fresh worker failed or timed out; retain partial execution")
            observed = json.loads(path.read_text())
            record["worker_result_sha256"] = file_sha(path)
            if observed["status"] != "COMPLETED" or observed["plan"]["pid"] != process["pid"]:
                raise RuntimeError("fresh worker did not complete its original source roster")
        result.update(status="COMPLETED", policy_phase_wall_ns=time.perf_counter_ns()-began,
                      policy_phase_parent_cpu_ns=time.process_time_ns()-cpu)
    except BaseException as error:
        result.update(status="FAILED", error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()),
                      policy_phase_wall_ns=time.perf_counter_ns()-began, policy_phase_parent_cpu_ns=time.process_time_ns()-cpu)
    write_new(root/"EXECUTION.json", result)
    audit_began, audit_cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        from .software_source_checker_audit import audit_cost_study
        audit = audit_cost_study(root, checkpoint)
        result.update(measurement_status=audit["measurement_status"], audit_sha256=file_sha(root/"AUDIT.json"))
    except BaseException as error:
        result.update(measurement_status="HOLD", audit_error=dict(type=type(error).__name__, message=str(error)))
    result.update(audit_wall_ns=time.perf_counter_ns()-audit_began, audit_parent_cpu_ns=time.process_time_ns()-audit_cpu,
        total_wall_ns=time.perf_counter_ns()-began, total_parent_cpu_ns=time.process_time_ns()-cpu,
        audit_only_program_calls=0, adoption_status="NO_ADOPTION", authority=False, seven_cell_superiority=False)
    write_new(root/"RESULT.json", result)
    return result
