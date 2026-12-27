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
SCIENCE_SHA = "9461236022f28011553490237d133b4f1e342e062c7bc1176f2687f175e95a63"
SCIENCE_FILES = {"PROTOCOL.json", "build_colab_task.py", "coordinator.py",
                 "owner_worker.py", "prepare_problem.py", "wire.py"}
TRANSPORT_FILES = {"supervise.py", "verified_entry.py", "PROTOCOL.json", "v7_history.py",
                   "history_v6/PROTOCOL.json", "history_v6/SCIENCE_PROTOCOL.json",
                   "history_v6/RETIREMENT_MANIFEST.json"}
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
        need({key: packet.get(key) for key in ("sha256", "bytes")} == problem.get("packets", {}).get(owner)
             and packet.get("path") == prior["run_path"] + "/problem/owner_" + owner + ".npz",
             "failed_controller_packet_identity_binding")
    return {"run_id": prior["run_id"], "stop_sha256": sha(get("STOPPED.json")),
        "ledger_sha256": sha(get("LEDGER.jsonl")), "ledger_events": len(kinds), "local_commands": 2,
        "original_identity": {}, "original_keys": [], "known_successful_cloud_jobs": 0,
        "owner_evaluations": 0, "known_exit_codes": [0, 1], "all_local_process_groups_stopped": True,
        "prepared_problem_sha256": sha(problem_raw), "prepared_problem_or_packets_reused": False,
        "prior_cost": cost, "prior_cost_is_separate_from_new_run": True, "registered_binding_unchanged": True,
        "scope": "fixed v5 preparation success followed by known init registration failure; no round, owner, cloud key or job was dispatched; new version does not replay or resume it"}



def verify_registered_cpu_binding(create_raw, bind_raw, spec, protocol, predecessor_admission):
    """Read root's completed management receipts; never manage a runtime here."""
    for raw, name in ((create_raw, "create"), (bind_raw, "bind")):
        need(len(raw) == spec[name]["bytes"] and sha(raw) == pin(spec[name]["sha256"]),
             "registered_cpu_evidence_hash_mismatch")
    create, bound = parse_json(create_raw), parse_json(bind_raw)
    key = protocol["provision_key"]
    cli = [protocol["colab_cli"], protocol["account_alias"]]
    need(create.get("argv") == cli + ["manage", "create", "--key", key, "--kind", "cpu",
             "--accelerator", "NONE", "--shape", "standard", "--resource-profile", "legacy-600s-32m-v1"]
         and bound.get("argv") == cli + ["--provision-key", key, "manage", "bind", "--key", key]
         and bound.get("scientific_execution_requested") is False,
         "registered_cpu_management_identity")
    for outer in (create, bound):
        need(outer.get("returncode") == 0 and outer.get("stderr") == ""
             and outer.get("timeout") is False and isinstance(outer.get("stdout"), str),
             "registered_cpu_management_not_completed")
    created, record = parse_json(create["stdout"].encode()), parse_json(bound["stdout"].encode())


    common = ("key", "endpoint", "client_session_id", "session_name", "created_at",
              "notebook_hash", "resource_contract", "requested_spec", "actual_spec",
              "owned_runtime", "runtime_submit_attempts")
    cpu = {"accelerator": "NONE", "shape": "STANDARD", "variant": "DEFAULT"}
    need(all(created.get(k) == record.get(k) for k in common)
         and created.get("key") == key and created.get("phase") == "runtime_ready"
         and created.get("owned_runtime") is True and type(created.get("runtime_submit_attempts")) is int
         and created["runtime_submit_attempts"] == 1 and created.get("owned_kernel") is False
         and created.get("kernel_submit_attempts") == 0
         and record.get("phase") == "bound" and record.get("owned_kernel") is True
         and type(record.get("kernel_submit_attempts")) is int and record["kernel_submit_attempts"] == 1
         and record.get("jobs_ledger_initialized_before_kernel") is True
         and record.get("requested_spec") == record.get("actual_spec") == cpu
         and record.get("resource_contract") == spec["resource_contract"]
         and record.get("bound_resource_contract_sha256") == spec["resource_contract"]["sha256"],
         "registered_cpu_owned_bound_state_not_proven")
    binding = {k: record.get(k) for k in ("profile_hash", "endpoint", "kernel_id")}
    binding["session_id"] = record.get("client_session_id")
    pin(binding["profile_hash"])
    need(set(spec["binding"]) == set(BINDING_FIELDS) and binding == spec["binding"]
         and all(isinstance(v, str) and v for v in binding.values())
         and binding != predecessor_admission["original_binding"]
         and key != protocol["retired_queued_predecessor"]["provision_key"],
         "registered_cpu_binding_mismatch")
    return {"provision_key": key, "binding": binding, "scope": "root-created CPU/runtime/kernel already bound; "
        "management is never performed by this supervisor", "source_create_sha256": sha(create_raw),
        "source_bind_sha256": sha(bind_raw), "owned_runtime": True, "owned_kernel": True,
        "prior_management_cost_is_separate": True, "create_wall_seconds": create["wall_seconds"],
        "bind_wall_seconds": bound["wall_seconds"], "automatic_runtime_replacement": False}


def load_registration_history(protocol, expected_source):
    raw = regular_bytes(HERE / "v7_history.py", 262144)
    need(sha(raw) == pin(expected_source), "v7_history_source_changed")
    module = types.ModuleType("_pft_v7_history")
    module.__file__ = str(HERE / "v7_history.py")
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module.admit_history(types.SimpleNamespace(**globals()), protocol, HERE)


def verify_current_cpu_binding(create_raw, bind_raw, spec, protocol, history):
    # Legacy admission is reused with an explicit, immutable previous origin.
    previous = history["v6"]
    shadow = {**protocol, "retired_queued_predecessor": {
        "provision_key": history["v6_spec"]["provision_key"]}}
    result = verify_registered_cpu_binding(create_raw, bind_raw, spec, shadow, previous)
    need(all(result["binding"][key] != previous["original_binding"][key]
             for key in BINDING_FIELDS), "new_cpu_reuses_retired_binding_field")
    return result


def verify_absence(observed, key, previous_binding=None):
    need(observed.get("idempotency_key") == key
         and observed.get("found") is False
         and observed.get("ledger_present") is True
         and observed.get("absence_verified") is True and observed.get("job") is None,
         "fresh_key_absence_not_verified")
    binding = {k: observed.get(k) for k in BINDING_FIELDS}
    pin(binding["profile_hash"])
    need(all(isinstance(binding[k], str) and binding[k] for k in BINDING_FIELDS),
         "provision_binding_missing")
    if previous_binding is not None:
        need(binding == previous_binding, "provision_binding_changed")
    return binding


def expected_payload(binding, code, runner_sha):
    return sha(runtime_canonical({"profile_hash": binding["profile_hash"],
        "code": code.decode("utf-8"), "artifacts": ["OWNER_RESPONSE.json"],
        "wall_seconds": 120, "runner_sha256": runner_sha, "adapter_schema": 1}))


def verify_submit(observed, binding, code, runner_sha):
    need("private_inputs" in observed and observed["private_inputs"] is None,
         "unexpected_private_input_branch")
    need(observed.get("state") == "queued" and type(observed.get("submit_attempts")) is int
         and observed["submit_attempts"] == 0 and observed.get("cloud_receipt") is None
         and observed.get("cloud_execution_stopped") is False
         and observed.get("error_code") is None and observed.get("cancel_requested_at") is None,
         "submit_not_new_queued_job")
    need(all(observed.get(k) == binding[k] for k in ("endpoint", "kernel_id", "session_id")),
         "submit_provision_identity_mismatch")
    job_id = observed.get("job_id")
    need(isinstance(job_id, str) and str(uuid.UUID(job_id)) == job_id, "invalid_job_id")
    remote = observed.get("remote_dir")
    need(isinstance(remote, str) and remote.startswith("/")
         and ".." not in Path(remote).parts and Path(remote).name == job_id, "invalid_remote_job_directory")
    need(observed.get("code_sha256") == sha(code)
         and observed.get("payload_sha256") == expected_payload(binding, code, runner_sha),
         "submit_source_or_payload_mismatch")
    return {k: observed[k] for k in (*IDENTITY_FIELDS, "code_sha256", "remote_dir")}


def verify_success(observed, submitted, response_limit=16384):
    need("private_inputs" in observed and observed["private_inputs"] is None,
         "unexpected_private_input_branch")
    need(observed.get("state") == "succeeded" and observed.get("cloud_observation") == "fresh"
         and observed.get("refresh_error") is None and observed.get("error_code") is None
         and type(observed.get("submit_attempts")) is int and observed["submit_attempts"] == 1
         and observed.get("cloud_execution_stopped") is True
         and observed.get("cancel_requested_at") is None, "cloud_success_not_proven")
    need(all(observed.get(k) == v for k, v in submitted.items()), "run_identity_mismatch")
    receipt = observed.get("cloud_receipt")
    need(isinstance(receipt, dict)
         and all(receipt.get(k) == submitted[k] for k in IDENTITY_FIELDS),
         "cloud_receipt_identity_mismatch")
    need(receipt.get("state") == "succeeded" and receipt.get("execution_started") is True
         and type(receipt.get("exit_code")) is int and receipt["exit_code"] == 0
         and receipt.get("cloud_execution_stopped") is True
         and receipt.get("cloud_process_group_alive") is False
         and type(receipt.get("cloud_pid")) is int and receipt["cloud_pid"] > 0
         and receipt.get("cloud_process_group") == receipt["cloud_pid"],
         "cloud_zero_exit_and_stop_not_proven")
    times = [receipt.get(k) for k in ("started_at", "finished_at")]
    need(all(type(x) in (float, int) and math.isfinite(x) for x in times)
         and times[1] >= times[0], "cloud_clock_receipt_invalid")
    entries = observed.get("artifacts")
    need(isinstance(entries, dict) and set(entries) == {"stdout", "stderr", "OWNER_RESPONSE.json"},
         "cloud_artifact_set_mismatch")
    for name, item in entries.items():
        need(isinstance(item, dict), "cloud_artifact_entry_invalid")
        suffix = {"stdout": "/stdout.bin", "stderr": "/stderr.bin"}.get(name, "/work/" + name)
        need(item.get("remote_path") == submitted["remote_dir"] + suffix, "cloud_artifact_path_mismatch")
        limit = response_limit if name == "OWNER_RESPONSE.json" else 1048576
        need(type(item.get("size")) is int and 0 <= item["size"] <= limit, "cloud_artifact_extent")
        pin(item.get("sha256"))
    need(entries["OWNER_RESPONSE.json"]["size"] > 0, "empty_owner_response")
    manifest = {**{k: submitted[k] for k in IDENTITY_FIELDS}, "entries": entries, "errors": []}
    raw = runtime_canonical(manifest)
    need(receipt.get("artifact_manifest_sha256") == sha(raw)
         and receipt.get("artifact_manifest_size") == len(raw), "cloud_manifest_binding_mismatch")
    return entries["OWNER_RESPONSE.json"]


def verify_fetch(observed, submitted, entry, destination, raw):
    need(observed.get("verified") is True and observed.get("job_id") == submitted["job_id"]
         and observed.get("artifact") == "OWNER_RESPONSE.json"
         and observed.get("path") == str(destination)
         and observed.get("sha256") == entry["sha256"]
         and observed.get("size") == entry["size"]
         and len(raw) == entry["size"] and sha(raw) == entry["sha256"],
         "fetched_owner_response_mismatch")


def colab_resource_wrapper(base, source_limit=262144):
    prefix = ("import resource as _transport_resource\n"
              "_transport_resource.setrlimit(_transport_resource.RLIMIT_AS,(1073741824,1073741824))\n"
              "_transport_resource.setrlimit(_transport_resource.RLIMIT_CPU,(120,120))\n")
    raw = prefix.encode() + base
    need(len(raw) <= source_limit, "wrapped_colab_source_exceeds_cap")
    return raw


class Ledger:
    def __init__(self, root, started, cpu_started=None):
        self.root, self.started, self.sequence, self.previous = root, started, 0, None
        self.cpu_started = MODULE_CPU if cpu_started is None else cpu_started
        self.path = root / "LEDGER.jsonl"
        write_new(self.path, b"")
        (root / "events").mkdir(mode=0o700)

    def event(self, kind, data):
        event = {"schema": "pft.physical-ce.transport-event.v1", "sequence": self.sequence,
            "previous_sha256": self.previous, "kind": kind,
            "elapsed_wall_seconds": time.monotonic() - self.started,
            "supervisor_cpu_seconds": time.process_time() - self.cpu_started, "data": data}
        raw = canonical(event)
        write_new(self.root / "events" / ("%05d_%s.json" % (self.sequence, kind)), raw)
        with self.path.open("ab") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        self.previous, self.sequence = sha(raw), self.sequence + 1
        return {"sequence": event["sequence"], "sha256": self.previous}


def group_observation_while_leader_held(pid):
    """Observe only a group whose leader has not been reaped by this parent."""
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return {"running": False, "method": "group_absent", "members": []}
    except PermissionError:
        return {"running": None, "method": "group_permission_unavailable", "members": []}
    try:
        if int(Path("/proc/self").resolve().name) != os.getpid():
            return {"running": None, "method": "proc_namespace_unverified", "members": []}
        members, incomplete, running, count = [], False, False, 0
        for item in Path("/proc").iterdir():
            if not item.name.isdigit():
                continue
            count += 1
            if count > 65536:
                incomplete = True
                break
            try:
                with (item / "stat").open("r") as stream:
                    raw = stream.read(8193)
                if len(raw) > 8192:
                    incomplete = True
                    continue
                fields = raw.rsplit(")", 1)[1].split()
                if int(fields[2]) == pid:
                    state = fields[0]
                    if len(members) < 128:
                        members.append({"pid": int(item.name), "state": state})
                    # The retained leader is normally a zombie at this point.
                    # Zombies/dead entries cannot continue owner computation.
                    running = running or state not in ("Z", "X")
            except (FileNotFoundError, ProcessLookupError):
                continue
            except (OSError, ValueError, IndexError):
                incomplete = True
        return {"running": True if running else None if incomplete else False,
                "method": "proc_scan_while_leader_unreaped", "members": members,
                "scan_complete": not incomplete}
    except (OSError, ValueError):
        return {"running": None, "method": "proc_observation_unavailable", "members": []}


def peek_child_exit(pid):
    """WNOWAIT reserves the leader PID until the final wait4 below."""
    observed = os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    return observed is not None and observed.si_pid == pid


def finish_owned_child(proc, leader_held):
    """Clean the original group before reaping; pending signals never raise here."""
    result = {"leader_held": leader_held, "leader_reaped": False, "returncode": None,
              "usage": None, "signals_sent": [], "errors": [],
              "group_before_reap": {"running": None, "method": "not_observed", "members": []},
              "local_process_group_stopped": False}
    exited = False

    def observe():
        nonlocal exited
        if not result["leader_held"]:
            return
        try:
            exited = peek_child_exit(proc.pid)
        except ChildProcessError:
            # Never use this numeric PGID again if another reaper consumed it.
            result["leader_held"] = False
            result["errors"].append("leader_no_longer_waitable")
            return
        except OSError as exc:
            result["errors"].append("waitid_" + type(exc).__name__)
            return
        result["group_before_reap"] = group_observation_while_leader_held(proc.pid)

    observe()
    for sig in (signal.SIGTERM, signal.SIGKILL):
        if not result["leader_held"] or (exited and result["group_before_reap"]["running"] is False):
            break
        # leader_held remains true for every nonzero signal; no wait/poll has
        # reaped it. Its PID cannot have become another process group's ID.
        try:
            os.killpg(proc.pid, sig)
            result["signals_sent"].append(sig)
        except ProcessLookupError:
            pass
        except OSError as exc:
            result["errors"].append("killpg_" + type(exc).__name__)
        grace = time.monotonic() + 2
        while time.monotonic() < grace:
            observe()
            if not result["leader_held"] or (exited and result["group_before_reap"]["running"] is False):
                break
            time.sleep(0.03)
    observe()
    stopped_before_reap = (result["leader_held"] and exited
                           and result["group_before_reap"]["running"] is False)
    if result["leader_held"] and exited:
        try:
            waited, status, usage = os.wait4(proc.pid, os.WNOHANG)
            if waited == proc.pid:
                result.update(leader_held=False, leader_reaped=True,
                              returncode=os.waitstatus_to_exitcode(status), usage=usage)
                proc.returncode = result["returncode"]
            else:
                result["errors"].append("exited_leader_not_reaped")
        except ChildProcessError:
            result["leader_held"] = False
            result["errors"].append("leader_reaped_elsewhere")
        except OSError as exc:
            result["errors"].append("wait4_" + type(exc).__name__)
    # No killpg or numeric-PGID observation is performed after the final wait4.
    result["local_process_group_stopped"] = bool(stopped_before_reap and result["leader_reaped"])
    return result


class CommandRunner:
    def __init__(self, root, ledger, bounds, deadline):
        self.root, self.ledger, self.bounds, self.deadline = root, ledger, bounds, deadline
        self.receipts = []
        self.last_receipt = None
        (root / "commands").mkdir(mode=0o700)

    def run(self, stage, argv, context, wall, memory, cpu):
        require_running()
        need(time.monotonic() + self.bounds["cleanup_reserve_seconds"] < self.deadline,
             "overall_deadline_before_next_command")
        need(argv and Path(argv[0]).is_absolute() and all(isinstance(x, str) for x in argv),
             "absolute_argv_required")
        call_id = "%04d_%s" % (len(self.receipts), stage)
        folder = self.root / "commands" / call_id
        folder.mkdir(mode=0o700)
        limits = {"wall_seconds": wall, "address_space_bytes": memory, "cpu_seconds": cpu,
                  "threads": 1, "file_bytes": self.bounds["local_command_file_bytes"]}
        intent = {"call_id": call_id, "stage": stage, "argv": argv, "shell": False,
                  "cwd": str(folder), "context": context, "limits": limits}
        write_new(folder / "INTENT.json", canonical(intent))
        self.ledger.event("command_intent", intent)
        started = time.monotonic()
        deadline = min(started + wall, self.deadline - self.bounds["cleanup_reserve_seconds"])
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "DYLD_"))
               and k not in {"LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH", "__PYVENV_LAUNCHER__"}}
        env.update(THREADS)

        def child_limits():
            os.umask(0o077)
            resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
            resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
            extent = self.bounds["local_command_file_bytes"]
            resource.setrlimit(resource.RLIMIT_FSIZE, (extent, extent))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

        proc, usage, returncode, reason, leader_held = None, None, None, None, False
        cleanup = {"leader_reaped": False, "signals_sent": [], "errors": [],
                   "group_before_reap": None, "local_process_group_stopped": True}
        stdout_path, stderr_path = folder / "stdout.bin", folder / "stderr.bin"
        with stdout_path.open("xb", buffering=0) as stdout, stderr_path.open("xb", buffering=0) as stderr:
            try:
                require_running()
                proc = subprocess.Popen(argv, cwd=folder, env=env, stdin=subprocess.DEVNULL,
                    stdout=stdout, stderr=stderr, shell=False, start_new_session=True, preexec_fn=child_limits)
                leader_held = True
                self.ledger.event("command_pid", {"call_id": call_id, "pid": proc.pid,
                    "process_group": proc.pid, "argv": argv, "context": context})
                while True:
                    try:
                        exited = peek_child_exit(proc.pid)
                    except ChildProcessError:
                        leader_held = False
                        raise
                    if exited:
                        group = group_observation_while_leader_held(proc.pid)
                        if group["running"] is not False:
                            reason = "descendant_group_live_or_unobserved"
                        break
                    if PENDING_SIGNAL is not None:
                        reason = "supervisor_signal_" + str(PENDING_SIGNAL)
                        break
                    if time.monotonic() >= deadline:
                        reason = "timeout"
                        break
                    if max(os.fstat(stdout.fileno()).st_size, os.fstat(stderr.fileno()).st_size) > self.bounds["local_command_output_bytes"]:
                        reason = "output_limit"
                        break
                    time.sleep(0.03)
            except BaseException as exc:
                reason = str(exc) if isinstance(exc, Stopped) else "launch_or_wait_" + type(exc).__name__
            finally:
                if proc is not None:
                    cleanup = finish_owned_child(proc, leader_held)
                    usage, returncode = cleanup["usage"], cleanup["returncode"]
                # Signal handlers only set flags, so repeated signals cannot
                # unwind this cleanup, these fsyncs, or the receipt below.
                stdout.flush()
                stderr.flush()
                os.fsync(stdout.fileno())
                os.fsync(stderr.fileno())
        stopped = cleanup["local_process_group_stopped"]
        if cleanup["errors"]:
            reason = reason or "child_cleanup_observation_error"
        if max(stdout_path.stat().st_size, stderr_path.stat().st_size) > self.bounds["local_command_output_bytes"]:
            reason = reason or "output_limit"
        state = ("succeeded" if reason is None and returncode == 0 and stopped
                 else "unknown" if not stopped else "failed")
        cost = {"wall_seconds": time.monotonic() - started,
                "cpu_user_seconds": usage.ru_utime if usage else None,
                "cpu_system_seconds": usage.ru_stime if usage else None,
                "peak_rss_bytes": usage.ru_maxrss * 1024 if usage else None,
                "scope": "fresh local process, including interpreter/import/CLI and its reaped descendants"}
        receipt = {**intent, "pid": proc.pid if proc else None, "returncode": returncode,
            "state": state, "reason": reason, "local_process_group_stopped": stopped, "cost": cost,
            "lifecycle": {k: v for k, v in cleanup.items() if k != "usage"},
            "pending_signal": PENDING_SIGNAL, "signal_handler_observations": PENDING_SIGNAL_COUNT,
            "stdout": file_record(stdout_path, self.bounds["local_command_file_bytes"]),
            "stderr": file_record(stderr_path, self.bounds["local_command_file_bytes"])}
        write_new(folder / "RECEIPT.json", canonical(receipt))
        self.receipts.append(receipt)
        self.last_receipt = receipt
        self.ledger.event("command_result", receipt)
        if PENDING_SIGNAL is not None:
            self.ledger.event("stop_signal_observed", {"call_id": call_id, "pending_signal": PENDING_SIGNAL,
                              "signal_handler_observations": PENDING_SIGNAL_COUNT,
                              "command_receipt_already_persisted": True})
        need(state == "succeeded", "command_" + state)
        require_running()
        value = parse_json(regular_bytes(stdout_path, self.bounds["local_command_output_bytes"]))
        write_new(folder / "PARSED_STDOUT.json", canonical(value))
        self.ledger.event("command_json", {"call_id": call_id, "value": value})
        require_running()
        return value, receipt


class Supervisor:
    def __init__(self, root, science_root, protocol, transport_manifest, freeze_sha, run_id, runner=None, chain_clock=None):
        self.root, self.science_root, self.protocol = root, science_root, protocol
        self.transport_manifest, self.freeze_sha, self.run_id = transport_manifest, freeze_sha, run_id
        self.started = MODULE_STARTED if chain_clock is None else chain_clock["science_started"]
        self.cpu_started = MODULE_CPU if chain_clock is None else chain_clock["science_cpu_started"]
        self.deadline = self.started + protocol["bounds"]["overall_wall_seconds"]
        if chain_clock is not None:
            self.deadline = min(self.deadline, chain_clock["chain_deadline"])
        self.ledger = Ledger(root, self.started, self.cpu_started)
        self.runner = runner or CommandRunner(root, self.ledger, protocol["bounds"], self.deadline)
        self.binding, self.current_identity, self.cloud_receipts = None, {}, []
        self.nonce = uuid.uuid4().hex
        self.original_keys = []
        self.local_python = protocol["local_python"]
        self.science = None
        self.external_deployment = None
        self.ledger.event("supervisor_started", {"run_id": run_id, "key_nonce": self.nonce,
            "transport_freeze_sha256": freeze_sha, "scientific_freeze_sha256": SCIENCE_SHA,
            "initial_deployment_included": False, "initial_deployment_receipt": "root may supply separately"})

    def sources(self):
        verify_manifest(HERE, self.freeze_sha, "TRANSPORT_SOURCE_FREEZE.json", TRANSPORT_FILES,
                        "pft.physical-ce.transport-source-freeze.v1")
        self.science = verify_manifest(self.science_root, SCIENCE_SHA, "SOURCE_FREEZE.json", SCIENCE_FILES,
                                       "pft.physical-ce.source-freeze.v1")
        return self.science

    def science_call(self, stage, script, args, context=None):
        require_running()
        self.sources()
        guard = HERE / "verified_entry.py"
        guard_args = ["--source-root", str(self.science_root), "--source-freeze-sha256", SCIENCE_SHA,
                      "--script", script, "--", *map(str, args)]
        argv = bootstrap_argv(self.local_python, guard, self.transport_manifest["files"]["verified_entry.py"], guard_args)
        bounds = self.protocol["bounds"]
        value, receipt = self.runner.run(stage, argv, context or {}, bounds["owner_wall_seconds"],
                                        bounds["owner_address_space_bytes"], bounds["owner_cpu_seconds"])
        self.sources()
        return value, receipt

    def cli_source(self):
        pins = self.protocol["runtime_bootstrap"]
        need(self.protocol["colab_cli"] == pins["wrapper"]["path"]
             and self.local_python == pins["interpreter"]["path"], "bootstrap_path_identity_mismatch")
        records = {}
        for name in ("wrapper", "interpreter", "dispatcher"):
            spec = pins[name]
            limit = 134217728 if name == "interpreter" else 262144
            record = file_record(Path(spec["path"]), limit)
            need(record["sha256"] == pin(spec["sha256"]), "installed_bootstrap_" + name + "_hash_mismatch")
            if name in ("wrapper", "interpreter"):
                need(os.access(spec["path"], os.X_OK), "bootstrap_" + name + "_not_executable")
            records[name] = record
        need(records["dispatcher"]["sha256"] == self.protocol["runtime_source_sha256"]["release_dispatcher.py"],
             "bootstrap_dispatcher_protocol_mismatch")
        return records

    def cloud_call(self, stage, tail):
        require_running()
        self.sources()
        chain = self.cli_source()
        dispatcher = chain["dispatcher"]
        logical_argv = [self.protocol["colab_cli"], self.protocol["account_alias"], "--provision-key",
                self.protocol["provision_key"], "run", *tail]
        need(tail and tail[0] in {"inspect-key", "submit", "run", "fetch"}
             and not any(str(value).split("=", 1)[0] in
                         {"--private-input-manifest", "--private-input-context"} for value in tail),
             "unregistered_colab_command_branch")
        # Resolve the exact public CLI plan without dispatching it. The fixed
        # dispatcher checks its private allowlist, ledger and every adapter
        # source. Pin the reviewed adapter semantics too, before SDK import.
        plan_started, plan_cpu = time.monotonic(), time.process_time()
        self.ledger.event("adapter_plan_intent", {"logical_cli_argv": logical_argv,
                          "original_identity": self.current_identity})
        module = types.ModuleType("_pft_verified_colab_dispatcher")
        module.__file__ = dispatcher["path"]
        sys.modules[module.__name__] = module
        try:
            raw = regular_bytes(Path(dispatcher["path"]), 262144)
            need(sha(raw) == dispatcher["sha256"], "dispatcher_changed_before_import")
            exec(compile(raw, module.__file__, "exec"), module.__dict__)
            try:
                plan = module.make_plan(logical_argv[1:])
            except module.DispatchError as exc:
                raise Stopped("adapter_plan_" + str(exc)) from None
            argv = list(plan.command)
            need(len(argv) >= 6 and argv[1:5] == ["-I", "-B", "-X", "pycache_prefix=/dev/null"]
                 and Path(argv[5]).name == "account_launcher.py"
                 and argv[6:] == logical_argv[1:], "adapter_plan_command_mismatch")
            need(os.environ.get("HOME") == plan.home, "adapter_plan_home_identity_mismatch")
            release_root = Path(argv[5]).parent
            need(plan.release == self.protocol["runtime_release"]
                 and str(release_root) == self.protocol["runtime_release_root"],
                 "adapter_plan_release_identity_mismatch")
            admitted = {name: file_record(release_root / name, 262144)
                        for name in ("account_launcher.py", "hepta_colab.py", "remote_runner.py",
                                     "resource_profiles.py", "colab_private_protocol.py")}
            need(all(item["sha256"] == self.protocol["runtime_source_sha256"][name]
                     for name, item in admitted.items()), "installed_adapter_differs_from_reviewed_contract")
            self.ledger.event("adapter_plan_verified", {"logical_cli_argv": logical_argv,
                "planned_effective_argv": argv, "executed_argv": logical_argv,
                "release": plan.release, "route_reason": plan.reason,
                "reviewed_contract_sources": admitted, "bootstrap_chain": chain,
                "wall_seconds": time.monotonic() - plan_started,
                "cpu_seconds": time.process_time() - plan_cpu,
                "scope": "read-only local dispatch plan and source admission; no provider execution"})
        finally:
            sys.modules.pop(module.__name__, None)
        bounds = self.protocol["bounds"]
        wall = bounds["cli_run_wall_seconds"] if stage.endswith("_run") else bounds["cli_metadata_wall_seconds"]
        need(self.cli_source() == chain, "bootstrap_changed_before_command")
        value, receipt = self.runner.run(stage, logical_argv,
            {**self.current_identity, "bootstrap_chain": chain, "logical_cli_argv": logical_argv,
             "planned_effective_argv": argv,
             "reviewed_contract_sources": admitted}, wall,
            bounds["cli_address_space_bytes"], int(wall))
        need(self.cli_source() == chain, "bootstrap_changed_during_command")
        need(all(file_record(Path(item["path"]), 262144) == item for item in admitted.values()),
             "adapter_contract_changed_during_command")
        return value, receipt

    def prepare(self):
        require_running()
        self.sources()
        history = load_registration_history(self.protocol, self.transport_manifest["files"]["v7_history.py"])
        need(self.run_id == self.protocol["registered_run_id"]
             and str(self.root) == self.protocol["registered_output"]
             and self.run_id not in (history["v4"]["run_id"], history["v5"]["run_id"], history["v6"]["run_id"])
             and str(self.root) != history["v6_spec"]["run_path"],
             "predecessor_run_or_output_reuse")
        registered = self.protocol["registered_cpu"]
        create_raw = regular_bytes(Path(registered["create"]["path"]), 32768)
        bind_raw = regular_bytes(Path(registered["bind"]["path"]), 32768)
        registered_admission = verify_current_cpu_binding(create_raw, bind_raw,
            registered, self.protocol, history)
        owner_registration = verify_science_owner_registration(
            regular_bytes(self.science_root / "PROTOCOL.json", 262144),
            self.science["files"]["PROTOCOL.json"], self.protocol)
        self.registered_binding = registered_admission["binding"]
        for filename, payload in history["evidence"].items():
            target = self.root / "PREDECESSOR_V6_EVIDENCE" / filename
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            write_new(target, payload)
        write_new(self.root / "REGISTERED_CPU_CREATE.json", create_raw)
        write_new(self.root / "REGISTERED_CPU_BIND.json", bind_raw)
        self.ledger.event("predecessor_v6_local_retirement_verified", history["v6"])
        self.ledger.event("historical_cpu_v2_preserved", history["cpu_v2"])
        self.ledger.event("registered_cpu_v3_binding_verified", registered_admission)
        self.ledger.event("science_owner_registration_verified", owner_registration)
        self.ledger.event("source_admission", {"science": self.science, "transport": self.transport_manifest,
            "bootstrap_chain": self.cli_source(), "local_interpreter": file_record(Path(self.local_python), 134217728)})
        training = file_record(Path(self.protocol["training_path"]), 9389444)
        need(training["sha256"] == self.protocol["training_sha256"] and training["bytes"] == 9389444,
             "training_identity_mismatch")
        self.ledger.event("training_admission", training)
        output = self.root / "problem"
        reported, receipt = self.science_call("preparation", "prepare_problem.py",
            ["--problem", "colab_bounded", "--training", self.protocol["training_path"],
             "--source-freeze-sha256", SCIENCE_SHA, "--out", output])
        manifest_raw = regular_bytes(output / "PROBLEM.json", 1048576)
        self.problem = parse_json(manifest_raw)
        self.problem_sha = sha(manifest_raw)
        core = self.problem["context"]
        need(reported.get("problem_sha256") == self.problem_sha
             and reported.get("alpha_solution_computed") is False
             and core.get("profile") == "distinct-prefix-train64-protection32-writable16"
             and [core.get(k) for k in ("training_rows", "protection_rows", "classes", "features", "vocabulary")]
                 == [64, 32, 16, 128, 50304]
             and core.get("source_training_sha256") == self.protocol["training_sha256"]
             and core.get("calibration_loaded") is False and core.get("final_data_loaded") is False,
             "prepared_problem_scope_mismatch")
        packet_records = {}
        for owner in (0, 1):
            item = file_record(output / ("owner_%d.npz" % owner), 16777216)
            need({k: item[k] for k in ("sha256", "bytes")} == self.problem["packets"][str(owner)],
                 "prepared_packet_identity_mismatch")
            packet_records[str(owner)] = item
        preparation = parse_json(regular_bytes(output / "PREPARATION.json", 65536))
        need(preparation.get("alpha_solution_computed") is False
             and preparation.get("problem_sha256") == self.problem_sha, "preparation_receipt_mismatch")
        self.ledger.event("prepared_problem", {"problem_sha256": self.problem_sha, "packets": packet_records,
            "inner_preparation": preparation, "outer_process_cost": receipt["cost"]})
        return self.science_call("controller_init", "coordinator.py",
            ["init", "--root", self.root / "controller", "--problem", output / "PROBLEM.json",
             "--problem-sha256", self.problem_sha, "--run-id", self.run_id, "--owner0", "rog",
             "--owner1", "colab:" + self.protocol["provision_key"], "--source-freeze-sha256", SCIENCE_SHA])[0]

    def transport_records(self, folder, owner, request_raw, response_raw, source_sha, source_bytes,
                          execution_id, evidence, elapsed):
        response = parse_json(response_raw)
        need(response.get("launch_source_sha256") == source_sha
             and response.get("launch_source_bytes") == source_bytes, "owner_launch_source_mismatch")
        receipt = {"schema": "pft.physical-ce.transport.v1", "owner": owner,
            "origin": "rog" if owner == 0 else "colab:" + self.protocol["provision_key"],
            "execution_id": execution_id, "execution_state": "succeeded", "unknown_replayed": False,
            "request_sha256": sha(request_raw), "response_sha256": sha(response_raw),
            "evidence_sha256": sha(canonical(evidence)),
            "submitted_source_sha256": source_sha, "submitted_source_bytes": source_bytes,
            "application_input_bytes": len(canonical(evidence["request_call"])),
            "application_response_bytes": len(response_raw), "roundtrip_wall_seconds": elapsed}
        evidence_path, receipt_path = folder / "EVIDENCE.json", folder / "TRANSPORT.json"
        write_new(evidence_path, canonical(evidence))
        write_new(receipt_path, canonical(receipt))
        self.ledger.event("owner_verified", {"owner": owner, "request_sha256": sha(request_raw),
            "execution_id": execution_id, "response_sha256": sha(response_raw),
            "worker_cost": response["cost"], "runtime": response["runtime"], "transport": receipt})
        return evidence_path, receipt_path

    def ingest(self, index, owner, response, evidence, transport):
        return self.science_call("controller_ingest_%d" % owner, "coordinator.py",
            ["ingest", "--root", self.root / "controller", "--round", index, "--owner", owner,
             "--response", response, "--evidence", evidence, "--transport", transport,
             "--source-freeze-sha256", SCIENCE_SHA], {"round": index, "owner": owner})[0]

    def local_owner(self, folder, request_path, request_raw, index):
        started = time.monotonic()
        owner_folder = folder / "owner_0"
        owner_folder.mkdir(mode=0o700)
        response_path = owner_folder / "OWNER_RESPONSE.json"
        self.current_identity = {"round": index, "owner": 0, "request_sha256": sha(request_raw)}
        result, execution = self.science_call("rog_owner", "owner_worker.py",
            ["--packet", self.root / "problem" / "owner_0.npz", "--request", request_path,
             "--request-sha256", sha(request_raw), "--source-freeze-sha256", SCIENCE_SHA,
             "--out", response_path], self.current_identity)
        raw = regular_bytes(response_path, self.protocol["bounds"]["owner_response_bytes"])
        need(result.get("complete") is True and result.get("owner") == 0 and result.get("round") == index
             and result.get("response_sha256") == sha(raw), "local_owner_completion_mismatch")
        source = file_record(self.science_root / "owner_worker.py", 262144)
        evidence = {"request_call": {"kind": "new_local_subprocess", "argv": execution["argv"],
                     "pid": execution["pid"], "request_sha256": sha(request_raw),
                     "packet": self.problem["packets"]["0"], "source": source,
                     "verified_entry_sha256": self.transport_manifest["files"]["verified_entry.py"]},
                    "status_result": execution,
                    "read_result": {**file_record(response_path, 16384), "parsed_stdout": result}}
        evidence_path, receipt_path = self.transport_records(owner_folder, 0, request_raw, raw,
            source["sha256"], source["bytes"], "rog-pid-%d-call-%s" % (execution["pid"], execution["call_id"]),
            evidence, time.monotonic() - started)
        return self.ingest(index, 0, response_path, evidence_path, receipt_path)

    def cloud_owner(self, folder, request_path, request_raw, index):
        started = time.monotonic()
        owner_folder = folder / "owner_1"
        owner_folder.mkdir(mode=0o700)
        base_path, code_path = owner_folder / "BASE_TASK.py", owner_folder / "COLAB_TASK.py"
        built, build_receipt = self.science_call("colab_source_build", "build_colab_task.py",
            ["--owner", 1, "--packet", self.root / "problem" / "owner_1.npz", "--request", request_path,
             "--request-sha256", sha(request_raw), "--source-freeze-sha256", SCIENCE_SHA, "--out", base_path],
            {"round": index, "owner": 1})
        base = regular_bytes(base_path, 262144)
        need(built.get("source_sha256") == sha(base) and built.get("execution_performed") is False,
             "generated_source_mismatch")
        code = colab_resource_wrapper(base, self.protocol["bounds"]["colab_source_bytes"])
        write_new(code_path, code)
        wrapper = {"base_source": built, "wrapped_source_sha256": sha(code),
                   "wrapped_source_bytes": len(code), "wrapper_prefix_bytes": len(code) - len(base),
                   "address_space_bytes": 1073741824, "cpu_seconds": 120,
                   "source_build_outer_cost": build_receipt["cost"]}
        write_new(owner_folder / "WRAPPER.json", canonical(wrapper))
        key = "pft-ce-" + self.nonce + "-r%03d-o1" % index
        need(key not in self.original_keys, "round_key_reuse")
        self.original_keys.append(key)
        self.current_identity = {"round": index, "owner": 1, "request_sha256": sha(request_raw),
            "idempotency_key": key, "provision_key": self.protocol["provision_key"], "job_id": None}
        self.ledger.event("colab_round_source", {**self.current_identity, **wrapper,
            "packet": self.problem["packets"]["1"], "code_path": str(code_path)})
        absent, inspect_call = self.cloud_call("colab_inspect_key", ["inspect-key", "--key", key])
        binding = verify_absence(absent, key, self.binding or self.registered_binding)
        if self.binding is None:
            self.binding = binding
            write_new(self.root / "COLAB_BINDING.json", canonical(binding))
        self.ledger.event("colab_key_absent", {"key": key, "binding": binding, "call_id": inspect_call["call_id"]})
        submitted_raw, submit_call = self.cloud_call("colab_submit", ["submit", "--key", key,
            "--code-file", str(code_path), "--wall-seconds", "120", "--artifact", "OWNER_RESPONSE.json"])
        write_new(owner_folder / "SUBMISSION_OBSERVED.json", canonical(submitted_raw))
        # Persist a returned identity even when subsequent validation rejects it.
        self.current_identity["observed_job_id"] = submitted_raw.get("job_id")
        submitted = verify_submit(submitted_raw, binding, code,
                                  self.protocol["runtime_source_sha256"]["remote_runner.py"])
        self.current_identity.update({k: submitted[k] for k in IDENTITY_FIELDS})
        write_new(owner_folder / "ORIGINAL_JOB.json", canonical({**self.current_identity,
                                                               "submission": submitted}))
        self.ledger.event("colab_job_identity", {**self.current_identity, "submission": submitted})
        observed, run_call = self.cloud_call("colab_run", ["run", "--job-id", submitted["job_id"]])
        entry = verify_success(observed, submitted)
        self.cloud_receipts.append(observed)
        self.ledger.event("colab_success_observed", {"job": observed,
            "remote_process_wall_seconds": observed["cloud_receipt"]["finished_at"] - observed["cloud_receipt"]["started_at"],
            "remote_full_process_cpu_seconds": None,
            "cpu_missing_reason": "adapter does not expose remote process rusage"})
        response_path = owner_folder / "OWNER_RESPONSE.json"
        need(not response_path.exists(), "fetch_destination_already_exists")
        fetched, fetch_call = self.cloud_call("colab_fetch", ["fetch", "--job-id", submitted["job_id"],
            "--artifact", "OWNER_RESPONSE.json", "--destination", str(response_path)])
        raw = regular_bytes(response_path, self.protocol["bounds"]["owner_response_bytes"])
        verify_fetch(fetched, submitted, entry, response_path, raw)
        evidence = {"request_call": {"kind": "original_colab_submission", "key": key,
                        "inspect_key": absent, "submit_argv": submit_call["argv"],
                        "submit": submitted_raw, "source": wrapper, "request_sha256": sha(request_raw)},
                    "status_result": {"provider": observed, "cli_execution": run_call},
                    "read_result": {"provider": fetched, "cli_execution": fetch_call,
                                    "local_file": file_record(response_path, 16384)}}
        evidence_path, receipt_path = self.transport_records(owner_folder, 1, request_raw, raw,
            sha(code), len(code), submitted["job_id"], evidence, time.monotonic() - started)
        return self.ingest(index, 1, response_path, evidence_path, receipt_path)

    def drive(self, decision):
        for index in range(67):
            require_running()
            need(isinstance(decision, dict) and type(decision.get("complete")) is bool, "controller_state_malformed")
            if decision["complete"]:
                solution = decision.get("next")
                need(isinstance(solution, dict) and solution.get("numerical_converged") is True,
                     "controller_terminal_without_convergence")
                result = file_record(self.root / "controller" / "RESULT.json", 4194304)
                self.ledger.event("controller_complete", {"solution": solution, "result": result})
                return {"solution": solution, "scientific_result": result}
            pending = decision.get("next")
            need(isinstance(pending, dict) and pending.get("round") == index and pending.get("waiting_owner") == 0,
                 "controller_prefix_not_fresh_round")
            request_path = self.root / "controller" / ("round_%03d_request.json" % index)
            request_raw = regular_bytes(request_path, 32768)
            request = parse_json(request_raw)
            need(sha(request_raw) == pending.get("request_sha256")
                 and request.get("round") == index and request.get("run_id") == self.run_id
                 and request.get("alpha_hex") == pending.get("alpha_hex")
                 and request.get("problem_sha256") == self.problem_sha
                 and request.get("packets") == self.problem["packets"], "controller_request_mismatch")
            folder = self.root / ("round_%03d" % index)
            folder.mkdir(mode=0o700)
            write_new(folder / "REQUEST.json", request_raw)
            self.ledger.event("round_request", {"round": index, "request": request,
                "request_sha256": sha(request_raw), "request_bytes": len(request_raw)})
            local = self.local_owner(folder, request_path, request_raw, index)
            need(local.get("complete") is False and local.get("next", {}).get("round") == index
                 and local["next"].get("waiting_owner") == 1
                 and local["next"].get("request_sha256") == sha(request_raw), "controller_advanced_before_second_owner")
            decision = self.cloud_owner(folder, request_path, request_raw, index)
        raise Stopped("controller_round_bound")

    def totals(self):
        receipts = self.runner.receipts
        return {"supervisor_session_wall_seconds": time.monotonic() - self.started,
            "supervisor_cpu_seconds": time.process_time() - self.cpu_started,
            "sum_local_command_wall_seconds": sum(r["cost"]["wall_seconds"] for r in receipts),
            "sum_local_command_cpu_seconds": sum((r["cost"]["cpu_user_seconds"] or 0)
                                                  + (r["cost"]["cpu_system_seconds"] or 0) for r in receipts),
            "local_commands": len(receipts),
            "local_command_stdout_bytes": sum(r["stdout"]["bytes"] for r in receipts),
            "local_command_stderr_bytes": sum(r["stderr"]["bytes"] for r in receipts),
            "known_successful_cloud_jobs": len(self.cloud_receipts),
            "sum_known_cloud_process_wall_seconds": sum(r["cloud_receipt"]["finished_at"] - r["cloud_receipt"]["started_at"]
                                                        for r in self.cloud_receipts),
            "full_remote_process_cpu_seconds": None, "initial_deployment_receipt": self.external_deployment,
            "initial_deployment_included": self.external_deployment is not None,
            "cost_scope_complete_for_all_cloud_process_cpu": False,
            "network_wire_bytes_measured": False,
            "scope": "ledger begins in this supervisor; root PTY startup and prior staging remain separate; do not sum overlapping wall intervals"}

    def execute(self):
        try:
            require_running()
            completion = self.drive(self.prepare())
            require_running()
            result = {"schema": "pft.physical-ce.transport-completion.v1", "status": "completed",
                "run_id": self.run_id, **completion, "cost": self.totals(),
                "science_freeze_sha256": SCIENCE_SHA, "transport_freeze_sha256": self.freeze_sha,
                "unknown_replayed": False, "new_runtime_allocated": False,
                "known_alpha_supplied": False, "decentralized_speedup_claim": False}
            self.ledger.event("session_completed", result)
            result["last_ledger_event_sha256"] = self.ledger.previous
            write_new(self.root / "COMPLETED.json", canonical(result))
            return 0
        except BaseException as exc:
            stopped = {"schema": "pft.physical-ce.transport-stop.v1", "status": "stopped",
                "run_id": self.run_id, "error_type": type(exc).__name__,
                "reason": str(exc) if isinstance(exc, Stopped) else "unexpected_exception_retained_without_retry",
                "original_identity": self.current_identity, "original_keys": self.original_keys,
                "pending_signal": PENDING_SIGNAL, "signal_handler_observations": PENDING_SIGNAL_COUNT,
                "last_command_receipt": self.runner.last_receipt,
                "cost": self.totals(), "automatic_retry": False, "automatic_cancellation": False,
                "instruction": "Inspect this original identity read-only. Do not restart this output or invent a replacement job."}
            self.ledger.event("session_stopped", stopped)
            stopped["last_ledger_event_sha256"] = self.ledger.previous
            write_new(self.root / "STOPPED.json", canonical(stopped))
            return 2


def main(argv=None, chain_clock=None):
    require_running()
    if chain_clock is not None:
        need(set(chain_clock) == {"science_started", "science_cpu_started", "chain_deadline"}
             and all(type(x) in (int, float) and math.isfinite(x) for x in chain_clock.values())
             and chain_clock["science_started"] <= time.monotonic() < chain_clock["chain_deadline"]
             and 0 <= chain_clock["science_cpu_started"] <= time.process_time(), "invalid_chain_clock")
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--science-root", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--transport-freeze-sha256", required=True)
    parser.add_argument("--initial-deployment-receipt")
    parser.add_argument("--initial-deployment-sha256")
    args = parser.parse_args(argv)
    os.umask(0o077)
    for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(signum, request_stop)
    need(re.fullmatch("[A-Za-z0-9_-]{1,80}", args.run_id), "invalid_run_id")
    root = safe_path(args.out)
    # No existing output directory can be reused, including a crashed STARTED.
    root.mkdir(mode=0o700, parents=False, exist_ok=False)
    write_new(root / "STARTED.json", canonical({"schema": "pft.physical-ce.transport-start.v1",
        "run_id": args.run_id, "pid": os.getpid(), "argv": sys.argv,
        "unix_seconds": time.time(), "source_check_complete": False,
        "transport_freeze_sha256": args.transport_freeze_sha256}))
    try:
        manifest = verify_manifest(HERE, args.transport_freeze_sha256, "TRANSPORT_SOURCE_FREEZE.json",
                                   TRANSPORT_FILES, "pft.physical-ce.transport-source-freeze.v1")
        protocol = parse_json(regular_bytes(HERE / "PROTOCOL.json", 32768))
        need(protocol["scientific_freeze_sha256"] == SCIENCE_SHA
             and Path(protocol["task_root"]) in root.parents, "unregistered_transport_output_or_science")
        supervisor = Supervisor(root, safe_path(args.science_root), protocol, manifest,
                                args.transport_freeze_sha256, args.run_id, chain_clock=chain_clock)
        if args.initial_deployment_receipt or args.initial_deployment_sha256:
            need(args.initial_deployment_receipt and args.initial_deployment_sha256, "deployment_pin_pair_required")
            raw = regular_bytes(args.initial_deployment_receipt, 4194304)
            need(sha(raw) == pin(args.initial_deployment_sha256), "deployment_receipt_hash_mismatch")
            parse_json(raw)
            write_new(root / "INITIAL_DEPLOYMENT.json", raw)
            supervisor.external_deployment = {"path": str(root / "INITIAL_DEPLOYMENT.json"), "sha256": sha(raw),
                                              "bytes": len(raw), "totals_not_automatically_combined": True}
            supervisor.ledger.event("initial_deployment_attached", supervisor.external_deployment)
        status = supervisor.execute()
    except BaseException as exc:
        if not (root / "STOPPED.json").exists():
            write_new(root / "STOPPED.json", canonical({"status": "stopped_before_execution",
                "error_type": type(exc).__name__, "reason": str(exc) if isinstance(exc, Stopped) else "startup_exception",
                "automatic_retry": False, "out": str(root)}))
        status = 2
    print(json.dumps({"status": "completed" if status == 0 else "stopped", "out": str(root)}, sort_keys=True))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
