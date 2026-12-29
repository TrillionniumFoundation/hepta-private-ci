"""Recheck fixed recording tests; this is a new CPU run, not old evidence."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import types
import unittest

EXPECTED = {
    "failure_recording.py": "22e7cfe8b95cbce271a39d2629104114927a9b01",
    "test_failure_recording.py": "5925d9ba6c87e7edfe1fb945b531866469624538",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-directory", required=True, type=Path)
    parser.add_argument("--output-directory", required=True, type=Path)
    args = parser.parse_args()
    args.output_directory.mkdir(parents=True, exist_ok=False)
    sources = {}
    for name, expected in EXPECTED.items():
        raw = (args.source_directory / name).read_bytes()
        git_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if git_blob != expected:
            raise RuntimeError("fixed source mismatch: " + name)
        sources[name] = {"git_blob": git_blob, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    import numpy as np
    package = types.ModuleType("hepta_recording_audit")
    package.__path__ = [str(args.source_directory.resolve())]
    sys.modules[package.__name__] = package
    spec = importlib.util.spec_from_file_location(
        package.__name__ + ".test_failure_recording", args.source_directory / "test_failure_recording.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    def flatten(value):
        if isinstance(value, unittest.TestSuite):
            return [name for child in value for name in flatten(child)]
        return [value.id()]
    names = flatten(suite)
    if len(names) != 12:
        raise RuntimeError("expected exactly 12 frozen tests")
    log = io.StringIO()
    started = datetime.now(timezone.utc).isoformat()
    wall, cpu = time.perf_counter(), time.process_time()
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
    log_path = args.output_directory / "tests.log"
    log_path.write_text(log.getvalue())
    report = {
        "schema": "hepta.failure-recording-fresh-local-tests.v1",
        "source_revision": "20be00585afe3f97c1dcabce32d63e714f314b15",
        "fresh_execution_this_delivery": True,
        "scope": "CPU/NumPy recording helper only; no HCSN model or GPU execution; not recovery of historical test logs",
        "sources": sources, "started_utc": started,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version, "numpy": np.__version__, "platform": platform.platform(),
        "test_names": names, "tests_run": result.testsRun,
        "failures": result.failures, "errors": result.errors, "skipped": result.skipped,
        "passed": result.wasSuccessful() and result.testsRun == 12 and not result.skipped,
        "unittest_wall_seconds": wall, "unittest_process_cpu_seconds": cpu,
        "log_sha256": hashlib.sha256(log_path.read_bytes()).hexdigest(),
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    (args.output_directory / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
