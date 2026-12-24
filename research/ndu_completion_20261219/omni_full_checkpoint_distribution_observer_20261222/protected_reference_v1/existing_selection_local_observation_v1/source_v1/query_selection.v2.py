#!/usr/bin/env python3
"""Read only public business columns of one original account ledger."""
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
SUBMISSION = "ndu-omni-fulltext-protected-reference-282018167c22-v1"
OTHER = "hc-88351f1e0597cf4c7264aa7df1830809f6cde738"
BA1F = "ba1f583c-63e4-4ce7-b696-0690e808472f"
UNKNOWN = "5e92790d-ceae-4cf4-b47e-47f96a344d76"
RECORD_SHA = "a8cbaaff697e7b1f9ca304eab599e2d4e965edcd10a11ea1a0cfc8f10bf5914b"
ACTIVE = {"queued", "dispatched", "running", "cancel_requested", "unknown"}
START = time.monotonic_ns()
CPU = time.process_time_ns()
COUNTERS = {"regular_bytes_returned": 0, "regular_reads": 0, "sql_progress_calls": 0}
RESULT = {"schema": "hepta.local-selection-ledger-observation.v1",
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
        rows = db.execute("""SELECT job_id,idempotency_key,profile_hash,runner_sha256,
          endpoint,kernel_id,session_id,state,submit_attempts,worker_pid,worker_start_ticks,
          created_at,updated_at,dispatched_at,cancel_requested_at,error_code,
          receipt_json IS NOT NULL AS receipt_present,
          manifest_json IS NOT NULL AS manifest_present
          FROM jobs WHERE endpoint=? OR job_id IN (?,?) OR idempotency_key=?
          ORDER BY job_id LIMIT 513""", (selected["endpoint"], BA1F, UNKNOWN, SUBMISSION)).fetchall()
        need(len(rows) <= 512, "job_projection_cap")
        projected = []
        for row in rows:
            item = dict(row)
            item["same_endpoint"] = item["endpoint"] == selected["endpoint"]
            item["same_other_kernel"] = item["kernel_id"] == other.get("kernel_id")
            item["same_other_profile"] = item["profile_hash"] == other.get("profile_hash")
            for key in ("endpoint", "kernel_id", "session_id", "idempotency_key"):
                value = item.pop(key)
                item[key + "_sha256"] = digest(value)
            projected.append(item)
        events = db.execute("""SELECT e.job_id,e.event,COUNT(*) AS event_count,MIN(e.at) AS first_at,
          MAX(e.at) AS last_at FROM events e JOIN jobs j ON e.job_id=j.job_id
          WHERE j.endpoint=? OR j.job_id IN (?,?) OR j.idempotency_key=?
          GROUP BY e.job_id,e.event ORDER BY e.job_id,e.event LIMIT 8193""",
          (selected["endpoint"], BA1F, UNKNOWN, SUBMISSION)).fetchall()
        need(len(events) <= 8192, "event_projection_cap")
        RESULT.update(ledger_snapshot={"path": str(ledger), "files_before": sizes,
                                      "is_sql_transaction_snapshot": True},
                      jobs=projected, events=[dict(e) for e in events],
                      same_endpoint_active_or_unknown=sum(x["same_endpoint"] and x["state"] in ACTIVE for x in projected))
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
