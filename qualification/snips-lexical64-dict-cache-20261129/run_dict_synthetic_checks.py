"""Prove module paths and select exactly six checks before invoking any case."""
import importlib
import json
import sys
from pathlib import Path
import unittest

from dict_common import BASELINE, ROOT, software_check, source_check

CASE_NAMES = (
    "test_dict_semantics.DictCacheSemantics.test_unicode_and_utf8_boundaries_equal_original_for_two_seeds",
    "test_dict_semantics.DictCacheSemantics.test_full_generation_clear_preserves_original_feature_bytes",
    "test_dict_semantics.DictCacheSemantics.test_zero_code_uses_hit_path",
    "test_dict_semantics.DictCacheSemantics.test_each_invocation_recomputes_its_first_mapping",
    "test_dict_claim_runner.CaseClaim.test_claim_is_written_before_spawn_and_completed_claim_is_not_replayed",
    "test_dict_claim_runner.CaseClaim.test_interruption_after_claim_is_unknown_and_refuses_resume",
)


def main():
    _, harness_sha, _ = source_check()
    importlib.import_module("test_dict_semantics")
    importlib.import_module("test_dict_claim_runner")
    expected = {
        "test_dict_semantics": ROOT / "test_dict_semantics.py",
        "test_dict_claim_runner": ROOT / "test_dict_claim_runner.py",
        "dict_cache_features": ROOT / "dict_cache_features.py",
        "dict_common": ROOT / "dict_common.py",
        "run_dict_experiment": ROOT / "run_dict_experiment.py",
        "study_common": BASELINE / "study_common.py",
    }
    observed = {name: str(Path(sys.modules[name].__file__).resolve()) for name in expected}
    if observed != {name: str(path.resolve()) for name, path in expected.items()}:
        raise ValueError("synthetic check module source mismatch")
    forbidden = (
        "test_case_claim", "run_experiment", "test_cache_claim_runner", "run_cache_experiment",
        "cache_common", "cache_features", "cache_worker", "test_cache_semantics",
    )
    if any(name in sys.modules for name in forbidden):
        raise ValueError("an earlier study's fixture, candidate or runner was unexpectedly imported")
    environment_sha = software_check(sys.modules["numpy"])
    suite = unittest.defaultTestLoader.loadTestsFromNames(CASE_NAMES)
    actual_names = [case.id() for group in suite for case in group]
    if actual_names != list(CASE_NAMES):
        raise ValueError("loaded cases differ from the six explicit frozen names")
    print(json.dumps({
        "new_harness_sha256": harness_sha, "environment_sha256": environment_sha,
        "module_paths_before_tests": observed, "fully_qualified_cases": actual_names,
        "old_claim_and_cache_modules_absent": True,
    }, sort_keys=True), flush=True)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() and result.testsRun == 6 else 1)


if __name__ == "__main__":
    main()
