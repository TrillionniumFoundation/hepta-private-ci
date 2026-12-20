"""One original, bounded ROG/Colab transport execution; never retry unknown work."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import signal
import stat
import subprocess
import sys
import time
import types
import uuid

MODULE_STARTED = time.monotonic()
MODULE_CPU = time.process_time()
PENDING_SIGNAL = None
PENDING_SIGNAL_COUNT = 0
HERE = Path(__file__).resolve().parent
SCIENCE_SHA = "20d94a790c94888dcfd78dd29d7181190499d096ea7f19e5e8f029165d8ae7a6"
SCIENCE_FILES = {"PROTOCOL.json", "build_colab_task.py", "coordinator.py",
                 "owner_worker.py", "prepare_problem.py", "wire.py"}
TRANSPORT_FILES = {"supervise.py", "verified_entry.py", "PROTOCOL.json"}
IDENTITY_FIELDS = ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")
BINDING_FIELDS = ("profile_hash", "endpoint", "kernel_id", "session_id")
THREADS = {k: "1" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")}
BOOTSTRAP = ("import hashlib,pathlib,sys;"
             "p=sys.argv[1];b=pathlib.Path(p).read_bytes();h=sys.argv[2];"
             "\nif hashlib.sha256(b).hexdigest()!=h: raise SystemExit('entry_source_changed')\n"
             "sys.argv=[p,*sys.argv[3:]];"
             "exec(compile(b,p,'exec'),{'__name__':'__main__','__file__':p})")


class Stopped(RuntimeError):
    pass


def need(condition, code):
    if not condition:
        raise Stopped(code)


def request_stop(signum, _frame):
    global PENDING_SIGNAL, PENDING_SIGNAL_COUNT
    if PENDING_SIGNAL is None:
        PENDING_SIGNAL = signum
    PENDING_SIGNAL_COUNT += 1


def require_running():
    need(PENDING_SIGNAL is None, "supervisor_signal_requested_" + str(PENDING_SIGNAL))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def runtime_canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode()


def unique_pairs(pairs):
    value = {}
    for key, item in pairs:
        need(key not in value, "duplicate_json_key")
        value[key] = item
    return value


def parse_json(raw):
    def bad_constant(_):
        raise Stopped("nonfinite_json_number")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs,
                       parse_constant=bad_constant)
    need(isinstance(value, dict), "json_object_required")
    return value


def pin(value):
    need(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), "invalid_sha256")
    return value


def safe_path(path):
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts
         and not any(p.is_symlink() for p in (path, *path.parents)), "unsafe_path")
    return path


def regular_bytes(path, limit):
    path = safe_path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size <= limit, "file_extent_or_type")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        after = os.fstat(fd)
        current = path.stat()
        identity = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        need(len(raw) <= limit and identity(before) == identity(after) == identity(current),
             "file_changed_during_read")
        return raw
    finally:
        os.close(fd)


def fsync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new(path, raw):
    path = safe_path(path)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fsync_directory(path.parent)


def file_record(path, limit):
    raw = regular_bytes(path, limit)
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def verify_manifest(root, expected, name, files, schema):
    raw = regular_bytes(root / name, 32768)
    need(sha(raw) == pin(expected), "source_manifest_hash_mismatch")
    manifest = parse_json(raw)
    need(manifest.get("schema") == schema and set(manifest.get("files", {})) == files,
         "source_manifest_schema_mismatch")
    for filename, expected_file in manifest["files"].items():
        need(sha(regular_bytes(root / filename, 262144)) == pin(expected_file),
             "source_bytes_changed")
    return manifest


def bootstrap_argv(python, script, expected, args):
    return [str(python), "-I", "-B", "-X", "pycache_prefix=/dev/null",
            "-c", BOOTSTRAP, str(script), pin(expected), *map(str, args)]


def verify_science_owner_registration(raw, expected_sha, protocol):
    """Check the actual provision origin against frozen science before work."""
    need(sha(raw) == pin(expected_sha), "scientific_protocol_hash_mismatch")
    science = parse_json(raw)
    key = protocol.get("provision_key")
    need(isinstance(key, str) and bool(key), "missing_registered_provision_key")
    owners = ["rog", "colab:" + key]
    pairs = science.get("owner_pairs")
    need(isinstance(pairs, list) and all(isinstance(pair, list) and len(pair) == 2
         and all(isinstance(item, str) for item in pair) and len(set(pair)) == 2 for pair in pairs),
         "scientific_owner_pair_schema")
    need(set(owners) in [set(pair) for pair in pairs]
         and science.get("colab_provision_key") == key,
         "scientific_transport_owner_pair_mismatch")
    return {"owner0": owners[0], "owner1": owners[1], "provision_key": key,
            "scientific_protocol_sha256": sha(raw), "scientific_freeze_sha256": SCIENCE_SHA,
            "logical_origin_equals_actual_provision": True,
            "no_origin_alias_or_runtime_creation": True}


def verify_zero_command_predecessor(stop_raw, ledger_raw, predecessor):
    need(sha(stop_raw) == pin(predecessor["stop_sha256"])
         and sha(ledger_raw) == pin(predecessor["ledger_sha256"]),
         "predecessor_evidence_hash_mismatch")
    stopped = parse_json(stop_raw)
    need(stopped.get("status") == "stopped"
         and stopped.get("run_id") == predecessor["run_id"]
         and stopped.get("reason") == "installed_dispatcher_differs_from_reviewed_contract"
         and stopped.get("original_identity") == {} and stopped.get("original_keys") == []
         and stopped.get("last_command_receipt") is None
         and stopped.get("cost", {}).get("local_commands") == 0
         and stopped["cost"].get("known_successful_cloud_jobs") == 0,
         "predecessor_execution_absence_not_proven")
    lines = ledger_raw.splitlines(keepends=True)
    need(len(lines) == 3, "predecessor_ledger_extent")
    expected_kinds = ("supervisor_started", "initial_deployment_attached", "session_stopped")
    previous, events = None, []
    for index, raw in enumerate(lines):
        event = parse_json(raw)
        need(raw == canonical(event) and event.get("sequence") == index
             and event.get("previous_sha256") == previous
             and event.get("kind") == expected_kinds[index], "predecessor_ledger_chain_mismatch")
        previous = sha(raw)
        events.append(event)
    initial = events[0]["data"]
    need(initial.get("run_id") == predecessor["run_id"]
         and initial.get("transport_freeze_sha256") == predecessor["transport_freeze_sha256"]
         and initial.get("scientific_freeze_sha256") == SCIENCE_SHA
         and stopped.get("last_ledger_event_sha256") == previous
         and events[-1]["data"] == {k: v for k, v in stopped.items() if k != "last_ledger_event_sha256"},
         "predecessor_ledger_stop_binding_mismatch")
    return {"run_id": predecessor["run_id"], "stop_sha256": sha(stop_raw),
            "ledger_sha256": sha(ledger_raw), "local_commands": 0,
            "original_keys": [], "original_identity": {},
            "scope": "this fixed predecessor stopped before any local command or cloud key/job"}


def verify_failed_preparation_predecessor(stop_raw, ledger_raw, stderr_raw, predecessor):
    """Admit only the fixed v3 known preparation failure, never unknown work."""
    need(sha(stop_raw) == pin(predecessor["stop_sha256"])
         and sha(ledger_raw) == pin(predecessor["ledger_sha256"])
         and sha(stderr_raw) == pin(predecessor["stderr_sha256"])
         and len(stderr_raw) == predecessor["stderr_bytes"], "failed_preparation_evidence_hash_mismatch")
    stopped = parse_json(stop_raw)
    cost = stopped.get("cost", {})
    need(stopped.get("schema") == "pft.physical-ce.transport-stop.v1"
         and stopped.get("status") == "stopped" and stopped.get("error_type") == "Stopped"
         and stopped.get("run_id") == predecessor["run_id"] and stopped.get("reason") == "command_failed"
         and stopped.get("original_identity") == {} and stopped.get("original_keys") == []
         and stopped.get("automatic_retry") is False and stopped.get("automatic_cancellation") is False
         and stopped.get("pending_signal") is None and stopped.get("signal_handler_observations") == 0
         and cost.get("local_commands") == 1 and cost.get("known_successful_cloud_jobs") == 0
         and cost.get("sum_known_cloud_process_wall_seconds") == 0,
         "failed_preparation_only_execution_not_proven")
    expected_kinds = ("supervisor_started", "initial_deployment_attached",
        "predecessor_zero_command_stop_verified", "source_admission", "training_admission",
        "command_intent", "command_pid", "command_result", "session_stopped")
    lines = ledger_raw.splitlines(keepends=True)
    need(len(lines) == len(expected_kinds), "failed_preparation_ledger_extent")
    previous, events = None, []
    for index, raw in enumerate(lines):
        event = parse_json(raw)
        need(raw == canonical(event) and event.get("schema") == "pft.physical-ce.transport-event.v1"
             and event.get("sequence") == index and event.get("previous_sha256") == previous
             and event.get("kind") == expected_kinds[index], "failed_preparation_ledger_chain_mismatch")
        previous = sha(raw)
        events.append(event["data"])
    need(events[0].get("run_id") == predecessor["run_id"]
         and events[0].get("transport_freeze_sha256") == predecessor["transport_freeze_sha256"]
         and events[0].get("scientific_freeze_sha256") == predecessor["scientific_freeze_sha256"]
         and events[1] == cost.get("initial_deployment_receipt")
         and events[2] == predecessor["previous_zero_command_admission"]
         and sha(canonical(events[3].get("science"))) == predecessor["scientific_freeze_sha256"]
         and sha(canonical(events[3].get("transport"))) == predecessor["transport_freeze_sha256"]
         and events[4] == predecessor["training_record"]
         and stopped.get("last_ledger_event_sha256") == previous
         and events[-1] == {k: v for k, v in stopped.items() if k != "last_ledger_event_sha256"},
         "failed_preparation_ledger_identity_mismatch")
    intent, launched, result = events[5:8]
    need(result == stopped.get("last_command_receipt")
         and intent == {key: result.get(key) for key in
             ("argv", "call_id", "context", "cwd", "limits", "shell", "stage")}
         and result.get("argv") == predecessor["preparation_argv"]
         and result.get("call_id") == "0000_preparation" and result.get("stage") == "preparation"
         and result.get("context") == {} and result.get("shell") is False
         and result.get("limits") == predecessor["limits"]
         and result.get("cwd") == predecessor["command_directory"]
         and type(result.get("pid")) is int and result["pid"] > 0
         and launched == {"argv": result["argv"], "call_id": result["call_id"], "context": {},
                          "pid": result["pid"], "process_group": result["pid"]},
         "failed_preparation_command_identity_mismatch")
    life = result.get("lifecycle", {})
    group = life.get("group_before_reap", {})
    need(result.get("state") == "failed" and result.get("returncode") == 1
         and result.get("reason") is None and result.get("local_process_group_stopped") is True
         and result.get("pending_signal") is None and result.get("signal_handler_observations") == 0
         and life.get("returncode") == 1 and life.get("local_process_group_stopped") is True
         and life.get("leader_reaped") is True and life.get("leader_held") is False
         and life.get("errors") == [] and life.get("signals_sent") == []
         and group.get("method") == "proc_scan_while_leader_unreaped"
         and group.get("scan_complete") is True and group.get("running") is False
         and group.get("members") == [{"pid": result["pid"], "state": "Z"}],
         "failed_preparation_known_exit_and_group_stop_not_proven")
    need(result.get("stdout") == {"path": predecessor["command_directory"] + "/stdout.bin",
                                  "bytes": 0, "sha256": sha(b"")}
         and result.get("stderr") == {"path": predecessor["stderr_path"],
             "bytes": len(stderr_raw), "sha256": sha(stderr_raw)}
         and stderr_raw.endswith(b"ValueError: Q proposal residual\n")
         and cost.get("local_command_stdout_bytes") == 0
         and cost.get("local_command_stderr_bytes") == len(stderr_raw)
         and cost.get("sum_local_command_wall_seconds") == result["cost"]["wall_seconds"]
         and cost.get("sum_local_command_cpu_seconds") == result["cost"]["cpu_user_seconds"]
             + result["cost"]["cpu_system_seconds"],
         "failed_preparation_error_or_cost_binding_mismatch")
    return {"run_id": predecessor["run_id"], "stop_sha256": sha(stop_raw),
        "ledger_sha256": sha(ledger_raw), "stderr_sha256": sha(stderr_raw), "ledger_events": len(lines),
        "local_commands": 1, "original_keys": [], "original_identity": {},
        "local_process_group_stopped": True, "returncode": 1, "prior_cost": cost,
        "prior_cost_is_separate_from_new_run": True,
        "scope": "fixed known preparation failure before any owner/cloud command or key; no unknown work is replayed"}



def require_undispatched_job(job, submitted, state):
    """The fixed adapter's local ledger evidence; not a remote-kill claim."""
    required = {"state", "submit_attempts", "dispatched_at", "worker_pid",
        "worker_start_ticks", "cloud_receipt", "cloud_execution_stopped",
        "cancel_requested_at", "local_only_cancel", "private_inputs", "error_code", "artifacts"}
    need(required <= set(job) and all(job.get(k) == v for k, v in submitted.items())
         and job["state"] == state and type(job["submit_attempts"]) is int
         and job["submit_attempts"] == 0
         and all(job[k] is None for k in ("dispatched_at", "worker_pid", "worker_start_ticks",
                                         "cloud_receipt", "private_inputs", "error_code"))
         and job["cloud_execution_stopped"] is False and job["artifacts"] == {},
         "predecessor_job_undispatched_identity_not_proven")
    if state == "queued":
        need(job["cancel_requested_at"] is None and job["local_only_cancel"] is False,
             "predecessor_queued_state_not_proven")
    else:
        at = job["cancel_requested_at"]
        need(state == "cancelled" and job["local_only_cancel"] is True
             and type(at) in (int, float) and math.isfinite(at)
             and at >= job.get("created_at", math.inf)
             and job.get("updated_at", -math.inf) >= at,
             "predecessor_local_retirement_not_proven")


def verify_retired_queued_predecessor(raw, prior, protocol):
    """Admit only the recorded v4 known failure and separately observed retirement."""
    need(set(raw) == set(prior["files"]), "retired_predecessor_evidence_set")
    for name, spec in prior["files"].items():
        need(len(raw[name]) == spec["bytes"] and sha(raw[name]) == pin(spec["sha256"]),
             "retired_predecessor_evidence_hash_mismatch")
    run = prior["relative_run"]
    get = lambda name: raw[run + "/" + name]
    stopped = parse_json(get("STOPPED.json"))
    lines = get("LEDGER.jsonl").splitlines(keepends=True)
    kinds = (
        "supervisor_started", "initial_deployment_attached",
        "predecessor_failed_preparation_stop_verified", "source_admission", "training_admission",
        "command_intent", "command_pid", "command_result", "command_json", "prepared_problem",
        "command_intent", "command_pid", "command_result", "command_json", "round_request",
        "command_intent", "command_pid", "command_result", "command_json", "owner_verified",
        "command_intent", "command_pid", "command_result", "command_json",
        "command_intent", "command_pid", "command_result", "command_json", "colab_round_source",
        "adapter_plan_intent", "adapter_plan_verified", "command_intent", "command_pid",
        "command_result", "command_json", "colab_key_absent", "adapter_plan_intent",
        "adapter_plan_verified", "command_intent", "command_pid", "command_result",
        "command_json", "colab_job_identity", "adapter_plan_intent",
        "adapter_plan_verified", "command_intent", "command_pid", "command_result", "session_stopped")
    need(len(lines) == 49, "retired_predecessor_ledger_extent")
    previous, events = None, []
    for index, line in enumerate(lines):
        event = parse_json(line)
        need(line == canonical(event) and event.get("schema") == "pft.physical-ce.transport-event.v1"
             and event.get("sequence") == index and event.get("previous_sha256") == previous
             and event.get("kind") == kinds[index], "retired_predecessor_ledger_chain")
        previous = sha(line)
        events.append(event["data"])
    cost = stopped.get("cost", {})
    need(stopped.get("schema") == "pft.physical-ce.transport-stop.v1"
         and stopped.get("status") == "stopped" and stopped.get("error_type") == "Stopped"
         and stopped.get("reason") == "command_failed" and stopped.get("run_id") == prior["run_id"]
         and stopped.get("automatic_retry") is False and stopped.get("automatic_cancellation") is False
         and stopped.get("pending_signal") is None and stopped.get("signal_handler_observations") == 0
         and cost.get("local_commands") == 8 and cost.get("known_successful_cloud_jobs") == 0
         and cost.get("sum_known_cloud_process_wall_seconds") == 0
         and stopped.get("last_ledger_event_sha256") == previous
         and events[-1] == {k: v for k, v in stopped.items() if k != "last_ledger_event_sha256"},
         "retired_predecessor_stop_or_count_mismatch")
    ancestor = verify_failed_preparation_predecessor(
        get("PREDECESSOR_STOPPED.json"), get("PREDECESSOR_LEDGER.jsonl"),
        get("PREDECESSOR_PREPARATION_STDERR.bin"), protocol["predecessor_failed_preparation_stop"])
    need(events[0].get("run_id") == prior["run_id"]
         and events[0].get("transport_freeze_sha256") == prior["transport_freeze_sha256"]
         and events[0].get("scientific_freeze_sha256") == pin(prior["scientific_freeze_sha256"])
         and events[1] == cost.get("initial_deployment_receipt") and events[2] == ancestor
         and sha(canonical(events[3].get("science"))) == prior["scientific_freeze_sha256"]
         and sha(canonical(events[3].get("transport"))) == prior["transport_freeze_sha256"]
         and events[4] == protocol["predecessor_failed_preparation_stop"]["training_record"],
         "retired_predecessor_source_or_history_binding")


    starts = (5, 10, 15, 20, 24, 31, 38, 45)
    stages = ("preparation", "controller_init", "rog_owner", "controller_ingest_0",
              "colab_source_build", "colab_inspect_key", "colab_submit", "colab_run")
    results, values = [], []
    for index, (start, stage) in enumerate(zip(starts, stages)):
        call_id = "%04d_%s" % (index, stage)
        intent, launched, result = events[start:start + 3]
        folder = "commands/" + call_id
        need(get(folder + "/RECEIPT.json") == canonical(result)
             and result.get("call_id") == call_id and result.get("stage") == stage
             and result.get("cwd") == prior["run_path"] + "/" + folder
             and sha(canonical(result.get("argv"))) == prior["command_argv_sha256"][call_id]
             and result.get("shell") is False
             and intent == {key: result.get(key) for key in
                            ("argv", "call_id", "context", "cwd", "limits", "shell", "stage")}
             and type(result.get("pid")) is int and result["pid"] > 0
             and launched == {"argv": result["argv"], "call_id": call_id,
                 "context": result["context"], "pid": result["pid"], "process_group": result["pid"]},
             "retired_predecessor_command_binding")
        exit_code = 2 if index == 7 else 0
        life = result.get("lifecycle", {})
        group = life.get("group_before_reap", {})
        need(result.get("state") == ("failed" if index == 7 else "succeeded")
             and result.get("returncode") == exit_code and result.get("reason") is None
             and result.get("local_process_group_stopped") is True
             and result.get("pending_signal") is None and result.get("signal_handler_observations") == 0
             and life.get("returncode") == exit_code and life.get("local_process_group_stopped") is True
             and life.get("leader_reaped") is True and life.get("leader_held") is False
             and life.get("errors") == [] and life.get("signals_sent") == []
             and group.get("method") == "proc_scan_while_leader_unreaped"
             and group.get("scan_complete") is True and group.get("running") is False
             and group.get("members") == [{"pid": result["pid"], "state": "Z"}],
             "retired_predecessor_known_command_stop_not_proven")
        for stream in ("stdout", "stderr"):
            payload = get(folder + "/" + stream + ".bin")
            need(result.get(stream) == {"path": prior["run_path"] + "/" + folder + "/" + stream + ".bin",
                 "bytes": len(payload), "sha256": sha(payload)}, "retired_predecessor_command_raw_binding")
        need(get(folder + "/stderr.bin") == b"", "retired_predecessor_unexpected_stderr")
        value = parse_json(get(folder + "/stdout.bin"))
        if index < 7:
            need(events[start + 3] == {"call_id": call_id, "value": value},
                 "retired_predecessor_command_json_binding")
        else:
            need(get(folder + "/stdout.bin") == canonical({
                "code": "fixed_cloud_runtime_no_longer_exists", "error": "IntegrityError"}),
                "retired_predecessor_run_error_not_exact")
        results.append(result)
        values.append(value)
    need(stopped.get("last_command_receipt") == results[-1]
         and cost.get("sum_local_command_wall_seconds") == sum(r["cost"]["wall_seconds"] for r in results)
         and cost.get("sum_local_command_cpu_seconds") == sum(
             r["cost"]["cpu_user_seconds"] + r["cost"]["cpu_system_seconds"] for r in results)
         and cost.get("local_command_stdout_bytes") == sum(r["stdout"]["bytes"] for r in results)
         and cost.get("local_command_stderr_bytes") == 0,
         "retired_predecessor_command_cost_binding")
    key = "pft-ce-" + events[0]["key_nonce"] + "-r000-o1"
    identity = stopped.get("original_identity")
    binding = verify_absence(values[5], key)
    code = get("round_000/owner_1/COLAB_TASK.py")
    submitted = verify_submit(values[6], binding, code, protocol["runtime_source_sha256"]["remote_runner.py"])
    need(identity == {k: v for k, v in events[42].items() if k != "submission"}
         and identity.get("idempotency_key") == key
         and identity.get("provision_key") == prior["provision_key"]
         and identity.get("round") == 0 and identity.get("owner") == 1
         and identity.get("observed_job_id") == submitted["job_id"]
         and all(identity.get(k) == submitted[k] for k in IDENTITY_FIELDS)
         and events[42].get("submission") == submitted and stopped.get("original_keys") == [key]
         and events[35] == {"key": key, "binding": binding, "call_id": "0005_colab_inspect_key"}
         and events[28].get("wrapped_source_sha256") == sha(code)
         and events[28].get("request_sha256") == identity.get("request_sha256")
         and events[14].get("request_sha256") == identity.get("request_sha256")
         and events[19].get("owner") == 0 and events[19].get("request_sha256") == identity.get("request_sha256")
         and values[3].get("complete") is False
         and values[3].get("next", {}).get("waiting_owner") == 1
         and values[3]["next"].get("round") == 0,
         "retired_predecessor_original_owner_job_binding")


    for at in (30, 37, 44):
        plan = events[at]
        need(plan.get("release") == protocol["runtime_release"]
             and all(plan.get("bootstrap_chain", {}).get(name, {}).get("sha256") == item["sha256"]
                     for name, item in protocol["runtime_bootstrap"].items())
             and all(plan.get("reviewed_contract_sources", {}).get(name, {}).get("sha256") == digest
                     for name, digest in protocol["runtime_source_sha256"].items()
                     if name != "release_dispatcher.py"),
             "retired_predecessor_runtime_source_binding")
    prefix = [protocol["colab_cli"], protocol["account_alias"],
              "--provision-key", prior["provision_key"], "run"]
    observations = []
    for filename, tail in [
        (prior["observation_file"], ["inspect-key", "--key", key]),
        (prior["cancellation_file"], ["cancel", "--job-id", submitted["job_id"]])
    ]:
        outer = parse_json(raw[filename])
        need(outer.get("argv") == prefix + tail and outer.get("returncode") == 0
             and outer.get("scientific_execution_requested") is False and outer.get("stderr") == ""
             and outer.get("timeout", False) is False and isinstance(outer.get("stdout"), str),
             "retired_predecessor_external_observation_failed")
        observations.append((outer, parse_json(outer["stdout"].encode())))
    (inspect_outer, observed), (cancel_outer, cancelled) = observations
    need(observed.get("idempotency_key") == key and observed.get("found") is True
         and observed.get("ledger_present") is True and observed.get("absence_verified") is False
         and {k: observed.get(k) for k in BINDING_FIELDS} == binding
         and observed.get("job") == values[6]
         and observed.get("request") == {"artifacts": ["OWNER_RESPONSE.json"],
             "code_sha256": submitted["code_sha256"], "private_inputs": None,
             "runner_matches_current": True,
             "runner_sha256": protocol["runtime_source_sha256"]["remote_runner.py"],
             "wall_seconds": 120},
         "retired_predecessor_key_observation_binding")
    require_undispatched_job(observed["job"], submitted, "queued")
    require_undispatched_job(cancelled, submitted, "cancelled")
    changed = {"state", "cancel_requested_at", "local_only_cancel", "updated_at"}
    need({k: v for k, v in cancelled.items() if k not in changed}
         == {k: v for k, v in values[6].items() if k not in changed},
         "retired_predecessor_cancelled_job_changed")


    return {"run_id": prior["run_id"], "stop_sha256": sha(get("STOPPED.json")),
        "ledger_sha256": sha(get("LEDGER.jsonl")), "ledger_events": 49, "local_commands": 8,
        "original_keys": [key], "original_identity": identity, "original_binding": binding,
        "known_successful_cloud_jobs": 0, "original_job_state": "cancelled",
        "submit_attempts": 0, "dispatched_at": None, "local_only_cancel": True,
        "cloud_receipt": None, "cloud_execution_stopped": False,
        "all_local_process_groups_stopped": True, "old_owner0_response_reused": False,
        "prior_cost": cost, "prior_cost_is_separate_from_new_run": True,
        "external_inspect_wall_seconds": inspect_outer.get("wall_seconds"),
        "external_cancel_wall_seconds": cancel_outer.get("wall_seconds"),
        "observation_sha256": sha(raw[prior["observation_file"]]),
        "cancellation_sha256": sha(raw[prior["cancellation_file"]]),
        "scope": "fixed original queued zero-attempt job retired locally before claim/dispatch; "
                 "not a claim that an unknown remote process was killed; no old scientific response reused"}


def verify_failed_controller_predecessor(raw, prior, protocol, retirement, registered):
    """Admit only stopped v5 preparation/init, with no owner or cloud dispatch."""
    need(set(raw) == set(prior["files"]), "failed_controller_evidence_set")
    for name, spec in prior["files"].items():
        need(len(raw[name]) == spec["bytes"] and sha(raw[name]) == pin(spec["sha256"]),
             "failed_controller_evidence_hash_mismatch")
    get = lambda name: raw[prior["relative_run"] + "/" + name]
    stopped, started = parse_json(get("STOPPED.json")), parse_json(get("STARTED.json"))
    lines = get("LEDGER.jsonl").splitlines(keepends=True)
    kinds = ("supervisor_started", "initial_deployment_attached",
        "predecessor_undispatched_job_retirement_verified", "registered_cpu_binding_verified",
        "source_admission", "training_admission", "command_intent", "command_pid",
        "command_result", "command_json", "prepared_problem", "command_intent",
        "command_pid", "command_result", "session_stopped")
    need(len(lines) == len(kinds), "failed_controller_ledger_extent")
    previous, events = None, []
    for index, line in enumerate(lines):
        event = parse_json(line)
        need(line == canonical(event) and event.get("schema") == "pft.physical-ce.transport-event.v1"
             and event.get("sequence") == index and event.get("previous_sha256") == previous
             and event.get("kind") == kinds[index], "failed_controller_ledger_chain")
        previous = sha(line)
        events.append(event["data"])
    cost = stopped.get("cost", {})
    need(stopped.get("schema") == "pft.physical-ce.transport-stop.v1"
         and stopped.get("status") == "stopped" and stopped.get("error_type") == "Stopped"
         and stopped.get("reason") == "command_failed" and stopped.get("run_id") == prior["run_id"]
         and stopped.get("original_identity") == {} and stopped.get("original_keys") == []
         and stopped.get("automatic_retry") is False and stopped.get("automatic_cancellation") is False
         and stopped.get("pending_signal") is None and stopped.get("signal_handler_observations") == 0
         and cost.get("local_commands") == 2 and cost.get("known_successful_cloud_jobs") == 0
         and cost.get("sum_known_cloud_process_wall_seconds") == 0
         and stopped.get("last_ledger_event_sha256") == previous
         and events[-1] == {key: value for key, value in stopped.items() if key != "last_ledger_event_sha256"},
         "failed_controller_known_stop_or_absence_not_proven")
    need(started.get("schema") == "pft.physical-ce.transport-start.v1"
         and started.get("run_id") == prior["run_id"]
         and started.get("transport_freeze_sha256") == prior["transport_freeze_sha256"]
         and started.get("source_check_complete") is False
         and sha(canonical(started.get("argv"))) == prior["started_argv_sha256"]
         and type(started.get("pid")) is int and started["pid"] > 0
         and events[0].get("run_id") == prior["run_id"]
         and events[0].get("transport_freeze_sha256") == pin(prior["transport_freeze_sha256"])
         and events[0].get("scientific_freeze_sha256") == pin(prior["scientific_freeze_sha256"])
         and events[1] == cost.get("initial_deployment_receipt")
         and events[2] == retirement and events[3] == registered
         and sha(canonical(events[4].get("science"))) == prior["scientific_freeze_sha256"]
         and sha(canonical(events[4].get("transport"))) == prior["transport_freeze_sha256"]
         and events[5] == protocol["predecessor_failed_preparation_stop"]["training_record"],
         "failed_controller_source_or_ancestor_binding")
    need(all(events[4].get("bootstrap_chain", {}).get(name, {}).get("sha256") == item["sha256"]
             for name, item in protocol["runtime_bootstrap"].items()),
         "failed_controller_runtime_source_binding")
    results = []
    for index, (start, stage) in enumerate(((6, "preparation"), (11, "controller_init"))):
        call_id = "%04d_%s" % (index, stage)
        intent, launched, result = events[start:start + 3]
        folder = "commands/" + call_id
        need(get(folder + "/RECEIPT.json") == canonical(result)
             and get(folder + "/INTENT.json") == canonical(intent)
             and result.get("call_id") == call_id and result.get("stage") == stage
             and result.get("context") == {} and result.get("shell") is False
             and result.get("cwd") == prior["run_path"] + "/" + folder
             and result.get("limits") == prior["limits"]
             and sha(canonical(result.get("argv"))) == prior["command_argv_sha256"][call_id]
             and intent == {key: result.get(key) for key in
                 ("argv", "call_id", "context", "cwd", "limits", "shell", "stage")}
             and type(result.get("pid")) is int and result["pid"] > 0
             and launched == {"argv": result["argv"], "call_id": call_id, "context": {},
                              "pid": result["pid"], "process_group": result["pid"]},
             "failed_controller_command_binding")
        life = result.get("lifecycle", {})
        group = life.get("group_before_reap", {})
        need(result.get("state") == ("succeeded" if index == 0 else "failed")
             and result.get("returncode") == index and result.get("reason") is None
             and result.get("local_process_group_stopped") is True
             and result.get("pending_signal") is None and result.get("signal_handler_observations") == 0
             and life.get("returncode") == index and life.get("local_process_group_stopped") is True
             and life.get("leader_reaped") is True and life.get("leader_held") is False
             and life.get("errors") == [] and life.get("signals_sent") == []
             and group.get("method") == "proc_scan_while_leader_unreaped"
             and group.get("scan_complete") is True and group.get("running") is False
             and group.get("members") == [{"pid": result["pid"], "state": "Z"}],
             "failed_controller_known_command_stop_not_proven")
        for stream in ("stdout", "stderr"):
            payload = get(folder + "/" + stream + ".bin")
            need(result.get(stream) == {"path": prior["run_path"] + "/" + folder + "/" + stream + ".bin",
                 "bytes": len(payload), "sha256": sha(payload)}, "failed_controller_raw_stream_binding")
        if index == 0:
            need(get(folder + "/stderr.bin") == b"", "failed_controller_preparation_stderr")
            value = parse_json(get(folder + "/stdout.bin"))
            need(events[start + 3] == {"call_id": call_id, "value": value},
                 "failed_controller_preparation_json_binding")
        else:
            need(get(folder + "/stdout.bin") == b""
                 and get(folder + "/stderr.bin").endswith(b"ValueError: unregistered owner pair\n"),
                 "failed_controller_error_not_exact")
        results.append(result)
    need(stopped.get("last_command_receipt") == results[-1]
         and cost.get("sum_local_command_wall_seconds") == sum(r["cost"]["wall_seconds"] for r in results)
         and cost.get("sum_local_command_cpu_seconds") == sum(
             r["cost"]["cpu_user_seconds"] + r["cost"]["cpu_system_seconds"] for r in results)
         and cost.get("local_command_stdout_bytes") == sum(r["stdout"]["bytes"] for r in results)
         and cost.get("local_command_stderr_bytes") == sum(r["stderr"]["bytes"] for r in results),
         "failed_controller_cost_binding")
    problem_raw = get("problem/PROBLEM.json")
    problem, preparation = parse_json(problem_raw), parse_json(get("problem/PREPARATION.json"))
    core, proposal_raw = problem.get("context", {}), get("problem/Q_PROPOSAL.json")
    proposal = parse_json(proposal_raw)
    need(problem.get("schema") == "pft.physical-ce.problem.v1"
         and problem.get("context_sha256") == sha(canonical(core))
         and core.get("source_freeze_sha256") == prior["scientific_freeze_sha256"]
         and core.get("source_training_sha256") == protocol["training_sha256"]
         and core.get("calibration_loaded") is False and core.get("final_data_loaded") is False
         and core.get("profile") == "distinct-prefix-train64-protection32-writable16"
         and [core.get(key) for key in ("training_rows", "protection_rows", "classes", "features", "vocabulary")]
             == [64, 32, 16, 128, 50304]
         and value.get("problem_sha256") == sha(problem_raw) and value.get("alpha_solution_computed") is False
         and preparation.get("problem_sha256") == sha(problem_raw)
         and preparation.get("alpha_solution_computed") is False
         and preparation.get("Q_proposal_artifact") == {"filename": "Q_PROPOSAL.json",
             "bytes": len(proposal_raw), "sha256": sha(proposal_raw)}
         and events[10].get("problem_sha256") == sha(problem_raw)
         and events[10].get("inner_preparation") == preparation
         and events[10].get("outer_process_cost") == results[0]["cost"],
         "failed_controller_prepared_problem_binding")
    need(proposal.get("schema") == "pft.physical-ce.q-proposal.v2"
         and proposal.get("source_freeze_sha256") == prior["scientific_freeze_sha256"]
         and proposal.get("source_training_sha256") == protocol["training_sha256"]
         and proposal.get("status") == "accepted_refinement" and proposal.get("accepted_iteration") == 1
         and proposal.get("quality_based_selection") is False and proposal.get("alpha_solution_computed") is False
         and [item.get("passes_original_dense_F64_absolute_gate") for item in proposal.get("trace", [])]
             == [False, True], "failed_controller_proposal_record_binding")
    for owner in ("0", "1"):
        packet = events[10].get("packets", {}).get(owner, {})
