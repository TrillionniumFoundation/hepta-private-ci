"""Actual HIA calls, guarded FFI boundaries and full delayed-graph regressions."""

from copy import deepcopy
import itertools
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from gain_bounds import check_trace
from native_fixed_gain import NativeFixedGain, NOISE_MAX, PINS, STATE_MAX, evidence_directory
from qualify import generate
from qualify_native import generate_native


@unittest.skipUnless(platform.system() == "Linux" and platform.machine() in ("x86_64", "AMD64"),
                     "the retained HIA image targets Linux x86-64")
class NativeFixedGainTests(unittest.TestCase):
    def test_integer_extremes_and_remainders_against_independent_formula(self):
        states = (0, 1, 7, 8, STATE_MAX - 1, STATE_MAX)
        with NativeFixedGain() as kernel:
            for x, y, mode, noise in itertools.product(states, states, (0, 1), (0, 8, NOISE_MAX)):
                expected = ((4 + mode) * x + (2 - mode) * y + 7) // 8 + noise
                self.assertEqual(kernel.step(x, y, mode, noise), expected)
            self.assertEqual(kernel.native_calls, 216)

    def test_invalid_python_inputs_never_reach_ffi(self):
        with NativeFixedGain() as kernel, patch.object(kernel, "_native") as ffi:
            for args in ((-1, 0, 0, 0), (STATE_MAX + 1, 0, 0, 0),
                         (0, -1, 0, 0), (0, STATE_MAX + 1, 0, 0),
                         (0, 0, -1, 0), (0, 0, 2, 0),
                         (0, 0, 0, -1), (0, 0, 0, NOISE_MAX + 1),
                         (False, 0, 0, 0), (0, 0.0, 0, 0),
                         (0, 0, True, 0), (0, 0, 0, "1")):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    kernel.step(*args)
            ffi.assert_not_called()
            self.assertEqual(kernel.native_calls, 0)

    def test_closed_consumer_rejects_calls(self):
        kernel = NativeFixedGain()
        kernel.close()
        with self.assertRaisesRegex(RuntimeError, "closed"):
            kernel.step(0, 0, 0, 0)

    def test_changed_evidence_is_rejected_before_loading_code(self):
        with tempfile.TemporaryDirectory(prefix="hepta-gain-corrupt-") as temp:
            directory = Path(temp)
            for name in PINS:
                shutil.copyfile(evidence_directory() / name, directory / name)
            for name in ("native.so", "NATIVE_EVIDENCE.json", "canonical.core.json"):
                original = (directory / name).read_bytes()
                (directory / name).write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
                with self.subTest(name=name), patch("native_fixed_gain.ctypes.CDLL") as loader:
                    with self.assertRaisesRegex(ValueError, "identity differs"):
                        NativeFixedGain(directory)
                    loader.assert_not_called()
                (directory / name).write_bytes(original)

    def test_native_integer_domain_and_quotient_traps_are_isolated(self):
        # Bypass only the Python convenience guard to observe the original native
        # invalid-input contract in disposable child processes. No proof gate is changed.
        invalid = ((STATE_MAX + 1, 0, 0, 0, 0, 0),
                   (0, STATE_MAX + 1, 0, 0, 0, 0),
                   (8, 0, 0, 0, 0, 0), (0, 0, 1, 0, 0, 0),
                   (0, 0, 1 << 61, 0, 0, 0), (0, 0, 0, 1 << 61, 0, 0),
                   (0, 0, 0, 0, 2, 0), (0, 0, 0, 0, 0, NOISE_MAX + 1))
        child = (
            "import json,resource,sys; "
            "resource.setrlimit(resource.RLIMIT_CORE,(0,0)); "
            "sys.dont_write_bytecode=True; "
            "from native_fixed_gain import NativeFixedGain; "
            "k=NativeFixedGain(); k._native(*json.loads(sys.argv[1]))"
        )
        for args in invalid:
            with self.subTest(args=args), tempfile.TemporaryDirectory(prefix="hepta-gain-abort-") as temp:
                result = subprocess.run([sys.executable, "-c", child, json.dumps(args)],
                                        cwd=Path(__file__).parent, capture_output=True, timeout=15,
                                        env={**os.environ, "TMPDIR": temp})
                self.assertEqual(result.returncode, -signal.SIGABRT, result.stderr.decode(errors="replace"))

    def test_full_independent_histories_with_delay_and_both_schedulers(self):
        with NativeFixedGain() as kernel:
            for seed, delay, schedule in itertools.product((0, 17), (0, 9), ("synchronous", "round_robin")):
                with self.subTest(seed=seed, delay=delay, schedule=schedule):
                    bound, reference_initial, reference = generate(seed, delay, schedule)
                    before = kernel.native_calls
                    initial, native = generate_native(seed, delay, schedule, kernel)
                    self.assertEqual((initial, native), (reference_initial, reference))
                    result = check_trace(bound, initial, native)
                    self.assertEqual(kernel.native_calls - before, result["coordinate_updates"])

    def test_corrupted_native_trace_is_not_accepted_as_a_bound(self):
        bound, _, _ = generate(0, 1, "round_robin")
        with NativeFixedGain() as kernel:
            initial, events = generate_native(0, 1, "round_robin", kernel)
        wrong_gain = deepcopy(events)
        wrong_gain[0][3][0] = STATE_MAX
        with self.assertRaisesRegex(ValueError, "transition exceeds"):
            check_trace(bound, initial, wrong_gain)
        wrong_delay = deepcopy(events)
        wrong_delay[0][2][0][0] = 2
        with self.assertRaisesRegex(ValueError, "delay outside"):
            check_trace(bound, initial, wrong_delay)

    def test_starved_coordinate_breaks_sliding_fairness_with_valid_native_steps(self):
        bound, _, _ = generate(0, 1, "round_robin")
        initial, events = [[0] * 7, [0] * 7], []
        with NativeFixedGain() as kernel:
            for tick in range(7):
                active = [tick] if tick < 6 else []
                nxt = [0] * 7
                for index in active:
                    nxt[index] = kernel.step(0, 0, 0, 0)
                events.append([0, active, [[0] * 7 for _ in range(7)], nxt])
        with self.assertRaisesRegex(ValueError, "sliding-window update fairness"):
            check_trace(bound, initial, events)


if __name__ == "__main__":
    unittest.main()
