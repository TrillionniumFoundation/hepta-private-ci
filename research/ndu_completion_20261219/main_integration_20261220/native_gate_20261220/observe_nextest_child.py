#!/usr/bin/env python3
"""Observe raw subprocess.call returns without changing the repository launcher.

Used only as the explicit `python` variable for one scoped `just test` command.
The original run-nextest.py is executed unchanged with its original arguments.
The observer is copied outside the checkout before use. It does not set signal
handlers, retry a command, alter child arguments, or change nextest configuration.
"""

import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import time


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("expected the unchanged repository Python launcher")

    script = Path(sys.argv[1]).resolve()
    expected = os.environ["HEPTA_NATIVE_OBSERVER_SCRIPT_SHA256"]
    actual = hashlib.sha256(script.read_bytes()).hexdigest()
    if script.name != "run-nextest.py" or actual != expected:
        raise SystemExit("repository launcher identity does not match")

    audit_path = Path(os.environ["HEPTA_NATIVE_CHILD_RETURN_LOG"])
    # The containing task-owned directory is created by the job preflight.
    audit_fd = os.open(audit_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    original_call = subprocess.call
    call_number = 0

    def emit(event: dict) -> None:
        encoded = None
        # An ordinary construction or I/O error must not replace a child's
        # return or exception. Interrupts and SystemExit are not intercepted.
        try:
            event = {
                "schema": "hepta.ndu.raw-child-return-observation.v1",
                "monotonic_ns": time.monotonic_ns(),
                "observer_pid": os.getpid(),
                **event,
            }
            encoded = (json.dumps(event, sort_keys=True) + "\n").encode()
            view = memoryview(encoded)
            while view:
                count = os.write(audit_fd, view)
                if count <= 0:
                    raise OSError("zero-byte diagnostic write")
                view = view[count:]
            os.fsync(audit_fd)
        except Exception as error:
            try:
                print(
                    "HEPTA_CHILD_RETURN_LOG_ERROR " + type(error).__name__,
                    file=sys.stderr,
                    flush=True,
                )
            except Exception:
                pass
        if encoded is not None:
            try:
                sys.stderr.write("HEPTA_CHILD_RETURN " + encoded.decode())
                sys.stderr.flush()
            except Exception:
                pass

    def observed_call(*args, **kwargs):
        nonlocal call_number
        call_number += 1
        current = call_number
        argv = args[0] if args else kwargs.get("args")
        emit(
            {
                "event": "call_begin",
                "call_number": current,
                "argv": argv,
                "keyword_names": sorted(kwargs),
            }
        )
        try:
            result = original_call(*args, **kwargs)
        except Exception as error:
            emit(
                {
                    "event": "call_raised",
                    "call_number": current,
                    "exception_type": type(error).__name__,
                }
            )
            raise
        emit(
            {
                "event": "call_returned",
                "call_number": current,
                "raw_returncode": result,
            }
        )
        return result

    emit(
        {
            "event": "observer_begin",
            "original_script_sha256": actual,
            "original_script_argv": sys.argv[1:],
            "observer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "signal_handlers_installed": False,
            "automatic_retries": 0,
        }
    )
    sys.argv = sys.argv[1:]
    subprocess.call = observed_call
    try:
        runpy.run_path(str(script), run_name="__main__")
    finally:
        subprocess.call = original_call
        try:
            os.close(audit_fd)
        except OSError:
            pass


if __name__ == "__main__":
    main()
