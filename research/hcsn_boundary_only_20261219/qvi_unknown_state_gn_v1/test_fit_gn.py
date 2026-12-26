"""Synthetic interface and derivative checks without experiment protocols or RNG."""

import copy
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "qvi_dynamic_v1"))
import qvi_dynamic as dynamics
from test_qvi_dynamic import fixture, serializable
import fit_gn as fitting


def with_parameters(template, parameters):
    config = copy.deepcopy(template)
    config["W"][1, 0], config["W"][2, 1], config["H"][0, 0] = parameters[:3]
    config["cells"][2]["weight_call"], config["cells"][2]["weight_risk"] = parameters[3:]
    return config


def base_counts():
    return {name: 0 for name in ("forward_trajectories", "reverse_trajectories", "scalar_qvi_solves",
                                "scalar_root_iterations", "finite_cell_steps", "local_adjoint_steps")}


def count_trace(counts, trace, reverse=False):
    counts["reverse_trajectories" if reverse else "forward_trajectories"] += 1
    for name, amount in trace["counts"].items():
        counts[name] += amount


def settings():
    return {"bounds": [[.1, 1.5]] * 5, "initial_parameters": [[.8, .7, .65, .42, .55], [1., .9, .8, .6, .7]],
            "state_initializations": [{"logit": 0., "boundary": .55}, {"logit": .15, "boundary": .7}],
            "logit_bounds": [-2., 2.], "boundary_bounds": [.2, 1.1],
            "optimizer": {"method": "trf", "ftol": 1e-9, "xtol": 1e-9, "gtol": 1e-10, "max_nfev": 4},
            "loss_scale": .03, "gradient_difference_step": 1e-5,
            "gradient_absolute_tolerance": 1e-7, "gradient_qa_directions": 2}


def independent_residual(training, template, vector, rows, mode, loss_scale, frozen):
    inputs = [{name: value for name, value in row.items() if name != "target"} for row in rows]
    predictions = fitting.latent.predict(training, template, vector, inputs, mode, fitting.latent.counters(training), frozen)
    return np.concatenate([(predicted["prediction"] - row["target"]).ravel()
                           for predicted, row in zip(predictions, rows)]) / (loss_scale * np.sqrt(sum(row["target"].size for row in rows)))


class GaussNewtonTests(unittest.TestCase):
    metrics = {"maximum_residual_error": 0., "maximum_loss_error": 0.,
               "maximum_adjoint_gradient_error": 0., "maximum_jacobian_fd_error": 0.}

    @classmethod
    def setUpClass(cls):
        cls.training = SimpleNamespace(model=dynamics, with_parameters=with_parameters, counters=base_counts, count_trace=count_trace)
        cls.template, unused_inputs, unused_initial, unused_boundary = fixture(steps=1)
        cls.template["Z"][:] = 0.
        cls.sizes, cls.width = fitting.latent.geometry(cls.training, cls.template)
        cls.rows, cls.oracle, locals_list = [], [], []
        teacher = with_parameters(cls.template, np.array([.93, .81, .74, .51, .62]))
        for row_index, horizon in enumerate((2, 3, 4)):
            inputs = .25 * np.sin(.4 * np.arange(horizon)[:, None] + np.arange(3) + .2 * row_index)
            local = np.r_[.1 * np.cos(np.arange(cls.width - 2) + row_index), .47 + .05 * row_index, .72 - .04 * row_index]
            initial, boundary = fitting.latent.decode_state(local, cls.sizes)
            trace = dynamics.forward(teacher, inputs, initial, boundary)
            target = trace["e"][:, 1:] + 1e-5 * np.cos(np.arange(2 * horizon).reshape(horizon, 2))
            cls.rows.append({"u": inputs, "target": target})
            cls.oracle.append({"u": inputs, "target": target, "x0": initial, "b0": boundary})
            locals_list.append(local)
        cls.parameters = np.array(settings()["initial_parameters"][0])
        cls.vector = np.r_[cls.parameters, np.concatenate(locals_list)]

    @classmethod
    def tearDownClass(cls):
        print("GN_SYNTHETIC_METRICS " + json.dumps(cls.metrics, sort_keys=True, allow_nan=False))

    def test_scaled_blocks_adjoint_objective_and_every_fd_column(self):
        cases = [("latent", self.rows, self.vector, None),
                 ("latent", self.rows[:1], self.vector[5:25], self.parameters),
                 ("nominal", self.rows, self.parameters, None), ("oracle", self.oracle, self.parameters, None)]
        for mode, rows, vector, frozen in cases:
            counts = fitting.counters(self.training)
            residual, jacobian = fitting.residual_jacobian(self.training, self.template, vector, rows, mode, counts, .03, frozen)
            expected = independent_residual(self.training, self.template, vector, rows, mode, .03, frozen)
            loss, adjoint = fitting.latent.objective(self.training, self.template, vector, rows, mode,
                                                   fitting.latent.counters(self.training), .03, frozen)
            self.metrics["maximum_residual_error"] = max(self.metrics["maximum_residual_error"], float(np.max(np.abs(residual - expected))))
            self.metrics["maximum_loss_error"] = max(self.metrics["maximum_loss_error"], abs(.5 * float(residual @ residual) - loss))
            self.metrics["maximum_adjoint_gradient_error"] = max(self.metrics["maximum_adjoint_gradient_error"], float(np.max(np.abs(jacobian.T @ residual - adjoint))))
            np.testing.assert_array_equal(residual, expected)
            np.testing.assert_allclose(.5 * residual @ residual, loss, atol=1e-13, rtol=1e-12)
            np.testing.assert_allclose(jacobian.T @ residual, adjoint, atol=2e-12, rtol=2e-10)
            for coordinate, direction in enumerate(np.eye(len(vector))):
                for spacing in (2e-5, 1e-5):
                    plus, minus = [independent_residual(self.training, self.template, vector + sign * spacing * direction,
                                                       rows, mode, .03, frozen) for sign in (1., -1.)]
                    difference = (plus - minus) / (2 * spacing)
                    error = float(np.max(np.abs(jacobian[:, coordinate] - difference)))
                    self.metrics["maximum_jacobian_fd_error"] = max(self.metrics["maximum_jacobian_fd_error"], error)
                    np.testing.assert_allclose(jacobian[:, coordinate], difference, atol=3e-9, rtol=2e-6)
            self.assertEqual(counts["forward_calls"], len(rows))
            self.assertEqual(counts["batched_cell_steps"], 3 * sum(len(row["u"]) for row in rows))
            self.assertEqual(counts["local_tangent_steps"], counts["batched_cell_steps"] * (25 if mode == "latent" and frozen is None else 20 if frozen is not None else 5))
            self.assertEqual(counts["reverse_trajectories"], 0)
            if len(vector) == 65:
                offset = 0
                for row_index, row in enumerate(rows):
                    segment = slice(offset, offset + row["target"].size)
                    other_columns = [column for column in range(5, 65) if not 5 + 20 * row_index <= column < 25 + 20 * row_index]
                    np.testing.assert_array_equal(jacobian[segment][:, other_columns], 0.)
                    offset = segment.stop

    def test_last_point_cache_and_bounded_history(self):
        evaluator = fitting.Evaluator(self.training, self.template, self.rows, "latent", .03)
        residual, jacobian = evaluator(self.vector, "residual")
        residual[:] = 99.
        jacobian[:] = 99.
        restored, derivative = evaluator(self.vector.copy(), "jacobian")
        self.assertLess(np.max(np.abs(restored)), 99.)
        self.assertLess(np.max(np.abs(derivative)), 99.)
        changed = self.vector.copy()
        changed[0] += .01
        evaluator(changed)
        evaluator(self.vector)
        self.assertEqual((evaluator.counts["evaluation_requests"], evaluator.counts["paired_evaluations"], evaluator.counts["cache_hits"]), (4, 3, 1))
        self.assertTrue(all("jacobian" not in entry and "residual" not in entry for entry in evaluator.history))
        self.assertTrue(all(len(entry["jacobian_sha256"]) == 64 for entry in evaluator.history))
        json.dumps(serializable(evaluator.history), allow_nan=False)

    def test_two_starts_exact_callbacks_selection_and_count_totals(self):
        def optimize(function, start, **options):
            self.assertEqual((options["method"], options["tr_solver"], options["loss"], options["x_scale"]), ("trf", "exact", "linear", 1.))
            self.assertTrue(callable(options["jac"]))
            for repeat in range(2):
                function(start)
                options["jac"](start)
            return SimpleNamespace(x=start, success=False, status=0, message="synthetic budget stop", nfev=1, njev=1)
        with patch.object(fitting, "least_squares", side_effect=optimize), patch.object(dynamics, "reverse", side_effect=AssertionError("No reverse in GN")):
            result = fitting.fit(self.training, self.template, self.rows, "latent", settings())
        self.assertEqual((result["status"], result["gradient_qa"]["status"], len(result["vector"])), ("candidate", "passed", 65))
        self.assertEqual(result["selected_attempt"], min(range(2), key=lambda index: result["attempts"][index]["train_loss"]))
        self.assertTrue(all(not attempt["optimizer_success"] for attempt in result["attempts"]))
        for name, total in result["counts"].items():
            self.assertEqual(total, result["gradient_qa"]["counts"][name] + sum(attempt["counts"][name] for attempt in result["attempts"]))
        self.assertEqual((result["counts"]["paired_evaluations"], result["counts"]["cache_hits"], result["counts"]["forward_calls"]), (7, 8, 21))

    def test_real_rank_deficient_trf_modes_and_frozen_prediction(self):
        for mode, rows, frozen in (("latent", self.rows, None), ("nominal", self.rows, None),
                                    ("oracle", self.oracle, None), ("latent", self.rows[:1], self.parameters.copy())):
            before = None if frozen is None else frozen.tobytes()
            with patch.object(dynamics, "reverse", side_effect=AssertionError("No reverse in GN")), patch.object(
                    self.training, "with_parameters", wraps=with_parameters) as mapped:
                result = fitting.fit(self.training, self.template, rows, mode, settings(), frozen)
            self.assertEqual(result["status"], "candidate")
            self.assertEqual(len(result["vector"]), 65 if mode == "latent" and frozen is None else 20 if frozen is not None else 5)
            self.assertTrue(result["primitive_work_complete"])
            self.assertTrue(all(attempt["nfev"] <= 4 for attempt in result["attempts"]))
            if frozen is not None:
                self.assertEqual(frozen.tobytes(), before)
                self.assertEqual(result["fixed_parameters"].tobytes(), before)
                self.assertTrue(all(np.asarray(call.args[1]).tobytes() == before for call in mapped.call_args_list))
                counts = fitting.counters(self.training)
                prediction = fitting.predict(self.training, self.template, result["vector"], [{"u": rows[0]["u"]}], "latent", counts, frozen)
                self.assertLess(np.max(np.abs(prediction[0]["mass"] - 1.)), 2e-13)
                self.assertEqual((counts["forward_calls"], counts["forward_trajectories"]), (1, 1))
                self.assertEqual(prediction[0]["b0"][2], .6)

    def test_qa_failure_keeps_both_not_run_attempts(self):
        original = fitting.block.event_jacobian
        def corrupted(trace, **options):
            answer = original(trace, **options)
            answer["jacobian"] += .1
            return answer
        with patch.object(fitting.block, "event_jacobian", side_effect=corrupted), patch.object(fitting, "least_squares") as optimizer:
            result = fitting.fit(self.training, self.template, self.rows, "latent", settings())
        optimizer.assert_not_called()
        self.assertEqual([attempt["status"] for attempt in result["attempts"]], ["not_run", "not_run"])
        self.assertEqual(result["gradient_qa"]["status"], "rejected")
        self.assertEqual(result["counts"], result["gradient_qa"]["counts"])

    def test_failed_work_and_invalid_endpoint_are_retained(self):
        original = dynamics.forward
        calls = []
        def failing_forward(*arguments, **keywords):
            calls.append(1)
            if len(calls) == 17:
                failure = ValueError("synthetic failed forward after one completed row")
                failure.partial_trace = {"completed_steps": 0, "synthetic": True}
                raise failure
            return original(*arguments, **keywords)
        def optimize(function, start, **options):
            function(start)
            options["jac"](start)
            return SimpleNamespace(x=start, success=False, status=0, message="synthetic", nfev=1, njev=1)
        with patch.object(dynamics, "forward", side_effect=failing_forward), patch.object(fitting, "least_squares", side_effect=optimize):
            result = fitting.fit(self.training, self.template, self.rows, "latent", settings())
        failed = result["attempts"][0]
        self.assertEqual([attempt["status"] for attempt in result["attempts"]], ["rejected", "candidate"])
        self.assertEqual((failed["counts"]["forward_calls"], failed["counts"]["forward_trajectories"], failed["counts"]["incomplete_work_calls"]), (2, 1, 1))
        self.assertEqual(failed["history"][0]["rows"][-1]["partial_trace"], {"completed_steps": 0, "synthetic": True})
        self.assertFalse(result["primitive_work_complete"])
        def invalid_endpoint(function, start, **options):
            function(start)
            changed = start.copy()
            changed[0] = options["bounds"][1][0] + 1.
            return SimpleNamespace(x=changed, success=True, status=1, message="invalid", nfev=1, njev=1)
        with patch.object(fitting, "least_squares", side_effect=invalid_endpoint):
            result = fitting.fit(self.training, self.template, self.rows, "latent", settings())
        self.assertEqual(result["status"], "rejected")
        self.assertTrue(all("returned_vector" in attempt and attempt["history"] for attempt in result["attempts"]))

    def test_teacher_future_and_invalid_settings_precede_numerical_work(self):
        for mode, source in (("latent", self.rows), ("nominal", self.rows), ("oracle", self.oracle)):
            for field in ("future_target", "teacher_parameters", "teacher_x", *(("x0", "b0") if mode != "oracle" else ())):
                rows = copy.deepcopy(source)
                rows[0][field] = self.oracle[0].get(field, [])
                with patch.object(dynamics, "forward") as forward, self.assertRaises(ValueError):
                    fitting.fit(self.training, self.template, rows, mode, settings())
                forward.assert_not_called()
        for field, value in (("method", "lm"), ("max_nfev", True), ("ftol", 0.), ("xtol", np.nan), ("gtol", 1e-20), ("future", 1)):
            protocol = settings()
            protocol["optimizer"][field] = value
            with patch.object(dynamics, "forward") as forward, self.assertRaises(ValueError):
                fitting.fit(self.training, self.template, self.rows, "latent", protocol)
            forward.assert_not_called()
        protocol = settings()
        protocol["teacher"] = {}
        with patch.object(dynamics, "forward") as forward, self.assertRaises(ValueError):
            fitting.fit(self.training, self.template, self.rows, "latent", protocol)
        forward.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
