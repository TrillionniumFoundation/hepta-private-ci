"""Bounded-memory subprocess capture with a finite cleanup grace.

Output is spooled to regular files and checked while the child runs. A writer
may overshoot the disk threshold between checks; every in-memory read is capped.
On POSIX with waitid/WNOWAIT, the leader stays unreaped until its process group
is signalled. Other platforms own and terminate the direct child only.
"""

import math
import os
import signal
import subprocess
import tempfile
import time

POLL_SECONDS = 0.02
CLEANUP_SECONDS = 1.0
_RETAIN_GROUP_LEADER = os.name == "posix" and all(
    hasattr(os, name) for name in ("waitid", "P_PID", "WEXITED", "WNOHANG", "WNOWAIT")
)


class OutputLimitExceeded(ValueError):
    """A stream exceeded its admitted byte count."""


class ProcessCleanupError(OSError):
    """An owned child could not be reaped within the cleanup grace."""


class ProcessOwnershipError(OSError):
    """Subprocess ownership prerequisites were not admitted before spawning."""


def _check_size(stream, maximum):
    if os.fstat(stream.fileno()).st_size > maximum:
        raise OutputLimitExceeded("subprocess output limit exceeded")


def run_to_files(
    argv,
    stdout,
    stderr,
    *,
    timeout,
    maximum_output_bytes,
    maximum_error_bytes=None,
    cwd=None,
    env=None,
    stdin=subprocess.DEVNULL,
    preexec_fn=None,
):
    """Return the actual exit code; supervision failures raise exceptions.

    Callers supply empty, private regular files. Cleanup has its own finite
    one-second grace, so this function does not claim a hard real-time deadline.
    On POSIX, SIGCHLD must keep its default disposition throughout the call.
    The caller must exclusively own this child: no external thread, handler,
    or library may wait/reap its PID. The entry guard rejects known nondefault
    signal dispositions; it cannot fence arbitrary external waitpid calls.
    """
    if maximum_error_bytes is None:
        maximum_error_bytes = maximum_output_bytes
    for maximum in (maximum_output_bytes, maximum_error_bytes):
        if type(maximum) is not int or maximum < 0:
            raise ValueError("invalid output byte limit")
    if not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("invalid subprocess timeout")
    deadline = time.monotonic() + timeout
    retain_leader = _RETAIN_GROUP_LEADER
    if os.name == "posix" and signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise ProcessOwnershipError(
            "default SIGCHLD disposition required for owned subprocess capture"
        )
    process = subprocess.Popen(
        argv,
        cwd=cwd,
        env=env,
        stdin=stdin,
        stdout=stdout,
        stderr=stderr,
        start_new_session=True,
        preexec_fn=preexec_fn,
    )
    leader_owned = True
    try:
        while True:
            _check_size(stdout, maximum_output_bytes)
            _check_size(stderr, maximum_error_bytes)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(argv, timeout)
            if retain_leader:
                try:
                    observation = os.waitid(
                        os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT
                    )
                except ChildProcessError:
                    leader_owned = False
                    raise ProcessCleanupError("owned child was reaped externally") from None
                if observation is not None:
                    break
                time.sleep(min(POLL_SECONDS, remaining))
            else:
                try:
                    process.wait(timeout=min(POLL_SECONDS, remaining))
                    break
                except subprocess.TimeoutExpired:
                    pass
    finally:
        # No poll()/wait() may reap a POSIX group leader before killpg().
        # On the fallback path, Popen.kill() owns only the direct child handle.
        if leader_owned:
            try:
                if retain_leader:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                elif process.returncode is None:
                    process.kill()
            finally:
                try:
                    process.wait(timeout=CLEANUP_SECONDS)
                except subprocess.TimeoutExpired:
                    raise ProcessCleanupError("owned child cleanup timed out") from None
    _check_size(stdout, maximum_output_bytes)
    _check_size(stderr, maximum_error_bytes)
    return process.returncode


def run_spooled(
    argv,
    *,
    timeout,
    maximum_output_bytes,
    cwd=None,
    env=None,
):
    """Capture at most the admitted count per stream, without PIPE buffering."""
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        returncode = run_to_files(
            argv,
            stdout,
            stderr,
            timeout=timeout,
            maximum_output_bytes=maximum_output_bytes,
            cwd=cwd,
            env=env,
        )
        stdout.seek(0)
        stderr.seek(0)
        out = stdout.read(maximum_output_bytes + 1)
        err = stderr.read(maximum_output_bytes + 1)
        if len(out) > maximum_output_bytes or len(err) > maximum_output_bytes:
            raise OutputLimitExceeded("subprocess output limit exceeded")
        return subprocess.CompletedProcess(argv, returncode, out, err)
