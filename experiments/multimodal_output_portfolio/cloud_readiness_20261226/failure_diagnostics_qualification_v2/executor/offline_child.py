#!/usr/bin/env python3
"""Isolated offline driver boundary. Never import an installed provider module."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
import sysconfig
import traceback

DRIVER_SHA256 = "78bc586b12f8fa88f474c50f4dbcfad13519dc047b16dc9a9882df7638102b71"
PYTHON_SHA256 = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"


def save(path, value):
    data = (json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    args = parser.parse_args()
    source, output, runtime = (item.resolve() for item in (args.source, args.output, args.runtime))
    if output.exists() or not source.is_dir() or not runtime.is_dir():
        raise ValueError("Fresh output and existing isolated roots required")
    executable = Path(sys.executable).resolve()
    if hashlib.sha256(executable.read_bytes()).hexdigest() != PYTHON_SHA256:
        raise ValueError("Frozen Python executable SHA mismatch")
    if sys.version_info[:3] != (3, 14, 4) or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        raise ValueError("Frozen isolated stdlib-only interpreter required")
    driver = source / "executor" / "qualified_driver.py"
    if hashlib.sha256(driver.read_bytes()).hexdigest() != DRIVER_SHA256:
        raise ValueError("Frozen driver SHA mismatch")
    stdlib = Path(sysconfig.get_path("stdlib")).resolve()
    allowed_reads = (source, output, runtime, stdlib)
    allowed_writes = (output, runtime)
    observations = {"blocked_events": [], "allowed_opens": 0,
                    "network_events": 0, "process_events": 0}
    network_events = {"socket.__new__", "socket.connect", "socket.connect_ex",
                      "socket.bind", "socket.getaddrinfo", "socket.gethostbyname",
                      "socket.gethostbyaddr", "socket.getnameinfo", "socket.sendto"}
    process_events = {"subprocess.Popen", "os.system", "os.exec", "os.posix_spawn",
                      "os.posix_spawnp", "os.fork", "os.forkpty", "ctypes.dlopen",
                      "ctypes.dlsym"}

    def within(path, roots):
        return any(path == root or root in path.parents for root in roots)

    def audit(event, values):
        if event in network_events or event in process_events:
            key = "network_events" if event in network_events else "process_events"
            observations[key] += 1
            observations["blocked_events"].append({"event": event})
            raise RuntimeError("Offline execution forbids network/process/native-loader activity")
        if event == "open":
            path, mode, flags = values
            if type(path) is int:
                if path not in (0, 1, 2):
                    raise RuntimeError("Unadmitted file descriptor open")
                return
            if not isinstance(path, (str, bytes)):
                raise RuntimeError("Unadmitted open path")
            resolved = Path(os.fsdecode(path)).resolve()
            writing = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            roots = allowed_writes if writing else allowed_reads
            if not within(resolved, roots):
                observations["blocked_events"].append({"event": "open", "writing": writing})
                raise RuntimeError("Offline execution rejected a path outside its isolated roots")
            observations["allowed_opens"] += 1
        if event in {"os.mkdir", "os.remove", "os.rmdir", "os.rename", "os.replace"}:
            path = values[0]
            if not isinstance(path, (str, bytes)):
                raise RuntimeError("Unadmitted mutation path")
            resolved = Path(os.fsdecode(path)).resolve()
            if not within(resolved, allowed_writes):
                observations["blocked_events"].append({"event": event})
                raise RuntimeError("Offline execution rejected a filesystem mutation")

    save(runtime / "INTERPRETER.json", {"executable": str(executable),
         "executable_sha256": PYTHON_SHA256, "python_version": sys.version,
         "isolated": True, "no_site": True, "dont_write_bytecode": True,
         "stdlib": str(stdlib), "driver_sha256": DRIVER_SHA256,
         "source": str(source), "output": str(output)})
    sys.addaudithook(audit)
    error = None
    try:
        sys.argv = [str(driver), "--source", str(source / "candidate_v1" / "candidate"),
                    "--output", str(output)]
        runpy.run_path(str(driver), run_name="__main__")
    except BaseException as exc:
        error = {"type": type(exc).__name__, "traceback": traceback.format_exc()}
        save(runtime / "ERROR.original.json", error)
        traceback.print_exc()
    result = {"schema": "cloud-readiness.offline-audit-boundary.v1",
              "passed": error is None and not observations["blocked_events"],
              "error": error, "observations": observations,
              "scope": "Closed source plus Python audit-event enforcement, not an OS malicious-code sandbox",
              "credentials_or_account_configuration_opened": False,
              "installed_provider_modules_imported": False,
              "provider_or_cloud_calls": 0}
    save(runtime / "GUARD_RESULT.json", result)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
