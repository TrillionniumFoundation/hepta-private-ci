"""Single-attempt runner; retains failure reports and all operation counts."""

import cProfile
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback
import unittest

BASE = Path(__file__).resolve().parent
EXPECTED = {"probability_interval_acceptance.py":"15ad7b27cfd70838770e2fe47c38624948d0c035b7ca2eb452f4b5903c3e33ba","test_probability_interval_acceptance.py":"39a7e235468221d888195203d12c0b8ab7e17b6a7f17a91d25833c3fe6deb3c2","INTERVAL_ACCEPTANCE_SPEC_V1.md":"3e1de37d2f2157f159e96fd17d441c6cf935777cdf76fc0266a6ef8fc2526077"}
SOURCE_COMMIT = "ed73484ab4e69cf79a1397a5acebd7ce9570600c"


def main():
    marker = BASE / "INTERVAL_RUN_STARTED.json"
    with marker.open("x") as stream:
        json.dump({"schema": "pft.interval.run-started.v1", "source_commit": SOURCE_COMMIT}, stream)
        stream.flush()
        os.fsync(stream.fileno())
    for name, digest in EXPECTED.items():
        if hashlib.sha256((BASE / name).read_bytes()).hexdigest() != digest:
            raise ValueError("frozen input differs: " + name)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(BASE))
    profile = cProfile.Profile()
    output = io.StringIO()
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    error = None
    result = None
    test_module = None
    profile.enable()
    try:
        test_module = importlib.import_module("test_probability_interval_acceptance")
        suite = unittest.defaultTestLoader.loadTestsFromModule(test_module)
        result = unittest.TextTestRunner(stream=output, verbosity=2).run(suite)
    except BaseException:
        error = traceback.format_exc()
    finally:
        profile.disable()
    calls = {}
    for entry in profile.getstats():
        code = entry.code
        if hasattr(code, "co_filename") and Path(code.co_filename).name == "probability_interval_acceptance.py":
            calls[code.co_name] = calls.get(code.co_name, 0) + entry.callcount
    status = "passed" if result is not None and result.wasSuccessful() and error is None else "failed"
    report = {
        "schema": "pft.interval.functional-checks.v1",
        "status": status,
        "source_commit": SOURCE_COMMIT,
        "source_sha256": EXPECTED,
        "python": sys.version,
        "platform": platform.platform(),
        "wall_seconds_including_profile_and_import": time.perf_counter() - start_wall,
        "cpu_seconds_including_profile_and_import": time.process_time() - start_cpu,
        "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "tests_run": result.testsRun if result is not None else 0,
        "failures": len(result.failures) if result is not None else None,
        "errors": len(result.errors) if result is not None else None,
        "traceback": error,
        "raw_unittest_output": output.getvalue(),
        "profiled_actual_function_calls": calls,
        "update_calls": getattr(test_module, "CALLS", None),
        "observations": getattr(test_module, "OBSERVATIONS", None),
        "quality_dataset_reads": 0,
        "fit_calls": 0,
        "scope": "synthetic functional verification; no generalization or native floating claim",
    }
    with (BASE / "INTERVAL_ACCEPTANCE_CHECKS.json").open("x") as stream:
        json.dump(report, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({key: report[key] for key in ("status", "tests_run", "update_calls", "profiled_actual_function_calls")}, sort_keys=True))
    return 0 if status == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

