"""One owned child, fixed limits, old reviewed cleanup bytes; no graph import."""
from pathlib import Path
import hashlib
import os
import resource
import subprocess
import sys
import time

CLEANUP_SHA = "68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2"

def load_cleanup(base):
    path = base / "wire_process_cleanup_v2.py"
    with path.open("rb") as stream:
        raw = stream.read(5293)
    if len(raw) != 5292 or hashlib.sha256(raw).hexdigest() != CLEANUP_SHA:
        raise ValueError("reviewed cleanup identity")
    scope = {"__name__": "hcsn_frozen_owned_child_cleanup", "__file__": str(path)}
    exec(compile(raw, str(path), "exec"), scope)
    return scope

def run_once(command, cwd, output, profile, progress):
    if type(progress) is not dict or progress:
        raise ValueError("fresh owned-process progress")
    if profile not in (
        {"wall_seconds": 60, "cpu_soft_seconds": 30, "cpu_hard_seconds": 31,
         "address_space_bytes": 536870912, "file_bytes": 8388608},
        {"wall_seconds": 240, "cpu_soft_seconds": 210, "cpu_hard_seconds": 211,
         "address_space_bytes": 536870912, "file_bytes": 8388608}):
        raise ValueError("one of two frozen process profiles")
    cleanup = load_cleanup(Path(__file__).resolve().parent)
    progress.update(schema="hepta.hcsn.async.owned-process.v1", profile=profile,
        process_start_attempted=0, process_started=0, child_terminal_received=False,
        terminal_unknown=False, wall_budget_exhausted=False, errors=[],
        descendants_authorized=0, scientific_retry_performed=False)
    process = None
    started = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)

    def limits():
        available = os.sched_getaffinity(0)
        os.sched_setaffinity(0, {min(available)})
        resource.setrlimit(resource.RLIMIT_CPU,
                           (profile["cpu_soft_seconds"], profile["cpu_hard_seconds"]))
        resource.setrlimit(resource.RLIMIT_AS, (profile["address_space_bytes"],) * 2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (profile["file_bytes"],) * 2)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    try:
        environment = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
            "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1"}
        with (output / "CHILD_STDOUT.txt").open("xb") as out, (output / "CHILD_STDERR.txt").open("xb") as err:
            progress["process_start_attempted"] += 1
            process = subprocess.Popen(command, cwd=cwd, env=environment, stdin=subprocess.DEVNULL,
                stdout=out, stderr=err, start_new_session=True, preexec_fn=limits)
            progress["process_started"] += 1
            progress["owned_child_pid"] = process.pid
            deadline = started + profile["wall_seconds"]
            while time.monotonic() < deadline:
                waited = os.wait4(process.pid, os.WNOHANG)
                if cleanup["observe_terminal"](process, progress, waited, "normal_wait"):
                    break
                time.sleep(min(0.02, max(0.0, deadline - time.monotonic())))
            if not progress["child_terminal_received"]:
                progress["wall_budget_exhausted"] = True
    except BaseException as error:
        progress["errors"].append({"stage": "owned_child", "error_type": type(error).__name__,
                                   "error": str(error)})
    finally:
        cleanup["cleanup_child"](process, progress)
        cleanup["finalize_cost"](process, progress, before,
            resource.getrusage(resource.RUSAGE_CHILDREN), time.monotonic() - started)
    progress["known_successful_exit"] = bool(
        progress["child_terminal_received"] and progress.get("child_exit_code") == 0 and
        not progress["wall_budget_exhausted"] and not progress["errors"] and
        not progress.get("cleanup_errors"))
    return progress

