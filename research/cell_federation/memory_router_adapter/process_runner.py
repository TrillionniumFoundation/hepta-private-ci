"""One owned Rust PID: bounded pipes, wait4 usage and independent cleanup attempts."""
import os
import selectors
import select
import signal
import subprocess
from threading import Lock
import time
import traceback

from .io_bound import publish_json
from .records import digest, require

MAX_PIPE_BYTES = 65536
CLEANUP_NS = 2_000_000_000
_REAPER_LOCK = Lock()
_HELD = {}  # Retain unreaped Popen objects so __del__ cannot silently poll them.


def _reserve():
    with _REAPER_LOCK:
        require(len(_HELD) < 64, "owned_child_capacity")
        key = object()
        _HELD[key] = None
        return key


def _hold(key, process, release):
    if key is not None:
        with _REAPER_LOCK:
            if release:
                del _HELD[key]
            else:
                _HELD[key] = process


class _Owned:
    def __init__(self, process):
        self.process, self.pid = process, process.pid
        self.status, self.usage, self.lost = None, None, False
        self.wait4_calls = 0

    def reap(self):
        if self.status is not None or self.lost:
            return
        self.wait4_calls += 1
        try:
            pid, status, usage = os.wait4(self.pid, os.WNOHANG)
        except InterruptedError:
            return
        except BaseException:
            self.lost = True
            raise
        if pid:
            require(pid == self.pid, "wait4_returned_foreign_pid")
            self.status, self.usage = status, usage
            self.process.returncode = os.waitstatus_to_exitcode(status)

    @property
    def confirmed(self):
        return (not self.lost and self.status is not None and self.usage is not None
                and self.process.returncode is not None)


def _usage(owned):
    if owned is None or owned.usage is None:
        return None
    value = owned.usage
    return dict(pid=owned.pid, user_seconds=str(value.ru_utime),
        system_seconds=str(value.ru_stime), maxrss=value.ru_maxrss,
        maxrss_units="platform-native ru_maxrss units",
        minor_faults=value.ru_minflt, major_faults=value.ru_majflt,
        input_blocks=value.ru_inblock, output_blocks=value.ru_oublock,
        voluntary_context_switches=value.ru_nvcsw,
        involuntary_context_switches=value.ru_nivcsw,
        scope="os.wait4 on this exact owned PID, including failed work")


def run_child(binary, request_path, output_directory, directory, guard, execution_id, deadline_ns):
    command = [str(binary), str(request_path), str(output_directory)]
    began = time.monotonic_ns()
    streams, selector, process, owned, reservation, token = {}, None, None, None, None, None
    kept = {name: bytearray() for name in ("stdout", "stderr")}
    seen, eof = dict.fromkeys(kept, 0), dict.fromkeys(kept, False)
    reason, errors, primary = None, [], None
    spawn_attempted, killed, group_missing = False, False, False
    cleanup_deadline, guard_completed = None, False

    def failed(phase, error=None):
        nonlocal reason, primary
        if reason is None:
            reason = phase
        if error is not None:
            if primary is None:
                primary = error
            raw = "".join(traceback.format_exception(error))
            errors.append(dict(phase=phase, error_type=type(error).__name__,
                error=str(error)[:4096], traceback=raw[:16384],
                traceback_truncated=len(raw) > 16384))

    def reap(phase):
        if owned is not None:
            try:
                owned.reap()
            except BaseException as error:
                owned.lost = True
                failed(phase, error)

    def kill(phase):
        nonlocal killed, group_missing
        if owned is None or owned.status is not None or owned.lost or killed:
            return
        killed = True
        try:
            os.killpg(owned.pid, signal.SIGKILL)
        except ProcessLookupError:
            group_missing = True
        except BaseException as error:
            failed(phase, error)

    try:
        require(time.monotonic_ns() < deadline_ns, "build_deadline_before_dispatch")
        publish_json(directory/"CHILD_START.json", dict(command=command,
            execution_id=execution_id, deadline_ns=deadline_ns, max_pipe_bytes=MAX_PIPE_BYTES,
            timing_scope="runner entry through child confirmation and stream cleanup",
            reaper="exact owned PID wait4; no Popen poll or wait"))
        for name in kept:
            streams[name] = (directory/("child."+name)).open("xb")
        selector = selectors.DefaultSelector()
        reservation = _reserve()
        token = guard.dispatch("rust_memory_builder", execution_id)
        spawn_attempted = True
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, start_new_session=True)
        owned = _Owned(process)
        _hold(reservation, process, False)
        for name in kept:
            pipe = getattr(process, name)
            os.set_blocking(pipe.fileno(), False)
            selector.register(pipe, selectors.EVENT_READ, name)
        while selector.get_map() or not owned.confirmed:
            reap("main_wait4")
            now = time.monotonic_ns()
            if now >= deadline_ns:
                failed("child_deadline")
            if owned.lost:
                failed("owned_wait4_status_unavailable")
            if reason is not None:
                if cleanup_deadline is None:
                    cleanup_deadline = now+CLEANUP_NS
                kill("main_signal")
            if cleanup_deadline is not None and now >= cleanup_deadline:
                break
            if not selector.get_map() and owned.confirmed:
                break
            boundary = deadline_ns if cleanup_deadline is None else cleanup_deadline
            for key, _ in selector.select(min(0.05, max(0, boundary-now)/1e9)):
                name = key.data
                raw = os.read(key.fileobj.fileno(), 65536)
                if not raw:
                    eof[name] = True
                    selector.unregister(key.fileobj)
                    key.fileobj.close()
                    continue
                seen[name] += len(raw)
                remaining = MAX_PIPE_BYTES-len(kept[name])
                retained = raw[:remaining]
                if retained:
                    streams[name].write(retained)
                    kept[name].extend(retained)
                if len(raw) > remaining:
                    failed("child_pipe_budget")
        if time.monotonic_ns() >= deadline_ns:
            failed("child_deadline_after_io")
    except BaseException as error:
        failed("child_exception", error)
    finally:
        # Each operation has its own catcher: one cleanup error cannot skip
        # reaping, other pipe closes, later flush/fsync calls or the receipt.
        reap("cleanup_wait4_initial")
        kill("cleanup_signal")
        try:
            if cleanup_deadline is None:
                cleanup_deadline = time.monotonic_ns()+CLEANUP_NS
            while owned is not None and not owned.confirmed and not owned.lost:
                reap("cleanup_wait4")
                if owned.confirmed or owned.lost:
                    break
                remaining = cleanup_deadline-time.monotonic_ns()
                if remaining <= 0:
                    failed("child_termination_unresolved")
                    break
                try:
                    select.select((), (), (), min(0.01, remaining/1e9))
                except BaseException as error:
                    failed("cleanup_wait_ready", error)
                    break
        except BaseException as error:
            failed("cleanup_wait_phase", error)
        if process is not None:
            for name in kept:
                try:
                    pipe = getattr(process, name)
                    if pipe is not None:
                        pipe.close()
                except BaseException as error:
                    failed("close_child_"+name, error)
        if selector is not None:
            try:
                selector.close()
            except BaseException as error:
                failed("close_selector", error)
        for name, stream in streams.items():
            for phase, operation in (("flush", stream.flush),
                                     ("fsync", lambda stream=stream: os.fsync(stream.fileno())),
                                     ("close", stream.close)):
                try:
                    operation()
                except BaseException as error:
                    failed(phase+"_"+name, error)
        confirmed = owned is not None and owned.confirmed
        if token is not None and confirmed:
            try:
                status = "returned" if process.returncode == 0 and reason is None else "failed_confirmed_quiescent"
                guard.complete(token, status=status)
                guard_completed = True
            except BaseException as error:
                failed("guard_completion", error)
        try:
            _hold(reservation, process, confirmed or (not spawn_attempted and token is None))
        except BaseException as error:
            failed("retain_or_release_owned_pid", error)
    receipt = dict(schema="hepta.memory-router.rust-child.v2", execution_id=execution_id,
        pid=None if process is None else process.pid,
        returncode=None if process is None else process.returncode,
        wait_status=None if owned is None else owned.status,
        wait4_calls=0 if owned is None else owned.wait4_calls,
        wait4_rusage=_usage(owned), spawn_attempted=spawn_attempted,
        reason=reason, errors=errors, confirmed_quiescent=confirmed,
        authority_completion_recorded=guard_completed,
        killed=killed, signal_group_missing=group_missing,
        stdout=dict(seen=seen["stdout"], stored=len(kept["stdout"]),
                    sha256=digest(bytes(kept["stdout"])), eof=eof["stdout"]),
        stderr=dict(seen=seen["stderr"], stored=len(kept["stderr"]),
                    sha256=digest(bytes(kept["stderr"])), eof=eof["stderr"]),
        wall_ns=time.monotonic_ns()-began,
        timing_scope="runner entry through child confirmation and stream cleanup; excludes this receipt publication",
        counts_after_unmatched_public_api_request="unknown", deadline_ns=deadline_ns)
    try:
        publish_json(directory/"CHILD_FINISH.json", receipt)
    except BaseException as error:
        failed("child_finish_publication", error)
        receipt["reason"] = reason
        # The returned receipt includes this failure; the caller must retain it.
    if primary is not None and not isinstance(primary, Exception):
        raise primary
    return receipt
