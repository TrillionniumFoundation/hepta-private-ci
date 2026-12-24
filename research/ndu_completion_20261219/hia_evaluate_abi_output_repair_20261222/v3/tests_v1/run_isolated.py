"""One isolated stdlib unittest entry; SOURCE ONLY until root dispatches it."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys
import time

PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
PINS = {
    "tree/hepta/hia_agent_process_output.py": "c9d4d94acf7234b904b3ac501b68ced3c968ac87a1c63263908b0eca96c3374f",
    "tree/hepta/hia_agent_runner.py": "d70491a65ce2e38882ee7d9a0b50d565f9281f321fc64e7278caf30d36fc898e",
    "tree/hepta/hia_agent_service.py": "79bf9cc72ca54883b27833702ec7603a9d0ccde463374cade94e45e672e2671d",
    "tests/abi_output_support.py": "52a4e9363a450b82aade0e025ef6daa51a999756ac964ceafc3b625b92ba981e",
    "tests/test_evaluate_admission.py": "5b625ecc0e802a39181e7c63992fab03135da033473fd385d64d766af089abf1",
    "tests/test_process_output.py": "ca7c8d72e0dfe7b7475f741aab6eb0e31c59fe52b864cf52a3f7efc7adab6254",
    "tests/test_runner_output.py": "90f520030a37b7fc21484a3ea6939f14a28d071641ce884ec1cf93404d0f5b77",
    "tests/fixtures/WORD_CASES.json": "44bdbd51c04a9052e8318a56b248a15961f2dfa80888ce265acc5bec963fe979",
    "tests/fixtures/workload_positive_12.json": "c14f9a2c3b7ed4d41cf1908a519c3da8ed37e44030fd1779e257714d886efd7e",
    "tests/fixtures/workload_negative_u64.json": "d727be41c8e919229f25984e09216069dc1a7d7dc49312c2738e37833154d292",
    "tests/fixtures/workload_above_u64_max.json": "9b335a6c271112c72c4f37abba09ce58c28782a124597c2dca4221282d2cb14b",
    "tests/fixtures/workload_floating_number.json": "596151055fc53565ffc05b4b0524b421e6f247c3046732c212e6385580a3c377",
    "tests/fixtures/workload_boolean_as_integer.json": "ea3eb3d24bfe6b4af6caeed56a54b1e7c89c7dfd77e2722e3d4ad856eb58799a",
}


def main():
    started = time.monotonic_ns()
    if sys.version_info < (3, 11) or len(sys.argv) != 3:
        raise RuntimeError("isolated invocation contract")
    if sha256(Path(sys.executable).read_bytes()).hexdigest() != PYTHON_SHA:
        raise RuntimeError("pinned Python identity differs")
    if any(k.startswith(("HEPTA_", "HIA_")) for k in os.environ):
        raise RuntimeError("isolated qualification must not select installed native profiles")
    supplied = {"tree": Path(sys.argv[1]), "tests": Path(sys.argv[2])}
    roots = {key: value.resolve(strict=True) for key, value in supplied.items()}
    if roots != supplied or not all(value.is_dir() for value in roots.values()):
        raise RuntimeError("qualification roots must be explicit canonical directories")
    def identities():
        result = {}
        for role, expected in PINS.items():
            group, relative = role.split("/", 1)
            path = roots[group] / relative
            if path.resolve(strict=True) != path or not path.is_file():
                raise RuntimeError("qualification file is not canonical")
            result[role] = sha256(path.read_bytes()).hexdigest()
            if result[role] != expected:
                raise RuntimeError("qualification input identity differs: " + role)
        return result
    before = identities()
    sys.path[:0] = [str(roots["tree"]), str(roots["tests"])]
    import unittest
    suite = unittest.defaultTestLoader.discover(str(roots["tests"]), pattern="test_*.py")
    if suite.countTestCases() != 31:
        raise RuntimeError("complete fixed test collection required")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    after = identities()
    passed = result.wasSuccessful() and result.testsRun == 31 and not result.skipped
    print(json.dumps({"schema": "ndu.hia.abi-output-isolated-tests.v1",
        "passed": passed, "methods": result.testsRun, "errors": len(result.errors),
        "failures": len(result.failures), "skipped": len(result.skipped),
        "source_identities_equal": before == after, "pinned_inputs": len(PINS),
        "elapsed_ns": time.monotonic_ns() - started,
        "fixture_Popen_only": True, "planned_external_Core_Native_HIA_calls": 0}, sort_keys=True), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
