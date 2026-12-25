"""Independent mass and renewal tests for the population-flux mechanism."""

from dataclasses import replace
import unittest
import json
import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr
from qualification.hcsn.population import (
    Population,
    PopulationConfig,
    PopulationState,
    killed_transition,
    _log_interval,
)
from qualification.hcsn.mechanisms import rate_pair_statistics, coupling_scan


class PopulationTests(unittest.TestCase):
    def test_rate_correlation_recovers_known_delay_with_correct_sign(self):
        rng = np.random.default_rng(123)
        first = rng.uniform(1.0, 2.0, 512)
        delay = 7
        second = np.concatenate((np.full(delay, 1.5), first[:-delay]))
        stats = rate_pair_statistics(np.column_stack((first, second)), 0.02, 20)
        self.assertEqual(stats["max_cross_correlation_lag_steps"], delay)
        self.assertAlmostEqual(stats["max_cross_correlation_lag_time"], 0.14)
        self.assertGreater(stats["max_cross_correlation"], 1 - 1e-12)
        self.assertLess(abs(stats["zero_lag_correlation"]), 0.2)
        self.assertEqual(stats["max_cross_correlation_overlap"], 512 - delay)

    def test_rate_correlation_does_not_invent_constant_or_nonfinite_results(self):
        rng = np.random.default_rng(456)
        for first in (np.ones(100), 1.0 + 1e-12 * rng.normal(size=100)):
            rates = np.column_stack((first, rng.uniform(0.0, 1.0, 100)))
            stats = rate_pair_statistics(rates, 0.02, 10)
            self.assertIsNone(stats["zero_lag_correlation"])
            self.assertIsNone(stats["max_cross_correlation"])
            self.assertEqual(stats["zero_lag_missing_reason"], "near_constant_series_0")
            json.dumps(stats, allow_nan=False)
        rates[-1, 0] = np.nan
        stats = rate_pair_statistics(rates, 0.02, 10)
        self.assertFalse(stats["all_finite"])
        self.assertIsNone(stats["zero_lag_correlation"])
        self.assertEqual(
            stats["cross_correlation_missing_reason"], "nonfinite_rate_series"
        )
        json.dumps(stats, allow_nan=False)

    def test_coupling_scan_is_reproducible_and_accounts_for_mass(self):
        cfg = PopulationConfig(bins=16, dt=0.04)
        options = dict(
            strengths=(0.0, 0.3), seed=17, steps=60, tail_steps=30, max_lag_steps=4
        )
        first, second = coupling_scan(cfg, **options), coupling_scan(cfg, **options)
        self.assertEqual(first, second)
        self.assertNotEqual(
            first["unit_configs"][0]["sigma"], first["unit_configs"][1]["sigma"]
        )
        self.assertEqual(first["tail_time_interval"], [1.2, 2.4])
        for row in first["records"]:
            self.assertTrue(row["all_finite"])
            self.assertTrue(row["numerically_valid"])
            self.assertLess(row["maximum_absolute_mass_error"], 1e-10)
            self.assertEqual(len(row["tail"]["mean_rate"]), 2)
            rho = row["tail"]["zero_lag_correlation"]
            self.assertTrue(rho is None or -1 <= rho <= 1)
        json.dumps(first, allow_nan=False)

    def test_empty_and_infinite_intervals(self):
        a = np.array([-np.inf, -np.inf, -np.inf, -2.0, -1.0, 0.0, 8.0])
        b = np.array([-np.inf, np.inf, -1.0, np.inf, -1.0, 1.0, 8.3])
        actual = np.exp(_log_interval(a, b))
        expected = np.array(
            [
                0.0,
                1.0,
                ndtr(-1.0),
                ndtr(2.0),
                0.0,
                ndtr(1.0) - 0.5,
                ndtr(-8.0) - ndtr(-8.3),
            ]
        )
        np.testing.assert_allclose(actual, expected, atol=1e-15, rtol=1e-13)
        self.assertTrue(np.isnan(_log_interval(np.array(1.0), np.array(0.0))))

    def test_refractory_from_actual_event_rounds_up_without_an_extra_step(self):
        cfg = PopulationConfig(bins=32, refractory=0.065, dt=0.02)
        model = Population(cfg)
        step = model.step(model.initial_state(), drive=100.0)
        self.assertGreater(float(step.absorbed), 1 - 1e-14)
        self.assertEqual(cfg.refractory_steps, 4)
        state = step.state
        for _ in range(4):
            step = model.step(state, drive=100.0)
            state = step.state
            self.assertLess(float(step.absorbed), 1e-20)
        self.assertAlmostEqual(float(state.active.sum()), 1.0)
        self.assertGreater(float(model.step(state, drive=100.0).absorbed), 1 - 1e-14)

    def test_transition_matches_density_quadrature(self):
        x, sigma, dt, mu = 0.45, 0.35, 0.2, -0.8
        edges = np.array([0.0, 0.2, 0.6, 1.0])
        matrix, hit, escape = killed_transition([x], edges, np.array([mu]), sigma, dt)
        s = sigma * np.sqrt(dt)

        def density(y):
            a = np.exp(-0.5 * ((y - x - mu * dt) / s) ** 2)
            b = np.exp(-2 * mu * x / sigma**2 - 0.5 * ((y + x - mu * dt) / s) ** 2)
            return (a - b) / (np.sqrt(2 * np.pi) * s)

        expected = np.array(
            [quad(density, a, b)[0] for a, b in zip(edges[:-1], edges[1:])]
        )
        np.testing.assert_allclose(matrix[0], expected, atol=2e-14)
        self.assertAlmostEqual(float(escape[0]), quad(density, 1, np.inf)[0], places=13)
        self.assertAlmostEqual(
            float(hit[0]), 1 - quad(density, 0, np.inf)[0], places=13
        )

    def test_mass_balance_under_drive_and_recovery(self):
        model = Population(PopulationConfig(bins=32, x_max=1.2))
        state = model.initial_state((2,))
        for k in range(120):
            step = model.step(state, np.array([3.5, -2.0]) if k < 60 else 0.0)
            state = step.state
            np.testing.assert_allclose(state.total_mass(), np.ones(2), atol=2e-12)
            self.assertGreaterEqual(float(state.active.min()), 0)
            self.assertTrue(np.all(step.rate <= 1 / model.config.dt + 1e-9))
        self.assertGreater(float(state.escaped[1]), 0.01)
        self.assertGreater(float(state.recovery[0]), 0.0)

    def test_refractory_has_no_early_release(self):
        cfg = PopulationConfig(bins=32, refractory=0.06, dt=0.02)
        model = Population(cfg)
        q = np.zeros(cfg.refractory_steps)
        q[-1] = 1.0
        state = PopulationState(np.zeros(cfg.bins), q, np.array(0.0), np.array(0.0))
        for _ in range(cfg.refractory_steps):
            step = model.step(state, drive=10.0)
            self.assertEqual(float(step.rate), 0.0)
            state = step.state
        self.assertAlmostEqual(float(state.active.sum()), 1.0)
        self.assertEqual(float(state.refractory.sum()), 0.0)
        self.assertGreater(float(model.step(state, drive=100.0).rate), 0.0)

    def test_zero_refractory_resets_at_end(self):
        cfg = PopulationConfig(bins=32, refractory=0.0, recovery_strength=0.0)
        model = Population(cfg)
        step = model.step(model.initial_state(), drive=100.0)
        self.assertGreater(float(step.absorbed), 0.99)
        np.testing.assert_allclose(step.state.active, model.reset_weights, atol=1e-12)
        self.assertEqual(step.state.refractory.size, 0)

    def test_quiet_state_and_repeatable_pulses(self):
        model = Population(PopulationConfig(bins=48))
        state = model.initial_state()
        rates = []
        for k in range(420):
            drive = 4.5 if 50 <= k < 75 or 250 <= k < 275 else 0.0
            step = model.step(state, drive)
            state = step.state
            rates.append(float(step.rate))
        self.assertLess(max(rates[:50]), 1e-8)
        self.assertGreater(max(rates[50:80]), 1.0)
        self.assertLess(max(rates[-50:]), 1e-8)
        self.assertLess(abs(max(rates[50:100]) - max(rates[250:300])), 0.02)
        self.assertLess(float(state.escaped), 1e-8)

    def test_first_passage_refinement(self):
        x, mu, sigma, horizon = 0.45, -0.25, 0.35, 1.2
        s = sigma * np.sqrt(horizon)
        exact = ndtr((-x - mu * horizon) / s) + np.exp(-2 * mu * x / sigma**2) * ndtr(
            (-x + mu * horizon) / s
        )
        errors = []
        for bins, dt in [(48, 0.04), (96, 0.02), (192, 0.01)]:
            cfg = PopulationConfig(
                bins=bins,
                x_max=2.4,
                dt=dt,
                sigma=sigma,
                rest_margin=x,
                reset_margin=x,
                leak=0.0,
                base_drift=mu,
                refractory=2.0,
                recovery_strength=0.0,
            )
            model, total = Population(cfg), 0.0
            state = model.initial_state()
            for _ in range(round(horizon / dt)):
                step = model.step(state)
                state = step.state
                total += float(step.absorbed)
            errors.append(abs(total - exact))
        self.assertLess(errors[1], errors[0])
        self.assertLess(errors[2], errors[1])
        self.assertLess(errors[-1], 0.003)

    def test_invalid_parameters_and_state_rejected(self):
        for change in [
            {"sigma": 0.0},
            {"dt": -1.0},
            {"reset_margin": 0.0},
            {"recovery_tau": 0.0},
            {"refractory": -0.1},
        ]:
            with self.assertRaises(ValueError):
                replace(PopulationConfig(), **change)
        model = Population()
        with self.assertRaises(ValueError):
            model.step(model.initial_state(), drive=np.nan)


if __name__ == "__main__":
    unittest.main()
