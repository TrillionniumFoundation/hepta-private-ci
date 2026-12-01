"""P_ALL-compatible owned group; independent qualification, no retry authority."""
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import resource
import select
import signal
import sys
import time
import traceback

FILE_CAP = 32 << 20
LIMITS = dict(job_cpu_seconds=480, job_wall_seconds=540, outer_wall_seconds=600,
    parent_cpu_seconds=120, parent_cpu_hard_seconds=125, parent_wall_seconds=135,
    file_bytes=FILE_CAP, address_space_bytes=2 << 30)
THREADS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, limit=FILE_CAP):
    if Path(path).is_symlink():
        raise ValueError("owned regular file required")
    with Path(path).open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("bounded complete file exceeded")
    return raw


def write(path, value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
    if len(raw) > 65536:
        raise ValueError("owner metadata cap")
    with Path(path).open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return dict(bytes=len(raw), sha256=digest(raw))


def no_children():
    """Only ECHILD proves empty. LIVE and WAITABLE are both nonempty."""
    try:
        os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    except ChildProcessError as exc:
        if exc.errno != errno.ECHILD:
            raise
        return True
    return False


def become_subreaper():
    if not no_children() or len(list(Path("/proc/self/task").iterdir())) != 1:
        raise RuntimeError("fresh single-thread owner with no children required")
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "PR_SET_CHILD_SUBREAPER")
    value = ctypes.c_int()
    if libc.prctl(37, ctypes.byref(value), 0, 0, 0) != 0 or value.value != 1:
        raise RuntimeError("subreaper not observed")


def child_limits():
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(10)
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_CAP, FILE_CAP))
    resource.setrlimit(resource.RLIMIT_CPU, (480, 485))
    signal.signal(signal.SIGCHLD, signal.SIG_DFL)


def decode_status(status):
    return dict(child_exit_code=os.WEXITSTATUS(status) if os.WIFEXITED(status) else None,
        child_signal=os.WTERMSIG(status) if os.WIFSIGNALED(status) else None)


def science_costs(waited, wall, complete):
    return dict(scientific_cost_complete=bool(complete),
        scientific_cpu_seconds=waited if complete else None,
        scientific_wall_seconds=wall if complete else None,
        waited_cpu_seconds=waited,
        cost_scope="Actual waited prefix; complete totals only after the whole owned group is reaped")


def supervise(argv, directory, provenance, environment=None, run_wall=540, cleanup_wall=30):
    """Only a fresh curated launcher calls this. Smaller bounds are for controls.

    Descendants must retain the science group. Signal the group exactly once while
    its leader is unreaped. After pidfd termination, reap the leader, then drain
    waitable same-group orphans until ECHILD. Never signal the group after leader
    reap. LIVE at the deadline is UNKNOWN. Not a sandbox for hostile children.
    """
    if not 0 < run_wall <= 540 or not 0 < cleanup_wall <= 30:
        raise ValueError("fixed upper wall bounds")
    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise RuntimeError("default SIGCHLD required")
    directory = Path(directory)
    directory.mkdir(mode=0o700, exist_ok=False)
    inode = directory.stat()
    owned = [inode.st_dev, inode.st_ino]
    start = time.monotonic()
    launch = dict(provenance, schema="hepta-fixed-b-owned-launch-v1",
        parent_pid=os.getpid(), boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        owned_directory_identity=owned, limits=LIMITS, no_automatic_retry=True)
    launch_pin = write(directory / "OWNED_LAUNCH.json", launch)
    pid, pidfd, read_fd, write_fd = None, None, None, None
    stdout = stderr = None
    reaped, orphan_receipts = False, []
    ready, timed_out, error, cleanup_error = None, False, None, None
    close_errors = []
    status = None
    group_confirmed, cleanup_certain = False, False
    leader_usage = None
    fork_wall, terminal_observed_wall = None, None
    try:
        become_subreaper()
        stdout = (directory / "STDOUT.log").open("xb")
        stderr = (directory / "STDERR.log").open("xb")
        read_fd, write_fd = os.pipe2(os.O_CLOEXEC)
        env = dict(os.environ if environment is None else environment)
        for key in THREADS:
            env[key] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env.pop("PYTHONPATH", None)
        env.pop("PYTHONSTARTUP", None)
        fork_wall = time.monotonic()
        pid = os.fork()
        if pid == 0:
            try:
                os.close(read_fd)
                os.setsid()
                child_limits()
                os.dup2(stdout.fileno(), 1); os.dup2(stderr.fileno(), 2)
                packet = json.dumps(dict(pid=os.getpid(), pgid=os.getpgrp())).encode()
                os.write(write_fd, packet); os.close(write_fd)
                os.execve(argv[0], argv, env)
            except BaseException:
                traceback.print_exc()
                os._exit(126)
        os.close(write_fd); write_fd = None
        pidfd = os.pidfd_open(pid)
        poller = select.poll(); poller.register(pidfd, select.POLLIN)
        if select.select([read_fd], [], [], min(2.0, run_wall))[0]:
            raw = os.read(read_fd, 4097)
            if len(raw) > 4096:
                raise ValueError("child handshake cap")
            if raw:
                ready = json.loads(raw)
                if ready != dict(pid=pid, pgid=pid) or os.getpgid(pid) != pid:
                    raise ValueError("child group handshake differs")
                group_confirmed = True
        write(directory / "OWNED_PROCESS.json", dict(pid=pid, pgid=pid,
            pidfd_open=True, group_confirmed=group_confirmed, handshake=ready))
        while not poller.poll(50):
            if time.monotonic() - start >= run_wall:
                timed_out = True
                break
        if poller.poll(0):
            terminal_observed_wall = time.monotonic()
    except BaseException:
        error = traceback.format_exc()
    finally:
        for fd in (read_fd, write_fd):
            if fd is not None:
                try: os.close(fd)
                except OSError:
                    close_errors.append(traceback.format_exc())
        # No group signal is issued after the leader is reaped.
        if pid is not None:
            deadline = min(start + 590, time.monotonic() + cleanup_wall)
            try:
                if pidfd is None:
                    pidfd = os.pidfd_open(pid)
                poller = select.poll(); poller.register(pidfd, select.POLLIN)
                if os.getpgid(pid) == pid:
                    group_confirmed = True
                    os.killpg(pid, signal.SIGKILL)
                else:
                    signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                # killpg above is the only mutating group signal; leader is still
                # unreaped. P_ALL cannot enumerate around a retained zombie leader.
                while time.monotonic() < deadline and not poller.poll(0):
                    poller.poll(10)
                if not poller.poll(0):
                    raise RuntimeError("leader termination not observed")
                if terminal_observed_wall is None:
                    terminal_observed_wall = time.monotonic()
                got, status, usage = os.wait4(pid, 0)
                reaped = got == pid
                if not reaped:
                    raise RuntimeError("owned leader terminal wait4 missing")
                leader_usage = dict(user_cpu=usage.ru_utime,
                    system_cpu=usage.ru_stime, max_rss_kib=usage.ru_maxrss)
                while time.monotonic() < deadline:
                    try:
                        observed = os.waitid(os.P_ALL, 0,
                            os.WEXITED | os.WNOHANG | os.WNOWAIT)
                    except ChildProcessError as exc:
                        if exc.errno != errno.ECHILD:
                            raise
                        cleanup_certain = True
                        break
                    if observed is None:
                        # Some child is still LIVE, not an empty child set.
                        select.select([], [], [], 0.01)
                        continue
                    child = observed.si_pid
                    if child == pid or not group_confirmed or os.getpgid(child) != pid:
                        raise RuntimeError("unexpected or escaped waitable descendant")
                    if len(orphan_receipts) >= 32:
                        raise RuntimeError("owned descendant receipt cap")
                    got, child_status, child_usage = os.wait4(child, 0)
                    if got != child:
                        raise RuntimeError("waitable descendant terminal wait4 missing")
                    orphan_receipts.append(dict(pid=got, **decode_status(child_status),
                        user_cpu=child_usage.ru_utime, system_cpu=child_usage.ru_stime))
                if cleanup_certain and group_confirmed:
                    try:
                        os.killpg(pid, 0)  # read-only; never signal a reused PGID
                    except ProcessLookupError:
                        pass
                    else:
                        cleanup_certain = False
                if not cleanup_certain:
                    raise RuntimeError("owned group termination not established")
            except BaseException:
                cleanup_error = traceback.format_exc()
        else:
            cleanup_certain = True
        if pidfd is not None:
            try:
                os.close(pidfd)
            except BaseException:
                close_errors.append(traceback.format_exc())
        for stream in (stdout, stderr):
            if stream is not None:
                try:
                    stream.flush(); os.fsync(stream.fileno()); stream.close()
                except BaseException:
                    close_errors.append(traceback.format_exc())
    current = directory.stat()
    if [current.st_dev, current.st_ino] != owned:
        raise RuntimeError("owned launcher directory identity changed")
    decoded = decode_status(status) if status is not None else dict(child_exit_code=None, child_signal=None)
    self_usage = resource.getrusage(resource.RUSAGE_SELF)
    waited = sum(r["user_cpu"] + r["system_cpu"] for r in orphan_receipts)
    if leader_usage:
        waited += leader_usage["user_cpu"] + leader_usage["system_cpu"]
    group_terminated = cleanup_certain and reaped
    cleanup_certain = cleanup_certain and not close_errors
    science_wall = None if terminal_observed_wall is None else terminal_observed_wall - fork_wall
    normal = (reaped and cleanup_certain and decoded["child_exit_code"] == 0 and error is None
        and not timed_out and not orphan_receipts and not close_errors and waited <= 480
        and science_wall is not None and science_wall <= 540)
    terminal = "SUCCEEDED" if normal else ("UNKNOWN_CLEANUP" if not cleanup_certain else
        ("TIMED_OUT" if timed_out else "FAILED"))
    result = dict(schema="hepta-fixed-b-owned-process-result-v1", terminal=terminal,
        **science_costs(waited, science_wall, group_terminated),
        launch_sha256=launch_pin["sha256"], **decoded, child_reaped=reaped,
        cleanup_certain=cleanup_certain, process_group_terminated=group_terminated,
        group_confirmed=group_confirmed, pid=pid, leader_usage=leader_usage,
        orphan_receipts=orphan_receipts,
        outer_self_cpu_cumulative=self_usage.ru_utime + self_usage.ru_stime,
        wall_seconds_before_receipt=time.monotonic() - start, error=error, cleanup_error=cleanup_error,
        close_errors=close_errors,
        scope="Cooperative authenticated descendants retain the group; kernel/hardware hangs and hostile escapes are not certified")
    write(directory / "PROCESS_RESULT.json", result)
    return launch, result


if __name__ == "__main__":
    raise SystemExit("Use the source-authenticated owned launcher, not this internal control module.")
