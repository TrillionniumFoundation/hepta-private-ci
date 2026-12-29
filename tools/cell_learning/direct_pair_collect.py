"""Owned group-leader collector for one direct-pair command.

The controller starts this file in a fresh session. After a real wait4 result
this leader stays alive until the controller kills the owned group and reaps it.
The PID/PGID is therefore never released before cleanup is requested. Group
cleanup is distinct from the command's already retained execution status.
"""
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def publish(path, data):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def observed_deadline_breach(wall_ns, budget_ns):
    """The observed owned-wall boundary is inclusive; this says nothing about kill."""
    if (type(wall_ns) is not int or wall_ns < 0 or type(budget_ns) is not int
            or not 0 < budget_ns <= 30_000_000_000):
        raise ValueError("bounded original wall interval and frozen budget required")
    return wall_ns >= budget_ns


def file_identity(path):
    raw = path.read_bytes()
    return {"sha256": sha256(raw).hexdigest(), "bytes": len(raw)}


def main():
    directory = Path(sys.argv[1])
    configuration = json.loads((directory / "collector-request.json").read_bytes())
    assert configuration["schema"] == "hepta-direct-owned-command-v1"
    budget = configuration["wall_budget_ns"]
    limit = configuration["output_limit"]
    assert type(budget) is int and 0 < budget <= 30_000_000_000
    assert type(limit) is int and 0 < limit <= 1024 * 1024
    command = configuration["command"]
    assert type(command) is list and command and all(type(arg) is str for arg in command)
    assert os.getpid() == os.getpgrp()
    before_wall = time.monotonic_ns()
    child, pid, status, usage, kill_requested, error = None, None, None, None, False, None
    started = time.monotonic_ns()

    def limits():
        resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    with (directory / "input.bin").open("rb") as source, \
            (directory / "stdout.bin").open("xb") as stdout, \
            (directory / "stderr.bin").open("xb") as stderr:
        try:
            child = subprocess.Popen(command, stdin=source, stdout=stdout, stderr=stderr,
                                     cwd=configuration["cwd"], env=configuration["env"],
                                     preexec_fn=limits, close_fds=True)
            publish(directory / "child-started.json", canonical({
                "collector_pid": os.getpid(), "child_pid": child.pid,
                "owned_pgid": os.getpgrp(), "started_monotonic_ns": started,
            }) + b"\n")
            while True:
                pid, status, usage = os.wait4(child.pid, os.WNOHANG)
                if pid:
                    break
                if observed_deadline_breach(time.monotonic_ns() - started, budget):
                    kill_requested = True
                    os.kill(child.pid, signal.SIGKILL)
                    pid, status, usage = os.wait4(child.pid, 0)
                    break
                time.sleep(0.002)
            child.returncode = os.waitstatus_to_exitcode(status)
        except BaseException as failure:
            error = {"type": type(failure).__name__, "message": str(failure)[:2048]}
            if child is not None and child.returncode is None:
                try:
                    kill_requested = True
                    os.kill(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                pid, status, usage = os.wait4(child.pid, 0)
                child.returncode = os.waitstatus_to_exitcode(status)
        finally:
            ended = time.monotonic_ns()
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
    # A late already-exited child can be observed by wait4 before the loop
    # checks its budget. Final measured wall governs the deadline in every case.
    # It includes the existing polling/return-handling interval, not OS exit time.
    wall_ns = ended - started
    timeout = observed_deadline_breach(wall_ns, budget)
    complete = child is not None and pid == child.pid and usage is not None and status is not None
    cpu = None
    raw_usage = None
    if complete:
        user, system = Fraction.from_float(usage.ru_utime), Fraction.from_float(usage.ru_stime)
        reported_ns = (user + system) * 1_000_000_000
        cpu = -(-reported_ns.numerator // reported_ns.denominator)
        raw_usage = {
            "user_reported_ratio": [str(user.numerator), str(user.denominator)],
            "system_reported_ratio": [str(system.numerator), str(system.denominator)],
            "maxrss_native": usage.ru_maxrss, "inblock": usage.ru_inblock, "oublock": usage.ru_oublock,
        }
    result = {
        "schema": "hepta-direct-owned-wait4-v2", "collector_pid": os.getpid(),
        "owned_pgid": os.getpgrp(), "child_pid": None if child is None else child.pid,
        "wait4_pid": pid, "wait4_status": status,
        "exit_code": None if child is None else child.returncode,
        "timed_out": timeout, "kill_requested": kill_requested, "launch_or_wait_error": error,
        "scope_complete": complete, "wall_ns": wall_ns,
        "reported_owned_cpu_ns": cpu, "raw_rusage": raw_usage,
        "cpu_measurement": "ceil-nanoseconds-from-original-wait4-reported-f64-ratios",
        "wall_measurement": "monotonic-before-Popen-to-wait4-return-including-poll-delay",
        "input": file_identity(directory / "input.bin"),
        "stdout": file_identity(directory / "stdout.bin"),
        "stderr": file_identity(directory / "stderr.bin"),
        "collector_request": file_identity(directory / "collector-request.json"),
        "collector_before_wall_ns": before_wall, "started_wall_ns": started, "ended_wall_ns": ended,
        "persistence_cost_included": False, "collector_cpu_included": False,
        "full_lifecycle_net_utility_established": False,
    }
    raw = canonical(result)
    publish(directory / "wait4.json", raw)
    publish(directory / "wait4.complete", sha256(raw).hexdigest().encode("ascii"))
    while True:
        signal.pause()


if __name__ == "__main__":
    main()
