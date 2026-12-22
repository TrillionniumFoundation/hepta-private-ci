"""Isolated POSIX ownership admission; no child is spawned under unsafe SIGCHLD."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

PACKAGE_ROOT = Path(__file__).resolve().parent
ISOLATED = r"""
import json
import os
import signal
import sys
sys.path.insert(0, sys.argv[1])
from control_engineering_v2 import process_capture

assert os.name == "posix"
mode = sys.argv[2]
assert mode in ("ignored", "custom")
original_disposition = signal.getsignal(signal.SIGCHLD)
original_popen = process_capture.subprocess.Popen
entered = []

def forbidden_spawn(*args, **kwargs):
    entered.append(True)
    # No actual fork or PID exists on the deliberately unsafe old path.
    raise RuntimeError("spawn boundary was entered before ownership admission")

def custom_handler(signum, frame):
    pass

record = {"mode": mode}
try:
    disposition = signal.SIG_IGN if mode == "ignored" else custom_handler
    signal.signal(signal.SIGCHLD, disposition)
    process_capture.subprocess.Popen = forbidden_spawn
    try:
        process_capture.run_spooled(
            [sys.executable, "-I", "-B", "-c", "pass"],
            timeout=1, maximum_output_bytes=4096,
        )
    except BaseException as error:
        record["exception_type"] = type(error).__name__
        record["exception_message"] = str(error)
    else:
        record["exception_type"] = None
        record["exception_message"] = None
finally:
    process_capture.subprocess.Popen = original_popen
    signal.signal(signal.SIGCHLD, original_disposition)
record["spawn_boundary_calls"] = len(entered)
record["disposition_restored"] = signal.getsignal(signal.SIGCHLD) == original_disposition
print(json.dumps(record, sort_keys=True), flush=True)
"""


class ProcessCaptureOwnershipTests(unittest.TestCase):
    def _assert_guard(self, mode):
        self.assertEqual(os.name, "posix", "ownership guard regression requires POSIX")
        observed = subprocess.run(
            [sys.executable, "-I", "-B", "-c", ISOLATED, str(PACKAGE_ROOT), mode],
            capture_output=True, text=True, check=False, timeout=10,
        )
        self.assertEqual(observed.returncode, 0, observed.stderr)
        self.assertEqual(observed.stderr, "")
        record = json.loads(observed.stdout)
        self.assertEqual(record["mode"], mode)
        self.assertEqual(
            record["exception_type"], "ProcessOwnershipError",
            "B67_CAPTURE_SIGNAL_OWNERSHIP: nondefault SIGCHLD crossed the spawn boundary",
        )
        self.assertEqual(
            record["exception_message"],
            "default SIGCHLD disposition required for owned subprocess capture",
        )
        self.assertEqual(record["spawn_boundary_calls"], 0)
        self.assertTrue(record["disposition_restored"])

    def test_ignored_sigchld_rejected_before_spawn(self):
        self._assert_guard("ignored")

    def test_custom_sigchld_rejected_before_spawn(self):
        self._assert_guard("custom")


if __name__ == "__main__":
    unittest.main(verbosity=2)
