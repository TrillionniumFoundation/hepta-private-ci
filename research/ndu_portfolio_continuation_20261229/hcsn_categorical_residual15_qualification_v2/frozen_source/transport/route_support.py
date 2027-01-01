"""Residual15 local route: byte identity, fixed limits and first-error-safe I/O."""
import json
import os
from pathlib import Path
import resource
import sys
import time
from actions_io import bounded_read, exact_path, identity, pin, put

BASE = Path(__file__).resolve().parent.parent
RUN_PATH = BASE / "RUN_V1.json"
ACTUAL = Path("/tmp/ndu-residual15-local-cohort2-actual-ca8ebade3ce1-v1")
THREAD_KEYS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
               "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")
AS_BYTES = 2147483648
FILE_BYTES = 2097152
TOTAL_BYTES = 16777216
HOST_RESERVE = 4194304
FINAL_RESERVE = 262144


def require(value, code):
    if not value:
        raise ValueError(code)


def json_file(path):
    return json.loads(bounded_read(path))


def check_clock(started_ns, maximum, expired=False):
    require(not expired and (time.monotonic_ns() - started_ns) < maximum * 1000000000,
            "LOCAL_OUTER_DEADLINE")


def load_run(path, expected):
    require(Path(path) == RUN_PATH, "EXACT_RUN_PATH")
    raw = bounded_read(path)
    require(pin(raw)["sha256"] == expected, "RUN_SHA256")
    run = json.loads(raw)
    require(run["schema"] == "hepta.residual15.local-run.v3", "RUN_SCHEMA")
    require(run["request_id"] == "ndu-residual15-local-cohort2-ca8ebade3ce1-v1", "REQUEST")
    require(run["actual_root"] == str(ACTUAL), "EXACT_ACTUAL_ROOT")
    require(run["source_root"] == str(BASE / "source"), "EXACT_SOURCE_ROOT")
    require(run["limits"] == {
        "scientific_seconds": 60, "child_supervision_seconds": 70,
        "outer_seconds": 90, "outer_alarm_seconds": 84,
        "single_file_bytes": FILE_BYTES, "inclusive_original_bytes": TOTAL_BYTES,
        "files": 1024, "affinity": [0], "per_process_as_bytes": AS_BYTES,
        "aggregate_owned_cgroup_memory_verified": False,
        "aggregate_owned_cgroup_memory_bytes": None}, "EXACT_LIMITS")
    require(run["maximum_scientific_executions_all_routes"] == 2
            and run["prior_observed_scientific_executions"] == 1
            and run["cohort"] == 2, "SINGLE_SCIENCE")
    require(run["science_argv"] == [
        str(BASE / "source" / "qualify_residual_head.py"),
        "--output", str(ACTUAL / "science")], "EXACT_SCIENCE_ARGV")
    require(run["child_argv_prefix"] == [run["environment"]["python_executable"],
        "-B", "-I", str(BASE / "transport" / "science_child.py"),
        "--run", str(RUN_PATH), "--run-sha256"], "EXACT_CHILD_ARGV_PREFIX")
    run["_admitted_sha256"] = expected
    return run


def enforce():
    os.umask(0o077)
    allowed = os.sched_getaffinity(0)
    require(0 in allowed, "PINNED_CPU_AVAILABLE")
    os.sched_setaffinity(0, {0})
    resource.setrlimit(resource.RLIMIT_AS, (AS_BYTES, AS_BYTES))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_BYTES, FILE_BYTES))
    for key in THREAD_KEYS:
        os.environ[key] = "1"
    require(sorted(os.sched_getaffinity(0)) == [0], "AFFINITY_READBACK")
    require(resource.getrlimit(resource.RLIMIT_AS) == (AS_BYTES, AS_BYTES),
            "AS_READBACK")
    require(resource.getrlimit(resource.RLIMIT_FSIZE) == (FILE_BYTES, FILE_BYTES),
            "FSIZE_READBACK")


def resources():
    return {"pid": os.getpid(), "parent_pid": os.getppid(),
            "affinity": sorted(os.sched_getaffinity(0)),
            "per_process_rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
            "per_file_rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "thread_environment": {k: os.environ.get(k) for k in THREAD_KEYS},
            "proc_self_cgroup": bounded_read("/proc/self/cgroup", 65536).decode(),
            "proc_self_status": bounded_read("/proc/self/status", 65536).decode(),
            "aggregate_owned_cgroup_memory_verified": False,
            "aggregate_owned_cgroup_memory_bytes": None}


def source_snapshot(run):
    require(identity(RUN_PATH)["sha256"] == run["_admitted_sha256"], "RUN_UNCHANGED")
    freeze_path = BASE / "SOURCE_FREEZE_V3.json"
    require(identity(freeze_path) == run["source_freeze"], "SOURCE_FREEZE_IDENTITY")
    freeze = json_file(freeze_path)
    rows = freeze["files"]
    require(0 < len(rows) <= 128 and len({r["path"] for r in rows}) == len(rows),
            "SOURCE_ROWS")
    observed = []
    for row in rows:
        path = exact_path(BASE, row["path"])
        actual = identity(path)
        require(actual == {"bytes": row["bytes"], "sha256": row["sha256"]},
                "SOURCE_FILE_IDENTITY")
        observed.append({"path": row["path"], **actual})
    return {"files": observed, "source_freeze": identity(freeze_path)}


def environment_snapshot(run):
    expected = run["environment"]
    require(sys.version == expected["python_version"], "PYTHON_VERSION")
    require(str(Path(sys.executable).resolve()) == expected["python_executable"],
            "PYTHON_BINARY_PATH")
    rows = expected["identity_files"]
    require(len(rows) <= 64 and sum(r["bytes"] for r in rows) <= 268435456,
            "ENVIRONMENT_IDENTITY_BOUND")
    observed = []
    for row in rows:
        path = Path(row["path"])
        require(path.is_absolute() and not path.is_symlink(), "ENVIRONMENT_REAL_FILE")
        actual = identity(path, 134217728)
        require(actual == {"bytes": row["bytes"], "sha256": row["sha256"]},
                "ENVIRONMENT_FILE_IDENTITY")
        observed.append({"path": str(path), **actual})
    return {"python_version": sys.version, "python_executable": str(Path(sys.executable).resolve()),
            "identity_files": observed, "resources": resources(),
            "numpy_version_from_frozen_metadata": expected["numpy_version"],
            "numpy_import_or_fit_performed_by_this_snapshot": False}


def fresh_root():
    for path in (ACTUAL.parent, *ACTUAL.parent.parents):
        require(not path.is_symlink(), "ACTUAL_PARENT_SYMLINK")
    require(os.statvfs(ACTUAL.parent).f_bavail * os.statvfs(ACTUAL.parent).f_frsize
            >= 134217728, "LOCAL_FREE_SPACE_128M")
    ACTUAL.mkdir(mode=0o700, exist_ok=False)
    require(ACTUAL.stat().st_uid == os.getuid(), "ACTUAL_OWNER")
    return ACTUAL
