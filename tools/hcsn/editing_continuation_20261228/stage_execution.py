"""Retain stage output and failure facts before propagating qualification errors."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback


def _write_raw(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _describe(error):
    return {
        "type": type(error).__name__,
        "message": str(error),
        "repr": repr(error),
        "traceback": "".join(traceback.format_exception(error)),
    }


def run_recorded_stage(command, output, stage, report, save_report, *, timeout_seconds):
    """Use byte capture; preserve failures and never retry or continue a failed stage."""
    output = Path(output)
    if not stage.isidentifier():
        raise ValueError("stage must be a simple identifier")
    started = time.perf_counter()
    result = None
    primary = None
    primary_traceback = None
    captured = {"stdout": None, "stderr": None}
    try:
        result = subprocess.run(command, capture_output=True, text=False, timeout=timeout_seconds)
        captured.update(stdout=result.stdout, stderr=result.stderr)
        if result.returncode:
            primary = RuntimeError("stage failed: " + stage)
    except BaseException as error:
        primary, primary_traceback = error, error.__traceback__
        if isinstance(error, subprocess.TimeoutExpired):
            captured.update(stdout=error.output, stderr=error.stderr)
    entry = {
        "schema": "hepta.hcsn.edited-session.stage-capture.v2",
        "stage": stage,
        "command": list(command),
        "timeout_seconds": timeout_seconds,
        "timed_out": isinstance(primary, subprocess.TimeoutExpired),
        "returncode": result.returncode if result is not None else None,
        "subprocess_wall_seconds": time.perf_counter() - started,
        "process_observation": "subprocess.run returned or raised; no descendant lease or exact PID accounting",
        "exception": _describe(primary) if primary is not None else None,
        "streams": {},
        "retention_errors": [],
    }
    report["stages"].append(entry)
    if primary is not None:
        try:
            sys.stderr.write(json.dumps({"stage": stage, "primary_error": entry["exception"]},
                                        sort_keys=True, allow_nan=False) + "\n")
            sys.stderr.flush()
        except BaseException as error:
            entry["retention_errors"].append({"artifact": "early-stderr", "error": _describe(error)})
    for name, original in captured.items():
        path = output / (stage + "." + name)
        info = {"present": original is not None, "path": path.name, "saved": False}
        entry["streams"][name] = info
        try:
            if original is not None and type(original) is not bytes:
                raise TypeError("byte capture produced a non-bytes stream")
            raw = original if original is not None else b""
            info.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
            _write_raw(path, raw)
            info["saved"] = True
        except BaseException as error:
            entry["retention_errors"].append({"artifact": path.name, "error": _describe(error)})
    entry["external_wall_seconds"] = time.perf_counter() - started
    entry["wall_scope"] = "through raw-prefix retention; excludes final stage/EXECUTION publication"
    stage_record = output / (stage + ".PROCESS.json")
    try:
        _write_raw(stage_record, (json.dumps(entry, sort_keys=True, indent=2,
                                            allow_nan=False) + "\n").encode("utf-8"))
    except BaseException as error:
        entry["retention_errors"].append({"artifact": stage_record.name, "error": _describe(error)})
    try:
        save_report(output / "EXECUTION.json", report)
    except BaseException as error:
        entry["retention_errors"].append({"artifact": "EXECUTION.json", "error": _describe(error)})
    if entry["retention_errors"]:
        try:
            sys.stderr.write(json.dumps({"stage": stage, "retention_errors": entry["retention_errors"]},
                                        sort_keys=True, allow_nan=False) + "\n")
            sys.stderr.flush()
        except BaseException:
            pass
    if primary is not None:
        raise primary.with_traceback(primary_traceback)
    if entry["retention_errors"]:
        raise RuntimeError("stage evidence retention failed: " + stage)
    return result
