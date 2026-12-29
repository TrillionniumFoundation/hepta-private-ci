"""One isolated child, dependency identity, then one scientific runpy entry."""
import json
import os
from pathlib import Path
import runpy
import sys
import time

source, output, freeze, freeze_sha, profile_file = sys.argv[1:]
started = time.monotonic()
record = {"schema": "ndu.heterogeneous-launcher.v1", "complete": False,
          "first_error": None, "cleanup_errors": [], "scientific_runpy_calls": 0,
          "python": sys.version, "executable": sys.executable,
          "isolated": sys.flags.isolated, "dont_write_bytecode": sys.dont_write_bytecode}
status = 1
try:
    if sys.version_info[:3] != (3, 14, 4) or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise RuntimeError("required Python 3.14.4 -I -B profile mismatch")
    import numpy
    import scipy
    record["numpy"], record["scipy"] = numpy.__version__, scipy.__version__
    if (record["numpy"], record["scipy"]) != ("2.3.5", "1.16.3"):
        raise RuntimeError("required NumPy/SciPy profile mismatch; no fallback")
    sys.path.insert(0, source)
    sys.argv = ["heterogeneous_control.supplement", "--output", output,
                "--source-freeze", freeze, "--freeze-sha256", freeze_sha]
    record["scientific_runpy_calls"] = 1
    record["runpy_started_monotonic"] = time.monotonic()
    try:
        runpy.run_module("heterogeneous_control.supplement", run_name="__main__", alter_sys=True)
        status = 0
    except SystemExit as exit_result:
        if exit_result.code is None:
            status = 0
        elif isinstance(exit_result.code, int):
            status = exit_result.code
        else:
            raise RuntimeError("noninteger scientific exit") from exit_result
    record["complete"] = True
except BaseException as error:
    record["first_error"] = {"type": type(error).__name__, "message": str(error)}
finally:
    record["returncode"] = status
    record["wall_seconds"] = time.monotonic()-started
    fd, primary = None, None
    try:
        raw = (json.dumps(record, sort_keys=True, separators=(",", ":"))+"\n").encode()
        fd = os.open(profile_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        written = 0
        while written < len(raw):
            count = os.write(fd, raw[written:])
            if count <= 0:
                raise OSError("launcher short write")
            written += count
        os.fsync(fd)
    except BaseException as error:
        primary = error
        record["cleanup_errors"].append({"type": type(error).__name__, "message": str(error)})
        status = 1
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                record["cleanup_errors"].append({"type": type(error).__name__, "message": str(error)})
                status = 1
        if record["cleanup_errors"]:
            print(json.dumps({"launcher_primary": record["first_error"],
                              "cleanup_errors": record["cleanup_errors"]}), file=sys.stderr, flush=True)
raise SystemExit(status)
