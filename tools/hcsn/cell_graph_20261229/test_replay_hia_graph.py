"""Behavioral host/ABI regressions for finite native graph execution."""

import copy
import io
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from qualify import generate
from replay_hia_graph import (FixedGainNative, NATIVE, NOISE_MAX, PINNED,
                              STATE_MAX, replay_trace)


ROOT = Path(__file__).resolve().parents[3]


class RecordingStep:
    def __init__(self):
        self.calls = []

    def step(self, x, y, mode, noise):
        self.calls.append((x, y, mode, noise))
        return ((4 + mode) * x + (2 - mode) * y + 7) // 8 + noise


class ReplayHostTests(unittest.TestCase):
    def setUp(self):
        _, initial, events = generate(0, 0, "synchronous")
        self.trace = {"initial_history": initial, "events": events[:2]}

    def replay(self, step, trace):
        return replay_trace(step, trace, seed=0, delay=0,
                            schedule="synchronous", observations=io.BytesIO())

    def test_synchronous_reads_share_old_snapshot(self):
        step = RecordingStep()
        result = self.replay(step, self.trace)
        self.assertEqual(result["native_calls"], 14)
        for t in range(2):
            prior = self.trace["initial_history"][-1] if t == 0 else self.trace["events"][t - 1][3]
            mode = self.trace["events"][t][0]
            for i, (x, y, _, _) in enumerate(step.calls[t * 7:(t + 1) * 7]):
                self.assertEqual((x, y), (prior[i], prior[(i + (1 if mode == 0 else -1)) % 7]))

    def test_schedule_delay_and_fairness_fail_before_native_calls(self):
        candidates = []
        bad = copy.deepcopy(self.trace)
        bad["events"][0][1] = list(reversed(bad["events"][0][1]))
        candidates.append(bad)
        bad = copy.deepcopy(self.trace)
        bad["events"][0][2][0][0] = 1
        candidates.append(bad)
        bad = copy.deepcopy(self.trace)
        bad["events"][0][1] = []
        bad["events"][0][3] = list(bad["initial_history"][-1])
        candidates.append(bad)
        for trace in candidates:
            step = RecordingStep()
            with self.subTest(trace=trace), self.assertRaises(ValueError):
                self.replay(step, trace)
            self.assertEqual(step.calls, [])

    def test_plausible_lower_saved_state_is_not_injected_into_native_history(self):
        bad = copy.deepcopy(self.trace)
        bad["events"] = bad["events"][:1]
        bad["events"][0][3][0] -= 1
        with self.assertRaisesRegex(ValueError, "native state differs"):
            self.replay(RecordingStep(), bad)

    def test_bad_native_output_cannot_pass_a_frozen_trace(self):
        step = RecordingStep()
        with patch.object(step, "step", return_value=0):
            with self.assertRaisesRegex(ValueError, "independent integer formula"):
                self.replay(step, self.trace)


@unittest.skipUnless(sys.platform == "linux" and platform.machine() in ("x86_64", "AMD64"),
                     "retained image uses Linux x86_64 SysV")
class NativeAbiTests(unittest.TestCase):
    def setUp(self):
        self.native = FixedGainNative(ROOT)
        self.addCleanup(self.native.close)

    def test_native_residues_and_closed_box_extremes(self):
        for mode in (0, 1):
            for x in range(8):
                for y in range(8):
                    self.assertEqual(self.native.step(x, y, mode, 0),
                                     ((4 + mode) * x + (2 - mode) * y + 7) // 8)
            self.assertEqual(self.native.step(STATE_MAX, STATE_MAX, mode, NOISE_MAX), STATE_MAX)
        self.assertEqual(self.native.calls, 130)

    def test_invalid_host_inputs_are_rejected_before_ffi(self):
        for words in [(-1, 0, 0, 0), (STATE_MAX + 1, 0, 0, 0),
                      (0, STATE_MAX + 1, 0, 0), (0, 0, 2, 0),
                      (0, 0, 0, NOISE_MAX + 1), (True, 0, 0, 0), (0.0, 0, 0, 0)]:
            with self.subTest(words=words), self.assertRaisesRegex(ValueError, "outside"):
                self.native.step(*words)
        self.assertEqual(self.native.calls, 0)

    def test_changed_native_bytes_are_rejected_before_loader(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / NATIVE
            target.mkdir(parents=True)
            for name in PINNED:
                shutil.copyfile(ROOT / NATIVE / name, target / name)
            image = bytearray((target / "native.so").read_bytes())
            image[-1] ^= 1
            (target / "native.so").write_bytes(image)
            with patch("replay_hia_graph.ctypes.CDLL") as loader:
                with self.assertRaisesRegex(ValueError, "native evidence identity"):
                    FixedGainNative(root)
            loader.assert_not_called()

    def test_native_delayed_round_robin_replay(self):
        _, initial, events = generate(17, 3, "round_robin")
        result = replay_trace(self.native, {"initial_history": initial, "events": events[:21]},
                              seed=17, delay=3, schedule="round_robin", observations=io.BytesIO())
        self.assertEqual((result["native_calls"], self.native.calls), (21, 21))

    def test_invalid_witness_and_mode_abort_in_isolated_process(self):
        script = """import resource, sys
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
sys.path.insert(0, sys.argv[1])
from replay_hia_graph import FixedGainNative
n = FixedGainNative(Path(sys.argv[2]))
n._function(*map(int, sys.argv[3:]))
"""
        for arguments in [(0, 0, 1, 0, 0, 0), (0, 0, 0, 0, 2, 0),
                          (0, 0, 1 << 61, 0, 0, 0)]:
            completed = subprocess.run([sys.executable, "-B", "-c", script,
                                        str(Path(__file__).parent), str(ROOT),
                                        *map(str, arguments)], capture_output=True, timeout=10)
            self.assertEqual(completed.returncode, -6, completed.stderr.decode())


if __name__ == "__main__":
    unittest.main()
