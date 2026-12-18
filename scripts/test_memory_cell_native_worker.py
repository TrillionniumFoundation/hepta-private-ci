"""Host-native peak memory measurement without loading or executing a model."""

import builtins
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest import mock


WORKER = Path(__file__).resolve().parent / "memory_cell_native/native_worker.py"


def load_worker():
    with mock.patch.object(sys, "path", sys.path.copy()):
        return runpy.run_path(str(WORKER), run_name="native_worker_measurement_test")


class NativeWorkerMemoryTests(unittest.TestCase):
    def test_worker_import_does_not_require_the_unix_resource_module(self):
        original_import = builtins.__import__

        def without_resource(name, *args, **kwargs):
            if name == "resource":
                raise ModuleNotFoundError("resource is unavailable on Windows")
            return original_import(name, *args, **kwargs)

        with mock.patch("builtins.__import__", side_effect=without_resource):
            worker = load_worker()
        self.assertTrue(callable(worker["process_peak_rss_bytes"]))

    def test_current_process_peak_measurement_is_positive_bytes(self):
        worker = load_worker()
        measured = worker["process_peak_rss_bytes"]()
        self.assertIs(type(measured), int)
        self.assertGreater(measured, 0)

    @unittest.skipIf(sys.platform == "win32", "Unix rusage units only")
    def test_unix_resource_units_are_preserved(self):
        import resource

        worker = load_worker()
        for system, expected in [("Darwin", 17), ("Linux", 17 * 1024)]:
            with self.subTest(system=system):
                with (
                    mock.patch.object(
                        resource,
                        "getrusage",
                        return_value=SimpleNamespace(ru_maxrss=17),
                    ),
                    mock.patch.object(
                        worker["platform"], "system", return_value=system
                    ),
                ):
                    self.assertEqual(worker["process_peak_rss_bytes"](), expected)

    @unittest.skipUnless(sys.platform == "win32", "Windows API errors only")
    def test_failed_windows_measurement_preserves_the_os_error(self):
        import ctypes

        worker = load_worker()
        original_loader = ctypes.WinDLL
        unavailable = SimpleNamespace(GetProcessMemoryInfo=mock.Mock(return_value=0))

        def load_library(name, *args, **kwargs):
            if name == "psapi":
                return unavailable
            return original_loader(name, *args, **kwargs)

        with (
            mock.patch.object(ctypes, "WinDLL", side_effect=load_library),
            mock.patch.object(ctypes, "get_last_error", return_value=5),
        ):
            with self.assertRaises(OSError) as error:
                worker["process_peak_rss_bytes"]()
        self.assertEqual(error.exception.winerror, 5)


if __name__ == "__main__":
    unittest.main()
