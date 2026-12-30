"""Actual loader and checkpoint-identity tests for the new phase session."""

import _ctypes
from concurrent.futures import ThreadPoolExecutor, TimeoutError
import ctypes
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.hcsn.native_stem_20261229 import session_v2 as driver
from tools.hcsn.native_stem_20261229.qualify_session_v2 import ARCHIVE_SHA, CLOUD, mapped

OBSERVED = {}


class ManagedSessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = (CLOUD / "rsi_native_phase_1596_v1.zip").read_bytes()
        if hashlib.sha256(raw).hexdigest() != ARCHIVE_SHA:
            raise ValueError("original archive differs")
        archive = zipfile.ZipFile(io.BytesIO(raw))
        cls.old_bytes = archive.read("transfers/runs/zero_resume/CHECKPOINT.json")
        cls.expected = json.loads(
            archive.read("transfers/runs/zero_resume/RECEIPT.json"))["checkpoint"]
        cls.old_state = json.loads(cls.old_bytes)
        cls.control = (0, cls.old_state["state_words"][2])

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hepta-session-v2-test-")
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "old.json"
        self.path.write_bytes(self.old_bytes)

    def migrate(self):
        return driver.NativeSession.fork_retained_v1(
            self.path, expected=self.expected, branch_id="managed-test")

    def test_explicit_migration_preserves_state_and_binds_new_generation(self):
        with self.migrate() as session:
            state = session.inspect()
            for name in ("state_words", "last_output_words", "next_event_index", "session_id"):
                self.assertEqual(state[name], self.old_state[name])
            self.assertEqual(state["generation"], self.expected["generation"] + 1)
            self.assertEqual(state["branch_id"], "managed-test")
            self.assertEqual(state["forked_from"], self.expected)
            self.assertEqual(state["kernel_binding"]["driver_source_sha256"], driver.DRIVER_SHA256)
            self.assertEqual(session.native_calls, 0)
        self.assertEqual(self.path.read_bytes(), self.old_bytes)
        OBSERVED["migration"] = {"old_bytes_unchanged": True, "native_calls": 0,
                                 "generation_increment": 1}

    def test_normal_restore_rejects_old_driver_before_loading(self):
        with patch.object(driver, "_ManagedPhase") as factory:
            with self.assertRaisesRegex(ValueError, "binding differs"):
                driver.NativeSession.restore(self.path, expected=self.expected)
            factory.assert_not_called()
        OBSERVED["implicit_migration_rejected"] = {"native_calls": 0}

    def test_migration_rejects_wrong_reference_before_loading(self):
        wrong_refs = []
        for key, value in (("checkpoint_sha256", "0" * 64),
                           ("next_event_index", self.expected["next_event_index"] + 1),
                           ("session_id", "different-session"),
                           ("generation", driver.MAX_CURSOR)):
            ref = dict(self.expected)
            ref[key] = value
            wrong_refs.append(ref)
        with patch.object(driver, "_ManagedPhase") as factory:
            for expected in wrong_refs:
                with self.subTest(expected=expected), self.assertRaises(ValueError):
                    driver.NativeSession.fork_retained_v1(
                        self.path, expected=expected, branch_id="managed-test")
            with self.assertRaisesRegex(ValueError, "new branch"):
                driver.NativeSession.fork_retained_v1(
                    self.path, expected=self.expected, branch_id=self.expected["branch_id"])
            factory.assert_not_called()
        OBSERVED["wrong_reference"] = {"native_calls": 0, "rejections": 5}

    def test_unknown_old_driver_is_rejected_before_loading(self):
        value = json.loads(self.old_bytes)
        value["kernel_binding"]["driver_source_sha256"] = "0" * 64
        raw = driver.encoded(value)
        self.path.write_bytes(raw)
        reference = dict(self.expected, checkpoint_sha256=hashlib.sha256(raw).hexdigest())
        with patch.object(driver, "_ManagedPhase") as factory:
            with self.assertRaisesRegex(ValueError, "binding differs"):
                driver.NativeSession.fork_retained_v1(
                    self.path, expected=reference, branch_id="managed-test")
            factory.assert_not_called()
        OBSERVED["unknown_old_driver"] = {"native_calls": 0}

    def test_real_close_unloads_exactly_once(self):
        session = self.migrate()
        image = Path(session._phase._temporary.name) / "phase_step.so"
        self.assertTrue(mapped(image))
        output = session.advance([self.control, self.control],
                                 expected_next_event_index=self.expected["next_event_index"])
        self.assertEqual(len(output), 2)
        with patch.object(driver._ctypes, "dlclose", wraps=_ctypes.dlclose) as unload:
            session.close()
            session.close()
            self.assertEqual(unload.call_count, 1)
        self.assertFalse(mapped(image))
        self.assertFalse(image.parent.exists())
        with self.assertRaisesRegex(ValueError, "session closed"):
            session.__enter__()
        OBSERVED["normal_close"] = {"native_calls": session.native_calls,
                                    "mapping_removed": True, "unload_calls": 1}

    def test_post_load_symbol_failure_unloads_and_cleans(self):
        original_loader = ctypes.CDLL
        opened = []

        class MissingSymbol:
            def __init__(self, library):
                self.library = library
                self._handle = library._handle

            def __getattr__(self, name):
                raise AttributeError("injected missing phase symbol")

        def loader(path):
            library = original_loader(path)
            opened.append(Path(path))
            self.assertTrue(mapped(path))
            return MissingSymbol(library)

        with patch.object(driver.native.ctypes, "CDLL", side_effect=loader), patch.object(
                driver._ctypes, "dlclose", wraps=_ctypes.dlclose) as unload:
            with self.assertRaisesRegex(AttributeError, "injected missing phase symbol"):
                self.migrate()
            self.assertEqual(unload.call_count, 1)
        self.assertEqual(len(opened), 1)
        self.assertFalse(mapped(opened[0]))
        self.assertFalse(opened[0].parent.exists())
        OBSERVED["symbol_failure"] = {"native_calls": 0, "mapping_removed": True,
                                      "unload_calls": 1}

    def test_close_waits_for_real_inflight_call(self):
        session = self.migrate()
        image = Path(session._phase._temporary.name) / "phase_step.so"
        actual = session._phase._native
        entered, release, close_started = threading.Event(), threading.Event(), threading.Event()

        def blocked(*args):
            entered.set()
            if not release.wait(10):
                raise TimeoutError("test did not release native call")
            return actual(*args)

        def close():
            close_started.set()
            session.close()

        try:
            with patch.object(session._phase, "_native", side_effect=blocked), patch.object(
                    driver._ctypes, "dlclose", wraps=_ctypes.dlclose) as unload:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    caller = pool.submit(session.advance, [self.control],
                                         expected_next_event_index=self.expected["next_event_index"])
                    self.assertTrue(entered.wait(5))
                    closer = pool.submit(close)
                    self.assertTrue(close_started.wait(5))
                    try:
                        with self.assertRaises(TimeoutError):
                            closer.result(timeout=0.05)
                        self.assertEqual(unload.call_count, 0)
                        self.assertTrue(mapped(image))
                    finally:
                        release.set()
                    self.assertEqual(len(caller.result(timeout=5)), 1)
                    closer.result(timeout=5)
                    self.assertEqual(unload.call_count, 1)
        finally:
            release.set()
            session.close()
        self.assertFalse(mapped(image))
        OBSERVED["concurrent_close"] = {"native_calls": session.native_calls,
                                        "mapping_removed": True, "unload_calls": 1}

    def test_table_corruption_closes_without_native_call(self):
        session = self.migrate()
        image = Path(session._phase._temporary.name) / "phase_step.so"
        before = session.inspect()
        session._phase._table[0] = bytes([session._phase._table.raw[0] ^ 1])
        with self.assertRaisesRegex(ValueError, "table changed"):
            session.advance([self.control],
                            expected_next_event_index=self.expected["next_event_index"])
        self.assertEqual(session.inspect(), before)
        self.assertEqual(session.native_calls, 0)
        self.assertFalse(mapped(image))
        self.assertTrue(session._closed)
        OBSERVED["table_corruption"] = {"native_calls": 0, "mapping_removed": True,
                                        "state_unchanged": True}

    def test_invalid_return_closes_after_actual_native_call(self):
        session = self.migrate()
        image = Path(session._phase._temporary.name) / "phase_step.so"
        before = session.inspect()
        real_step = session._phase.step_words

        def invalid_after_real_return(*args):
            words = list(real_step(*args))
            words[0] = session._profile["state_abs_limit"] * driver.native.Q24 + 1
            words[3] = words[0] - words[2]
            return tuple(words)

        try:
            with patch.object(session._phase, "step_words", side_effect=invalid_after_real_return), patch.object(
                    driver._ctypes, "dlclose", wraps=_ctypes.dlclose) as unload:
                with self.assertRaisesRegex(ValueError, "state outside frozen"):
                    session.advance([self.control],
                                    expected_next_event_index=self.expected["next_event_index"])
                self.assertTrue(session._closed)
                self.assertEqual(session.native_calls, 1)
                self.assertEqual(session.inspect(), before)
                self.assertEqual(unload.call_count, 1)
                self.assertFalse(mapped(image))
                with self.assertRaisesRegex(ValueError, "session closed"):
                    session.checkpoint(Path(self.temporary.name) / "rejected-output.json",
                                       expected_next_event_index=self.expected["next_event_index"])
                self.assertFalse((Path(self.temporary.name) / "rejected-output.json").exists())
        finally:
            session.close()
        OBSERVED["invalid_return"] = {"native_calls": 1, "mapping_removed": True,
                                       "state_unchanged": True, "unload_calls": 1}

    def test_ffi_exception_closes_and_keeps_old_state(self):
        session = self.migrate()
        image = Path(session._phase._temporary.name) / "phase_step.so"
        before = session.inspect()
        try:
            with patch.object(session._phase, "_native", side_effect=OSError("injected FFI failure")):
                with self.assertRaisesRegex(OSError, "injected FFI failure"):
                    session.advance([self.control],
                                    expected_next_event_index=self.expected["next_event_index"])
            self.assertTrue(session._closed)
            self.assertEqual(session.inspect(), before)
            with self.assertRaisesRegex(ValueError, "session closed"):
                session.checkpoint(Path(self.temporary.name) / "rejected.json",
                                   expected_next_event_index=self.expected["next_event_index"])
            self.assertFalse((Path(self.temporary.name) / "rejected.json").exists())
        finally:
            session.close()
        self.assertFalse(mapped(image))
        OBSERVED["ffi_exception"] = {"native_calls": 0, "mapping_removed": True,
                                    "state_unchanged": True}


if __name__ == "__main__":
    import argparse
    import time
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    stream = io.StringIO()
    start = time.perf_counter_ns()
    result = unittest.TextTestRunner(verbosity=2, stream=stream).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(ManagedSessionTests))
    raw_log = stream.getvalue().encode()
    (args.output / "unittest.log").write_bytes(raw_log)
    report = {
        "schema": "hepta.hcsn.managed-phase-lifecycle-tests.v2",
        "status": "passed" if result.wasSuccessful() else "failed",
        "tests_run": result.testsRun, "failures": len(result.failures),
        "errors": len(result.errors), "skipped": len(result.skipped),
        "completed_real_native_calls": sum(row["native_calls"] for row in OBSERVED.values()),
        "observed": OBSERVED, "wall_ns": time.perf_counter_ns() - start,
        "driver_source_sha256": driver.DRIVER_SHA256,
        "test_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "log_sha256": hashlib.sha256(raw_log).hexdigest(),
        "new_hia_proof_execution": False, "production_owner_authority": False,
    }
    (args.output / "RESULT.json").write_bytes(driver.encoded(report))
    print(json.dumps({k: report[k] for k in (
        "status", "tests_run", "failures", "errors", "skipped", "completed_real_native_calls")}))
    raise SystemExit(0 if result.wasSuccessful() else 1)
