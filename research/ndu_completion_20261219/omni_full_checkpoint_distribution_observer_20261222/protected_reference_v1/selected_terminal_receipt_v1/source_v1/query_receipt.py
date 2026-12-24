#!/usr/bin/env python3
"""Project typed stop evidence of one fixed terminal job; no provider calls."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

HERE = Path(__file__).resolve().parent
RELEASE = Path("/home/qian-qi/.hepta-colab-releases/private-owned-encoder-v1")
STATE = Path("/home/qian-qi/.local/state/hepta-colab")
KEY = "ndu-omni-protected-reference-282018167c22-v1"
OTHER = "hc-88351f1e0597cf4c7264aa7df1830809f6cde738"
TARGET_JOB = "4863f1ae-187c-401d-a8b1-8346a9dc848e"
RECORD_SHA = "a8cbaaff697e7b1f9ca304eab599e2d4e965edcd10a11ea1a0cfc8f10bf5914b"
ACTIVE = {"queued", "dispatched", "running", "cancel_requested", "unknown"}
START = time.monotonic_ns()
CPU = time.process_time_ns()
COUNTERS = {"regular_bytes_returned": 0, "regular_reads": 0, "sql_progress_calls": 0}
RESULT = {"schema": "hepta.local-selected-terminal-receipt-observation.v1",
          "provider_calls": 0, "credential_store_reads": 0,
          "create_gate_passed": False, "remote_idle_proven": False,
          "runtime_ownership_transferred": False, "record_mutations": 0,
          "sqlite_readonly_not_zero_filesystem_effect": True}
def need(ok, code):
    if not ok:
        raise ValueError(code)
def check():
    need(time.monotonic_ns() - START <= 20_000_000_000, "observation_deadline")
def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
def read(path, cap, expected=None):
    check()
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "regular_path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    primary = None
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "regular_single_link")
        need(before.st_size <= cap, "regular_size_cap")
        data = bytearray()
        while len(data) < before.st_size:
            part = os.read(fd, min(65536, before.st_size - len(data)))
            COUNTERS["regular_bytes_returned"] += len(part)
            need(bool(part), "regular_premature_eof")
            data.extend(part)
            check()
        tail = os.read(fd, 1)
        COUNTERS["regular_bytes_returned"] += len(tail)
        need(not tail, "regular_extra_bytes")
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        need(all(getattr(before, f) == getattr(after, f) for f in fields), "regular_changed")
        raw = bytes(data)
        sha = hashlib.sha256(raw).hexdigest()
        need(expected is None or sha == expected, "regular_sha")
        COUNTERS["regular_reads"] += 1
        return raw, {"path": str(path), "bytes": len(raw), "sha256": sha}
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as exc:
            RESULT.setdefault("cleanup_errors", []).append(type(exc).__name__)
            if primary is None:
                raise
def record(key, expected=None):
    path = STATE / "bootstrap/provisioning" / (digest(key) + ".json")
    raw, pin = read(path, 16384, expected)
    obj = json.loads(raw)
    need(type(obj) is dict and obj.get("schema") == 1 and obj.get("key") == key, "record_identity")
    return obj, pin
def project_record(obj, pin):
    return {**pin, "key": obj["key"], "phase": obj["phase"],
            "endpoint_sha256": digest(obj["endpoint"]),
            "owned_runtime": obj["owned_runtime"], "owned_kernel": obj["owned_kernel"],
            "runtime_submit_attempts": obj["runtime_submit_attempts"],
            "kernel_submit_attempts": obj["kernel_submit_attempts"],
            "release_submit_attempts": obj.get("release_submit_attempts", 0),
            "profile_hash": obj.get("profile_hash"), "updated_at": obj.get("updated_at")}
def dependencies(pins):
    # One pre-existing pinned module is 149178 bytes; no other read cap changes.
    return [read(p["path"], 149178 if p["path"] == str(RELEASE / "colab_private_owned_encoder.py")
                 else 131072, p["sha256"])[1] for p in pins]
def main():
    need(__debug__, "optimized_python_refused")
    pins = json.loads(read(HERE / "RELEASE_PINS.json", 16384)[0])
    before_sources = dependencies(pins)
    # These installed modules have a stdlib entry and a lazy optional SDK.
    # This imports no Manager/Backend, calls no authorize(), and creates no Ledger.
    sys.path.insert(0, str(RELEASE))
    from hepta_colab import read_only_ledger
    selected, selected_pin = record(KEY, RECORD_SHA)
    other, other_pin = record(OTHER)
    need(selected.get("selection", {}).get("source") == "existing_assignment", "selection_source")
    need(selected.get("phase") == "runtime_ready" and selected.get("owned_runtime") is False
         and selected.get("owned_kernel") is False
         and type(selected.get("runtime_submit_attempts")) is int
         and selected["runtime_submit_attempts"] == 0
         and type(selected.get("kernel_submit_attempts")) is int
         and selected["kernel_submit_attempts"] == 0
         and not any(selected.get(k) for k in
                     ("kernel_id", "profile_path", "profile_hash", "release_submit_attempts")),
         "selected_record_no_dispatch_shape")
    need(other.get("endpoint") == selected["endpoint"], "other_endpoint_changed")
    RESULT["provision_before"] = [project_record(selected, selected_pin), project_record(other, other_pin)]
    ledger = STATE / "jobs/jobs.sqlite3"
    sizes = {}
    for suffix, cap in (("", 67108864), ("-wal", 67108864),
                        ("-shm", 4194304), ("-journal", 67108864)):
        path = Path(str(ledger) + suffix)
        try:
            info = path.lstat()
        except FileNotFoundError:
            need(bool(suffix), "original_ledger_missing")
            continue
        need(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
             and info.st_nlink == 1 and not info.st_mode & 0o077, "ledger_private_identity")
        need(info.st_size <= cap, "ledger_file_size_cap")
        sizes[suffix or "main"] = {"bytes": info.st_size, "device": info.st_dev, "inode": info.st_ino}
    def progress():
        COUNTERS["sql_progress_calls"] += 1
        return int(COUNTERS["sql_progress_calls"] >= 5000 or time.monotonic_ns() - START > 20_000_000_000)
    # mode=ro, query_only, BEGIN and existing private sidecar checks are the
    # original helper. SQLite may acquire WAL read locks or touch shared state.
    context = read_only_ledger(STATE / "jobs")
    db = context.__enter__()
    primary = None
    try:
        need(db is not None, "original_ledger_missing")
        db.set_progress_handler(progress, 1000)
        need(db.execute("PRAGMA query_only").fetchone()[0] == 1, "query_only_required")
        db.execute("PRAGMA mmap_size=0")
        db.execute("PRAGMA cache_size=-1024")
        need(db.execute("PRAGMA encoding").fetchone()[0] == "UTF-8", "original_ledger_utf8")
        columns = ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")
        meta = db.execute("""SELECT job_id,payload_sha256,endpoint,kernel_id,session_id,
          profile_hash,runner_sha256,state,submit_attempts,
          json_valid(receipt_json) AS receipt_valid,
          length(CAST(receipt_json AS BLOB)) AS receipt_bytes,
          CASE WHEN length(CAST(receipt_json AS BLOB)) BETWEEN 1 AND 65536
               THEN CAST(receipt_json AS BLOB) ELSE NULL END AS receipt_blob
          FROM jobs WHERE job_id=? LIMIT 2""", (TARGET_JOB,)).fetchall()
        need(len(meta) == 1, "one_fixed_original_job")
        job = dict(meta[0])
        raw = job.pop("receipt_blob")
        COUNTERS["receipt_blob_bytes_returned"] = len(raw) if type(raw) is bytes else 0
        need(type(raw) is bytes and len(raw) == job["receipt_bytes"]
             and 0 < len(raw) <= 65536, "bounded_complete_stored_receipt")
        RESULT["ledger_receipt_bytes"] = {
            "job_id": TARGET_JOB, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "scope": "Complete UTF-8 receipt_json bytes stored in the original SQLite row; "
                     "not a claim about unretained provider status.json formatting."}
        need(job["receipt_valid"] == 1, "recorded_receipt_valid_json")
        typed = dict(db.execute("""SELECT
          json_type(receipt_json,'$.state') AS state_type,
          json_extract(receipt_json,'$.state') AS state_value,
          json_type(receipt_json,'$.exit_code') AS exit_code_type,
          json_extract(receipt_json,'$.exit_code') AS exit_code_value,
          json_type(receipt_json,'$.cloud_execution_stopped') AS stopped_type,
          json_extract(receipt_json,'$.cloud_execution_stopped') AS stopped_value,
          json_type(receipt_json,'$.cloud_process_group_alive') AS group_alive_type,
          json_extract(receipt_json,'$.cloud_process_group_alive') AS group_alive_value
          FROM jobs WHERE job_id=?""", (TARGET_JOB,)).fetchone())
        expressions = []
        for name in columns:
            expressions += [f"json_type(receipt_json,'$.{name}') AS {name}_type",
                            f"json_extract(receipt_json,'$.{name}') AS {name}_value"]
        identity_values = dict(db.execute("SELECT " + ",".join(expressions) +
                              " FROM jobs WHERE job_id=?", (TARGET_JOB,)).fetchone())
        identities = {}
        for name in columns:
            value, kind = identity_values[name + "_value"], identity_values[name + "_type"]
            need(type(job[name]) is str and len(job[name].encode()) <= 512, "bounded_source_identity")
            identities[name] = {"json_type": kind,
                "source_value_sha256": digest(job[name]),
                "receipt_value_sha256": digest(value) if type(value) is str else None,
                "equal": kind == "text" and type(value) is str and value == job[name]}
        checks = {
            "source_state_succeeded": job["state"] == "succeeded",
            "source_attempt_exact_one": type(job["submit_attempts"]) is int and job["submit_attempts"] == 1,
            "receipt_state_succeeded": typed["state_type"] == "text" and typed["state_value"] == "succeeded",
            "exit_exact_integer_zero": typed["exit_code_type"] == "integer" and
                                      type(typed["exit_code_value"]) is int and typed["exit_code_value"] == 0,
            "stopped_json_true": typed["stopped_type"] == "true" and typed["stopped_value"] == 1,
            "group_alive_json_false": typed["group_alive_type"] == "false" and typed["group_alive_value"] == 0,
            "all_five_identity_fields_equal": all(v["equal"] for v in identities.values()),
            "same_selected_endpoint": job["endpoint"] == selected["endpoint"],
            "same_other_kernel": job["kernel_id"] == other.get("kernel_id"),
            "same_other_profile": job["profile_hash"] == other.get("profile_hash"),
            "runner_matches_original_pinned_release":
                job["runner_sha256"] == "80b94654b31fb659a1468f4ffa634ce31f99f13308275684da6c0ed74fa37171"}
        # Wrong JSON object/array/text values are never echoed as an error payload.
        public_typed = {k: v for k, v in typed.items() if k.endswith("_type")}
        states = {"succeeded", "failed", "cancelled", "timed_out", "starting", "running", "unknown"}
        public_typed["state_value"] = (typed["state_value"] if typed["state_type"] == "text"
                                       and typed["state_value"] in states else None)
        public_typed["exit_code_value"] = (typed["exit_code_value"]
            if typed["exit_code_type"] == "integer" and type(typed["exit_code_value"]) is int else None)
        for name in ("stopped", "group_alive"):
            public_typed[name + "_value"] = (typed[name + "_value"]
                if typed[name + "_type"] in ("true", "false")
                and type(typed[name + "_value"]) is int and typed[name + "_value"] in (0, 1) else None)
        RESULT["terminal_typed_fields"] = public_typed
        RESULT["receipt_identity_fields"] = identities
        RESULT["original_job_checks"] = checks
        RESULT["original_job_stop_proof_complete"] = all(checks.values())
        active = db.execute("""SELECT job_id,state,submit_attempts,kernel_id,profile_hash
          FROM jobs WHERE endpoint=? AND state IN ('queued','dispatched','running',
          'cancel_requested','unknown') ORDER BY job_id LIMIT 513""",
          (selected["endpoint"],)).fetchall()
        need(len(active) <= 512, "active_projection_cap")
        RESULT["same_endpoint_active_or_unknown"] = len(active)
        RESULT["current_endpoint_no_registered_active_or_unknown"] = len(active) == 0
        RESULT["active_or_unknown_jobs"] = [
            {"job_id": x["job_id"], "state": x["state"], "submit_attempts": x["submit_attempts"],
             "kernel_id_sha256": digest(x["kernel_id"]), "profile_hash": x["profile_hash"]}
            for x in active]
        RESULT["local_reuse_prerequisites_observed"] = all(checks.values()) and not active
        RESULT["ledger_snapshot"] = {"path": str(ledger), "files_before": sizes,
                                     "is_sql_transaction_snapshot": True}
        del raw, job, identity_values
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            context.__exit__(None, None, None)
        except BaseException as exc:
            RESULT.setdefault("cleanup_errors", []).append(type(exc).__name__)
            if primary is None:
                raise
    selected_after, selected_after_pin = record(KEY, RECORD_SHA)
    other_after, other_after_pin = record(OTHER)
    RESULT["provision_after"] = [project_record(selected_after, selected_after_pin),
                                 project_record(other_after, other_after_pin)]
    need(selected_pin == selected_after_pin, "selected_record_changed")
    RESULT["other_record_same_bytes"] = other_pin == other_after_pin
    need(before_sources == dependencies(pins), "source_changed")
    RESULT["source_pins"] = before_sources
    RESULT["observed_local_only"] = True
    RESULT["all_provision_records_atomically_scanned"] = False
    check()
error = None
try:
    main()
except BaseException as exc:
    error = exc
    RESULT["observed_local_only"] = False
    RESULT["primary_error"] = {"type": type(exc).__name__,
                              "code": str(exc) if isinstance(exc, ValueError) else "local_projection_failed"}
RESULT["work"] = {**COUNTERS, "wall_ns": time.monotonic_ns() - START,
                  "cpu_ns": time.process_time_ns() - CPU}
raw = json.dumps(RESULT, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n"
if len(raw.encode()) > 262144:
    raw = json.dumps({"schema": RESULT["schema"], "observed_local_only": False,
                      "primary_error": {"code": "stdout_projection_cap"}, "work": RESULT["work"]}) + "\n"
    error = RuntimeError("stdout_projection_cap")
sys.stdout.write(raw)
sys.stdout.flush()
if time.monotonic_ns() - START > 20_000_000_000:
    error = error or RuntimeError("observation_deadline_after_stdout")
raise SystemExit(1 if error is not None else 0)
