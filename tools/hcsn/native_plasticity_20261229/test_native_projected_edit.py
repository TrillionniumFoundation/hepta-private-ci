"""Real local FFI regression tests; use --evidence-dir while running in staging."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import native_projected_edit as native


SUPPORTED = platform.system() == "Linux" and platform.machine() in ("x86_64", "AMD64")


@unittest.skipUnless(SUPPORTED, "retained ELF is specifically Linux x86-64")
class NativeProjectedEditTests(unittest.TestCase):
    evidence_dir = native.evidence_directory()
    observations = []

    def setUp(self):
        self.consumers = []
        self.temporary = tempfile.TemporaryDirectory(prefix="hepta-projected-edit-test-")
        self.details = {}

    def tearDown(self):
        calls = sum(consumer.native_calls for consumer in self.consumers)
        for consumer in self.consumers:
            consumer.close()
        self.temporary.cleanup()
        self.observations.append({"test": self._testMethodName,
                                  "completed_real_native_calls": calls, **self.details})

    def consumer(self, directory=None):
        value = native.NativeProjectedEdit(self.evidence_dir if directory is None else directory)
        self.consumers.append(value)
        return value

    def evidence_copy(self):
        destination = Path(self.temporary.name) / "evidence"
        for name in native.PINS:
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.evidence_dir / name, target)
        return destination

    def test_frozen_valid_workload_executes_native(self):
        cases = json.loads((self.evidence_dir / "inputs/workload.json").read_bytes())["cases"]
        valid = [case for case in cases if case["expected"]["status"] == "returned"]
        engine = self.consumer()
        actual = engine.project_many([case["arguments"] for case in valid])
        self.assertEqual(actual, tuple(case["expected"]["values"][0] for case in valid))
        self.assertEqual(engine.native_calls, 500)
        self.details = {"fixture_records": 512, "fixture_unique_arguments": 506,
                        "valid_fixture_calls": len(valid)}

    def test_known_boundaries_and_large_cancellation(self):
        limit = native.LIMIT
        examples = [
            ((0, 0, 0, 0), 0), ((0, 0, limit, 0), 0),
            ((0, limit, limit, 0), limit), ((limit, limit, limit, 0), limit),
            ((limit, limit, 0, limit), 0), ((limit, limit, limit, limit), limit),
            ((10, 10, limit, limit), 10), ((1, limit, limit, limit), 1),
            ((0, limit, limit, 1), limit - 1), ((1, limit, limit, 1), limit),
            ((1, limit, 1, 3), 0), ((123, 1000, 17, 23), 117),
            ((4, 100, 3, 2), 5), ((limit, limit, limit, limit - 1), limit),
            ((limit, limit, limit - 1, limit), limit - 1),
        ]
        engine = self.consumer()
        self.assertEqual(engine.project_many([args for args, _ in examples]),
                         tuple(expected for _, expected in examples))
        self.assertEqual(engine.native_calls, len(examples))

    def test_cancellation_and_reflection_invariants(self):
        engine = self.consumer()
        cancellations = 0
        reflections = 0
        for upper in (0, 1, 255, native.LIMIT):
            for weight in sorted({0, upper // 2, upper}):
                for step in (0, 1, native.LIMIT):
                    self.assertEqual(engine.project(weight, upper, step, step), weight)
                    cancellations += 1
                for positive, negative in ((0, native.LIMIT), (native.LIMIT, 0),
                                           (native.LIMIT, native.LIMIT), (1, 2), (2, 1), (17, 23)):
                    forward = engine.project(weight, upper, positive, negative)
                    reflected = engine.project(upper - weight, upper, negative, positive)
                    self.assertEqual(forward + reflected, upper)
                    reflections += 1
        self.details = {"cancellation_identities": cancellations, "reflection_pairs": reflections}

    def test_invalid_domain_and_exact_integer_rejection_before_ffi(self):
        cases = json.loads((self.evidence_dir / "inputs/workload.json").read_bytes())["cases"]
        invalid = [case["arguments"] for case in cases if case["expected"]["status"] == "trapped"]
        for bad in (-1, 1 << 64, True, False, 0.0, 1.0, "0", None):
            for index in range(4):
                args = [0, 0, 0, 0]
                args[index] = bad
                invalid.append(args)
        engine = self.consumer()
        with mock.patch.object(engine, "_native", side_effect=AssertionError("FFI reached")) as call:
            for args in invalid:
                with self.subTest(args=args), self.assertRaises(ValueError):
                    engine.project(*args)
            call.assert_not_called()
        self.assertEqual(engine.native_calls, 0)
        self.details = {"rejected_inputs": len(invalid), "frozen_trap_inputs_rejected_in_python": 12}

    def test_batch_prevalidates_every_row(self):
        engine = self.consumer()
        invalid_batches = [None, "", (row for row in [(0, 0, 0, 0)]),
                           [(0, 0, 0)], [(0, 0, 0, 0), (1, 0, 0, 0)],
                           [(0, 0, 0, 0), (0, 0, True, 0)]]
        with mock.patch.object(engine, "_native", side_effect=AssertionError("FFI reached")) as call:
            for batch in invalid_batches:
                with self.assertRaises(ValueError):
                    engine.project_many(batch)
            self.assertEqual(engine.project_many([]), ())
            call.assert_not_called()
        self.assertEqual(engine.native_calls, 0)
        self.details = {"rejected_batches": len(invalid_batches)}

    def test_each_changed_evidence_file_rejected_before_loader(self):
        directory = self.evidence_copy()
        for name in native.PINS:
            path = directory / name
            original = path.read_bytes()
            changed = bytearray(original)
            changed[len(changed) // 2] ^= 1
            path.write_bytes(changed)
            with self.subTest(name=name), mock.patch.object(native.ctypes, "CDLL") as loader:
                with self.assertRaises(native.EvidenceMismatch):
                    native.NativeProjectedEdit(directory)
                loader.assert_not_called()
            path.write_bytes(original)
        self.details = {"mutated_files_rejected_before_loader": len(native.PINS)}

    def test_changed_evidence_after_loading_closes_before_ffi(self):
        directory = self.evidence_copy()
        engine = self.consumer(directory)
        snapshot = engine._snapshot_path
        image = directory / "native.so"
        changed = bytearray(image.read_bytes())
        changed[-1] ^= 1
        image.write_bytes(changed)
        with mock.patch.object(engine, "_native", side_effect=AssertionError("FFI reached")) as call:
            with self.assertRaises(native.EvidenceMismatch):
                engine.project(0, 0, 0, 0)
            call.assert_not_called()
        self.assertTrue(engine.closed)
        self.assertEqual(engine.native_calls, 0)
        self.assertFalse(snapshot.exists())

    def test_loader_uses_checked_private_snapshot(self):
        directory = self.evidence_copy()
        original = (directory / "native.so").read_bytes()
        real_check = native.checked_evidence
        real_loader = native.ctypes.CDLL
        observed = []

        def change_original_after_check(path):
            data = real_check(path)
            (directory / "native.so").write_bytes(b"x" * len(original))
            return data

        def load_checked(path, mode):
            loaded = Path(path)
            self.assertNotEqual(loaded, directory / "native.so")
            self.assertEqual(loaded.read_bytes(), original)
            self.assertEqual(mode, os.RTLD_NOW | os.RTLD_LOCAL)
            observed.append(str(loaded))
            return real_loader(path, mode=mode)

        with mock.patch.object(native, "checked_evidence", side_effect=change_original_after_check), \
                mock.patch.object(native.ctypes, "CDLL", side_effect=load_checked):
            engine = self.consumer(directory)
        self.assertEqual(len(observed), 1)
        (directory / "native.so").write_bytes(original)
        self.assertEqual(engine.project(7, 9, native.LIMIT, native.LIMIT), 7)

    def test_closed_consumer_rejects_and_cleans_snapshot(self):
        engine = self.consumer()
        self.assertEqual(engine.project(0, 0, 0, 0), 0)
        snapshot = engine._snapshot_path
        handle = engine._handle
        maps = Path("/proc/self/maps")
        if maps.is_file():
            self.assertIn(str(snapshot), maps.read_text())
        with mock.patch.object(native._ctypes, "dlclose", wraps=native._ctypes.dlclose) as unload:
            engine.close()
            engine.close()
            unload.assert_called_once_with(handle)
        self.assertFalse(snapshot.exists())
        if maps.is_file():
            self.assertNotIn(str(snapshot), maps.read_text())
        self.details = {"dlclose_calls": 1, "mapping_removal_observed": maps.is_file()}
        with self.assertRaises(RuntimeError):
            engine.project(0, 0, 0, 0)
        with self.assertRaises(RuntimeError):
            engine.project_many([])
        with self.assertRaises(RuntimeError):
            engine.__enter__()
        self.assertEqual(engine.native_calls, 1)

    def test_failed_load_removes_snapshot(self):
        real_temporary = tempfile.TemporaryDirectory
        made = []

        def temporary(**kwargs):
            result = real_temporary(**kwargs)
            made.append(result)
            return result

        with mock.patch.object(native.tempfile, "TemporaryDirectory", side_effect=temporary), \
                mock.patch.object(native.ctypes, "CDLL", side_effect=OSError("injected loader failure")):
            with self.assertRaisesRegex(OSError, "injected loader failure"):
                native.NativeProjectedEdit(self.evidence_dir)
        self.assertEqual(len(made), 1)
        self.assertFalse(Path(made[0].name).exists())

    def test_symbol_failure_unloads_successfully_opened_handle(self):
        real_loader = native.ctypes.CDLL
        opened = []

        class MissingSymbol:
            def __init__(self, library):
                self._library = library
                self._handle = library._handle

            def __getattr__(self, name):
                raise AttributeError(f"injected missing symbol: {name}")

        def load_without_symbol(path, mode):
            library = real_loader(path, mode=mode)
            opened.append((Path(path), library._handle))
            return MissingSymbol(library)

        with mock.patch.object(native.ctypes, "CDLL", side_effect=load_without_symbol), \
                mock.patch.object(native._ctypes, "dlclose", wraps=native._ctypes.dlclose) as unload:
            with self.assertRaisesRegex(AttributeError, "injected missing symbol"):
                native.NativeProjectedEdit(self.evidence_dir)
            self.assertEqual(len(opened), 1)
            snapshot, handle = opened[0]
            unload.assert_called_once_with(handle)
        self.assertFalse(snapshot.exists())
        maps = Path("/proc/self/maps")
        if maps.is_file():
            self.assertNotIn(str(snapshot), maps.read_text())
        self.details = {"dlclose_calls_after_symbol_failure": 1,
                        "mapping_removal_observed": maps.is_file()}

    def test_ffi_exception_has_no_python_fallback(self):
        engine = self.consumer()
        with mock.patch.object(engine, "_native", side_effect=RuntimeError("injected FFI failure")):
            with self.assertRaisesRegex(RuntimeError, "injected FFI failure"):
                engine.project(7, 9, 3, 1)
        self.assertTrue(engine.closed)
        self.assertEqual(engine.native_calls, 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, default=native.evidence_directory())
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    NativeProjectedEditTests.evidence_dir = args.evidence_dir.resolve()
    before = ({name: hashlib.sha256((args.evidence_dir / name).read_bytes()).hexdigest()
               for name in native.PINS} if SUPPORTED else {})
    log = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(NativeProjectedEditTests)
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    after = ({name: hashlib.sha256((args.evidence_dir / name).read_bytes()).hexdigest()
              for name in native.PINS} if SUPPORTED else {})
    unchanged = before == after
    all_skipped = len(result.skipped) == result.testsRun
    status = "skipped" if all_skipped else "passed" if result.wasSuccessful() and unchanged else "failed"
    report = {
        "schema": "hepta.projected-edit.native-consumer-tests.v1", "status": status,
        "tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
        "skipped": len(result.skipped), "evidence_directory": str(args.evidence_dir.resolve()),
        "evidence_unchanged": unchanged, "per_test": NativeProjectedEditTests.observations,
        "completed_real_native_calls": sum(row["completed_real_native_calls"]
                                            for row in NativeProjectedEditTests.observations),
        "frozen_evidence_sha256": before,
        "source_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                          for path in (Path(__file__), Path(native.__file__))},
        "proofs_rerun": False, "raw_invalid_abi_calls_executed": 0,
        "live_owner_modified": False, "adoption_authority_granted": False,
        "rsi_completion_claimed": False, "unittest_output": log.getvalue(),
    }
    raw = json.dumps(report, indent=2, sort_keys=True) + "\n"
    with args.output.open("x", encoding="utf-8") as output:
        output.write(raw)
    print(log.getvalue(), end="", file=sys.stderr)
    print(json.dumps({key: report[key] for key in ("status", "tests_run", "failures", "errors",
                                                  "skipped", "completed_real_native_calls")}))
    raise SystemExit(0 if result.wasSuccessful() and unchanged else 1)


if __name__ == "__main__":
    main()
