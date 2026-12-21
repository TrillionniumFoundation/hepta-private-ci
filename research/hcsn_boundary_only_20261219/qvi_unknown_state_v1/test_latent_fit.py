"""Synthetic derivative/interface tests; no declared experimental seeds execute."""

import copy
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "qvi_dynamic_v1")]
import run_training as training
import latent_fit as fitting
import run_forecast as runner


class LatentFitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol = json.loads((HERE / "PROTOCOL.json").read_text())
        cls.template = training.configuration()
        teacher = training.with_parameters(cls.template, [.9, .8, .75, .5, .6])
        cls.raw, _costs = training.observations(teacher, np.random.default_rng(45125), 2, 6)
        cls.rows = [{"u": row["u"], "target": row["target"]} for row in cls.raw]
        cls.sizes, cls.width = fitting.geometry(training, cls.template)
        cls.vector = np.r_[cls.protocol["initial_parameters"][0], np.tile(np.r_[np.zeros(cls.width - 2), .6, .6], 2)]

    def test_full_joint_and_frozen_weight_derivatives(self):
        for fixed in (None, self.vector[:5]):
            vector = self.vector if fixed is None else self.vector[5:]
            analytic = fitting.objective(training, self.template, vector, self.rows, "latent", fitting.counters(training), .02, fixed)[1]
            numerical = []
            for direction in np.eye(len(vector)) * 1e-5:
                losses = [fitting.objective(training, self.template, vector + shift, self.rows, "latent", fitting.counters(training),
                                           .02, fixed, gradient=False)[0] for shift in (direction, -direction)]
                numerical.append((losses[0] - losses[1]) / 2e-5)
            np.testing.assert_allclose(analytic, numerical, atol=2e-10, rtol=2e-7)

    def test_state_simplexes_and_exact_unobserved_boundary(self):
        initial, boundary = fitting.decode_state(self.vector[5:5 + self.width], self.sizes)
        self.assertTrue(np.all(initial > 0))
        offset = 0
        for size in self.sizes:
            self.assertAlmostEqual(initial[offset:offset + size].sum(), 1.)
            offset += size
        config = training.with_parameters(self.template, self.vector[:5])
        original = training.model.forward(config, self.rows[0]["u"], initial, boundary)
        changed = boundary.copy()
        changed[2] = 8.
        modified = training.model.forward(config, self.rows[0]["u"], initial, changed)
        np.testing.assert_array_equal(original["x"], modified["x"])
        np.testing.assert_array_equal(original["e"], modified["e"])
        np.testing.assert_array_equal(original["b"][1:], modified["b"][1:])
        tangent = training.model.jvp(original, {"b0": [0., 0., 1.]})
        np.testing.assert_array_equal(tangent["de"], np.zeros_like(original["e"]))

    def test_teacher_and_suffix_fields_are_rejected(self):
        for mode in ("nominal", "latent"):
            for field, value in (("x0", self.raw[0]["x0"]), ("b0", self.raw[0]["b0"]), ("future_target", []), ("teacher_parameters", [])):
                rows = copy.deepcopy(self.rows)
                rows[0][field] = value
                with self.subTest(mode=mode, field=field), self.assertRaises(ValueError), patch.object(training.model, "forward") as forward:
                    fitting.fit(training, self.template, rows, mode, self.protocol)
                forward.assert_not_called()

    def test_prefix_builder_cannot_expose_future_or_initial_state(self):
        noise = np.full((2, 3, 2), .1)
        baseline = runner.observed_rows(self.raw, noise, 1e-4, 3, "latent")
        altered = copy.deepcopy(self.raw)
        for row in altered:
            row["target"][3:] = 999.
            row["x0"][:] = 999.
            row["b0"][:] = 999.
        following = runner.observed_rows(altered, noise, 1e-4, 3, "latent")
        for before, after in zip(baseline, following):
            self.assertEqual(set(before), {"u", "target"})
            for key in before:
                np.testing.assert_array_equal(before[key], after[key])

    def test_two_starts_selection_and_counts(self):
        def optimize(objective, start, **settings):
            self.assertEqual((settings["method"], settings["jac"]), ("L-BFGS-B", True))
            objective(start)
            return SimpleNamespace(x=start, success=False, message="synthetic budget stop", nit=1, nfev=1, njev=1)
        with patch.object(fitting, "minimize", side_effect=optimize):
            result = fitting.fit(training, self.template, self.rows, "latent", self.protocol)
        self.assertEqual((result["status"], result["gradient_qa"]["status"], len(result["attempts"])), ("candidate", "passed", 2))
        self.assertEqual(result["selected_attempt"], min(range(2), key=lambda index: result["attempts"][index]["train_loss"]))
        for name, total in result["counts"].items():
            self.assertEqual(total, result["gradient_qa"]["counts"][name] + sum(attempt["counts"][name] for attempt in result["attempts"]))
        self.assertEqual((result["counts"]["gradient_evaluations"], result["counts"]["loss_evaluations"], result["counts"]["optimizer_calls"]), (3, 8, 2))
        self.assertTrue(all(not attempt["optimizer_success"] for attempt in result["attempts"]))

    def test_frozen_calibration_and_prediction_do_not_refit_weights(self):
        frozen = np.asarray(self.protocol["initial_parameters"][1])
        before = frozen.copy()
        def optimize(objective, start, **settings):
            self.assertEqual(len(start), self.width * len(self.rows))
            objective(start)
            return SimpleNamespace(x=start, success=True, message="mock", nit=1, nfev=1, njev=1)
        with patch.object(fitting, "minimize", side_effect=optimize):
            fit = fitting.fit(training, self.template, self.rows, "latent", self.protocol, fixed_parameters=frozen)
        replay = fitting.predict(training, self.template, fit["vector"], [{"u": row["u"]} for row in self.raw],
                                 "latent", fitting.counters(training), frozen)
        np.testing.assert_array_equal(frozen, before)
        self.assertEqual(len(replay), 2)
        self.assertLess(max(np.max(np.abs(row["mass"] - 1.)) for row in replay), 3e-13)
        with self.assertRaises(ValueError):
            fitting.predict(training, self.template, fit["vector"], self.rows, "latent", fitting.counters(training), frozen)

    def test_qa_failure_has_no_optimizer_fallback(self):
        original = fitting.objective
        def corrupted(*arguments, **keywords):
            loss, derivative = original(*arguments, **keywords)
            return loss, derivative + 1.
        with patch.object(fitting, "objective", side_effect=corrupted), patch.object(fitting, "minimize") as optimizer:
            result = fitting.fit(training, self.template, self.rows, "latent", self.protocol)
        optimizer.assert_not_called()
        self.assertEqual(result["gradient_qa"]["status"], "rejected")
        self.assertEqual([attempt["status"] for attempt in result["attempts"]], ["not_run", "not_run"])
        self.assertEqual(result["counts"], result["gradient_qa"]["counts"])

    def test_protocol_rejection_precedes_numerical_work(self):
        for name, value in (("maxiter", 0), ("gtol", float("nan")), ("maxls", True)):
            protocol = copy.deepcopy(self.protocol)
            protocol["optimizer"][name] = value
            with self.subTest(option=name), self.assertRaises(ValueError), patch.object(training.model, "forward") as forward:
                fitting.fit(training, self.template, self.rows, "latent", protocol)
            forward.assert_not_called()

    def test_source_guard_precedes_declared_randomness_and_checks_bytes(self):
        def git_output(arguments, **settings):
            if arguments[1] == "rev-parse":
                return b"a" * 40
            return (runner.ROOT / arguments[2].split(":", 1)[1]).read_bytes()
        with patch.object(runner.subprocess, "run"), patch.object(runner.subprocess, "check_output", side_effect=git_output), patch.object(
                runner.np.random, "default_rng", side_effect=AssertionError("RNG before source guard")):
            _training, _fitting, _protocol, manifest, snapshots, _tip = runner.load_sources("a" * 40, "refs/remotes/origin/unit")
        self.assertEqual({record["path"] for record in manifest}, set(snapshots))
        self.assertIn(str(HERE.joinpath("latent_fit.py").relative_to(runner.ROOT)), snapshots)
        def changed_output(arguments, **settings):
            value = git_output(arguments, **settings)
            return value + b"changed" if arguments[1] == "show" and arguments[2].endswith("latent_fit.py") else value
        with patch.object(runner.subprocess, "run"), patch.object(runner.subprocess, "check_output", side_effect=changed_output), self.assertRaises(ValueError):
            runner.load_sources("a" * 40, "refs/remotes/origin/unit")


if __name__ == "__main__":
    unittest.main()
