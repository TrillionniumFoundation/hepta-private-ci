"""Metadata-only freezer and concrete invocation writer; never imports science."""
import ast
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time

BEGAN = time.monotonic()
BASE = Path(__file__).resolve().parent
ACTUAL = Path("/tmp/ndu-residual15-local-cohort2-actual-ca8ebade3ce1-v1")


def alarm(*unused):
    raise TimeoutError("METADATA_BUILD_TWENTY_SECONDS")


signal.signal(signal.SIGALRM, alarm)
signal.setitimer(signal.ITIMER_REAL, 20)


def identity(path):
    p = Path(path)
    if p.is_symlink() or not p.is_file() or p.stat().st_size > 134217728:
        raise ValueError("BOUNDED_REAL_SOURCE_FILE")
    data = p.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def save(name, value):
    data = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(data) > 2097152:
        raise ValueError("METADATA_FILE_CAP")
    p = BASE / name
    stream, primary = p.open("xb"), None
    try:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    except BaseException as error:
        primary = (error, error.__traceback__)
    finally:
        try:
            stream.close()
        except BaseException as error:
            if primary is None:
                primary = (error, error.__traceback__)
    if primary is not None:
        raise primary[0].with_traceback(primary[1])
    if p.read_bytes() != data:
        raise ValueError("METADATA_WRITE_READBACK")
    return identity(p)


if ACTUAL.exists() or ACTUAL.is_symlink():
    raise ValueError("ACTUAL_ALREADY_EXISTS")
anchors = json.loads((BASE / "basis/ORIGINAL_IDENTITIES_V1.json").read_bytes())
for row in anchors["rows"]:
    if identity(BASE / row["path"]) != {"bytes": row["bytes"], "sha256": row["sha256"]}:
        raise ValueError("EXACT_ORIGINAL_OR_REUSED_SOURCE")
environment = json.loads((BASE / "basis/LOCAL_ENVIRONMENT_BEFORE_V1.json").read_bytes())
expected = [environment["python"]["binary"], *environment["numpy"]["binary_and_configuration_files"]]
if sys.version != environment["python"]["version"]:
    raise ValueError("CURRENT_PYTHON_VERSION")
if str(Path(sys.executable).resolve()) != environment["python"]["binary"]["path"]:
    raise ValueError("CURRENT_PYTHON_PATH")
for row in expected:
    if identity(row["path"]) != {"bytes": row["bytes"], "sha256": row["sha256"]}:
        raise ValueError("CURRENT_ENVIRONMENT_IDENTITY")
free = os.statvfs(BASE).f_bavail * os.statvfs(BASE).f_frsize
if free < 134217728 or 0 not in os.sched_getaffinity(0):
    raise ValueError("CURRENT_LOCAL_RESOURCE_PRECONDITION")
rows, ast_rows = [], []
for path in sorted(BASE.rglob("*")):
    if path.is_symlink():
        raise ValueError("SOURCE_SYMLINK")
    if not path.is_file():
        continue
    rel = path.relative_to(BASE).as_posix()
    row = {"path": rel, **identity(path)}
    rows.append(row)
    if path.suffix == ".py":
        ast.parse(path.read_bytes(), filename=rel)
        ast_rows.append(rel)
if len(rows) > 128 or sum(r["bytes"] for r in rows) > 1048576:
    raise ValueError("STATIC_PACKAGE_BOUND")
freeze = save("SOURCE_FREEZE_V3.json", {
    "schema": "hepta.residual15.local-source-freeze.v3", "files": rows,
    "science_packet_blob": "419213b63e439cf95ffee4486fddf711d5de6447",
    "status": "SOURCE_ONLY_NO_QUALIFICATION_EXECUTION"})
run = {
    "schema": "hepta.residual15.local-run.v3",
    "request_id": "ndu-residual15-local-cohort2-ca8ebade3ce1-v1",
    "source_root": str(BASE / "source"), "actual_root": str(ACTUAL),
    "source_freeze": freeze,
    "maximum_scientific_executions_all_routes": 2,
    "prior_observed_scientific_executions": 1, "cohort": 2,
    "environment": {
        "python_executable": environment["python"]["binary"]["path"],
        "python_version": environment["python"]["version"],
        "numpy_version": environment["numpy"]["version"],
        "historical_import_observation_blob": "bb2cbd0a651fc27b31121544865e018b4d289679",
        "identity_files": expected},
    "limits": {"scientific_seconds": 60, "child_supervision_seconds": 70,
        "outer_seconds": 90, "outer_alarm_seconds": 84, "single_file_bytes": 2097152,
        "inclusive_original_bytes": 16777216, "files": 1024, "affinity": [0],
        "per_process_as_bytes": 2147483648,
        "aggregate_owned_cgroup_memory_verified": False,
        "aggregate_owned_cgroup_memory_bytes": None},
    "science_argv": [str(BASE / "source/qualify_residual_head.py"),
                     "--output", str(ACTUAL / "science")],
    "child_argv_prefix": [environment["python"]["binary"]["path"], "-B", "-I",
        str(BASE / "transport/science_child.py"), "--run", str(BASE / "RUN_V1.json"),
        "--run-sha256"],
    "qualification": {"cases": 15, "positive": 4, "refusals": 11,
                      "fit_entries": 14, "probability_entries": 5,
                      "source_paper_file_bound": 299, "natural_inputs": 0},
    "route_history": {
        "cloud_evaluate_blob": "0a549dfd438c2cc333d08728078df14e412e2980",
        "rog_numpy_failure_blob": "9bbd46980f58929b329b3cbb907bc6d1ae33f5d8",
        "previous_scientific_executions": 1,
        "cohort1_science_exit": 0, "cohort1_original_archive": "LOST_ON_ENVIRONMENT_RESET",
        "cohort1_root_review": "01cec14f5ac12fba22cda407427a8f007aea02c4",
        "cohort1_retained_root_observation": "dbe051566756a48d5945e7512345b18bd965829a",
        "cohort1_transfer_gap": "5c79e2b3de1354dfe303beb27837d82dbedc36ee",
        "local_v1_draft": "unfrozen draft lost on workspace reconnect; 0 executions"},
    "capture": {"launch_root": "/tmp/ndu-residual15-local-cohort2-launch-ca8ebade3ce1-v1",
        "archive_name": "RESIDUAL15_COHORT2_COMPLETE_ORIGINALS_V1.zip",
        "archive_max_bytes": 131072, "wire_max_bytes": 196608,
        "wire_base64_chunk_chars": 4096, "outer_seconds": 90,
        "source_static_bytes": 1048576, "whole_retained_and_wire_bytes": 20971520},
    "authorization_required": True}
run_pin = save("RUN_V1.json", run)
invocation = {
    "schema": "hepta.residual15.local-invocation.v1",
    "argv": [run["environment"]["python_executable"], "-B", "-I",
        str(BASE / "transport/CAPTURE_AND_RETURN.py"), "--run", str(BASE / "RUN_V1.json"),
        "--run-sha256", run_pin["sha256"], "--authorization",
        str(BASE / "EXECUTION_AUTHORIZATION_V1.json"), "--authorization-sha256",
        "ROOT_TO_FILL_EXACT_AUTHORIZATION_SHA256"],
    "cwd": str(BASE), "science_submit_count_at_freeze": 0,
    "outer_seconds": 90, "run": run_pin}
inv_pin = save("LOCAL_INVOCATION_V1.json", invocation)
report = {"schema": "hepta.residual15.local-build-receipt.v3",
          "passed": True, "source_freeze": freeze, "run": run_pin,
          "invocation": inv_pin, "files": rows, "ast_only": ast_rows,
          "fresh_environment_identity_files": len(expected), "free_bytes": free,
          "observed_affinity": sorted(os.sched_getaffinity(0)),
          "proc_self_cgroup": Path("/proc/self/cgroup").read_text(),
          "aggregate_owned_cgroup_memory_verified": False,
          "actual_root_exists": ACTUAL.exists(), "candidate_calls": 0,
          "reference_calls": 0, "numpy_imports_by_builder": 0,
          "elapsed_seconds": time.monotonic() - BEGAN}
receipt = save("BUILD_RECEIPT_V3.json", report)
print(json.dumps({"passed": True, "run": run_pin, "source_freeze": freeze,
                  "invocation": inv_pin, "receipt": receipt,
                  "candidate_calls": 0}), flush=True)
if time.monotonic() - BEGAN >= 20:
    raise TimeoutError("METADATA_BUILD_FINAL_DEADLINE")
signal.setitimer(signal.ITIMER_REAL, 0)
