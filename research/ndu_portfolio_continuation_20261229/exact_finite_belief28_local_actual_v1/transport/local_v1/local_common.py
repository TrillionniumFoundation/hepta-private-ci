"""Local-only binding checks; no candidate imports or scientific work."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys

from actions_guard import match, read, source_snapshot

REQUEST = "ndu-exact-belief28-actual-local-ca8ebade3ce1-v1"
CAPS = {"cpu_affinity": 1, "as_bytes": 268435456, "file_bytes": 2097152,
        "output_files": 128, "output_bytes": 33554432,
        "internal_seconds": 60, "tree_seconds": 90, "outer_seconds": 120}
ACTIVE = {"actions_guard.py", "actions_driver.py", "actions_io.py", "actions_child.py",
          "actions_metadata.py", "completion_supervisor.py",
          "local_common.py", "local_guard.py", "local_driver.py", "local_outer.py"}


def absolute(path, exists=True):
    value = Path(path)
    if not value.is_absolute() or any(p.is_symlink() for p in (value, *value.parents)):
        raise ValueError("ABSOLUTE_UNLINKED_PATH")
    if value.resolve(strict=exists) != value:
        raise ValueError("CANONICAL_ABSOLUTE_PATH")
    return value


def arguments(child=False):
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--run-sha256", required=True)
    parser.add_argument("--authorization", required=True)
    parser.add_argument("--authorization-sha256", required=True)
    if child:
        parser.add_argument("--started", required=True, type=float)
    return parser.parse_args()


def load_binding(args):
    raw = read(absolute(args.run), 131072)
    if hashlib.sha256(raw).hexdigest() != args.run_sha256:
        raise ValueError("LOCAL_RUN_SHA256")
    run = json.loads(raw)
    if (run.get("schema") != "hepta.belief28.local-run.v1"
            or run.get("request_id") != REQUEST or run.get("caps") != CAPS
            or run.get("source_gate_status") != "ROOT_ACCEPTED"
            or run.get("execution_route") != "local_executor"
            or run.get("maximum_scientific_executions") != 1
            or run.get("actions_activation") is not False):
        raise ValueError("LOCAL_RUN_CONTRACT")
    gate_raw = read(absolute(args.authorization), 65536)
    if hashlib.sha256(gate_raw).hexdigest() != args.authorization_sha256:
        raise ValueError("LOCAL_AUTHORIZATION_SHA256")
    gate = json.loads(gate_raw)
    if (gate.get("schema") != "hepta.belief28.local-execution-authorization.v1"
            or gate.get("authorized") is not True
            or gate.get("request_id") != REQUEST
            or gate.get("run") != {"bytes": len(raw), "sha256": args.run_sha256}
            or gate.get("maximum_scientific_executions") != 1
            or gate.get("caps") != CAPS):
        raise ValueError("EXACT_ROOT_AUTHORIZATION_REQUIRED")
    here = Path(__file__).resolve(strict=True).parent
    if absolute(run["transport_root"]) != here or Path.cwd().resolve(strict=True) != here:
        raise ValueError("LOCAL_TRANSPORT_CWD")
    if not 1 <= len(run["prerequisite_files"]) <= 16:
        raise ValueError("PREREQUISITE_COUNT")
    prerequisites, total = [], 0
    for row in run["prerequisite_files"]:
        body = read(absolute(row["path"]))
        match(body, row)
        total += len(body)
        prerequisites.append({"path": row["path"], "bytes": len(body),
                              "sha256": hashlib.sha256(body).hexdigest()})
    if total > 4194304:
        raise ValueError("PREREQUISITE_BYTES")
    admission = {"route": "local_executor", "request_id": REQUEST,
                 "authorization": {"bytes": len(gate_raw),
                                   "sha256": args.authorization_sha256},
                 "run": {"bytes": len(raw), "sha256": args.run_sha256},
                 "maximum_scientific_executions": 1,
                 "actions_activated": False, "prerequisite_files": prerequisites}
    return run, admission


def resources(run):
    if (sys.platform != "linux" or platform.python_version() != "3.12.16"
            or not sys.flags.isolated or not sys.flags.dont_write_bytecode):
        raise ValueError("LOCAL_PYTHON_FLAGS_VERSION")
    expected = run["python_binary"]
    executable = Path(sys.executable).resolve(strict=True)
    if str(executable) != expected["path"]:
        raise ValueError("LOCAL_PYTHON_PATH")
    match(read(executable, 16777216), expected)
    timeout = run["external_timeout_binary"]
    match(read(absolute(timeout["path"])), timeout)
    cpus = sorted(os.sched_getaffinity(0))
    selected = run["selected_cpu"]
    if type(selected) is not int or selected not in cpus:
        raise ValueError("LOCAL_CPU_ADMISSION")
    os.sched_setaffinity(0, {selected})
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2097152, 2097152))
    resource.setrlimit(resource.RLIMIT_CPU, (110, 115))
    if (sorted(os.sched_getaffinity(0)) != [selected]
            or resource.getrlimit(resource.RLIMIT_AS) != (268435456, 268435456)
            or resource.getrlimit(resource.RLIMIT_FSIZE) != (2097152, 2097152)):
        raise ValueError("LOCAL_RESOURCE_READBACK")
    return {"python": platform.python_version(), "executable": str(executable),
            "affinity": [selected],
            "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
            "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "aggregate_cgroup_memory_verified": False,
            "aggregate_cgroup_memory_bytes": None}


def transport_snapshot(run, parse=False):
    if set(run["transport_files"]) != ACTIVE:
        raise ValueError("LOCAL_EXACT_TRANSPORT_SET")
    here = Path(__file__).resolve(strict=True).parent
    rows = {}
    for name, expected in sorted(run["transport_files"].items()):
        raw = read(absolute(str(here / name)))
        match(raw, expected)
        if parse:
            ast.parse(raw, filename=name)
        rows[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    return rows
