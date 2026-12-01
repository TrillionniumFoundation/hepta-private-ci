"""Derived public-model GPU worker owner; ordinary bounded evaluation only.

This profile deliberately requires unlimited inherited virtual address space
for CUDA and allows the pinned 988 MB public safetensors input file. It is not
the earlier 2 GiB-address-space/32 MiB-file qualification and does not exercise
private runtime interruption or recovery.
"""
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import resource
import select
import signal
import subprocess
import sys
import time
import traceback
import zipfile


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def child_snapshot():
    """None means live children may remain. Only ECHILD establishes emptiness."""
    try:
        result = os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        return ("LIVE_OR_NOT_WAITABLE", None) if result is None else ("WAITABLE", result.si_pid)
    except ChildProcessError as error:
        if error.errno != errno.ECHILD:
            raise
        return "ECHILD", None


def inventory(directory):
    files = sorted(x for x in Path(directory).rglob("*") if x.is_file())
    if (len(files) > 330 or any(x.is_symlink() or x.stat().st_size > 32 << 20 for x in files)
            or sum(x.stat().st_size for x in files) > 32 << 20):
        raise ValueError("bounded owned output closure")
    return files


def supervise(argv, directory, wall_seconds, child_cpu=(600, 601), cleanup_seconds=5):
    """Caller supplies a reviewed no-spawn science program, never a general sandbox."""
    started = time.monotonic()
    if child_snapshot()[0] != "ECHILD":
        raise RuntimeError("fresh owner already has children")
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "PR_SET_CHILD_SUBREAPER")
    actual = ctypes.c_int()
    if libc.prctl(37, ctypes.byref(actual), 0, 0, 0) != 0 or actual.value != 1:
        raise RuntimeError("subreaper acknowledgement missing")
    hard = resource.getrlimit(resource.RLIMIT_CPU)[1]
    if hard != resource.RLIM_INFINITY and hard < child_cpu[1]:
        raise ValueError("inherited CPU hard limit cannot establish child contract")
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    logs = [None, None]; process = None; pidfd = None
    reaped = False; empty = False; timed_out = False; live_seen = False
    waited = 0.; rows = []; errors = []; child_exit = None; child_signal = None
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1",
               OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")

    def limits():
        resource.setrlimit(resource.RLIMIT_CPU, child_cpu)
        if resource.getrlimit(resource.RLIMIT_AS) != (resource.RLIM_INFINITY, resource.RLIM_INFINITY):
            raise ValueError("public CUDA profile requires unlimited inherited virtual address space")
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})

    def collect(pid, leader=False):
        nonlocal waited, reaped, child_exit, child_signal
        observed, status, usage = os.wait4(pid, 0)
        if observed != pid:
            raise RuntimeError("wait4 identity mismatch")
        cpu = usage.ru_utime + usage.ru_stime; waited += cpu
        rows.append(dict(pid=pid, leader=leader, status=status, cpu_seconds=cpu))
        if leader:
            reaped = True
            child_exit = os.WEXITSTATUS(status) if os.WIFEXITED(status) else None
            child_signal = os.WTERMSIG(status) if os.WIFSIGNALED(status) else None
            process.returncode = child_exit if child_signal is None else -child_signal

    try:
        logs = [(directory / name).open("xb") for name in ("STDOUT.log", "STDERR.log")]
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=logs[0], stderr=logs[1],
            env=env, start_new_session=True, close_fds=True, preexec_fn=limits)
        pidfd = os.pidfd_open(process.pid, 0)
        while not select.select([pidfd], [], [], .02)[0]:
            if time.monotonic() - started >= wall_seconds:
                timed_out = True
                signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                break
        if select.select([pidfd], [], [], cleanup_seconds)[0]:
            collect(process.pid, True)
        else:
            raise TimeoutError("owned leader death not acknowledged")
        until = time.monotonic() + cleanup_seconds
        while True:
            state, pid = child_snapshot()
            if state == "ECHILD":
                empty = True; break
            if state == "WAITABLE":
                collect(pid); continue
            live_seen = True
            if time.monotonic() >= until:
                break
            time.sleep(.01)
    except BaseException:
        errors.append(traceback.format_exc())
        if process is not None and not reaped and pidfd is not None:
            try:
                signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                if select.select([pidfd], [], [], cleanup_seconds)[0]:
                    collect(process.pid, True)
            except BaseException:
                errors.append(traceback.format_exc())
        try:
            empty = child_snapshot()[0] == "ECHILD"
        except BaseException:
            errors.append(traceback.format_exc())
    finally:
        for stream in logs:
            if stream is not None:
                try:
                    stream.flush(); os.fsync(stream.fileno()); stream.close()
                except BaseException:
                    errors.append(traceback.format_exc())
        if pidfd is not None:
            try:
                os.close(pidfd)
            except BaseException:
                errors.append(traceback.format_exc())
    complete = reaped and empty
    result = dict(schema="hepta-single-science-owner-process-v1", child_reaped=reaped,
        all_children_absent_echild=empty, live_child_observed=live_seen,
        unexpected_descendants=len(rows) > 1 or live_seen, waited=rows,
        waited_cpu_prefix_seconds=waited, scientific_cpu_seconds=waited if complete else None,
        scientific_cost_complete=complete, child_exit_code=child_exit, child_signal=child_signal,
        timed_out=timed_out, cleanup_certain=complete and not errors, errors=errors,
        wall_seconds=time.monotonic() - started)
    write(directory / "PROCESS_RESULT.json", result)
    return result



def model_job(source_root, output_root, worker_protocol_sha256, payload_started, payload_cpu):
    """Supervise one known public worker, and retain every failure prefix."""
    source_root, output_root = Path(source_root), Path(output_root)
    process = supervise([
        sys.executable, "-B", str(source_root / "scientific_worker.py"),
        str(source_root), worker_protocol_sha256, str(output_root),
    ], output_root / "process", 900, child_cpu=(600, 601), cleanup_seconds=5)
    result = {
        "schema": "hepta-public-icl-gpu-owner-v1",
        "worker_protocol_sha256": worker_protocol_sha256,
        "process": process,
        "profile": {
            "worker_cpu_soft_hard_seconds": [600, 601],
            "worker_wall_seconds": 900,
            "cleanup_seconds": 5,
            "virtual_address_space": "requires_unlimited_inherited_for_CUDA",
            "hard_physical_memory_bound_by_this_owner": False,
            "file_size_bytes": 1073741824,
            "purpose": "one public stored edit mechanism replay",
        },
        "worker_cost_scope": "public input download, hashes, model load, inference, restoration and validation",
        "whole_controlled_cpu_seconds_before_final_write":
            time.process_time() - payload_cpu + process["waited_cpu_prefix_seconds"],
        "whole_controlled_wall_seconds_before_final_write": time.monotonic() - payload_started,
        "prior_Kaggle_parent_startup_and_provider_cost_not_included": True,
        "GPU_active_time_is_separate_from_CPU_seconds": True,
        "final_receipt_manifest_write_and_interpreter_tail_not_included": True,
        "terminal": "WORKER_FAILED",
    }
    if not process["cleanup_certain"]:
        result["terminal"] = "UNKNOWN_CLEANUP"
    elif (not process["unexpected_descendants"]
          and process["child_exit_code"] == 0
          and not process["timed_out"]):
        result["terminal"] = "WORKER_COMPLETE_REQUIRES_SCIENTIFIC_RESULT"
    write(output_root / "OWNER_RESULT.json", result)
    return result
