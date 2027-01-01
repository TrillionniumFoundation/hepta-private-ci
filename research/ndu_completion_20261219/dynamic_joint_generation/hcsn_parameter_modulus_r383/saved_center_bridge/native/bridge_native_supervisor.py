"""SOURCE_ONLY exactly-one child, independent file streams, bounded cooperative cleanup."""
import ctypes
import os
from pathlib import Path
import resource
import signal
import subprocess
import time
from bridge_native_io import need, issue, meta, close_fd, sync_directory, write_json

GIB = 1024**3
MIB = 1048576


def parent_guard(expected_parent, install=False):
    """Linux only; explicit machine-word variadic arguments and parent race check."""
    need(os.uname().sysname == "Linux", "Linux parent-death ABI")
    need(type(expected_parent) is int and expected_parent > 1
         and ctypes.sizeof(ctypes.c_ulong) == ctypes.sizeof(ctypes.c_void_p),
         "native parent PID and unsigned-long pointer width")
    prctl = ctypes.CDLL(None, use_errno=True).prctl
    prctl.restype = ctypes.c_int
    prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong]*4
    if install:
        need(prctl(1, int(signal.SIGKILL), 0, 0, 0) == 0,
             "install Linux parent-death SIGKILL")
    value = ctypes.c_int(-1)
    address = ctypes.cast(ctypes.byref(value), ctypes.c_void_p).value
    need(prctl(2, address, 0, 0, 0) == 0 and value.value == signal.SIGKILL
         and os.getppid() == expected_parent, "actual parent-death guard and original parent")
    return value.value


def child_limits(parent_pid):
    parent_guard(parent_pid, install=True)
    resource.setrlimit(resource.RLIMIT_CPU, (1800, 1920))
    resource.setrlimit(resource.RLIMIT_AS, (3*GIB, 3*GIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*MIB, 4*MIB))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    if nice < 15:
        os.nice(15-nice)
    available = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {available[0]})


def supervise(argv, root, report, began):
    """No retry. A successful Popen owns a new session/group with that same PID."""
    proc = None
    out_fd = err_fd = None
    primary = None
    report.update(launch_attempts=0, launches_returned=0, terminal_known=False,
        pid=None, pgid=None, exit_code=None, errors=[], signals=[],
        stdout=dict(path=str(root/"WORKER_STDOUT.original.txt"), status="CREATING"),
        stderr=dict(path=str(root/"WORKER_STDERR.original.txt"), status="CREATING"),
        argv=list(argv), candidate_calls_unknown_until_worker_receipt=True)
    try:
        out_fd = os.open(root/"WORKER_STDOUT.original.txt",
                        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        err_fd = os.open(root/"WORKER_STDERR.original.txt",
                        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        report["stdout"]["status"] = report["stderr"]["status"] = "OPEN"
        sync_directory(root, report)
        need(time.monotonic() < began+1800, "prelaunch owner wall budget")
        report["launch_attempts"] = 1
        env = {key: value for key, value in os.environ.items()
               if key in ("PATH", "LANG", "LC_ALL", "TZ", "TMPDIR")}
        env.update(PYTHONHASHSEED="0", PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
                   OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
                   HEPTA_NATIVE_OWNER_PID=str(os.getpid()))
        parent_pid = os.getpid()
        need(len(os.listdir("/proc/self/task")) == 1, "single-threaded native preexec owner")
        report["expected_parent_pid"] = parent_pid
        proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out_fd, stderr=err_fd,
            cwd=root, env=env, close_fds=True, start_new_session=True,
            preexec_fn=lambda: child_limits(parent_pid))
        report.update(launches_returned=1, pid=proc.pid, pgid=proc.pid,
                      launched_wall_ns=time.monotonic_ns())
        report["launch_receipt"] = {}
        write_json(root/"WORKER_LAUNCH.json", dict(pid=proc.pid, pgid=proc.pid,
            launch_attempts=1, launches_returned=1, argv=list(argv),
            expected_parent_pid=parent_pid, parent_death_signal_requested=int(signal.SIGKILL),
            no_replay_authorized=True), report["launch_receipt"])
        while proc.poll() is None and time.monotonic() < began+1800:
            try:
                proc.wait(timeout=min(1, max(.001, began+1800-time.monotonic())))
            except subprocess.TimeoutExpired:
                pass
    except BaseException as error:
        primary = error
        report["errors"].append(dict(stage="launch-or-wait", error=issue(error)))
    finally:
        if proc is not None and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                report["signals"].append(dict(signal="SIGTERM", pgid=proc.pid,
                                             wall_ns=time.monotonic_ns()))
            except ProcessLookupError:
                pass
            except BaseException as error:
                report["errors"].append(dict(stage="terminate", error=issue(error)))
                if primary is None:
                    primary = error
            while proc.poll() is None and time.monotonic() < began+1940:
                try:
                    proc.wait(timeout=min(1, max(.001, began+1940-time.monotonic())))
                except subprocess.TimeoutExpired:
                    pass
                except BaseException as error:
                    report["errors"].append(dict(stage="reap-after-term", error=issue(error)))
                    if primary is None:
                        primary = error
                    break
        if proc is not None and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
                report["signals"].append(dict(signal="SIGKILL", pgid=proc.pid,
                                             wall_ns=time.monotonic_ns()))
                proc.wait(timeout=max(.001, min(15, began+1955-time.monotonic())))
            except BaseException as error:
                report["errors"].append(dict(stage="kill-reap", error=issue(error)))
                if primary is None:
                    primary = error
        if proc is not None:
            code = proc.poll()
            report.update(terminal_known=code is not None, exit_code=code)
            if code is None:
                report["terminal_scope"] = "UNKNOWN_DO_NOT_HASH_LIVE_STREAMS_OR_REPLAY"
                if primary is None:
                    primary = RuntimeError("owned worker terminal status remains unknown")
        else:
            report["terminal_scope"] = ("NO_LAUNCH_ATTEMPT" if report["launch_attempts"] == 0
                                        else "POPEN_NOT_RETURNED_EFFECT_UNKNOWN_NO_REPLAY")
        for label, fd in (("stdout", out_fd), ("stderr", err_fd)):
            row = report[label]
            quiescent = report["terminal_known"] or report["launch_attempts"] == 0
            if fd is not None and quiescent:
                try:
                    os.fsync(fd)
                    row.update(file_synced=True, metadata=meta(os.fstat(fd)))
                    sync_directory(root, row)
                except BaseException as error:
                    row.setdefault("errors", []).append(issue(error))
                    if primary is None:
                        primary = error
            primary = close_fd(fd, row, primary, label+" owner descriptor close")
            row["status"] = ("CLOSED_QUIESCENT" if quiescent
                             else "OWNER_DESCRIPTOR_CLOSED_TERMINAL_UNPROVEN")
    report["supervision_first_error"] = None if primary is None else issue(primary)
    if primary is not None:
        raise primary
    return report["exit_code"]
