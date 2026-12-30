"""Run this frozen mathematical-reference suite into a fresh evidence directory."""

import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import unittest


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parent
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    manifest_path = root / "SOURCE_FREEZE_V2.json"
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    manifest_before = hashlib.sha256(manifest_bytes).hexdigest()
    start = time.perf_counter()
    started_utc = datetime.now(timezone.utc).isoformat()
    before = {item["path"]: digest(root / item["path"]) for item in manifest["files"]}
    if before != {item["path"]: item["sha256"] for item in manifest["files"]}:
        raise RuntimeError("frozen source identity mismatch")
    required_env = protocol["execution"]["cpu_thread_environment"]
    if any(os.environ.get(key) != value for key, value in required_env.items()):
        raise RuntimeError("declared single-thread environment is required")
    suite = unittest.TestSuite()
    for name in protocol["test_modules"]:
        module = importlib.import_module(__package__ + "." + name)
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
    with (args.output / "test_log.txt").open("w") as stream:
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    from .near_gap_analysis import parameter_comparison
    from .reference import assess_head_delta, reachable_space, word_features
    from .witnesses import common_invariant_positive, mixed_sequence_counterexample
    import numpy as np
    import scipy

    examples = {}
    for name, factory, delta in (
        ("mixed", mixed_sequence_counterexample, ((1, 0),)),
        ("positive", common_invariant_positive, ((Fraction(1, 16), Fraction(-1, 32), 0),)),
    ):
        system = factory()
        space = reachable_space(system)
        examples[name] = {
            "assessment": assess_head_delta(system, space, delta),
            "reachable_basis": [[str(x) for x in column] for column in space.basis],
            "witness_words": [list(word) for word in space.witness_words],
            "feature_columns": [[str(x) for x in column] for column in space.feature_columns],
            "head_nullspace": [[str(x) for x in column] for column in space.head_nullspace],
            "ab_features": [[str(x) for x in column] for column in word_features(system, ("a", "b"))],
        }
    near = parameter_comparison()
    after = {item["path"]: digest(root / item["path"]) for item in manifest["files"]}
    observed_threads = None
    try:
        from threadpoolctl import threadpool_info
        observed_threads = threadpool_info()
    except ImportError:
        pass
    manifest_after = digest(manifest_path)
    elapsed = time.perf_counter() - start
    success = (result.wasSuccessful() and result.testsRun == protocol["expected_tests"]
               and len(result.skipped) == protocol["required_skips"] and before == after
               and manifest_before == manifest_after)
    record = {
        "schema": "hepta.recurrent-protection.finite-alphabet.reference-result.v2",
        "success": success,
        "started_utc": started_utc,
        "tests_run": result.testsRun,
        "failures": len(result.failures), "errors": len(result.errors),
        "skips": len(result.skipped),
        "manifest_sha256": manifest_before,
        "manifest_sha256_after": manifest_after,
        "source_hashes_before": before, "source_hashes_after": after,
        "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
        "platform": platform.platform(),
        "thread_environment": {key: os.environ.get(key) for key in required_env},
        "observed_threadpools": observed_threads,
        "elapsed_seconds": elapsed,
        "max_rss_kib_on_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "timing_scope": "source verification, test imports, all tests, example reports and post-source checks; excludes interpreter startup, argument parsing and final output writing",
        "brute_test_asserted_words": 252,
        "brute_test_asserted_token_positions_per_evaluator": 1284,
        "counts_are_not_total_suite_flops": True,
        "actual_torch_model_calls": 0, "optimizer_steps": 0,
        "production_installs": 0, "cloud_execution_claimed": False,
        "examples": examples, "near_branch_comparisons": near,
        "unbounded_floating_point_protection_established": False,
        "quality_improvement_claimed": False,
    }
    (args.output / "result.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: record[key] for key in (
        "success", "tests_run", "failures", "errors", "skips", "manifest_sha256",
        "elapsed_seconds", "max_rss_kib_on_linux", "actual_torch_model_calls")}, indent=2))
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
