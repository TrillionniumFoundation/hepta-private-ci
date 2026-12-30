"""Single bounded acquisition entry. Runtime authorization is external to this source."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import stat
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
PYTHON_FILES = {"b07_contract.py", "b07_io.py", "b07_http.py", "b07_zip.py", "acquire_testdev.py"}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def raw_identity(path, maximum):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and before.st_size <= maximum, "bounded regular source")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as source:
        opened = os.fstat(source.fileno())
        require((opened.st_dev, opened.st_ino) == (before.st_dev, before.st_ino), "source inode")
        raw = source.read(maximum+1)
        after = os.fstat(source.fileno())
    require(len(raw) == before.st_size <= maximum
            and (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns),
            "source changed during read")
    return raw, {"relative_path": path.name, "bytes": len(raw),
                 "sha256": hashlib.sha256(raw).hexdigest()}

def verify_source(path, expected):
    path = Path(path)
    require(path == HERE/"SOURCE_FREEZE_V2.json" and re.fullmatch("[0-9a-f]{64}", expected),
            "fixed source-freeze location/digest")
    raw, freeze_pin = raw_identity(path, 65536)
    require(freeze_pin["sha256"] == expected, "source-freeze identity")
    value = json.loads(raw)
    require(set(value) == {"schema", "status", "files"}
            and value["schema"] == "hepta.b07-testdev2017-acquisition-source-freeze.v1"
            and value["status"] == "SOURCE_ONLY", "freeze schema/history")
    rows = value["files"]
    require(type(rows) is list and 5 <= len(rows) <= 16, "bounded source package")
    found, actual = set(), []
    for row in rows:
        require(set(row) == {"relative_path", "bytes", "sha256"}, "source row fields")
        name = row["relative_path"]
        require(type(name) is str and re.fullmatch("[A-Za-z0-9_.-]+", name)
                and name not in (".", "..") and name not in found, "unique source basename")
        require(type(row["bytes"]) is int and 0 <= row["bytes"] <= 1048576
                and re.fullmatch("[0-9a-f]{64}", row["sha256"]), "source pin syntax")
        _, observed = raw_identity(HERE/name, 1048576)
        require(observed == row, "source file pin: " + name)
        actual.append(observed)
        found.add(name)
    require({name for name in found if name.endswith(".py")} == PYTHON_FILES | {"WRITE_AND_FREEZE_V1.py"}
            and "RANGE_PLAN_V1.json" in found, "exact Python execution modules")
    return {"freeze": freeze_pin, "files": actual}

def expired(signum, frame):
    raise TimeoutError("fixed 300-second acquisition phase deadline")

def apply_resources(limits):
    available = sorted(os.sched_getaffinity(0))
    require(bool(available), "available CPU affinity")
    os.sched_setaffinity(0, {available[0]})
    for kind, cap in ((resource.RLIMIT_AS, limits["address_space_bytes"]),
                      (resource.RLIMIT_FSIZE, limits["response_body_and_header_bytes"])):
        soft, hard = resource.getrlimit(kind)
        require(hard == resource.RLIM_INFINITY or hard >= cap, "preexisting hard resource cap")
        resource.setrlimit(kind, (cap, hard))
    membership = None
    try:
        with open("/proc/self/cgroup", "r", encoding="ascii") as source:
            membership = source.read(4096)
    except OSError:
        pass
    return {"pid": os.getpid(), "python": sys.version, "actual_affinity": sorted(os.sched_getaffinity(0)),
            "address_space_soft_hard": list(resource.getrlimit(resource.RLIMIT_AS)),
            "file_size_soft_hard": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "observed_cgroup_membership": membership,
            "external_memory_request_bytes": limits["requested_host_memory_max_bytes"],
            "external_memory_request_is_not_an_observed_enforcement_proof": True,
            "aggregate_memory_enforcement_proven": False, "subprocesses_requested": 0}

def role_manifest(role, contract, members, plan_pin, source_pin, passed):
    selected = [dict(row) for row in members if row["role"] == role]
    expected_frames = list(range(4)) if role == "past" else list(range(4, 8))
    rows = []
    for capture in contract.CAPTURES:
        available = [row for row in selected if row["capture_id"] == capture]
        rows.append({"capture_id": capture, "weight": {"numerator": 1, "denominator": 30},
                     "window_start": 0, "expected_frames": expected_frames,
                     "available_frames": [row["frame_index"] for row in available],
                     "status": "complete" if len(available) == 4 else "incomplete",
                     "members": available})
    return {"schema": "hepta.b07-testdev2017-private-" + role + "-jpeg-manifest.v1",
            "status": "MEMBERS_COMPLETE" if all(row["status"] == "complete" for row in rows) else "MEMBERS_PARTIAL",
            "acquisition_checks_passed_before_manifest_write": passed,
            "final_acquisition_receipt_required_before_any_downstream_use": True,
            "role": role, "source_freeze_sha256": source_pin["freeze"]["sha256"],
            "range_plan_sha256": plan_pin["sha256"], "finite_denominator": 30,
            "rows": rows, "jpeg_pixel_decode_performed": False, "future_scoring_performed": False,
            "access_rule": ("Only this manifest and past/ JPEGs may enter a later policy-input preparation."
                            if role == "past" else
                            "Scorer-only input; do not provide this manifest or future/ JPEGs to a policy."),
            "raw_transport_is_not_policy_input": True, "missing_records_are_not_zero_returns": True}

def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-freeze", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    before_source = verify_source(args.source_freeze, args.freeze_sha256)
    sys.path.insert(0, str(HERE))
    modules = {}
    for name in ("b07_contract", "b07_io", "b07_http", "b07_zip"):
        module = importlib.import_module(name)
        require(Path(module.__file__).resolve() == HERE/(name+".py"), "imported source location")
        modules[name] = module
    contract, io = modules["b07_contract"], modules["b07_io"]
    resources = apply_resources(contract.LIMITS)
    deadline = started + contract.LIMITS["internal_wall_seconds"]
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, deadline-time.monotonic()))
    # Pre-admission failures are retained in the external process stdout/stderr.
    metadata, before_metadata = contract.verified_metadata()
    plan, plan_pin = contract.validate_plan(HERE/"RANGE_PLAN_V1.json", args.plan_sha256, metadata)
    store = io.PrivateStore(contract.OUTPUT)
    fetcher = None
    members, captures, retained_manifests = [], [], {}
    live = {"stage": "admitted", "capture_id": None, "frame_index": None, "completed_members": 0}
    primary, primary_tb, secondary = None, None, []
    after_source = after_metadata = after_plan = None
    def attempt(label, callback):
        nonlocal primary, primary_tb
        try:
            return callback()
        except BaseException as error:
            secondary.append(dict(io.error_record(error), stage=label))
            if primary is None:
                primary, primary_tb = error, error.__traceback__
            return None
    try:
        store.json("SOURCE_BEFORE.json", before_source)
        store.json("METADATA_BEFORE.json", before_metadata)
        for key, raw in metadata.items():
            store.write("provenance/"+key+".source", raw, contract.LIMITS["metadata_file_bytes"])
        store.json("RESOURCE_OBSERVATION.json", resources)
        store.json("RANGE_PLAN_COPY.json", plan)
        fetcher = modules["b07_http"].BoundedFetcher(store, deadline)
        live["stage"] = "head"
        fetcher.fetch()
        for number, group in enumerate(plan["ranges"]):
            live.update(stage="range_get", capture_id=group["capture_id"], frame_index=None)
            response = fetcher.fetch(group)
            capture = modules["b07_zip"].extract_capture(store, group, response, members, live)
            captures.append(capture)
            store.json("progress/%02d_%s.json" % (number, group["capture_id"]), capture)
        require(len(members) == 240 and len(captures) == 30
                and all(sum(row["role"] == role for row in members) == 120 for role in ("past", "future")),
                "complete fixed 30-by-8 acquisition")
        require(fetcher.open_attempts == 31 and fetcher.get_attempts == 30, "fixed successful request counts")
        live["stage"] = "completed_acquisition"
    except BaseException as error:
        primary, primary_tb = error, error.__traceback__
    finally:
        # No retry or additional network call occurs in this retention phase.
        after_source = attempt("source_after", lambda: verify_source(args.source_freeze, args.freeze_sha256))
        metadata_after_pair = attempt("metadata_after", contract.verified_metadata)
        if metadata_after_pair is not None:
            after_metadata = metadata_after_pair[1]
            after_plan_pair = attempt("plan_after", lambda: contract.validate_plan(
                HERE/"RANGE_PLAN_V1.json", args.plan_sha256, metadata_after_pair[0]))
            after_plan = None if after_plan_pair is None else after_plan_pair[1]
        if after_source is not None:
            attempt("compare_source", lambda: require(after_source == before_source, "unchanged source"))
        if after_metadata is not None:
            attempt("compare_metadata", lambda: require(after_metadata == before_metadata, "unchanged metadata"))
        if after_plan is not None:
            attempt("compare_plan", lambda: require(after_plan == plan_pin, "unchanged Range plan"))
        attempt("source_after_retention", lambda: store.json("SOURCE_AFTER.json", after_source))
        attempt("metadata_after_retention", lambda: store.json("METADATA_AFTER.json", after_metadata))
        if fetcher is not None:
            attempt("http_ledger", lambda: store.json("HTTP_LEDGER.json", {
                "summary": fetcher.summary(), "records": fetcher.records}))
        passed = primary is None and not secondary and not store.retention_errors
        for role in ("past", "future"):
            retained_manifests[role] = attempt(role+"_manifest", lambda role=role: store.json(
                role.upper()+"_MANIFEST.json",
                role_manifest(role, contract, members, plan_pin, before_source, passed)))
        passed = primary is None and not secondary and not store.retention_errors
        failure = None if primary is None else dict(io.error_record(primary),
                    traceback="".join(traceback.format_exception(type(primary), primary, primary_tb))[-8192:])
        receipt = {"schema": "hepta.b07-testdev2017-acquisition-receipt.v1",
                   "status": "ACQUIRED" if passed else "FAILED_WITH_RETAINED_PARTIAL",
                   "passed": passed, "finite_capture_count": 30, "expected_jpeg_members": 240,
                   "complete_captures": len(captures), "written_members": len(members),
                   "elapsed_to_receipt_seconds": time.monotonic()-started,
                   "live_context": live, "primary_failure": failure, "secondary_errors": secondary,
                   "writer_retention_errors": list(store.retention_errors),
                   "resources": resources, "fixed_limits": contract.LIMITS,
                   "http": None if fetcher is None else fetcher.summary(),
                   "source_before": before_source, "source_after": after_source,
                   "metadata_before": before_metadata, "metadata_after": after_metadata,
                   "plan_before": plan_pin, "plan_after": after_plan,
                   "role_manifests": retained_manifests,
                   "storage_before_this_receipt": store.totals(),
                   "retained_files_before_this_receipt": list(store.records),
                   "missing_captures_or_frames_keep_their_original_denominator": True,
                   "zip_decompression_is_not_jpeg_pixel_decoding": True,
                   "jpeg_pixel_decodes": 0, "model_calls": 0, "native_calls": 0, "training_updates": 0,
                   "hard_kill_durability_beyond_completed_fsync_not_claimed": True,
                   "license_scope": "Preserve original README BY/BY-NC discrepancy and unresolved per-new-sequence attribution."}
        receipt_pin = attempt("final_receipt", lambda: store.json("ACQUISITION_RECEIPT.json", receipt))
        attempt("cancel_alarm", lambda: signal.setitimer(signal.ITIMER_REAL, 0))
        summary = {"schema": "hepta.b07-testdev2017-acquisition-terminal.v1",
                   "passed": primary is None and not secondary and not store.retention_errors,
                   "receipt": receipt_pin, "storage_after_receipt": store.totals(),
                   "written_members": len(members), "expected_members": 240,
                   "elapsed_seconds": time.monotonic()-started}
        attempt("terminal_stdout", lambda: print(json.dumps(summary, sort_keys=True, allow_nan=False), flush=True))
    if primary is not None:
        raise primary.with_traceback(primary_tb)
    require(not secondary and not store.retention_errors, "retention failure")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
