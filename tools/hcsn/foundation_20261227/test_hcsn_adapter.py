"""Independent scalar-oracle, residual, and direct-construction checks."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import time
import unittest
from unittest.mock import patch

import numpy as np
import scipy

from hcsn_adapter import AnalyticHCSNBank, HCSNCell, HCSNState, MovingImplicit


class AdapterTests(unittest.TestCase):
    metrics = {}

    def test_direct_control_realizes_coordinates_without_forward_during_construction(self):
        cell = HCSNCell()
        before = cell.initial_state()
        maximum = 0.0
        for margin in (-0.5, 0.0, 0.25, 1.0, 3.0):
            for change in (-0.02, 0.0, 0.02):
                desired_boundary = before.b + change
                with patch.object(MovingImplicit, "step", side_effect=AssertionError("forward in constructor")):
                    drive, logit = cell.analytic_control(
                        before, next_margin=margin, next_boundary=desired_boundary)
                out = cell.step(before, drive, logit)
                maximum = max(maximum, abs(out.margin - margin), abs(out.boundary - desired_boundary))
                self.assertLess(out.dynamic_residual_max, 2e-13)
        self.assertLess(maximum, 2e-13)
        self.metrics["direct_target_max_absolute_error"] = maximum
        self.metrics["direct_target_cases"] = 15

    def test_vectorized_channels_match_scalar_at_contacts_and_interior(self):
        bank = AnalyticHCSNBank()
        lo, hi = bank.operator.phase.boundary_box
        boundaries = np.linspace(lo, hi, 13)
        states = []
        for boundary in boundaries:
            for x in (boundary - 1, boundary, boundary + 1e-12, boundary + 1e-5,
                      boundary + 0.3, 1.75 - 1e-12, 1.75, 2.75):
                states.append((x, boundary))
        x, b = np.asarray(states).T
        call, risk = bank.channels(x, b)
        oracle = np.asarray([bank.operator.phase.channels(float(a), float(v))[:2]
                             for a, v in states])
        error = float(np.max(np.abs(np.column_stack((call, risk)) - oracle)))
        self.assertLess(error, 3e-14)
        # The scalar source itself rounds the Call value one ULP above one
        # immediately below H. Preserve its law and measure that roundoff.
        overshoot = float(max(0.0, -np.min(call), np.max(call) - 1))
        self.assertLessEqual(overshoot, 4 * np.finfo(np.float64).eps)
        self.assertTrue(np.all(risk > 0))
        self.metrics["channel_oracle_max_absolute_error"] = error
        self.metrics["channel_oracle_cases"] = len(states)
        self.metrics["call_range_roundoff"] = overshoot

    def test_vectorized_multistep_law_matches_scalar_oracle(self):
        bank = AnalyticHCSNBank()
        cell = bank.cell
        rng = np.random.default_rng(20261227)
        lo, hi = bank.operator.phase.boundary_box
        actual = np.column_stack((rng.uniform(-1.5, 2.5, 31),
                                  rng.uniform(-0.3, 0.3, 31),
                                  rng.uniform(lo, hi, 31)))
        expected = actual.copy()
        max_error, max_residual = 0.0, 0.0
        for _ in range(9):
            drive = rng.uniform(-4, 4, 31)
            logits = rng.uniform(-3, 3, 31)
            result = bank.step_many(actual, drive, logits)
            scalar = [cell.step(s, u, l) for s, u, l in zip(expected, drive, logits)]
            expected = np.asarray([v.state.as_tuple() for v in scalar])
            actual = result["state"]
            max_error = max(max_error, float(np.max(np.abs(actual - expected))))
            max_residual = max(max_residual, float(np.max(np.abs(result["root_residual"]))))
            self.assertTrue(np.all(actual[:, 2] >= lo) and np.all(actual[:, 2] <= hi))
            pairs = np.column_stack((result["margin"], result["risk"], result["call"], result["boundary"]))
            oracle = np.asarray([[v.margin, v.risk, v.call, v.boundary] for v in scalar])
            self.assertLess(float(np.max(np.abs(pairs - oracle))), 3e-13)
        self.assertLess(max_error, 3e-13)
        self.assertLess(max_residual, 3e-13)
        self.metrics["multistep_scalar_bank_max_state_error"] = max_error
        self.metrics["multistep_max_root_residual"] = max_residual
        self.metrics["multistep_cell_steps"] = 279

    def test_actual_scalar_equations_and_recovery(self):
        cell = HCSNCell(risk_weight=6.2594850859985565)
        before = HCSNState(0.35, -0.13, cell.initial_state().b)
        out = cell.step(before, 0.8, -0.7)
        phase = cell.operator.phase
        h = phase.dt
        x, v, b = out.state.as_tuple()
        residual_x = x - before.x - h * (0.8 - phase.damping * x - phase.restoring * out.call
                                        - phase.risk_weight * out.risk - v)
        residual_v = v - before.v - h * phase.epsilon * (x - phase.gamma * v)
        residual_b = b - (before.b + -np.expm1(-phase.relaxation * h) * (out.target_boundary - before.b))
        self.assertLess(max(abs(residual_x), abs(residual_v), abs(residual_b)), 3e-14)
        self.metrics["default_source_phase_law_max_residual"] = max(abs(residual_x), abs(residual_v), abs(residual_b))

    def test_invalid_and_unreachable_inputs_reject(self):
        cell, bank = HCSNCell(), AnalyticHCSNBank()
        before = cell.initial_state()
        invalid_calls = [lambda: cell.step(before, float("nan"), 0),
                         lambda: cell.step(before, 0, 1000),
                         lambda: cell.analytic_control(before, next_margin=1, next_boundary=10),
                         lambda: cell.step((0, 0, 10), 0, 0),
                         lambda: bank.step_many([before.as_tuple()], [0], [1000]),
                         lambda: bank.step_many([[0, float("inf"), before.b]], [0], [0]),
                         lambda: bank.channels([float("nan")], [before.b])]
        for call in invalid_calls:
            with self.assertRaises((ValueError, ArithmeticError)):
                call()
        self.metrics["invalid_calls_rejected"] = len(invalid_calls)

    def test_no_undeclared_hard_phase_reset(self):
        cell = HCSNCell()
        before = cell.initial_state()
        drive, logit = cell.analytic_control(before, next_margin=4)
        out = cell.step(before, drive, logit)
        self.assertGreater(out.state.x, cell.operator.phase.model.upper)
        self.assertAlmostEqual(out.margin, 4, places=12)
        self.assertEqual(out.call, 1.0)
        self.assertNotEqual(out.state.x, cell.operator.phase.model.reset)
        self.metrics["hard_phase_reset_performed"] = False


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    started = time.perf_counter()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(AdapterTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    base = Path(__file__).resolve().parents[3]
    sources = [Path(__file__), Path(__file__).with_name("hcsn_adapter.py")]
    for name in ("fixed_upper_cost_20261222/fixed_upper.py", "fixed_upper_geometry_20261222/geometry.py",
                 "fixed_upper_moving_phase_20261222/moving.py", "fixed_upper_moving_implicit_edit_20261222/implicit.py"):
        sources.append(base / "tools/hcsn" / name)
    receipt = dict(schema="hepta.hcsn.foundation.adapter-qualification.v1",
                   passed=result.wasSuccessful(), tests_run=result.testsRun,
                   failures=len(result.failures), errors=len(result.errors),
                   metrics=AdapterTests.metrics, elapsed_seconds=time.perf_counter() - started,
                   environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
                   source_sha256={str(p.relative_to(base)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
                   scope="Synthetic dynamics and direct control construction; no dataset quality or foundation model capability claim")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x") as handle:
            json.dump(receipt, handle, indent=2)
            handle.write("\n")
    print(json.dumps(receipt, indent=2))
    raise SystemExit(0 if result.wasSuccessful() else 1)
