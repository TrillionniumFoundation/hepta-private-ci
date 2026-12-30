"""Real loader lifecycle regressions for the retained fixed-gain HIA image."""

import _ctypes
from concurrent.futures import ThreadPoolExecutor, TimeoutError
import ctypes
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import native_fixed_gain as module
from native_fixed_gain import NativeFixedGain


OBSERVED = {}


def mapped(path):
    return str(path) in Path("/proc/self/maps").read_text()


class NativeFixedGainLifecycleTests(unittest.TestCase):
    def test_close_releases_mapping_once(self):
        kernel = NativeFixedGain()
        path = kernel._snapshot_path
        self.assertTrue(mapped(path))
        self.assertEqual(kernel.step(16, 8, 0, 0), 10)
        with patch.object(module._ctypes, "dlclose", wraps=_ctypes.dlclose) as unload:
            kernel.close()
            kernel.close()
            self.assertEqual(unload.call_count, 1)
        self.assertFalse(mapped(path))
        self.assertFalse(path.parent.exists())
        with self.assertRaisesRegex(RuntimeError, "closed"):
            kernel.__enter__()
        OBSERVED["normal_close"] = {
            "native_calls": kernel.native_calls, "unload_calls": 1,
            "mapping_removed": True, "snapshot_removed": True,
        }

    def test_post_load_symbol_failure_releases_mapping(self):
        real_loader = ctypes.CDLL
        opened = []

        class MissingSymbol:
            def __init__(self, library):
                self._handle = library._handle
                self.library = library

            def __getattr__(self, name):
                raise AttributeError("injected missing symbol")

        def load(path):
            library = real_loader(path)
            opened.append(Path(path))
            self.assertTrue(mapped(path))
            return MissingSymbol(library)

        with patch.object(module.ctypes, "CDLL", side_effect=load), patch.object(
                module._ctypes, "dlclose", wraps=_ctypes.dlclose) as unload:
            with self.assertRaisesRegex(AttributeError, "injected missing symbol"):
                NativeFixedGain()
            self.assertEqual(unload.call_count, 1)
        self.assertEqual(len(opened), 1)
        self.assertFalse(mapped(opened[0]))
        self.assertFalse(opened[0].parent.exists())
        OBSERVED["post_load_failure"] = {
            "native_calls": 0, "unload_calls": 1,
            "mapping_removed": True, "snapshot_removed": True,
        }

    def test_close_waits_for_inflight_real_native_call(self):
        kernel = NativeFixedGain()
        path = kernel._snapshot_path
        actual = kernel._native
        entered = threading.Event()
        release = threading.Event()
        close_attempted = threading.Event()

        def blocked(*args):
            entered.set()
            if not release.wait(10):
                raise TimeoutError("test did not release native call")
            return actual(*args)

        def close():
            close_attempted.set()
            kernel.close()

        try:
            with patch.object(kernel, "_native", side_effect=blocked), patch.object(
                    module._ctypes, "dlclose", wraps=_ctypes.dlclose) as unload:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    caller = pool.submit(kernel.step, 16, 8, 0, 0)
                    self.assertTrue(entered.wait(5))
                    closer = pool.submit(close)
                    self.assertTrue(close_attempted.wait(5))
                    try:
                        with self.assertRaises(TimeoutError):
                            closer.result(timeout=0.05)
                        self.assertEqual(unload.call_count, 0)
                        self.assertTrue(mapped(path))
                    finally:
                        release.set()
                    self.assertEqual(caller.result(timeout=5), 10)
                    closer.result(timeout=5)
                    self.assertEqual(unload.call_count, 1)
        finally:
            release.set()
            kernel.close()
        self.assertFalse(mapped(path))
        OBSERVED["inflight_close"] = {
            "native_calls": kernel.native_calls, "unload_calls": 1,
            "close_waited_for_call": True, "mapping_removed": True,
        }

    def test_loader_failure_removes_private_snapshot(self):
        real_temporary = tempfile.TemporaryDirectory
        created = []

        def temporary(*args, **kwargs):
            result = real_temporary(*args, **kwargs)
            created.append(Path(result.name))
            return result

        with patch.object(module.tempfile, "TemporaryDirectory", side_effect=temporary), patch.object(
                module.ctypes, "CDLL", side_effect=OSError("injected loader failure")), patch.object(
                module._ctypes, "dlclose", wraps=_ctypes.dlclose) as unload:
            with self.assertRaisesRegex(OSError, "injected loader failure"):
                NativeFixedGain()
            self.assertEqual(unload.call_count, 0)
        self.assertEqual(len(created), 1)
        self.assertFalse(created[0].exists())
        OBSERVED["loader_failure"] = {
            "native_calls": 0, "unload_calls": 0, "snapshot_removed": True,
        }

    def test_ffi_exception_closes_before_next_call(self):
        kernel = NativeFixedGain()
        path = kernel._snapshot_path
        try:
            with patch.object(kernel, "_native", side_effect=OSError("injected FFI exception")), patch.object(
                    module._ctypes, "dlclose", wraps=_ctypes.dlclose) as unload:
                with self.assertRaisesRegex(OSError, "injected FFI exception"):
                    kernel.step(16, 8, 0, 0)
                self.assertEqual(unload.call_count, 1)
                with self.assertRaisesRegex(RuntimeError, "closed"):
                    kernel.step(16, 8, 0, 0)
        finally:
            kernel.close()
        self.assertFalse(mapped(path))
        self.assertEqual(kernel.native_calls, 0)
        OBSERVED["ffi_exception"] = {
            "native_calls": 0, "unload_calls": 1, "mapping_removed": True,
        }


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(NativeFixedGainLifecycleTests))
    print(json.dumps({
        "schema": "hepta.fixed-gain.lifecycle-tests.v1",
        "tests_run": result.testsRun, "failures": len(result.failures),
        "errors": len(result.errors), "skipped": len(result.skipped),
        "completed_real_native_calls": sum(x["native_calls"] for x in OBSERVED.values()),
        "observed": OBSERVED,
    }, sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)
