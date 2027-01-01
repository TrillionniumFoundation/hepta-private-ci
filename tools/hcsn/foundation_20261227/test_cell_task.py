"""Toy-fixture tests; none evaluates a candidate on the frozen 16 scenarios."""

import copy
from dataclasses import replace
import unittest

import numpy as np

from tools.hcsn.foundation_20261227.cell_task import KnownController, load_protocol
from tools.hcsn.foundation_20261227.plant_task import (
    Scenario, TRACE_COLUMNS, apply_budget, audit_trace, observe, plant_step, run_scenario,
)


class ExternalCellTaskTests(unittest.TestCase):
    def setUp(self):
        self.protocol = copy.deepcopy(load_protocol())
        self.protocol["steps"] = 8
        self.scenario = Scenario(
            seed=-1, family="toy-only", initial_position=.1, initial_velocity=-.02,
            noise_sigma=.03, delay_ticks=2, targets=np.full(8, .3),
            standardized_noise=np.array([0, 1, -.5, .2, -.3, .4, -.1, 0.]),
            forces=np.zeros(8))

    def test_independent_hand_computed_physical_transition(self):
        actual = plant_step(.2, -.1, .5, -.02, self.protocol["plant"])
        # Acceleration=.52, next velocity=-.048, next position=.1952.
        self.assertAlmostEqual(actual[0], .1952, places=14)
        self.assertAlmostEqual(actual[1], -.048, places=14)

    def test_budget_charges_actual_clipped_impulse_and_exhausts(self):
        remaining = .23
        applied = []
        charges = []
        for proposal in (100., 100., -100., 100., -100.):
            command, remaining, charge = apply_budget(proposal, remaining, .1)
            applied.append(command)
            charges.append(charge)
        np.testing.assert_allclose(applied, [1, 1, -.3, 0, 0], atol=1e-15)
        self.assertAlmostEqual(sum(charges), .23, places=15)
        self.assertEqual(remaining, 0)
        with self.assertRaises(ValueError):
            apply_budget(float("nan"), .1, .1)

    def test_sensor_uses_delayed_past_and_exposes_only_four_scalars(self):
        public, index, _ = observe(self.scenario, [.1, .8, -.6, .9], 3, .45, self.protocol)
        self.assertEqual(index, 1)
        self.assertEqual(len(public), 4)
        self.assertAlmostEqual(public[0], .806)
        self.assertAlmostEqual(public[1], .3)
        self.assertAlmostEqual(public[2], .37)
        self.assertAlmostEqual(public[3], .5)
        with self.assertRaises(ValueError):
            observe(replace(self.scenario, delay_ticks=0), [.1], 3, .45, self.protocol)

    def test_future_target_noise_and_force_do_not_change_previous_decisions(self):
        future_targets = self.scenario.targets.copy()
        future_noise = self.scenario.standardized_noise.copy()
        future_forces = self.scenario.forces.copy()
        future_targets[4:] = -.8
        future_noise[4:] = 5
        future_forces[4:] = -.2
        changed = replace(self.scenario, targets=future_targets,
                          standardized_noise=future_noise, forces=future_forces)
        _, first = run_scenario(self.scenario, KnownController("observed_pd", self.protocol), self.protocol)
        _, second = run_scenario(changed, KnownController("observed_pd", self.protocol), self.protocol)
        np.testing.assert_array_equal(first["trace"][:4], second["trace"][:4])
        self.assertFalse(np.array_equal(first["trace"][4:], second["trace"][4:]))

    def test_independent_replay_checks_outcomes_and_detects_tampering(self):
        _, arrays = run_scenario(self.scenario, KnownController("observed_pd", self.protocol), self.protocol)
        self.assertTrue(audit_trace(self.scenario, arrays, self.protocol)["all_passed"])
        changed = {key: value.copy() for key, value in arrays.items()}
        column = TRACE_COLUMNS.index("position_after")
        changed["trace"][5, column] += .001
        with self.assertRaises(ValueError):
            audit_trace(self.scenario, changed, self.protocol)

    def test_actual_actions_change_plant_outcomes_with_reconciled_budget(self):
        zero, zero_arrays = run_scenario(self.scenario, KnownController("zero", self.protocol), self.protocol)
        controlled, controlled_arrays = run_scenario(
            self.scenario, KnownController("proportional", self.protocol), self.protocol)
        self.assertEqual(zero["impulse_used"], 0)
        self.assertGreater(controlled["impulse_used"], 0)
        self.assertNotEqual(zero["tracking_mse"], controlled["tracking_mse"])
        self.assertTrue(controlled["budget_reconciled"])
        self.assertTrue(audit_trace(self.scenario, controlled_arrays, self.protocol)["all_passed"])
        self.assertTrue(audit_trace(self.scenario, zero_arrays, self.protocol)["all_passed"])

    def test_reflected_plant_preserves_cost_without_a_directional_advantage(self):
        reflected = replace(self.scenario, initial_position=-self.scenario.initial_position,
                            initial_velocity=-self.scenario.initial_velocity,
                            targets=-self.scenario.targets,
                            standardized_noise=-self.scenario.standardized_noise,
                            forces=-self.scenario.forces)
        first, _ = run_scenario(self.scenario, KnownController("observed_pd", self.protocol), self.protocol)
        second, _ = run_scenario(reflected, KnownController("observed_pd", self.protocol), self.protocol)
        self.assertAlmostEqual(first["total_task_cost"], second["total_task_cost"], places=14)
        self.assertAlmostEqual(first["impulse_used"], second["impulse_used"], places=14)


if __name__ == "__main__":
    unittest.main()
