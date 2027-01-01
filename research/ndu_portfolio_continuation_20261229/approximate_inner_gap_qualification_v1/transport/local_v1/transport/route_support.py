"""Gap22 one-shot local route; the original scientific Phase owns its child alarm."""
import json
import os
from pathlib import Path
import resource
import sys
import time
from actions_io import bounded_read, exact_path, identity, pin, put

BASE = Path(__file__).resolve().parent.parent
RUN_PATH = BASE / "RUN_V1.json"
ACTUAL = Path("/tmp/ndu-gap22-local-actual-ca8ebade3ce1-v1")
HOST = Path("/tmp/ndu-gap22-local-launch-ca8ebade3ce1-v1")
REQUEST = "ndu-gap22-local-ca8ebade3ce1-v1"
AS_BYTES = 536870912
OUTER_AS_BYTES = 1073741824
SCIENCE_FILE_BYTES = 4194304
OUTER_FILE_BYTES = 167772160
ACTUAL_BYTES = 146800640
SCIENCE_BYTES = 134217728
ORIGINAL_SCIENCE_FREEZE_SHA256 = "11af101ec6f957a94d80c11f8e9ca8894e6cb5a670b73206bf41979df50548a2"
THREAD_KEYS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
               "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")
LIMITS = {
    "science_seconds": 180, "science_cleanup_absolute_seconds": 210,
    "supervisor_seconds": 215, "driver_alarm_seconds": 225,
    "capture_outer_seconds": 240, "affinity": [0],
    "per_process_as_bytes": AS_BYTES, "outer_per_process_as_bytes": OUTER_AS_BYTES,
    "per_process_cpu_seconds": 210, "outer_per_process_cpu_seconds": 240,
    "science_fsize_bytes": SCIENCE_FILE_BYTES,
    "outer_fsize_bytes": OUTER_FILE_BYTES,
    "science_bytes": SCIENCE_BYTES, "science_files": 256,
    "actual_bytes": ACTUAL_BYTES, "actual_files": 224,
    "host_stream_bytes_each": 1048576, "source_bytes": 2097152,
    "archive_payload_bytes": 155189248, "archive_bytes": 167772160,
    "archive_members": 320, "whole_worker_bytes": 335544320,
    "minimum_free_bytes": 536870912,
    "aggregate_owned_cgroup_memory_verified": False,
    "aggregate_owned_cgroup_memory_bytes": None}


def require(value, code):
    if not value:
        raise ValueError(code)


def json_file(path, limit=4194304):
    return json.loads(bounded_read(path, limit),
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError("JSON_NONFINITE")))


def check_clock(started_ns, maximum, expired=False):
    require(not expired and time.monotonic_ns() - started_ns < maximum * 1000000000,
            "GAP22_OUTER_DEADLINE")


def load_run(path, expected):
    require(Path(path) == RUN_PATH, "EXACT_RUN_PATH")
    require(identity(path)["sha256"] == expected, "RUN_SHA256")
    run = json_file(path)
    require(run["schema"] == "hepta.gap22.local-run.v1", "RUN_SCHEMA")
    require(run["request_id"] == REQUEST, "EXACT_REQUEST")
    require(run["actual_root"] == str(ACTUAL) and run["launch_root"] == str(HOST),
            "EXACT_FRESH_ROOTS")
    require(run["source_root"] == str(BASE / "science"), "EXACT_SOURCE_ROOT")
    require(run["limits"] == LIMITS, "EXACT_LIMITS")
    require(run["science_freeze"]["sha256"] == ORIGINAL_SCIENCE_FREEZE_SHA256,
            "EXACT_SCIENCE_FREEZE")
    require(run["maximum_scientific_executions_all_routes"] == 1
            and run["prior_scientific_executions"] == 0, "SINGLE_SCIENCE")
    require(run["science_argv"] == [str(BASE / "science/RUN_QUALIFICATION.py"),
        "--source-root", str(BASE / "science"), "--output", str(ACTUAL / "science"),
        "--freeze-sha256", ORIGINAL_SCIENCE_FREEZE_SHA256],
        "EXACT_SCIENCE_ARGV")
    require(run["child_argv_prefix"] == [run["environment"]["python_executable"],
        "-B", "-I", str(BASE / "transport/science_child.py"),
        "--run", str(RUN_PATH), "--run-sha256"], "EXACT_CHILD_ARGV")
    run["_admitted_sha256"] = expected
    return run


def enforce(science=False):
    os.umask(0o077)
    require(0 in os.sched_getaffinity(0), "PINNED_CPU_AVAILABLE")
    os.sched_setaffinity(0, {0})
    fsize = SCIENCE_FILE_BYTES if science else OUTER_FILE_BYTES
    as_bound = AS_BYTES if science else OUTER_AS_BYTES
    cpu_seconds = 210 if science else 240
    resource.setrlimit(resource.RLIMIT_AS, (as_bound, as_bound))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
    resource.setrlimit(resource.RLIMIT_FSIZE, (fsize, fsize))
    for key in THREAD_KEYS:
        os.environ[key] = "1"
    require(sorted(os.sched_getaffinity(0)) == [0], "AFFINITY_READBACK")
    require(resource.getrlimit(resource.RLIMIT_AS) == (as_bound, as_bound), "AS_READBACK")
    require(resource.getrlimit(resource.RLIMIT_CPU) == (cpu_seconds, cpu_seconds), "CPU_READBACK")
    require(resource.getrlimit(resource.RLIMIT_FSIZE) == (fsize, fsize), "FSIZE_READBACK")


def resources():
    return {"pid": os.getpid(), "parent_pid": os.getppid(),
        "affinity": sorted(os.sched_getaffinity(0)),
        "per_process_rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
        "per_process_rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "per_file_rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "proc_self_cgroup": bounded_read("/proc/self/cgroup", 65536).decode(),
        "proc_self_status": bounded_read("/proc/self/status", 65536).decode(),
        "aggregate_owned_cgroup_memory_verified": False,
        "aggregate_owned_cgroup_memory_bytes": None}


def source_snapshot(run):
    require(identity(RUN_PATH)["sha256"] == run["_admitted_sha256"], "RUN_UNCHANGED")
    freeze_path = BASE / "SOURCE_FREEZE_V1.json"
    require(identity(freeze_path) == run["source_freeze"], "OUTER_SOURCE_FREEZE")
    freeze = json_file(freeze_path)
    rows = freeze["files"]
    require(0 < len(rows) <= 87 and len({r["path"] for r in rows}) == len(rows),
            "OUTER_SOURCE_ROWS")
    observed = []
    for row in rows:
        actual = identity(exact_path(BASE, row["path"]))
        require(actual == {"bytes": row["bytes"], "sha256": row["sha256"]},
                "OUTER_SOURCE_IDENTITY")
        observed.append({"path": row["path"], **actual})
    require(identity(BASE / "science/SOURCE_FREEZE_V1.json") == run["science_freeze"],
            "ORIGINAL_SCIENTIFIC_FREEZE")
    return {"files": observed, "source_freeze": identity(freeze_path)}


def environment_snapshot(run):
    expected = run["environment"]
    require(sys.version == expected["python_version"], "PYTHON_VERSION")
    require(str(Path(sys.executable).resolve()) == expected["python_executable"],
            "PYTHON_BINARY_PATH")
    rows = expected["identity_files"]
    require(len(rows) <= 64 and sum(r["bytes"] for r in rows) <= 134217728,
            "ENVIRONMENT_BYTE_BOUND")
    observed = []
    for row in rows:
        path = Path(row["path"])
        require(path.is_absolute() and not path.is_symlink(), "ENVIRONMENT_REAL_FILE")
        actual = identity(path, 67108864)
        require(actual == {"bytes": row["bytes"], "sha256": row["sha256"]},
                "ENVIRONMENT_IDENTITY")
        observed.append({"path": str(path), **actual})
    return {"python_version": sys.version, "python_executable": str(Path(sys.executable).resolve()),
            "identity_files": observed, "resources": resources(),
            "scientific_imports_by_snapshot": 0}


def fresh_root(root):
    for path in (root.parent, *root.parent.parents):
        require(not path.is_symlink(), "FRESH_PARENT_SYMLINK")
    stat = os.statvfs(root.parent)
    require(stat.f_bavail * stat.f_frsize >= LIMITS["minimum_free_bytes"],
            "FREE_SPACE_512_MIB")
    root.mkdir(mode=0o700, exist_ok=False)
    require(root.stat().st_uid == os.getuid(), "OWNED_FRESH_ROOT")
    return root
