"""Actual native trajectories against independent scalar physical dynamics."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

try:
    from .hia_phase_operator import HIAQ24Phase, NATIVE_SHA256, PROFILE_SHA256, Q24
    from .hcsn_adapter import HCSNCell, AnalyticHCSNBank
except ImportError:
    from hia_phase_operator import HIAQ24Phase, NATIVE_SHA256, PROFILE_SHA256, Q24
    from hcsn_adapter import HCSNCell, AnalyticHCSNBank


METRICS, TRACES = {}, []


class NativePhaseQualification(unittest.TestCase):
    def test_full_independent_physical_trajectories(self):
        native, oracle = HIAQ24Phase(), HCSNCell().operator
        lo, hi = native.boundary_box
        scenarios = [("zero", (0, 0, (lo + hi) / 2), 0),
                     ("oscillating", (0, 0, lo), 1),
                     ("low_contact", (-3, 0.2, hi), 2),
                     ("upper_exterior", (3, -0.1, lo), 3),
                     ("boundary_sweep", (0.4, 0.1, (lo + hi) / 2), 4),
                     ("switching", (-0.8, -0.3, hi), 5),
                     ("held_out_random", (0.3, -0.2, (lo + hi) / 2), 6)]
        rng = np.random.default_rng(20261228)
        random_controls = np.column_stack((rng.uniform(-1.5, 1.5, 256), rng.uniform(0, 1, 256)))
        summaries = []
        for name, initial, mode in scenarios:
            words = tuple(round(value * Q24) for value in initial)
            reference = np.asarray(words, dtype=float) / Q24
            state_error = np.zeros(3)
            field_error = np.zeros(2)
            physical_residual = physical_dynamic = 0.0
            integer_residual = 0
            trace = {"name": name, "initial_words": list(words), "steps": []}
            for tick in range(256):
                if mode == 0:
                    drive, fraction = 0.0, 0.5
                elif mode == 1:
                    drive, fraction = 1.2 * math.sin(0.05 * tick), 0.5 + 0.49 * math.sin(0.037 * tick)
                elif mode == 2:
                    drive, fraction = 0.7 + 0.3 * math.sin(0.07 * tick), 0.0 if (tick // 32) % 2 else 1.0
                elif mode == 3:
                    drive, fraction = -0.3 + 0.9 * math.sin(0.025 * tick), 0.1 + 0.8 * tick / 255
                elif mode == 4:
                    drive, fraction = 0.4 * math.cos(0.13 * tick), (tick % 64) / 63
                elif mode == 5:
                    drive, fraction = 1.5 if (tick // 24) % 2 else -1.0, 1.0 if (tick // 40) % 2 else 0.0
                else:
                    drive, fraction = random_controls[tick]
                uq, bq = round(drive * Q24), round((lo + (hi - lo) * fraction) * Q24)
                control = (uq / Q24, bq / Q24)
                before = np.asarray(words[:3], dtype=float) / Q24
                words = native.step_words(words, uq, bq)
                observed = np.asarray(words[:3], dtype=float) / Q24
                # Each trajectory maintains its own independent physical state.
                # The scalar reference is never restarted from the native state.
                reference = oracle.step(reference, control).after
                state_error = np.maximum(state_error, np.abs(observed - reference))
                call, risk, *_ = oracle.phase.channels(float(observed[0]), float(observed[2]))
                field_error = np.maximum(field_error, np.abs(np.asarray(words[4:6]) / Q24 - [call, risk]))
                residuals = oracle.residuals(before, control, observed)
                physical_residual = max(physical_residual, abs(residuals["scalar"]))
                physical_dynamic = max(physical_dynamic, float(np.max(np.abs(residuals["dynamic"]))))
                integer_residual = max(integer_residual, abs(words[6]))
                self.assertTrue(lo <= observed[2] <= hi)
                self.assertTrue(all(0 <= value <= Q24 for value in words[4:6]))
                self.assertEqual(words[7], 32)
                trace["steps"].append({"control_words": [uq, bq], "native_words": list(words),
                                       "physical_state": reference.tolist(),
                                       "physical_root_residual": residuals["scalar"]})
            self.assertLessEqual(state_error[0], 0.002)
            self.assertLessEqual(state_error[1], 0.001)
            self.assertLessEqual(state_error[2], 1e-6)
            self.assertLessEqual(float(field_error.max()), 0.001)
            self.assertLessEqual(physical_residual, 0.0002)
            summaries.append({"name": name, "steps": 256,
                              "max_state_error": dict(zip(("x", "v", "b"), state_error.tolist())),
                              "max_field_error": dict(zip(("call", "risk"), field_error.tolist())),
                              "max_physical_root_residual": physical_residual,
                              "max_physical_dynamic_residual": physical_dynamic,
                              "max_integer_equation_residual_units": integer_residual,
                              "final_native_state": observed.tolist(), "final_physical_state": reference.tolist()})
            TRACES.append(trace)
        self.assertEqual(native.native_calls, 1792)
        self.assertEqual(hashlib.sha256(native._table.raw).hexdigest(), native.profile["table_sha256"])
        METRICS["trajectories"] = summaries
        METRICS["native_steps"] = native.native_calls
        METRICS["read_only_table_preserved"] = True
        METRICS["native_profile"] = native.describe()

    def test_native_path_has_no_oracle_fallback(self):
        native = HIAQ24Phase()
        with patch.object(AnalyticHCSNBank, "channels", side_effect=AssertionError("oracle forbidden")):
            with patch.object(HCSNCell, "step", side_effect=AssertionError("oracle forbidden")):
                result = native.step(native.initial_state(), 0.0, sum(native.boundary_box) / 2)
        self.assertEqual(native.native_calls, 1)
        self.assertEqual(result.iterations, 32)
        self.assertTrue(math.isfinite(result.state.x))
        METRICS["oracle_disabled_native_step_passed"] = True

    def test_invalid_controls_rejected_before_ffi(self):
        native = HIAQ24Phase()
        b = round(native.initial_state().b * Q24)
        inputs = [((33 * Q24, 0, b), 0, b),
                  ((0, 33 * Q24, b), 0, b),
                  ((0, 0, b), 9 * Q24, b),
                  ((0, 0, b), 0, native.profile["boundary_low_q24"] - 1),
                  ((0, 0, b), 0, native.profile["boundary_high_q24"] + 1),
                  ((31 * Q24, 16 * Q24, b), 8 * Q24, b),
                  ((True, 0, b), 0, b)]
        for state, drive, target in inputs:
            with self.assertRaises((ValueError, TypeError)):
                native.step_words(state, drive, target)
        self.assertEqual(native.native_calls, 0)
        METRICS["wrapper_invalid_cases"] = len(inputs)

    def test_changed_profile_and_table_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "changed.json"
            path.write_text("{}")
            with self.assertRaisesRegex(ValueError, "profile identity"):
                HIAQ24Phase(profile_path=path)
            path.write_text("AA==")
            with self.assertRaisesRegex(ValueError, "table identity"):
                HIAQ24Phase(table_path=path)
        METRICS["changed_profile_and_table_rejected"] = True


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument("--trace-output", type=Path)
    args = parser.parse_args()
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(NativePhaseQualification))
    receipt = {"schema": "hepta.hcsn.hia-phase.trajectory-qualification.v1",
               "observed_at": datetime.now(timezone.utc).isoformat(),
               "passed": result.wasSuccessful(), "tests": result.testsRun,
               "failures": len(result.failures), "errors": len(result.errors),
               "python": platform.python_version(), "platform": platform.platform(),
               "numpy": np.__version__, "native_sha256": NATIVE_SHA256,
               "profile_sha256": PROFILE_SHA256, "metrics": METRICS,
               "scope": "complete finite native phase trajectories versus scalar physical reference",
               "universal_numeric_error_bound_proved": False,
               "independent_native_refinement_proved": False,
               "full_foundation_model_native": False, "runtime_slot_changed": False}
    if args.trace_output:
        args.trace_output.parent.mkdir(parents=True, exist_ok=True)
        args.trace_output.write_text(json.dumps({"schema": "hepta.hcsn.hia-phase.trajectories.v1", "trajectories": TRACES}, separators=(",", ":")) + "\n")
        receipt["trace_sha256"] = hashlib.sha256(args.trace_output.read_bytes()).hexdigest()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))
    raise SystemExit(0 if result.wasSuccessful() else 1)
