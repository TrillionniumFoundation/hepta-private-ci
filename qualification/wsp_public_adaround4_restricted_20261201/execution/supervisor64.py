"""DRAFT ordinary AdaRound CUDA supervisor with owned-process cleanup.

Only supervise is invoked. Derived from the original ordinary public GPU owner,
with 64 MiB FSIZE, parent-death binding, and bounded owned-child kill/reap.
The unused legacy inventory/model_job below are not this profile. This is
cooperative fixed-source supervision, not a hostile-process or GPU-driver fence.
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
    reaped = False; empty = False; timed_out = False; live_seen = False; unexpected_live_seen = False
    waited = 0.; rows = []; errors = []; child_exit = None; child_signal = None
    parent_pid = os.getpid()
    cleanup_deadline = None
    kill_events = []
    signalled_children = set()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1",
               OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")

    def limits():
        # Close the parent-death race before exec. This is an additional guard;
        # pidfd/wait4/P_ALL below, not this declaration, establishes cleanup.
        if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
            raise OSError(ctypes.get_errno(), "PR_SET_PDEATHSIG")
        death_signal = ctypes.c_int()
        if libc.prctl(2, ctypes.byref(death_signal), 0, 0, 0) != 0 or death_signal.value != signal.SIGKILL:
            raise RuntimeError("parent-death signal acknowledgement missing")
        if os.getppid() != parent_pid:
            os._exit(125)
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

    def stop_leader(reason):
        if process is None or reaped:
            return
        if len(kill_events) >= 256:
            raise RuntimeError("bounded cleanup signal record")
        event = dict(reason=reason, kind="owned_session_group", leader=process.pid,
                     group_signal_attempted=True, group_signal_returned=False,
                     leader_pidfd_signal_returned=False)
        kill_events.append(event)
        # The unreaped Popen leader owns this start_new_session group. Do not
        # signal a numeric group after reaping the leader and permitting reuse.
        try:
            os.killpg(process.pid, signal.SIGKILL)
            event["group_signal_returned"] = True
        except ProcessLookupError:
            event["group_already_absent"] = True
        if pidfd is not None:
            try:
                signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                event["leader_pidfd_signal_returned"] = True
            except ProcessLookupError:
                event["leader_already_dead"] = True

    def kill_owned_children():
        nonlocal unexpected_live_seen
        # This stdlib owner has one thread. Inspect only its own direct/adopted
        # children, never a host-wide registry or a scientific output directory.
        with open("/proc/self/task/%d/children" % os.getpid(), "rb") as stream:
            raw = stream.read(65537)
        tokens = raw.split()
        if len(raw) > 65536 or len(tokens) > 128 or any(not x.isdigit() for x in tokens):
            raise RuntimeError("bounded owned-child metadata")
        for token in tokens:
            if time.monotonic() >= cleanup_deadline:
                return
            child = int(token)
            if child <= 0:
                raise RuntimeError("owned-child pid")
            if process is None or child != process.pid:
                unexpected_live_seen = True
            if len(kill_events) >= 256:
                raise RuntimeError("bounded cleanup signal record")
            fd = None
            try:
                fd = os.pidfd_open(child, 0)
                with open("/proc/%d/stat" % child, "rb") as stream:
                    raw_stat = stream.read(8193)
                if len(raw_stat) > 8192 or not raw_stat.startswith(str(child).encode()+b" ("):
                    raise RuntimeError("bounded owned-child stat")
                fields = raw_stat.rsplit(b")", 1)[1].split()
                if len(fields) < 20 or int(fields[1]) != os.getpid():
                    raise RuntimeError("child ownership changed before signal")
                identity = (child, int(fields[19]))
                if identity in signalled_children:
                    continue
                # Do not signal an unrelated process group. Escaped sessions
                # are still killed by their own verified adopted-child pidfd.
                event = dict(kind="owned_direct_or_adopted_pidfd", pid=child,
                             starttime_ticks=int(fields[19]), signal_attempted=True,
                             signal_returned=False)
                kill_events.append(event)
                signal.pidfd_send_signal(fd, signal.SIGKILL)
                event["signal_returned"] = True
                signalled_children.add(identity)
            except ProcessLookupError:
                # The subsequent wait4/P_ALL result remains the authority.
                pass
            finally:
                if fd is not None:
                    os.close(fd)

    def drain_owned():
        nonlocal empty, live_seen, unexpected_live_seen
        while True:
            state, child = child_snapshot()
            if state == "ECHILD":
                empty = True
                return
            if state != "WAITABLE":
                live_seen = True
                if reaped:
                    unexpected_live_seen = True
            if time.monotonic() >= cleanup_deadline:
                return
            if state == "WAITABLE":
                collect(child, process is not None and child == process.pid and not reaped)
                continue
            kill_owned_children()
            time.sleep(min(.01, max(0., cleanup_deadline-time.monotonic())))

    try:
        logs = [(directory / name).open("xb") for name in ("STDOUT.log", "STDERR.log")]
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=logs[0], stderr=logs[1],
            env=env, start_new_session=True, close_fds=True, preexec_fn=limits)
        pidfd = os.pidfd_open(process.pid, 0)
        while not select.select([pidfd], [], [], .02)[0]:
            if time.monotonic() - started >= wall_seconds:
                timed_out = True
                break
        cleanup_deadline = time.monotonic() + cleanup_seconds
        if time.monotonic() - started > wall_seconds:
            timed_out = True
        if timed_out:
            stop_leader("wall_deadline")
        remaining = max(0., cleanup_deadline-time.monotonic())
        if select.select([pidfd], [], [], remaining)[0]:
            collect(process.pid, True)
        else:
            raise TimeoutError("owned leader death not acknowledged")
        drain_owned()
    except BaseException:
        errors.append(traceback.format_exc())
        if cleanup_deadline is None:
            cleanup_deadline = time.monotonic() + cleanup_seconds
        try:
            stop_leader("supervisor_exception")
            drain_owned()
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
        unexpected_descendants=len(rows) > 1 or unexpected_live_seen, waited=rows,
        waited_cpu_prefix_seconds=waited, scientific_cpu_seconds=waited if complete else None,
        scientific_cost_complete=complete, child_exit_code=child_exit, child_signal=child_signal,
        timed_out=timed_out, cleanup_certain=complete and not errors, errors=errors,
        cleanup_signals=kill_events, cleanup_scope="owned leader session group plus verified adopted-child pidfds; P_ALL ECHILD required",
        parent_death_binding="child pre-exec PR_SET_PDEATHSIG SIGKILL plus parent identity race check",
        GPU_driver_completion_proven=False,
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
