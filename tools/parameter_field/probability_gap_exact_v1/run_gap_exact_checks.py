"""Run frozen synthetic exact-gap checks; preserve one new receipt."""
import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import platform
import re
import sys
import time
import traceback
import unittest

EXPECTED_TESTS = 7
FILES = ("probability_gap_exact.py", "test_probability_gap_exact.py",
         "GAP_EXACT_SPEC_V1.md", "run_gap_exact_checks.py")


def source_hashes(directory):
    return {name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in FILES}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--output", default="GAP_EXACT_FUNCTIONAL_CHECKS.json")
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.frozen_commit):
        parser.error("--frozen-commit must be a full lowercase 40-hex identifier")
    output = Path(args.output)
    if output.exists():
        raise FileExistsError("Receipt already exists; do not overwrite a prior run")
    directory = Path(__file__).resolve().parent
    before = source_hashes(directory)
    started = datetime.now(timezone.utc).isoformat()
    wall_start, cpu_start = time.perf_counter(), time.process_time()
    stream = io.StringIO()
    result, tests_module, exception, fresh_import = None, None, None, False
    try:
        names = ("probability_gap_exact", "test_probability_gap_exact")
        if any(name in sys.modules for name in names):
            raise RuntimeError("Use a fresh process; target modules were already imported")
        fresh_import = True
        sys.path.insert(0, str(directory))
        import test_probability_gap_exact as tests_module
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(tests_module.ExactGapTests)
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    except Exception:
        exception = traceback.format_exc()
    wall_seconds, cpu_seconds = time.perf_counter() - wall_start, time.process_time() - cpu_start
    after = source_hashes(directory)
    reports = tests_module.REPORTS if tests_module is not None else []
    rejections = tests_module.REJECTIONS if tests_module is not None else []
    passed = (result is not None and result.wasSuccessful() and result.testsRun == EXPECTED_TESTS
              and not result.skipped and exception is None and before == after)
    receipt = {
        "schema": "hepta.probability-exact-gap-functional-checks.v1",
        "declared_frozen_commit": args.frozen_commit,
        "declared_commit_verified_against_remote": False,
        "started_utc": started, "finished_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(), "fresh_import_checked": fresh_import,
        "status": "passed" if passed else "failed",
        "tests_run": result.testsRun if result is not None else 0, "expected_test_methods": EXPECTED_TESTS,
        "skipped": [{"test": str(t), "reason": reason} for t, reason in result.skipped] if result else [],
        "failures": [{"test": str(t), "traceback": text} for t, text in result.failures] if result else [],
        "errors": [{"test": str(t), "traceback": text} for t, text in result.errors] if result else [],
        "exception": exception, "test_log": stream.getvalue(),
        "wall_seconds": wall_seconds, "cpu_seconds": cpu_seconds,
        "source_sha256_before": before, "source_sha256_after": after,
        "source_unchanged_during_run": before == after,
        "successful_reported_api_calls": len(reports), "expected_rejections_observed": rejections,
        "rational_operations_in_successful_reported_calls":
            sum(report["budget"]["rational_operations"] for report in reports),
        "api_reports": reports,
        "execution_scope": "finite synthetic rational fixtures and rejection checks",
        "model_training_or_quality_evaluation": False, "original_data_authentication": False,
        "ideal_gaussian_or_libm_verification": False, "automatic_pon_credit": False,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(receipt, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps({"status": receipt["status"], "tests_run": receipt["tests_run"],
                      "receipt": str(output), "wall_seconds": wall_seconds, "cpu_seconds": cpu_seconds}))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
