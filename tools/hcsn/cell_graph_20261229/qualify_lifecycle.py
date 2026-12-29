"""Record actual original and lifecycle regressions without replacing old runs."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import platform
import resource
import sys
import threading
import time
import unittest
from unittest.mock import patch

import native_fixed_gain
import test_native_fixed_gain_lifecycle


def qualify(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    paths = [
        "native_fixed_gain.py", "test_native_fixed_gain.py",
        "test_native_fixed_gain_lifecycle.py", "qualify_lifecycle.py",
        "gain_bounds.py", "qualify.py", "qualify_native.py",
    ]
    sources = {}
    for name in paths:
        raw = Path(__file__).with_name(name).read_bytes()
        sources[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    actual_step = native_fixed_gain.NativeFixedGain.step
    count = [0]
    counter_lock = threading.Lock()

    def counted_step(self, *args):
        result = actual_step(self, *args)
        with counter_lock:
            count[0] += 1
        return result

    suite = unittest.TestSuite()
    for module in ("test_native_fixed_gain", "test_native_fixed_gain_lifecycle"):
        suite.addTests(unittest.defaultTestLoader.loadTestsFromName(module))
    stream = io.StringIO()
    start = time.perf_counter_ns()
    cpu = time.process_time_ns()
    children_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    with patch.object(native_fixed_gain.NativeFixedGain, "step", counted_step):
        result = unittest.TextTestRunner(verbosity=2, stream=stream).run(suite)
    children_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    elapsed = time.perf_counter_ns() - start
    transcript = stream.getvalue()
    (output / "unittest.log").write_text(transcript)
    summary = {
        "schema": "hepta.fixed-gain.lifecycle-qualification.v1",
        "status": "passed" if result.wasSuccessful() else "failed",
        "tests_run": result.testsRun, "failures": len(result.failures),
        "errors": len(result.errors), "skipped": len(result.skipped),
        "completed_real_native_calls_in_parent": count[0],
        "original_isolated_abort_cases": 8,
        "lifecycle_observed": test_native_fixed_gain_lifecycle.OBSERVED,
        "source_manifest": sources,
        "original_numeric_evidence_pins": native_fixed_gain.PINS,
        "environment": {
            "python": sys.version, "system": platform.system(),
            "machine": platform.machine(), "libc": list(platform.libc_ver()),
        },
        "costs": {
            "observed_test_wall_ns": elapsed,
            "observed_parent_cpu_ns": time.process_time_ns() - cpu,
            "observed_children_cpu_seconds": (
                children_after.ru_utime + children_after.ru_stime
                - children_before.ru_utime - children_before.ru_stime),
            "external_model_and_discovery_cost": None,
            "full_research_cost_complete": False,
        },
        "raw_log_sha256": hashlib.sha256(transcript.encode()).hexdigest(),
        "historical_runs_replaced": False,
        "numeric_core_or_native_image_changed": False,
        "new_hia_proof_execution": False,
        "rsi_improvement_established": False,
    }
    (output / "RESULT.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.output)
    print(json.dumps({
        key: result[key] for key in (
            "status", "tests_run", "failures", "errors", "skipped",
            "completed_real_native_calls_in_parent", "costs")
    }, sort_keys=True))
    raise SystemExit(0 if result["status"] == "passed" else 1)
