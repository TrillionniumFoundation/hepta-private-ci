"""Independent forward and tangent checks of the initial-message equivalence."""

import copy
import json
from pathlib import Path
import sys
import unittest

import numpy as np


HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "qvi_dynamic_v1")]
import block_jacobian
import initial_message_gauge as gauge
import qvi_dynamic as model
from test_qvi_dynamic import fixture


class InitialMessageGaugeTests(unittest.TestCase):
    metrics = {"maximum_event_error": 0., "maximum_retained_state_error": 0.,
               "maximum_tangent_null_error": 0., "minimum_numerical_rank_of_null_directions": 2}

    @classmethod
    def tearDownClass(cls):
        print("INITIAL_MESSAGE_GAUGE_METRICS " + json.dumps(cls.metrics, sort_keys=True))

    def fixture_trace(self):
        config, inputs, initial, boundary = fixture(steps=64)
        config["Z"][:] = 0.
        return model.forward(config, inputs, initial, boundary)

    def test_constructed_pairs_preserve_all_observed_events_and_future_states(self):
        trace = self.fixture_trace()
        for displacement in ((.01, 0.), (0., -.015), (.008, .012), (-.011, -.009)):
            transported = gauge.equivalent_initialization(model, trace, trace["b"][0, :2] + displacement)
            replay = model.forward(trace["config"], trace["u"], transported["initial"], transported["boundary"])
            error = float(np.max(np.abs(replay["e"][:, 1:] - trace["e"][:, 1:])))
            self.metrics["maximum_event_error"] = max(self.metrics["maximum_event_error"], error)
            self.assertLess(error, 2e-13)
            for cell_index, first_equal in ((0, 0), (1, 1), (2, 2)):
                start, _end, stop = trace["layout"][cell_index]
                error = float(np.max(np.abs(replay["x"][first_equal:, start:stop] - trace["x"][first_equal:, start:stop])))
                self.metrics["maximum_retained_state_error"] = max(self.metrics["maximum_retained_state_error"], error)
                self.assertLess(error, 3e-13)
            self.assertGreater(np.linalg.norm(transported["initial"] - trace["x"][0]), 1e-7)
            self.assertEqual(transported["boundary"][2], trace["b"][0, 2])
            self.assertEqual(transported["counts"]["linear_system_solves"], 2)

    def test_two_independent_tangents_lie_in_the_observation_kernel(self):
        trace = self.fixture_trace()
        jacobian = block_jacobian.event_jacobian(trace, include_shared=False)["jacobian"]
        tangents = []
        for message_index in (0, 1):
            shift = np.zeros(2)
            shift[message_index] = 2e-5
            positive, negative = [gauge.equivalent_initialization(model, trace, trace["b"][0, :2] + sign * shift)
                                  for sign in (1., -1.)]
            state_tangent = (positive["initial"] - negative["initial"]) / (2 * shift[message_index])
            local = []
            for start, _end, stop in trace["layout"]:
                ratios = state_tangent[start:stop] / trace["x"][0, start:stop]
                local.extend(ratios[:-1] - ratios[-1])
            tangent = np.r_[local, np.eye(2)[message_index]]
            error = float(np.max(np.abs(jacobian @ tangent)))
            self.metrics["maximum_tangent_null_error"] = max(self.metrics["maximum_tangent_null_error"], error)
            self.assertLess(error, 2e-10)
            tangents.append(tangent)
        directions = np.column_stack(tangents)
        self.assertEqual(np.linalg.matrix_rank(directions), 2)
        np.testing.assert_array_equal(directions[-2:], np.eye(2))

    def test_transition_matrix_matches_independent_core_step(self):
        trace = self.fixture_trace()
        _layer, core = model.modules()
        for cell_index, (start, end, stop) in enumerate(trace["layout"]):
            cell, rates = trace["config"]["cells"][cell_index], trace["rates"][0][cell_index]
            active, queue, _event, _released = core.step(cell, trace["x"][0, start:end], trace["x"][0, end:stop], rates)
            np.testing.assert_allclose(gauge.transition_matrix(cell, rates) @ trace["x"][0, start:stop],
                                       np.r_[active, queue], atol=2e-16, rtol=0.)

    def test_rejects_unproved_topology_and_infeasible_probability(self):
        trace = self.fixture_trace()
        for field, index in (("W", (0, 2)), ("Z", (0, 0))):
            changed = copy.deepcopy(trace)
            changed["config"][field][index] = .1
            with self.assertRaisesRegex(ValueError, "strict delayed chain"):
                gauge.equivalent_initialization(model, changed, trace["b"][0, :2])
        with self.assertRaisesRegex(ValueError, "singular-value floor"):
            gauge.equivalent_initialization(model, trace, trace["b"][0, :2], singular_floor=0.)
        with self.assertRaisesRegex(ValueError, "Noninvertible or numerically rejected"):
            gauge.equivalent_initialization(model, trace, trace["b"][0, :2], singular_floor=10.)
        changed = copy.deepcopy(trace)
        changed["x"][0, 0] = 0.
        with self.assertRaisesRegex(ValueError, "strictly interior"):
            gauge.equivalent_initialization(model, changed, trace["b"][0, :2])


if __name__ == "__main__":
    unittest.main(verbosity=2)
