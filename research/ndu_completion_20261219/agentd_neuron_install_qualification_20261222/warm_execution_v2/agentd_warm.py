"""Fresh warm admission using the frozen read-only observer primitives; no installer."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import sys
import time
import observe_io as io
import observe_process as proc
import observe_agentd as prior

READ_RESERVE = 1536 * 1024 ** 2
CALL_RESERVE = 80000
PROC_READ_CAP = 64 * 1024 ** 2
PROC_CALL_CAP = 20000
FAILED_PUBLICATION = "4f9d3ab5a93027bcc8c20094d8726b2d13cd2ba8"
FAILED_MANIFEST = {"bytes": 1466,
    "sha256": "5b43e54de9753aa72ed2ed0a50959070a251f21da8b6ee1ccedc0972074db931"}
OBSERVATION_FREEZE = {"bytes": 2710,
    "sha256": "28850211d385484898dff4c057a67fd0d1107746393c5ff3cf9b3157673270ea"}
OBSERVATION_RECEIPTS = prior.TASK + "/transport_v2/OBSERVATION_RECEIPTS.json"
STATE = {"schema": "hepta.agentd-warm.admission.v1", "admitted": False,
         "active": None, "historical": None, "observation": None,
         "source_files_copied": 0, "source_bytes_copied": 0,
         "cache_files_copied": 0, "cache_bytes_copied": 0,
         "fresh": {}, "process": {}, "process_read_bytes": 0, "process_read_calls": 0,
         "runtime_before": {}, "runtime_after": {}, "inputs_after_complete": False,
         "global_writer_absence_proved": False, "generated_target_content_manifest": False}
EXPECTED, BEFORE, AFTER, RAW, FRESH = {}, {}, {}, {}, {}
FILES = CACHE = PAIRS = HISTORICAL = None
OBSERVED_AFTER = {}


def initialize(deadline, boot):
    prior.io, prior.proc = io, proc
    io.DEADLINE = deadline
    io.LIMITS.update(read_bytes=READ_RESERVE, read_calls=CALL_RESERVE,
                     write_bytes=0, write_calls=0, fsync_calls=0)
    io.COUNTS.update(read_bytes=boot["read_bytes"], read_calls=boot["read_calls"],
                     metadata_calls=8192, opens=4096)
    io.need(not io.CLEANUP and not EXPECTED and not io.OUTPUTS, "fresh_warm_reader_state")


def take(path, wanted, keep=False):
    path = str(path)
    io.absolute(path)
    io.need(io.valid_pin(wanted), "bounded_fixed_warm_input")
    if path in EXPECTED:
        io.need(EXPECTED[path] == wanted, "one_full_pin_per_warm_input")
        if not keep or path in RAW:
            return RAW.get(path)
    EXPECTED[path] = wanted
    raw, row = prior.observed(path, wanted, keep)
    if path in BEFORE:
        io.need(row == BEFORE[path], "repeat_warm_input_identity")
    BEFORE[path] = row
    if keep:
        RAW[path] = raw
    return raw if keep else None


def document(path, wanted):
    return io.decode(take(path, wanted, True))


def closed_observation(receipt, actual, report):
    io.need(set(receipt) == {"schema", "publication", "request", "dispatch", "status",
                            "read", "Root_review"} and
            receipt["schema"] == "hepta.agentd-warm.observation-receipts.v1" and
            receipt["publication"] == actual["publication"], "exact_Root_observation_receipt_envelope")
    request, dispatch = receipt["request"], receipt["dispatch"]
    status, read = receipt["status"], receipt["read"]
    job = dispatch["job"]
    io.need(dispatch["audit_recorded"] is True and dispatch["local_record_pending"] is False and
            job["host"] == "rog" and job["launch_state"] == "launched" and
            job["launch_error"] is None and dispatch["launch"]["ok"] is True and
            status["job_id"] == read["job_id"] == job["id"] and
            len(job["request_digest"]) == 64 and
            status["state"] == "succeeded" and type(status["exit_code"]) is int and
            status["exit_code"] == 0 and status["cancelled"] is False and status["timed_out"] is False and
            all(status[k] is True for k in ("output_complete", "output_durable",
                                            "terminal_publication_confirmed")) and
            status["log_errors"] == {"stdout": None, "stderr": None} and
            status["log_truncated"] == {"stdout": False, "stderr": False} and
            status["log_synced"] == {"stdout": True, "stderr": True},
            "actual_closed_observation_H")
    args = ["-I", "-S", "-B", prior.SOURCE + "/observe_agentd.py",
            "--source-freeze-sha256", OBSERVATION_FREEZE["sha256"],
            "--authority-sha256", report["authority"]["sha256"]]
    io.need(request["host"] == "rog" and request["executable"] == job["executable"] ==
            "/usr/bin/python3.14" and request["args"] == job["args"] == args and
            request["timeout_seconds"] == 180 and request["memory_max_bytes"] == 1073741824 and
            request["cpu_quota_percent"] == 100 and
            request["idempotency_key"] == job["idempotency_key"] and
            request.get("cwd") == job["cwd"] and request.get("env", {}) == {} and
            request.get("stdin", "") == "", "original_observer_request_identity")
    raw_stdout = None
    for key in ("stdout", "stderr"):
        row = read[key]
        data = bytes.fromhex(row["bytes_hex"])
        io.need(row["eof"] is True and row["offset"] == 0 and
                len(data) == row["next_offset"] == row["size"] ==
                status["log_bytes"][key]["seen"] == status["log_bytes"][key]["stored"] and
                data.decode("utf-8") == row["text"], "whole_original_observer_H_stream")
        if key == "stdout":
            raw_stdout = data
    message = io.decode(raw_stdout)
    io.need(message["RESULT"] == actual["result_pin"] and
            message["manifest"] == actual["manifest_pin"] and
            message["observation_complete"] is True and message["warm_permission"] is False and
            message["first_error"] is None, "H_stdout_binds_full_observation_outputs")
    review = receipt["Root_review"]
    io.need(review == {"accepted": True, "result_pin": actual["result_pin"],
                       "manifest_pin": actual["manifest_pin"],
                       "bounded_scope_unknowns_explicitly_accepted": True,
                       "global_writer_absence_claimed": False,
                       "observation_itself_grants_compile": False},
            "Root_explicit_limited_observation_acceptance")
    return {"job_id": job["id"], "request_digest": job["request_digest"],
            "status": status, "receipt_pin": actual["receipt_pin"],
            "publication": actual["publication"]}


def admit(authority):
    global FILES, CACHE, PAIRS, HISTORICAL
    STATE["active"] = "retained_failed_evidence"
    FILES, CACHE, PAIRS, HISTORICAL = prior.admit_old(
        {"old_manifest_pin": FAILED_MANIFEST, "failed_actual_publication": FAILED_PUBLICATION},
        STATE, EXPECTED, BEFORE, RAW)
    actual = authority["observation_actual"]
    io.need(type(actual) is dict and set(actual) ==
            {"result_pin", "manifest_pin", "receipt_pin", "publication"} and
            all(io.valid_pin(actual[k]) for k in ("result_pin", "manifest_pin", "receipt_pin")) and
            actual["result_pin"]["bytes"] <= 1048576 and actual["manifest_pin"]["bytes"] <= 131072 and
            actual["receipt_pin"]["bytes"] <= 1048576 and
            type(actual["publication"]) is str and len(actual["publication"]) == 40 and
            set(actual["publication"]) <= set("0123456789abcdef"),
            "actual_observation_slots_are_filled")
    STATE["active"] = "complete_observation_evidence"
    report = document(prior.OUTPUT + "/RESULT.json", actual["result_pin"])
    manifest = document(prior.OUTPUT + "/OUTPUT_MANIFEST.json", actual["manifest_pin"])
    names = {"RESULT.json", "INPUTS_BEFORE.json", "INPUTS_AFTER.json"} | {
        k + "_" + suffix + ".json" for k in ("SOURCE", "CACHE", "TARGET", "TMP", "PROCESS")
        for suffix in ("BEFORE", "AFTER")}
    io.need(manifest["schema"] == "hepta.agentd-warm.readonly-output-manifest.v1" and
            manifest["warm_permission"] is False and set(manifest["files"]) == names and
            manifest["files"]["RESULT.json"] == actual["result_pin"] and
            sum(v["bytes"] for v in manifest["files"].values()) <= 96 * 1024 ** 2,
            "complete_exact_observation_manifest")
    for name, wanted in sorted(manifest["files"].items()):
        io.need("/" not in name and io.valid_pin(wanted), "fixed_observation_member")
        take(prior.OUTPUT + "/" + name, wanted,
             name in {"INPUTS_BEFORE.json", "INPUTS_AFTER.json"} or name.endswith("_AFTER.json"))
    io.need(report["schema"] == "hepta.agentd-warm.readonly-result.v1" and
            report["observation_complete"] is True and report["first_error"] is None and
            report["cleanup_errors"] == [] and report["warm_permission"] is False and
            report["bounded_warm_prerequisites_observed"] is True and
            report["inputs_complete_before_after"] is True and report["old_run_top_equal"] is True and
            all(report[k] == 0 for k in ("Cargo_calls", "child_execs", "signals",
                                        "old_domain_writes", "tests_run")) and
            report["source_freeze"] == OBSERVATION_FREEZE and
            report["historical"]["RESULT"] == prior.RESULT_PIN and
            report["historical"]["manifest"] == FAILED_MANIFEST and
            report["historical"]["failed_actual_publication"] == FAILED_PUBLICATION and
            report["historical"]["historical_group_absent_false_preserved"] is True and
            all(report["comparisons"][k]["equal"] is True for k in ("SOURCE", "CACHE", "TARGET", "TMP")),
            "successful_readonly_observation_is_a_prerequisite_not_a_grant")
    observed_before = document(prior.OUTPUT + "/INPUTS_BEFORE.json", report["inputs_before"])
    observed_after = document(prior.OUTPUT + "/INPUTS_AFTER.json", report["inputs_after"])
    frozen = document(prior.SOURCE + "/SOURCE_FREEZE.json", OBSERVATION_FREEZE)
    old_paths = {p for p in EXPECTED if p.startswith(prior.OLD + "/") or
                 p.startswith(prior.OLD_SOURCE + "/") or p == prior.OLD_AUTH}
    old_paths |= set(io.decode(RAW[prior.OLD_SOURCE + "/SOURCE_FREEZE.json"])["external_files"])
    observer_paths = {prior.SOURCE + "/" + n for n in frozen["files"]} | {
        prior.SOURCE + "/SOURCE_FREEZE.json", prior.AUTH, prior.UNIT_INPUT}
    io.need(observed_before == observed_after and
            set(observed_after) == old_paths | observer_paths, "complete_prior_observer_input_roles")
    for path, row in sorted(observed_after.items()):
        take(path, row["pin"])
        io.need(BEFORE[path] == row, "same_actual_observer_input_identity:" + path)
    io.need(report["authority"] == observed_after[prior.AUTH]["pin"] and
            report["current_unit"]["input"] == observed_after[prior.UNIT_INPUT]["pin"] and
            report["current_unit"]["global_writer_absence_implied"] is False,
            "actual_unit_and_authority_bound_without_PID_fabrication")
    for kind in ("SOURCE", "CACHE", "TARGET", "TMP", "PROCESS"):
        name = kind + "_AFTER"
        io.need(report["snapshots"][name] == manifest["files"][name + ".json"],
                "actual_full_snapshot_pin")
        value = document(prior.OUTPUT + "/" + name + ".json", report["snapshots"][name])
        io.need(value["complete"] is True, "complete_saved_snapshot")
        if kind in ("SOURCE", "CACHE"):
            io.need(value["content_complete"] is True, "saved_full_content_observed")
        if kind == "PROCESS":
            io.need(value["bounded_scope_clear"] is True and
                    value["no_global_writer_proof"] is True, "saved_limited_process_scope")
        OBSERVED_AFTER[kind] = value
    receipt = document(OBSERVATION_RECEIPTS, actual["receipt_pin"])
    STATE["observation"] = closed_observation(receipt, actual, report)
    STATE["observation"].update(result_pin=actual["result_pin"], manifest_pin=actual["manifest_pin"],
        historical_group_absent=False, source_freeze=report["source_freeze"],
        current_unit=report["current_unit"], scope_limits=report["scope_limits"])
    io.need(bool(OBSERVED_AFTER["TARGET"]["files"]), "existing_failed_target_is_present")
    return FILES


def summary(state):
    inventory = {k: state[k] for k in ("root", "files", "directories", "logical_bytes", "allocated_bytes")}
    return {"root": state["root"], "complete": state["complete"],
            "files": len(state["files"]), "directories": len(state["directories"]),
            "logical_bytes": state["logical_bytes"], "allocated_bytes": state["allocated_bytes"],
            "inventory_pin": io.pin(io.encoded(inventory)),
            "content_complete": state.get("content_complete"),
            "content_identity": None if "content" not in state else io.pin(io.encoded(state["content"])),
            "unhashed_generated_count": len(state.get("unhashed_generated_names", [])),
            "unhashed_generated_name_identity": io.pin(io.encoded(state.get("unhashed_generated_names", []))),
            "start_ns": state["start_ns"], "end_ns": state["end_ns"]}


def snapshot(kind, phase):
    state = {}
    FRESH[kind + "_" + phase] = state
    STATE["active"] = kind + "_" + phase
    try:
        if kind == "SOURCE":
            prior.source_snapshot(FILES, state)
        elif kind == "CACHE":
            history = HISTORICAL if phase == "BEFORE" else {"files": FRESH["CACHE_BEFORE"]["content"]}
            prior.cache_snapshot(CACHE, PAIRS, history, state)
        else:
            io.inventory(prior.PATHS[kind.lower()], state)
        row = summary(state)
        STATE["fresh"][kind + "_" + phase] = row
        if phase == "BEFORE":
            delta = prior.differences(OBSERVED_AFTER[kind], state)
            row["same_as_observation"] = delta["equal"]
            row["difference_counts"] = {k: {n: len(v) for n, v in d.items()}
                                        for k, d in delta.items() if k != "equal"}
            io.need(delta["equal"], "fresh_exact_saved_inventory:" + kind)
        elif kind == "SOURCE":
            delta = prior.differences(FRESH["SOURCE_BEFORE"], state)
            row["same_as_before"] = delta["equal"]
            io.need(delta["equal"], "full_workspace_after_unchanged")
        return row
    finally:
        if kind + "_" + phase not in STATE["fresh"]:
            STATE["fresh"][kind + "_" + phase] = {
                "complete": False, "files_observed": len(state.get("files", {})),
                "content_files_observed": len(state.get("content", {})), "last_file": io.LAST_FILE}


def process(phase):
    STATE["active"] = "PROCESS_" + phase
    state = {}
    STATE["process"][phase] = state
    original, calls = io.LIMITS["read_bytes"], io.LIMITS["read_calls"]
    start, start_calls = io.COUNTS["read_bytes"], io.COUNTS["read_calls"]
    io.LIMITS["read_bytes"] = min(original, start + PROC_READ_CAP - STATE["process_read_bytes"])
    io.LIMITS["read_calls"] = min(calls, start_calls + PROC_CALL_CAP - STATE["process_read_calls"])
    try:
        proc.sample(prior.TASK, state)
        io.need(state["complete"] is True and state["bounded_scope_clear"] is True and
                state["no_global_writer_proof"] is True, "fresh_bounded_process_scope_clear")
    finally:
        STATE["process_read_bytes"] += io.COUNTS["read_bytes"] - start
        STATE["process_read_calls"] += io.COUNTS["read_calls"] - start_calls
        io.LIMITS["read_bytes"], io.LIMITS["read_calls"] = original, calls


def runtime(rows, phase):
    STATE["active"] = "OWNER_RUNTIME_" + phase
    io.need(len(rows) == 15 and len({r["path"] for r in rows}) == 15, "fifteen_original_Owner7_runtime_files")
    destination = STATE["runtime_" + phase.lower()]
    for row in rows:
        wanted = {"bytes": row["size"], "sha256": row["sha256"]}
        path = row["path"]
        if phase == "BEFORE":
            take(path, wanted)
            current = BEFORE[path]
        else:
            raw, current = prior.observed(path, wanted)
            AFTER[path] = current
            io.need(current == BEFORE[path], "Owner7_runtime_before_after")
        m = current["metadata"]
        version = ":".join(str(m[i]) for i in (0, 1, 6, 7, 8))
        io.need(version == row["version"] and stat.S_IMODE(m[2]) == row["mode"] and
                m[3] == row["metadata"]["uid"] and m[4] == row["metadata"]["gid"] and
                m[5] == row["metadata"]["link_count"], "qualified_Owner7_runtime_content_and_stat")
        destination[path] = current
    import ctypes
    import _ctypes
    io.need(str(Path(ctypes.__file__).resolve()) in destination and
            str(Path(_ctypes.__file__).resolve()) in destination,
            "actual_loaded_ctypes_implementations_are_bound")


def inputs_after():
    STATE["active"] = "FULL_INPUTS_AFTER"
    for path, wanted in sorted(EXPECTED.items()):
        if path in AFTER:
            continue
        raw, observed = prior.observed(path, wanted)
        AFTER[path] = observed
        io.need(observed == BEFORE[path], "all_warm_input_full_before_after:" + path)
    STATE["inputs_after_complete"] = set(AFTER) == set(EXPECTED) and AFTER == BEFORE
    io.need(STATE["inputs_after_complete"], "complete_warm_input_identity")


def old_top_after():
    current = prior.top_snapshot(STATE["old_run_top_before"]["entries"])
    before = STATE["old_run_top_before"]
    io.need(current["root_metadata"] == before["root_metadata"], "retained_run_top_directory_unchanged")
    for name, row in current["entries"].items():
        if name in ("cargo_home", "target", "tmp"):
            a, b = row["metadata"], before["entries"][name]["metadata"]
            io.need(a[:5] == b[:5], "same_reused_generated_directory_inode")
        else:
            io.need(row == before["entries"][name], "retained_evidence_or_workspace_root_unchanged")
    STATE["old_run_top_after"] = current
    STATE["retained_top_complete"] = True
