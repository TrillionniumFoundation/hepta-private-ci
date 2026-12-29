"""One owned subprocess; retain timeout exception bytes and observed termination."""
from pathlib import Path
import subprocess
import time
from types import SimpleNamespace
from wsp_retention_io import error_record, write_bytes, write_json

PROFILE = "hepta.wsp-record-replay-child-retention.v1"
MAX_STREAM_BYTES = 4 * 1024 * 1024


class RetainedChildTimeout(TimeoutError):
    pass


def stream_bytes(value):
    if value is None:
        return b""
    if type(value) is not bytes:
        raise TypeError("Binary subprocess capture must return bytes or None")
    return value


def keep_exception(root, name, error):
    raw_out, raw_err = stream_bytes(error.stdout), stream_bytes(error.stderr)
    record = {"exception": error_record(error), "timeout_seconds": error.timeout,
              "stdout_was_none": error.stdout is None, "stderr_was_none": error.stderr is None}
    for label, raw in (("stdout", raw_out), ("stderr", raw_err)):
        record[label] = write_bytes(root / (name + "." + label + ".bin"), raw, limit=MAX_STREAM_BYTES)
    write_json(root / (name + ".json"), record)
    return raw_out, raw_err


def run_retained(argv, *, cwd, env, timeout, output, preexec_fn=None, cleanup_timeout=3.0):
    if (type(argv) not in (list, tuple) or not argv or any(type(x) is not str for x in argv)
            or type(timeout) not in (int, float) or not 0 < timeout <= 70
            or type(cleanup_timeout) not in (int, float) or not 0 < cleanup_timeout <= 3):
        raise ValueError("An explicit bounded single child request is required")
    root = Path(output)
    if not root.is_dir():
        raise ValueError("The caller must create a fresh output directory")
    write_json(root / "UPSTREAM_INTENT.json", {
        "schema": PROFILE, "argv": list(argv), "cwd": str(cwd),
        "timeout_seconds": timeout, "cleanup_timeout_seconds": cleanup_timeout,
        "automatic_restarts": 0,
    })
    process = None
    stdout = stderr = b""
    timed_out = False
    output_complete = False
    failure = None
    cleanup = {}
    began = time.monotonic()
    try:
        process = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, preexec_fn=preexec_fn)
        write_json(root / "UPSTREAM_STARTED.json", {"pid": process.pid, "inherits_supervisor_process_group": True})
        try:
            stdout, stderr = process.communicate(timeout=max(0.0, timeout - (time.monotonic() - began)))
            output_complete = True
        except subprocess.TimeoutExpired as error:
            timed_out = True
            failure = error
            # These exact exception fields are saved before attempting termination.
            stdout, stderr = keep_exception(root, "UPSTREAM_TIMEOUT_EXCEPTION", error)
            try:
                process.kill()
                cleanup["owned_child_kill_sent"] = True
            except ProcessLookupError:
                cleanup["owned_child_already_absent"] = True
            try:
                # Drain the same process once; communicate returns the whole capture.
                # Do not concatenate its bytes with the earlier exception prefix.
                stdout, stderr = process.communicate(timeout=cleanup_timeout)
                output_complete = True
            except subprocess.TimeoutExpired as cleanup_error:
                stdout, stderr = keep_exception(root, "UPSTREAM_CLEANUP_TIMEOUT_EXCEPTION", cleanup_error)
                cleanup["pipe_drain_completed"] = False
                try:
                    process.wait(timeout=cleanup_timeout)
                except subprocess.TimeoutExpired:
                    cleanup["termination_unconfirmed"] = True
    except BaseException as error:
        if failure is None:
            failure = error
        cleanup["outer_error"] = error_record(error)
        if process is not None and process.poll() is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=cleanup_timeout)
            except subprocess.TimeoutExpired:
                cleanup["termination_unconfirmed"] = True
    finally:
        stdout, stderr = stream_bytes(stdout), stream_bytes(stderr)
        out_pin = write_bytes(root / "upstream_stdout.txt", stdout, limit=MAX_STREAM_BYTES)
        err_pin = write_bytes(root / "upstream_stderr.txt", stderr, limit=MAX_STREAM_BYTES)
        code = process.poll() if process is not None else None
        terminal = {"schema": PROFILE, "exit_code": code,
            "state": ("timeout" if timed_out else "launch_failed" if process is None else
                      "capture_failed" if failure is not None else "exited_zero" if code == 0 else "exited_nonzero"),
            "timed_out": timed_out, "child_launched": process is not None,
            "termination_confirmed": process is not None and code is not None,
            "confirmation_scope": "owned Popen child reaped; no claim about a hostile detached descendant",
            "output_complete": output_complete, "wall_seconds": time.monotonic() - began,
            "stdout": out_pin, "stderr": err_pin, "cleanup": cleanup,
            "error": error_record(failure) if failure is not None else None,
            "automatic_restarts": 0}
        write_json(root / "UPSTREAM_TERMINAL.json", terminal)
    if timed_out:
        raise RetainedChildTimeout("Child timed out; exception bytes, surviving capture and terminal retained") from failure
    if failure is not None:
        raise failure
    return SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr,
                           wall_seconds=terminal["wall_seconds"], terminal=terminal)
