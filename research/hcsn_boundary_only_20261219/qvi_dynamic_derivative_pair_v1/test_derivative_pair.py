"""Dedicated small fixtures only; none of the declared diagnostic seeds execute."""

import copy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "qvi_dynamic_v1")]
import run_training as training
import derivative_fit as fitting
import run_diagnostic as runner


class DerivativePairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol = json.loads((HERE / "PROTOCOL.json").read_text())
        cls.specification = {name: cls.protocol[name] for name in fitting.FIT_FIELDS}
        cls.template, _inputs, _initial, _boundaries = training.fixture(steps=4)
        cls.template["Z"][:] = 0.
        synthetic = training.with_parameters(cls.template, [.9, .8, .75, .5, .6])
        raw, _costs = training.observations(synthetic, np.random.default_rng(45123), 2, 4)
        cls.data = training.learner_data(raw)
        generator = np.random.default_rng(45124)
        for row in cls.data:
            row["target"] = row["target"] + generator.normal(0., 1e-7, row["target"].shape)

    def test_gradient_modes_and_central_differences(self):
        parameters = np.array(self.protocol["initial_parameters"][0])
        results = {}
        for mode, forbidden in (("forward", "reverse"), ("reverse", "jvp")):
            counts = fitting.counters(training)
            with patch.object(training.model, forbidden, side_effect=AssertionError("wrong derivative mode")):
                results[mode] = fitting.objective_gradient(training, self.template, parameters, self.data, counts, mode)
            self.assertEqual(counts["forward_trajectories"], 2)
            self.assertEqual((counts["reverse_trajectories"], counts["tangent_trajectories"]), (0, 10) if mode == "forward" else (2, 0))
        np.testing.assert_allclose(results["forward"][1], results["reverse"][1], rtol=1e-11, atol=1e-13)
        self.assertAlmostEqual(results["forward"][0], results["reverse"][0], places=15)
        differences = []
        for direction in np.eye(5) * self.protocol["gradient_difference_step"]:
            values = [training.objective(self.template, parameters + shift, self.data, training.counters())["loss"]
                      for shift in (direction, -direction)]
            differences.append((values[0] - values[1]) / (2 * self.protocol["gradient_difference_step"]))
        np.testing.assert_allclose(results["forward"][1], differences, rtol=0., atol=self.protocol["gradient_absolute_tolerance"])

    def test_all_starts_and_rejections_are_completely_charged(self):
        for mode in ("forward", "reverse"):
            for fail_first in (False, True):
                calls = []
                def optimize(objective, start, **settings):
                    self.assertEqual((settings["method"], settings["jac"]), ("L-BFGS-B", True))
                    self.assertEqual(settings["options"], {name: value for name, value in self.protocol["optimizer"].items() if name != "method"})
                    calls.append(start)
                    objective(start)
                    if fail_first and len(calls) == 1:
                        raise ValueError("synthetic failed optimizer attempt")
                    return SimpleNamespace(x=start, success=True, message="mock", nit=1, nfev=1, njev=1)
                with self.subTest(mode=mode, fail_first=fail_first), patch.object(fitting, "minimize", side_effect=optimize):
                    result = fitting.fit(training, self.template, self.data, mode, self.specification)
                self.assertEqual(result["gradient_qa"]["status"], "passed")
                self.assertEqual(len(calls), 2)
                self.assertEqual(result["counts"]["forward_trajectories"], 28 if fail_first else 30)
                self.assertEqual(result["counts"]["gradient_evaluations"], 3)
                self.assertEqual(result["counts"]["loss_evaluations"], 11 if fail_first else 12)
                self.assertEqual(result["counts"]["tangent_trajectories"], 30 if mode == "forward" else 0)
                self.assertEqual(result["counts"]["reverse_trajectories"], 6 if mode == "reverse" else 0)
                for name, total in result["counts"].items():
                    self.assertEqual(total, result["gradient_qa"]["counts"][name] + sum(attempt["counts"][name] for attempt in result["attempts"]))
                available = [index for index, attempt in enumerate(result["attempts"]) if attempt["status"] == "candidate"]
                self.assertEqual(result["selected_attempt"], min(available, key=lambda index: result["attempts"][index]["train_loss"]))
                self.assertTrue(all(attempt["wall_seconds"] > 0 for attempt in result["attempts"]))

    def test_options_and_observation_validation_precedes_model_calls(self):
        with patch.object(training.model, "forward", side_effect=AssertionError("unexpected model work")):
            for name, value in (("method", "trf"), ("maxiter", 0), ("gtol", np.nan), ("extra", 1)):
                protocol = copy.deepcopy(self.specification)
                protocol["optimizer"][name] = value
                with self.subTest(option=name), self.assertRaises(ValueError):
                    fitting.fit(training, self.template, self.data, "forward", protocol)
            for name, value in (("target", np.zeros((4, 3))), ("x0", [np.inf]), ("unknown_parameters", [1.])):
                data = copy.deepcopy(self.data)
                data[0][name] = value
                with self.subTest(field=name), self.assertRaises(ValueError):
                    fitting.fit(training, self.template, data, "reverse", self.specification)
            with self.assertRaises(ValueError):
                fitting.fit(training, self.template, self.data, "forward", self.protocol)

    def test_gradient_qa_rejection_preserves_partial_costs_and_skips_all_starts(self):
        original = fitting.objective_gradient
        for numerical_error in (False, True):
            def rejected_gradient(current_training, template, values, data, counts, mode):
                if numerical_error:
                    counts["gradient_evaluations"] += 1
                    current_training.objective(template, values, data[:1], counts)
                    raise FloatingPointError("synthetic partial QA failure")
                loss, gradient = original(current_training, template, values, data, counts, mode)
                return loss, gradient + 1.
            with self.subTest(numerical_error=numerical_error), patch.object(
                    fitting, "objective_gradient", side_effect=rejected_gradient), patch.object(fitting, "minimize") as optimizer:
                result = fitting.fit(training, self.template, self.data, "forward", self.specification)
                optimizer.assert_not_called()
            self.assertEqual((result["status"], result["parameters"], result["gradient_qa"]["status"]), ("rejected", None, "rejected"))
            self.assertEqual([attempt["status"] for attempt in result["attempts"]], ["not_run", "not_run"])
            self.assertEqual(result["counts"], result["gradient_qa"]["counts"])
            expected = (1, 1, 0) if numerical_error else (22, 1, 10)
            self.assertEqual(tuple(result["counts"][name] for name in
                                   ("forward_trajectories", "gradient_evaluations", "loss_evaluations")), expected)
            self.assertEqual(result["counts"]["optimizer_calls"], 0)
            self.assertGreater(result["gradient_qa"]["wall_seconds"], 0.)
            self.assertGreaterEqual(result["wall_seconds"], result["gradient_qa"]["wall_seconds"])

    def test_guard_covers_research_imports_without_rng_and_checks_bytes(self):
        def git_output(arguments, **settings):
            if arguments[1] == "rev-parse":
                return b"a" * 40
            return (runner.ROOT / arguments[2].split(":", 1)[1]).read_bytes()
        with patch.object(runner.subprocess, "run"), patch.object(runner.subprocess, "check_output", side_effect=git_output), patch.object(
                runner.np.random, "default_rng", side_effect=AssertionError("RNG before guard")):
            _training, _fitting, _protocol, manifest, snapshots, _tip = runner.load_sources("a" * 40, "refs/remotes/origin/test")
        self.assertEqual(len(manifest), 12)
        self.assertEqual(len(snapshots), 12)
        with patch.object(runner.subprocess, "run"), patch.object(runner.subprocess, "check_output", return_value=b"mismatch"):
            with self.assertRaises(ValueError):
                runner.load_sources("a" * 40, "refs/remotes/origin/test")

    def test_creation_only_persistence_and_complete_quality_gate(self):
        with tempfile.TemporaryDirectory(dir=HERE) as temporary:
            target = Path(temporary) / "record.json"
            runner.save_json(target, {"value": np.nan})
            self.assertEqual(json.loads(target.read_text())["value"], {"nonfinite": "nan"})
            with self.assertRaises(FileExistsError):
                runner.save_json(target, {})
            archive = Path(temporary) / "observations.npz"
            runner.save_arrays(archive, {"target": np.zeros((2, 4, 2))})
            with self.assertRaises(FileExistsError):
                runner.save_arrays(archive, {})
        methods = {mode: {"inclusive_seconds": 2., "endpoint_pass": True} for mode in self.protocol["arms"]}
        case = {"seed": 45125, "noise_std": 0., "methods": methods}
        self.assertIsNone(runner.summary([case], self.protocol, [45125, 45126])[0]["matched_quality_reverse_over_forward"])
        self.assertEqual(runner.summary([case], self.protocol, [45125])[0]["matched_quality_reverse_over_forward"], 1.)
        case["methods"]["reverse"]["endpoint_pass"] = False
        self.assertIsNone(runner.summary([case], self.protocol, [45125])[0]["matched_quality_reverse_over_forward"])


if __name__ == "__main__":
    unittest.main()
