#!/usr/bin/env python3
"""One original router row, logical read-only SQLite; no provider or router import."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sqlite3
import stat
import sys
import time

EXECUTION_ID = "wsp-bd719729-cloud-original-identity-db-v2"
REQUEST_ID = "wsp-bd719729-primary12-ewma-private-colab-v1"
DB = Path("/home/qian-qi/.local/state/hepta-compute/router.sqlite3")
MAX_ROW = 1024 * 1024
MAX_OUTPUT = 128 * 1024
START = time.monotonic()
QUERIES = 0
PHASE = "initialization"
SCALARS = (
    "schema", "phase", "state", "status", "key", "job_id", "idempotency_key",
    "profile_hash", "resource_profile", "resource_profile_name", "code_sha256",
    "payload_sha256", "runner_sha256", "runner_matches_current", "wall_seconds",
    "submit_attempts", "runtime_submit_attempts", "kernel_submit_attempts",
    "owned_runtime", "owned_kernel", "cloud_execution_stopped", "found",
    "ledger_present", "absence_verified", "never_dispatched",
    "local_only_cancel", "identity_verified", "remote_effect_unknown",
    "remote_submission_state", "submission_state", "remote_state",
    "compute_succeeded", "provider_terminal_state", "error_code",
    "cleanup_reason", "historical_allocation_outcome",
    "original_request_must_not_be_replayed", "current_allocation_absence_verified",
    "at", "created_at", "updated_at", "recovered_from_original_ledger",
    "source_sha256", "timeout", "accelerator", "requested_provider",
    "requested_account", "private_input_manifest_sha256",
    "private_input_total_bytes", "colab_resource_profile",
)

def stop(signum, frame):
    os._exit(124 if signum == signal.SIGALRM else 152)

def emit(value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    if len(raw) > MAX_OUTPUT:
        raise ValueError("bounded output")
    view = memoryview(raw)
    while view:
        done = os.write(1, view)
        if done <= 0:
            raise OSError("stdout write")
        view = view[done:]

def regular(path, optional=False):
    try:
        s = path.lstat()
    except FileNotFoundError:
        if optional:
            return None
        raise
    if not stat.S_ISREG(s.st_mode) or path.resolve(strict=True) != path:
        raise ValueError("regular canonical file required")
    return {"path": str(path), "bytes": s.st_size, "device": s.st_dev,
            "inode": s.st_ino, "mtime_ns": s.st_mtime_ns}

def scalar(v):
    if v is None or type(v) in (bool, int):
        return v
    if type(v) is float:
        if v != v or abs(v) == float("inf"):
            raise ValueError("nonfinite metadata")
        return v
    if type(v) is str:
        if len(v.encode("utf-8")) > 512:
            return {"omitted": "long scalar",
                    "utf8_sha256": hashlib.sha256(v.encode("utf-8")).hexdigest()}
        return v
    return {"omitted": "non-scalar"}

def projection(v, depth=0):
    if type(v) is not dict:
        return None
    out = {k: scalar(v.get(k)) for k in SCALARS if k in v}
    if depth < 2:
        for k in ("job", "request", "allocation_reconciliation", "outcome"):
            if k in v:
                out[k] = projection(v[k], depth + 1)
    return out

def no_duplicates(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate JSON key")
        d[k] = v
    return d

def authorizer(action, arg1, arg2, database, trigger):
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and database == "main":
        allowed = {
            "jobs": {"request_id", "digest", "provider", "account", "state",
                     "lease_until", "data"},
            "sqlite_master": {"type", "name"},
            "operator_retired_requests": {"request_id"},
        }
        if arg1 in allowed and arg2 in allowed[arg1]:
            return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and arg2 == "length":
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_TRANSACTION and arg1 in ("BEGIN", "ROLLBACK"):
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY

def query(db, sql, args=()):
    global QUERIES
    if time.monotonic() - START >= 15:
        raise TimeoutError("work deadline")
    QUERIES += 1
    return db.execute(sql, args)

def main():
    global PHASE
    os.umask(0o077)
    signal.signal(signal.SIGALRM, stop)
    signal.signal(signal.SIGXCPU, stop)
    signal.alarm(17)
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024,) * 2)
    available = os.sched_getaffinity(0)
    if not available:
        raise ValueError("CPU affinity unavailable")
    os.sched_setaffinity(0, {min(available)})
    if len(os.sched_getaffinity(0)) != 1:
        raise ValueError("one CPU binding required")
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise ValueError("isolated no-bytecode interpreter required")
    emit({"schema": "hepta.cloud-original-identity.intent.v1",
          "execution_id": EXECUTION_ID, "request_id": REQUEST_ID,
          "provider_calls": 0, "scientific_calls": 0,
          "logical_database_writes_authorized": False})
    PHASE = "file_metadata"
    before = {str(p): regular(p, p != DB)
              for p in (DB, Path(str(DB) + "-wal"), Path(str(DB) + "-shm"))}
    fd = os.open(DB, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        header = os.read(fd, 100)
    finally:
        os.close(fd)
    if len(header) != 100 or header[:16] != b"SQLite format 3\x00":
        raise ValueError("SQLite header")
    # mode=ro keeps the database read-only. SQLite may coordinate or create
    # WAL/SHM sidecars normally; absent sidecars are valid after checkpoint.
    # Never use immutable/nolock or copy a live database without its WAL.
    PHASE = "readonly_connection"
    db = sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True,
                         timeout=0.25, isolation_level=None)
    data_hash = None
    try:
        query(db, "PRAGMA query_only=ON")
        query(db, "PRAGMA trusted_schema=OFF")
        db.set_authorizer(authorizer)
        db.set_progress_handler(lambda: int(time.monotonic() - START >= 15), 1000)
        query(db, "BEGIN")
        PHASE = "exact_original_row"
        row = query(db, "SELECT request_id,digest,provider,account,state,lease_until,"
                    "length(CAST(data AS BLOB)) FROM jobs WHERE request_id=?",
                    (REQUEST_ID,)).fetchone()
        table = query(db, "SELECT 1 FROM sqlite_master WHERE type='table' "
                      "AND name='operator_retired_requests'").fetchone()
        retired = bool(query(db, "SELECT 1 FROM operator_retired_requests "
                             "WHERE request_id=?", (REQUEST_ID,)).fetchone()) if table else False
        result = {
            "schema": "hepta.cloud-original-identity.observation.v1",
            "execution_id": EXECUTION_ID, "request_id": REQUEST_ID,
            "database_row_present": row is not None,
            "operator_retired_row_present": retired,
            "request_record": None,
            "current_provider_state_queried": False,
            "original_plan_digest_independently_matched": None,
            "whole_database_unchanged_claimed": False,
            "physical_WAL_SHM_coordination_unchanged_claimed": False,
            "logical_database_writes": 0, "provider_calls": 0,
            "scientific_calls": 0,
        }
        if row is not None:
            if type(row[6]) is not int or not 0 < row[6] <= MAX_ROW:
                raise ValueError("bounded original row")
            text = query(db, "SELECT data FROM jobs WHERE request_id=?",
                         (REQUEST_ID,)).fetchone()[0]
            if type(text) is not str:
                raise ValueError("original row JSON text")
            raw = text.encode("utf-8")
            if len(raw) > MAX_ROW:
                raise ValueError("bounded UTF-8 JSON")
            data_hash = hashlib.sha256(raw).hexdigest()
            record = json.loads(text, object_pairs_hook=no_duplicates,
                                parse_constant=lambda x: (_ for _ in ()).throw(ValueError("JSON constant")))
            if type(record) is not dict:
                raise ValueError("router record object")
            names = ("request_id", "digest", "provider", "account", "state", "lease_until")
            if any(record.get(k) != row[i] for i, k in enumerate(names)):
                raise ValueError("stored columns and JSON disagree")
            if row[0] != REQUEST_ID or row[2] != "colab":
                raise ValueError("original provider identity")
            out = {k: scalar(record.get(k)) for k in
                   ("schema", "router_version", "request_id", "provider_request_id",
                    "provision_key", "digest", "provider", "account",
                    "account_identity_sha256", "state", "created_at", "updated_at",
                    "lease_until", "adapter_job_id", "last_error", "observation_error",
                    "release_blocker", "source", "private_input_manifest")}
            intent = record.get("intent")
            if type(intent) is not dict:
                raise ValueError("original intent metadata")
            intent_wire = json.dumps(intent, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":"), allow_nan=False).encode("utf-8")
            intent_sha = hashlib.sha256(intent_wire).hexdigest()
            if intent_sha != record["digest"]:
                raise ValueError("original canonical intent digest")
            out["intent"] = projection(intent)
            out["intent_canonical_sha256"] = intent_sha
            out["account_matches_prior_Root_tomas_report"] = record["account"] == "tomas"
            for group in ("effects", "receipts"):
                value = record.get(group, {})
                if type(value) is not dict or len(value) > 64:
                    raise ValueError("bounded metadata group")
                out[group] = {str(k): projection(v) for k, v in sorted(value.items())
                              if type(k) is str and len(k.encode("utf-8")) <= 128}
            for k in ("outcome", "submit_lookup", "reservation_retirement"):
                out[k] = projection(record.get(k))
            result["request_record"] = out
            result["stored_JSON_UTF8_bytes"] = len(raw)
            result["stored_JSON_UTF8_sha256"] = data_hash
        query(db, "ROLLBACK")
    finally:
        db.close()
    PHASE = "post_observation"
    result["file_metadata_before"] = before
    result["file_metadata_after"] = {
        str(p): regular(p, p != DB)
        for p in (DB, Path(str(DB) + "-wal"), Path(str(DB) + "-shm"))
    }
    result["sqlite_version"] = sqlite3.sqlite_version
    result["python_version"] = sys.version
    result["SQL_statement_calls"] = QUERIES
    result["elapsed_before_output_seconds"] = time.monotonic() - START
    result["status"] = "OBSERVED_LOCAL_RECORD_ONLY"
    emit(result)

if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        emit({"schema": "hepta.cloud-original-identity.failure.v1",
              "execution_id": EXECUTION_ID, "phase": PHASE,
              "error_type": type(exc).__name__,
              "internal_value_error": str(exc)[:256] if type(exc) is ValueError else None,
              "SQL_statement_calls": QUERIES,
              "provider_calls": 0, "scientific_calls": 0,
              "historical_unknown_resolved": False})
        raise SystemExit(1)
