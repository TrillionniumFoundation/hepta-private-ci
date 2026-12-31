"""Three scoped stdlib-only hardening checks; no numerical/model imports."""
import errno
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("pft_extractor_v4_under_test", ROOT/"extract_features.py")
extractor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(extractor)
OBSERVATIONS = {}


def version_spec(packages):
    frozen = {"python": ".".join(map(str, sys.version_info[:3])), "packages": dict(sorted(packages.items()))}
    return {"expected_python_version": frozen["python"],
            "expected_package_versions": frozen["packages"],
            "expected_runtime_versions_sha256": hashlib.sha256(extractor.canonical(frozen)).hexdigest()}


def terminal_fault_child(mode):
    with tempfile.TemporaryDirectory(prefix="pft-v4-terminal-fault-") as directory:
        output = Path(directory)
        receipt = extractor.Receipt(output)
        receipt.data["fixture_kind"] = "STDLIB_CALLBACKS_NOT_MODEL_EXECUTION"
        receipt.checked_call("model_load", lambda: "fixture-loaded", lambda value: value)
        original_error = None
        if mode == "existing_error":
            def fail_validation(value):
                raise ValueError("injected output validation failure")
            try:
                receipt.checked_call("full_forward", lambda: "fixture-returned", fail_validation)
            except ValueError as error:
                original_error = {"type": type(error).__name__, "message": str(error)}
            requested = "FAILED"
        elif mode == "completion_requested":
            receipt.checked_call("full_forward", lambda: "fixture-returned", lambda value: value)
            requested = "COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION"
        else:
            raise ValueError("Unknown fault fixture")
        attempts = []
        def partial_disk_failure(raw):
            attempts.append(len(raw))
            with (output/"terminal.private.json").open("xb") as stream:
                stream.write(raw[:64])
            raise OSError(errno.ENOSPC, "injected disk full after partial terminal write")
        with mock.patch.object(receipt, "_persist_terminal", side_effect=partial_disk_failure):
            first = receipt.terminal(requested, original_error)
            second = receipt.terminal("FAILED", {"type": "retry", "message": "must not retry immutable terminal"})
        assert first is False and second is False and len(attempts) == 1
        assert (output/"terminal.private.json").stat().st_size == 64
        assert receipt.data["status"] == "FAILED_TERMINAL_PERSISTENCE"
        assert receipt.data["terminal_log_fallback"]["complete"]
        summary = {"mode": mode, "terminal_persisted": first, "terminal_write_attempts": len(attempts),
                   "partial_terminal_bytes": 64, "fallback_write": receipt.data["terminal_log_fallback"],
                   "counts": {key: receipt.data[key] for values in extractor.CALL_COUNTERS.values() for key in values},
                   "real_model_calls": 0, "fixture_callbacks_only": True,
                   "numpy_imported": "numpy" in sys.modules, "torch_imported": "torch" in sys.modules}
        print(json.dumps(summary, sort_keys=True))
        assert not summary["numpy_imported"] and not summary["torch_imported"]


class HardeningTests(unittest.TestCase):
    def test_terminal_io_failure_logs_observed_fixture_counts_once(self):
        checks = []
        for mode in ("existing_error", "completion_requested"):
            with self.subTest(mode=mode):
                child = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                                        "--terminal-fault-child", mode], capture_output=True, timeout=5)
                self.assertEqual(child.returncode, 0, child.stderr.decode("utf-8", "replace"))
                summary = json.loads(child.stdout)
                self.assertLessEqual(len(child.stderr), extractor.FALLBACK_LIMIT_BYTES)
                lines = child.stderr.splitlines()
                self.assertEqual(len(lines), 1)
                prefix = b"PFT_TERMINAL_FALLBACK "
                self.assertTrue(lines[0].startswith(prefix))
                fallback = json.loads(lines[0][len(prefix):])
                self.assertEqual(fallback["status"], "FAILED_TERMINAL_PERSISTENCE")
                self.assertFalse(fallback["scientific_success_claimed"])
                self.assertEqual(fallback["observed_counts"], summary["counts"])
                self.assertEqual(summary["terminal_write_attempts"], 1)
                self.assertEqual(summary["partial_terminal_bytes"], 64)
                self.assertEqual(fallback["observed_counts"]["model_loads"], 1)
                self.assertEqual(fallback["observed_counts"]["full_forwards"], 1)
                self.assertEqual(fallback["observed_counts"]["validated_full_forwards"],
                                 0 if mode == "existing_error" else 1)
                if mode == "existing_error":
                    self.assertEqual(fallback["original_error"]["type"], "ValueError")
                else:
                    self.assertEqual(fallback["requested_terminal_status"],
                                     "COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION")
                checks.append({"mode": mode, "stderr_bytes": len(child.stderr), "passed": True,
                               "fallback_receipt": fallback, "child_observation": summary})
        OBSERVATIONS["R1"] = checks

    def test_validated_count_advances_only_after_validation_returns(self):
        checks = []
        for kind, keys in extractor.CALL_COUNTERS.items():
            with self.subTest(kind=kind):
                receipt = extractor.Receipt(Path("unused-fixture-output"))
                seen_in_validation = []
                def reject(value):
                    seen_in_validation.append([receipt.data[key] for key in keys])
                    self.assertEqual(seen_in_validation[-1], [1, 1, 0])
                    raise ValueError("injected validation rejection")
                with self.assertRaisesRegex(ValueError, "validation rejection"):
                    receipt.checked_call(kind, lambda: "fixture", reject)
                after_rejection = [receipt.data[key] for key in keys]
                self.assertEqual(after_rejection, [1, 1, 0])
                def accept(value):
                    seen_in_validation.append([receipt.data[key] for key in keys])
                    self.assertEqual(seen_in_validation[-1], [2, 2, 0])
                    return "checked-"+value
                self.assertEqual(receipt.checked_call(kind, lambda: "fixture", accept), "checked-fixture")
                after_acceptance = [receipt.data[key] for key in keys]
                self.assertEqual(after_acceptance, [2, 2, 1])
                def fail_operation():
                    raise RuntimeError("injected operation failure before return")
                with self.assertRaisesRegex(RuntimeError, "before return"):
                    receipt.checked_call(kind, fail_operation, accept)
                after_operation_failure = [receipt.data[key] for key in keys]
                self.assertEqual(after_operation_failure, [3, 2, 1])
                checks.append({"kind": kind, "counter_order": list(keys), "passed": True,
                               "seen_inside_validators": seen_in_validation,
                               "after_validation_rejection": after_rejection,
                               "after_validation_acceptance": after_acceptance,
                               "after_operation_failure": after_operation_failure,
                               "fixture_callbacks_only": True, "real_model_calls": 0})
        OBSERVATIONS["R2"] = checks

    def test_complete_version_freeze_is_mandatory_and_exact(self):
        packages = {**extractor.REQUIRED_PACKAGE_VERSIONS, "pip": "25.1"}
        execution = version_spec(packages)
        checks = []
        with self.assertRaisesRegex(ValueError, "nonempty complete"):
            extractor.frozen_runtime_versions({})
        checks.append({"case": "missing_version_map", "rejected": True})
        missing_transitive = dict(packages)
        missing_transitive.pop("filelock")
        with self.assertRaisesRegex(ValueError, "39-package"):
            extractor.frozen_runtime_versions(version_spec(missing_transitive))
        checks.append({"case": "declared_transitive_filelock_missing", "rejected": True})
        missing_python = dict(execution)
        missing_python.pop("expected_python_version")
        with self.assertRaisesRegex(ValueError, "Python patch"):
            extractor.frozen_runtime_versions(missing_python)
        checks.append({"case": "missing_python_patch_version", "rejected": True})
        wrong_digest = {**execution, "expected_runtime_versions_sha256": "0"*64}
        with self.assertRaisesRegex(ValueError, "identity differs"):
            extractor.frozen_runtime_versions(wrong_digest)
        checks.append({"case": "incorrect_version_set_digest", "rejected": True})

        def mocked_distributions(mapping):
            return [SimpleNamespace(metadata={"Name": name}, version=version)
                    for name, version in mapping.items()]

        with mock.patch.object(extractor.importlib.metadata, "distributions",
                               return_value=mocked_distributions(packages)):
            observed = extractor.verify_runtime_versions(execution)
        self.assertEqual(observed["package_count"], 40)
        self.assertEqual(observed["sha256"], execution["expected_runtime_versions_sha256"])
        checks.append({"case": "complete_synthetic_metadata_set", "accepted": True,
                       "package_count": observed["package_count"]})
        altered = dict(packages)
        altered["filelock"] = "4.7.1"
        for case, mapping in (("installed_transitive_missing", missing_transitive),
                              ("undeclared_installed_extra", {**packages, "fixture-extra": "1.0"}),
                              ("installed_version_mismatch", altered)):
            with self.subTest(case=case):
                with mock.patch.object(extractor.importlib.metadata, "distributions",
                                       return_value=mocked_distributions(mapping)):
                    with self.assertRaisesRegex(ValueError, "Actual complete"):
                        extractor.verify_runtime_versions(execution)
                checks.append({"case": case, "rejected": True})
        OBSERVATIONS["R3"] = {"checks": checks, "required_baseline_count": 39,
                               "metadata_provider_mocked": True,
                               "extra_pip_version_is_synthetic_fixture": "25.1",
                               "real_runtime_qualified": False}


def main():
    target = ROOT/"HARDENING_CHECK_RESULTS.json"
    if target.exists():
        raise FileExistsError("Preserve the existing check record before another execution")
    wall, cpu = time.perf_counter(), time.process_time()
    children_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(HardeningTests)
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    children_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    payload = {
        "schema": "pft.extractor-v4-stdlib-hardening-checks.v1",
        "kind": "scoped fault injection and metadata mocks; not scientific extraction",
        "tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
        "passed": result.wasSuccessful(), "observations": OBSERVATIONS,
        "test_log": stream.getvalue(),
        "source_sha256": {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                          for name in ("extract_features.py", "test_extract_hardening.py", "DEPENDENCY_BASELINE.json")},
        "cost": {"wall_seconds": time.perf_counter()-wall,
                 "parent_cpu_seconds": time.process_time()-cpu,
                 "child_cpu_seconds": ((children_after.ru_utime+children_after.ru_stime)
                                       -(children_before.ru_utime+children_before.ru_stime)),
                 "terminal_fault_child_processes": 2},
        "actual_scientific_work": {"model_loads": 0, "full_forwards": 0,
                                   "physical_workers": 0, "cloud_calls": 0,
                                   "numpy_imported": "numpy" in sys.modules,
                                   "torch_imported": "torch" in sys.modules,
                                   "v4_runtime_qualified": False},
    }
    with target.open("x") as output:
        json.dump(payload, output, sort_keys=True, indent=2, allow_nan=False)
        output.write("\n")
    print(json.dumps({"tests_run": result.testsRun, "passed": result.wasSuccessful(),
                      "cost": payload["cost"], "output": str(target)}, sort_keys=True))
    return 0 if (result.wasSuccessful() and result.testsRun == 3
                 and not payload["actual_scientific_work"]["numpy_imported"]
                 and not payload["actual_scientific_work"]["torch_imported"]) else 1


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--terminal-fault-child":
        terminal_fault_child(sys.argv[2])
    else:
        raise SystemExit(main())
