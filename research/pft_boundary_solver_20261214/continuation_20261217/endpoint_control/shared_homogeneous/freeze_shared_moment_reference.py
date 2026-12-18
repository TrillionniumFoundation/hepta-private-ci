"""Run the exact shared-moment suite and freeze an honest execution receipt."""
import argparse
import datetime
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
PINNED_BLOBS = {
    "shared_moment_reachability.py": "a4459b4f3486a35af1c57f0d6e6c1396a4a5d1c3",
    "test_shared_moment_reachability.py": "d11a7547230fbbc4379f6d981e6a25f2e16deb4d",
}
SOURCE_NAMES = tuple(PINNED_BLOBS) + (Path(__file__).name,)


def describe(name):
    data = (ROOT / name).read_bytes()
    return {
        "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob_sha": hashlib.sha1(
            ("blob " + str(len(data)) + "\0").encode() + data).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--executor-label", default="unspecified")
    parser.add_argument("--receipt", default=str(ROOT / "SHARED_MOMENT_REFERENCE_RECEIPT.json"))
    args = parser.parse_args()
    receipt_path = Path(args.receipt)
    sources_before = {name: describe(name) for name in SOURCE_NAMES}
    pinned = all(sources_before[name]["git_blob_sha"] == sha
                 for name, sha in PINNED_BLOBS.items())
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    common = {
        "schema": "hepta.shared-linear-endpoint-reachability.execution-receipt.v1",
        "executor_label": args.executor_label,
        "python_executable": sys.executable,
        "python_version": platform.python_version(),
        "platform_system": platform.system(),
        "platform_machine": platform.machine(),
        "started_utc": started,
        "sources_before": sources_before,
        "pinned_source_blobs_match": pinned,
        "scope": {
            "reference_kind": "exact Fraction algebra for paired-row matrix controls",
            "real_model_training_executed": False,
            "native_ingress_changed": False,
            "scalar_affine_reference_changed": False,
            "external_source_truth_established": False,
            "sample_identity_or_overlap_verified": False,
            "general_minimum_energy_computed": False,
            "wall_time_is_a_speedup_claim": False,
        },
    }
    if not pinned:
        common.update(all_passed=False, execution_status="source_pin_mismatch",
                      tests_run=0)
        receipt_path.write_text(json.dumps(common, indent=2) + "\n")
        print(json.dumps({"all_passed": False, "receipt": str(receipt_path),
                          "execution_status": "source_pin_mismatch"}))
        return 2
    import test_shared_moment_reachability as test_module
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_module)
    stream = io.StringIO()
    begin = time.perf_counter_ns()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    elapsed = time.perf_counter_ns() - begin
    sources_after = {name: describe(name) for name in SOURCE_NAMES}
    unchanged = sources_before == sources_after
    passed = result.wasSuccessful() and unchanged
    common.update(
        all_passed=passed, execution_status="completed",
        finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        test_elapsed_ns=elapsed, tests_run=result.testsRun,
        failures=len(result.failures), errors=len(result.errors),
        skipped=len(result.skipped), unittest_output=stream.getvalue(),
        independent_test_evidence=test_module.TEST_EVIDENCE,
        sources_after=sources_after, sources_unchanged=unchanged,
    )
    receipt_path.write_text(json.dumps(common, indent=2) + "\n")
    receipt_bytes = receipt_path.read_bytes()
    print(json.dumps({
        "all_passed": passed, "tests_run": result.testsRun,
        "failures": len(result.failures), "errors": len(result.errors),
        "source_pins_match": pinned, "sources_unchanged": unchanged,
        "receipt": str(receipt_path),
        "receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest(),
        "evidence": test_module.TEST_EVIDENCE,
    }))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
