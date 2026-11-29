"""Select the six frozen checks and prove module paths before running any test."""
import importlib
import json
import sys
from pathlib import Path
import unittest

from cache_common import BASELINE, ROOT, source_check

CASE_NAMES = (
    "test_cache_semantics.CacheSemantics.test_64_byte_boundary_and_domain_separation",
    "test_cache_semantics.CacheSemantics.test_full_key_equality_prevents_crc_collision_hits",
    "test_cache_semantics.CacheSemantics.test_original_feature_bytes_on_unicode_repetition_and_long_words",
    "test_cache_semantics.CacheSemantics.test_per_call_cache_is_fresh_and_retained_bound_is_enforced",
    "test_cache_claim_runner.CaseClaim.test_claim_is_written_before_spawn_and_completed_claim_is_not_replayed",
    "test_cache_claim_runner.CaseClaim.test_interruption_after_claim_is_unknown_and_refuses_resume",
)


def main():
    _, harness_sha, _ = source_check()
    importlib.import_module("test_cache_semantics")
    importlib.import_module("test_cache_claim_runner")
    expected = {
        "test_cache_semantics": ROOT / "test_cache_semantics.py",
        "test_cache_claim_runner": ROOT / "test_cache_claim_runner.py",
        "cache_features": ROOT / "cache_features.py",
        "run_cache_experiment": ROOT / "run_cache_experiment.py",
        "study_common": BASELINE / "study_common.py",
    }
    observed = {name: str(Path(sys.modules[name].__file__).resolve()) for name in expected}
    if observed != {name: str(path.resolve()) for name, path in expected.items()}:
        raise ValueError("synthetic check module source mismatch")
    if "test_case_claim" in sys.modules or "run_experiment" in sys.modules:
        raise ValueError("old claim fixture or old runner was unexpectedly imported")
    suite = unittest.defaultTestLoader.loadTestsFromNames(CASE_NAMES)
    actual_names = [case.id() for group in suite for case in group]
    if actual_names != list(CASE_NAMES):
        raise ValueError("loaded cases differ from the six explicit frozen names")
    print(json.dumps({
        "new_harness_sha256": harness_sha, "module_paths_before_tests": observed,
        "fully_qualified_cases": actual_names, "old_claim_modules_absent": True,
    }, sort_keys=True), flush=True)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() and result.testsRun == 6 else 1)


if __name__ == "__main__":
    main()
