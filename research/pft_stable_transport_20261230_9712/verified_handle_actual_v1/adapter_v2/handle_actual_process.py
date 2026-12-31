"""Shared bounded process launcher; unchanged cleanup bytes, one start, no retries."""
from pathlib import Path
import os
import resource
import subprocess
import sys
import time
from handle_actual_common import require, read_bytes, digest

BASE = Path(__file__).resolve().parent
CLEANUP = BASE / "qualified_wrapper" / "wire_process_cleanup_v2.py"
CLEANUP_SHA = "68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2"
ACTUAL_LIMITS = {"address_space_bytes": 536870912, "cpu_soft_seconds": 180,
    "cpu_hard_seconds": 181, "wall_seconds": 180.0, "file_bytes": 8388608, "nice_increment": 15}
QUALIFICATION_LIMITS = {"address_space_bytes": 536870912, "cpu_soft_seconds": 30,
    "cpu_hard_seconds": 31, "wall_seconds": 60.0, "file_bytes": 8388608, "nice_increment": 15}
CLI_LIMITS = {"address_space_bytes": 536870912, "cpu_soft_seconds": 5,
    "cpu_hard_seconds": 6, "wall_seconds": 5.0, "file_bytes": 8388608, "nice_increment": 0}


def load_cleanup(result):
    raw = read_bytes(CLEANUP, 65536, result, "unchanged_cleanup_helper")
    require(digest(raw) == CLEANUP_SHA, "unchanged cleanup helper identity")
    namespace = {"__name__": "verified_handle_actual_owned_child_cleanup",
                 "__file__": str(CLEANUP)}
    exec(compile(raw, str(CLEANUP), "exec"), namespace)
    return namespace


def child_once(command, directory, prefix, limits, cleanup, row):
    require(type(row) is dict and not row, "empty caller-owned child trace")
    require(limits in (ACTUAL_LIMITS, QUALIFICATION_LIMITS, CLI_LIMITS), "fixed resource profile")
    row.update(process_start_attempted=0, process_started=0, child_terminal_received=False,
        normal_terminal_received=False, child_exit_code=None, wall_timed_out=False,
        errors=[], wait4_attempted=0, wait4_returned=0, limits=dict(limits))
    process = None
    start = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = None

    def constrain():
        os.sched_setaffinity(0, {cpu})
        resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"],) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (limits["cpu_soft_seconds"], limits["cpu_hard_seconds"]))
        resource.setrlimit(resource.RLIMIT_FSIZE, (limits["file_bytes"],) * 2)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.nice(limits["nice_increment"])

    env = {k: v for k, v in os.environ.items() if k in ("PATH", "LANG", "LC_ALL", "TMPDIR")}
    env.update(PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    try:
        cpu = min(os.sched_getaffinity(0))
        row["cpu_affinity"] = [cpu]
        stdout_path, stderr_path = directory / (prefix + ".stdout"), directory / (prefix + ".stderr")
        with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
            row["process_start_attempted"] = 1
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                cwd=BASE, env=env, start_new_session=True, preexec_fn=constrain)
            row["process_started"] = 1
            row["pid"] = process.pid
            deadline = time.monotonic() + limits["wall_seconds"]
            while time.monotonic() < deadline and row["wait4_attempted"] < 10000:
                row["wait4_attempted"] += 1
                waited = os.wait4(process.pid, os.WNOHANG)
                row["wait4_returned"] += 1
                if cleanup["observe_terminal"](process, row, waited, "normal_loop"):
                    row["normal_terminal_received"] = True
                    break
                time.sleep(0.02)
            if not row["normal_terminal_received"]:
                row["wall_timed_out"] = True
    except BaseException as error:
        row["errors"].append({"error_type": type(error).__name__, "error": str(error)})
    finally:
        cleanup["cleanup_child"](process, row)
        cleanup["finalize_cost"](process, row, before,
            resource.getrusage(resource.RUSAGE_CHILDREN), time.monotonic() - start)
    row["normal_success"] = bool(row["normal_terminal_received"] and
        row["child_exit_code"] == 0 and not row["wall_timed_out"] and
        not row["errors"] and row["cleanup_completed"])
    return row

