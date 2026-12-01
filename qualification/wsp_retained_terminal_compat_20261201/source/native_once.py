# Copyright 2026 Muvon Un Limited
# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Raw4 frame with P_ALL empty-child gate; independently qualified owner scope."""
import errno
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import select
import signal
import time
import traceback

FILE_CAP = 1 << 20
REQUEST_CAP = 12 + 4096 * 32
RESPONSE_CAP = 20 + 4096 * 19 * 8


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    def unique(items):
        value = {}
        for key, item in items:
            if key in value:
                raise ValueError("duplicate JSON key")
            value[key] = item
        return value
    def invalid(_):
        raise ValueError("nonfinite JSON")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def read(path, expected=None, size=None, cap=FILE_CAP):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("owned regular input required")
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    if len(raw) > cap or (expected is not None and digest(raw) != expected) or (
            size is not None and len(raw) != size):
        raise ValueError("complete bounded input pin differs: " + path.name)
    return raw


def inside(root, relative):
    relative = Path(relative)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("frozen relative member required")
    root = Path(root).resolve()
    path = root / relative
    current = root
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("symlinked input member")
    path.resolve().relative_to(root)
    return path


def gunzip(raw, cap=FILE_CAP):
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
        decoded = stream.read(cap + 1)
    if len(decoded) > cap:
        raise ValueError("decompressed input cap")
    return decoded


def save(path, value):
    path = Path(path)
    raw = canonical(value) + b"\n"
    if len(raw) > FILE_CAP:
        raise ValueError("private output cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parent)
    finally:
        os.close(parent)
    return dict(bytes=len(raw), sha256=digest(raw))


def cpu():
    own, child = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    return own.ru_utime + own.ru_stime + child.ru_utime + child.ru_stime


def native_once(executable, request, directory, claim, wall_seconds=5):
    """The external scientific owner must own this entire inherited process group.

    This fixed Rust executable has no child-spawning code. A single reaper holds
    its PID unreaped until wait4, so direct kill after failed pidfd_open cannot
    target a reused PID. Unknown wait/close stops the whole private probe.
    """
    if not 0 < wall_seconds <= 5 or signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise ValueError("fixed wall cap and default SIGCHLD required")
    if len(list(Path("/proc/self/task").iterdir())) != 1:
        raise ValueError("single-thread native child owner required")
    try:
        os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    except ChildProcessError as exc:
        if exc.errno != errno.ECHILD:
            raise
    else:
        # None means a LIVE child; a returned record means WAITABLE. Neither
        # permits a new scientific child under this exclusive-owner contract.
        raise ValueError("native owner must have no other children")
    directory = Path(directory)
    directory.mkdir(mode=0o700, exist_ok=False)
    owned = (directory.stat().st_dev, directory.stat().st_ino)
    if type(request) is not bytes or not 12 <= len(request) <= REQUEST_CAP:
        raise ValueError("one bounded complete binary operator request")
    with (directory / "REQUEST.bin").open("xb") as stream:
        stream.write(request); stream.flush(); os.fsync(stream.fileno())
    request_pin = dict(bytes=len(request), sha256=digest(request))
    save(directory / "CLAIM_BEFORE_FORK.json", dict(claim, request=request_pin,
        no_automatic_retry=True, inherited_group_owned_externally=True))
    source = (directory / "REQUEST.bin").open("rb")
    output_fd = os.open(directory / "NATIVE.bin", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    error_fd = os.open(directory / "STDERR.log", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    pid = pidfd = None
    numeric_identity_certain = False
    reaped, timed_out, cleanup_certain = False, False, False
    status = usage = None
    errors = []
    started = time.monotonic()
    try:
        pid = os.fork()
        if pid == 0:
            try:
                resource.setrlimit(resource.RLIMIT_CPU, (2, 3))
                resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_CAP, FILE_CAP))
                resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
                os.dup2(source.fileno(), 0); os.dup2(output_fd, 1); os.dup2(error_fd, 2)
                os.execve(str(executable), [str(executable)], dict(os.environ))
            except BaseException:
                os._exit(126)
        numeric_identity_certain = True
        try:
            pidfd = os.pidfd_open(pid)
        except OSError:
            errors.append("pidfd_open failed; owned-unreaped direct wait fallback")
        while time.monotonic()-started < wall_seconds:
            got, observed_status, observed_usage = os.wait4(pid, os.WNOHANG)
            if got == pid:
                status, usage = observed_status, observed_usage
                reaped = cleanup_certain = True
                break
            if pidfd is not None:
                poller = select.poll(); poller.register(pidfd, select.POLLIN); poller.poll(25)
            else:
                select.select([], [], [], 0.025)
        if not reaped:
            timed_out = True
    except BaseException:
        numeric_identity_certain = False
        errors.append(traceback.format_exc())
    finally:
        if pid is not None and not reaped:
            try:
                # No other reaper is admitted. The unreaped direct child anchors
                # numeric fallback identity if pidfd creation failed.
                try:
                    if pidfd is None:
                        if not numeric_identity_certain:
                            raise RuntimeError("unknown wait identity forbids numeric PID signal")
                        os.kill(pid, signal.SIGKILL)
                    else:
                        signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                except ProcessLookupError:
                    pass  # A known exit still requires the original wait4 receipt.
                end = time.monotonic() + 5
                while time.monotonic() < end:
                    got, observed_status, observed_usage = os.wait4(pid, os.WNOHANG)
                    if got == pid:
                        status, usage = observed_status, observed_usage
                        reaped = cleanup_certain = True
                        break
                    select.select([], [], [], 0.025)
            except BaseException:
                errors.append(traceback.format_exc())
        for fd in (pidfd, output_fd, error_fd):
            if fd is not None:
                if fd in (output_fd, error_fd):
                    try:
                        os.fsync(fd)
                    except BaseException:
                        errors.append(traceback.format_exc()); cleanup_certain = False
                try:
                    os.close(fd)
                except BaseException:
                    errors.append(traceback.format_exc()); cleanup_certain = False
        try:
            source.close()
        except BaseException:
            errors.append(traceback.format_exc()); cleanup_certain = False
    now = directory.stat()
    if (now.st_dev, now.st_ino) != owned:
        raise RuntimeError("owned native child directory changed")
    exit_code = os.WEXITSTATUS(status) if reaped and os.WIFEXITED(status) else None
    child_signal = os.WTERMSIG(status) if reaped and os.WIFSIGNALED(status) else None
    complete = reaped and cleanup_certain and not timed_out and exit_code == 0 and not errors
    record = dict(schema="hepta.renewal.exp235-terminal-child.v1", pid=pid,
        complete=complete, child_reaped=reaped, cleanup_certain=cleanup_certain,
        timed_out=timed_out, exit_code=exit_code, child_signal=child_signal,
        waited_child_cpu_seconds=None if not reaped or usage is None else usage.ru_utime+usage.ru_stime,
        terminal_wait4_received=reaped,
        cpu_scope="Only terminal wait4 for this child; missing receipt means UNKNOWN, not zero",
        wall_seconds_before_receipt=time.monotonic()-started, errors=errors,
        native_work_on_failure="UNKNOWN unless an authenticated complete response exists",
        request=request_pin, hidden_forwards=0, head_forwards=0, graph_constructions=0, dp_calls=0,
        response_cap=RESPONSE_CAP, model_writes=0, production_promotions=0)
    save(directory / "PROCESS.json", record)
    return record
