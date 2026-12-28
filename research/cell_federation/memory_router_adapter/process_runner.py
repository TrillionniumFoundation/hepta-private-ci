"""One real Rust child with bounded pipes and explicit quiescence accounting."""
import os
import resource
import selectors
import signal
import subprocess
import time

from .io_bound import publish_json
from .records import digest, require

MAX_PIPE_BYTES = 65536
CLEANUP_NS = 2_000_000_000


def run_child(binary, request_path, output_directory, directory, guard, execution_id, deadline_ns):
    command = [str(binary), str(request_path), str(output_directory)]
    require(time.monotonic_ns() < deadline_ns, "build_deadline_before_dispatch")
    publish_json(directory/"CHILD_START.json", dict(command=command,
        execution_id=execution_id, deadline_ns=deadline_ns, max_pipe_bytes=MAX_PIPE_BYTES,
        timing_scope="child dispatch, pipe handling and confirmed termination"))
    streams = {name: (directory/("child."+name)).open("xb") for name in ("stdout", "stderr")}
    kept, seen, eof = {name: bytearray() for name in streams}, dict.fromkeys(streams, 0), dict.fromkeys(streams, False)
    process, selector, reason, caught = None, selectors.DefaultSelector(), None, None
    killed, cleanup_deadline = False, None
    began, usage = time.monotonic_ns(), resource.getrusage(resource.RUSAGE_CHILDREN)
    token = guard.dispatch("rust_memory_builder", execution_id)
    try:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, start_new_session=True)
        for name in streams:
            pipe = getattr(process, name)
            os.set_blocking(pipe.fileno(), False)
            selector.register(pipe, selectors.EVENT_READ, name)
        while selector.get_map() or process.poll() is None:
            now = time.monotonic_ns()
            if now >= deadline_ns and reason is None:
                reason = "child_deadline"
            if reason is not None and not killed:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                killed, cleanup_deadline = True, now+CLEANUP_NS
            if cleanup_deadline is not None and now >= cleanup_deadline:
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
                if len(raw) > remaining and reason is None:
                    reason = "child_pipe_budget"
        if time.monotonic_ns() >= deadline_ns and reason is None:
            reason = "child_deadline_after_io"
    except BaseException as error:
        caught = error
        reason = "child_exception:"+type(error).__name__
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                reason = "child_termination_unresolved"
        if process is not None:
            for name in streams:
                pipe = getattr(process, name)
                if pipe is not None and not pipe.closed:
                    pipe.close()
        selector.close()
        for stream in streams.values():
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
        # A constructor exception without an owned PID is not a quiescence proof.
        confirmed = process is not None and process.poll() is not None
        if confirmed:
            status = "returned" if process is not None and process.returncode == 0 and reason is None else "failed_confirmed_quiescent"
            guard.complete(token, status=status)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = dict(schema="hepta.memory-router.rust-child.v1", execution_id=execution_id,
        pid=None if process is None else process.pid,
        returncode=None if process is None else process.returncode,
        reason=reason, confirmed_quiescent=confirmed,
        stdout=dict(seen=seen["stdout"], stored=len(kept["stdout"]),
                    sha256=digest(bytes(kept["stdout"])), eof=eof["stdout"]),
        stderr=dict(seen=seen["stderr"], stored=len(kept["stderr"]),
                    sha256=digest(bytes(kept["stderr"])), eof=eof["stderr"]),
        wall_ns=time.monotonic_ns()-began,
        child_user_seconds=str(after.ru_utime-usage.ru_utime),
        child_system_seconds=str(after.ru_stime-usage.ru_stime),
        cpu_scope="parent process RUSAGE_CHILDREN delta, not a per-API clock",
        counts_after_unmatched_public_api_request="unknown",
        deadline_ns=deadline_ns)
    publish_json(directory/"CHILD_FINISH.json", receipt)
    if caught is not None and not isinstance(caught, Exception):
        raise caught
    return receipt
