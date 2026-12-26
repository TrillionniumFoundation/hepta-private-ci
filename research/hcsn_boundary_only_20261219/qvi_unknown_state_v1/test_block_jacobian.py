"""Deterministic unit fixtures only: no optimization or experimental seeds."""

import copy
from contextlib import ExitStack
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np


HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "qvi_dynamic_v1")]
import block_jacobian as block
import latent_fit as fitting
import qvi_dynamic as model
from test_qvi_dynamic import fixture, serializable


def scalar_directions(trace, include_shared, include_initial_state):
    """Build independent scalar seeds in the fitter's parameter order."""
    if include_shared:
        for name, index in (("W", (1, 0)), ("W", (2, 1)), ("H", (0, 0)),
                            ("channels", (2, 0)), ("channels", (2, 1))):
            direction = np.zeros((3, 2) if name == "channels" else trace["config"][name].shape)
            direction[index] = 1.
            yield {name: direction}
    if include_initial_state:
        for start, _end, stop in trace["layout"]:
            probability = trace["x"][0, start:stop]
            for column in range(len(probability) - 1):
                direction = np.zeros(trace["x"].shape[1])
                direction[start:stop] = [value * (float(row == column) - probability[column])
                                         for row, value in enumerate(probability)]
                yield {"x0": direction}
        for column in (0, 1):
            direction = np.zeros(3)
            direction[column] = 1.
            yield {"b0": direction}


class BlockJacobianTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.traces = []
        for variant, steps in enumerate((1, 4, 9)):
            config, inputs, _initial, _boundary = fixture(steps=steps)
            sizes = [cell["nodes"] + cell["queue_length"] for cell in config["cells"]]
            local = np.r_[variant * np.cos(np.arange(sum(sizes) - 3)), .37 + .1 * variant, .89 - .1 * variant]
            initial, boundary = fitting.decode_state(local, sizes)
            config["W"][1, 0], config["W"][2, 1] = .9 - .5 * variant, .8 + .1 * variant
            config["H"][0, 0] = .75
            config["cells"][2].update(weight_call=.5, weight_risk=.6)
            if variant != 2:
                config["Z"][:] = 0.
            cls.traces.append(model.forward(config, inputs, initial, boundary))
        cls.modes = ((True, True), (False, True), (True, False))

    def test_every_column_against_scalar_jvp_and_work_counts(self):
        for trace in self.traces:
            for shared, initial in self.modes:
                with self.subTest(steps=len(trace["u"]), shared=shared, initial=initial):
                    actual = block.event_jacobian(trace, include_shared=shared, include_initial_state=initial)
                    directions = list(scalar_directions(trace, shared, initial))
                    references = [model.jvp(trace, direction) for direction in directions]
                    expected = np.column_stack([item["de"][:, 1:].reshape(-1) for item in references])
                    np.testing.assert_allclose(actual["jacobian"], expected, atol=2e-13, rtol=2e-11)
                    self.assertEqual(actual["jacobian"].shape, (2 * len(trace["u"]), 5 * shared + 20 * initial))
                    self.assertEqual((actual["shared_columns"], actual["initial_state_columns"]), (5 * shared, 20 * initial))
                    self.assertEqual(len(actual["columns"]), len(directions))
                    self.assertEqual(actual["counts"], {
                        "scalar_qvi_solves": 0, "scalar_root_iterations": 0,
                        "local_tangent_steps": sum(item["counts"]["local_tangent_steps"] for item in references),
                        "batched_cell_steps": 3 * len(trace["u"])})

    def test_reverse_cotangent_and_anchored_chain_rule(self):
        for trace in self.traces:
            sizes = [stop - start for start, _end, stop in trace["layout"]]
            event_bar = np.zeros_like(trace["e"])
            event_bar[:, 1:] = np.cos(np.arange(2 * len(event_bar)) + .3).reshape(-1, 2)
            reverse = model.reverse(trace, np.zeros(trace["x"].shape[1]), np.zeros(3), event_bar)
            shared_bar = np.array([reverse["W"][1, 0], reverse["W"][2, 1], reverse["H"][0, 0],
                                   reverse["channels"][2, 0], reverse["channels"][2, 1]])
            initial_bar = fitting.encode_adjoint(trace["x"][0], reverse["x0"], reverse["b0"], sizes)
            for shared, initial in self.modes:
                with self.subTest(steps=len(event_bar), shared=shared, initial=initial):
                    actual = block.event_jacobian(trace, include_shared=shared, include_initial_state=initial)
                    expected = np.concatenate(([shared_bar] if shared else []) + ([initial_bar] if initial else []))
                    np.testing.assert_allclose(actual["jacobian"].T @ event_bar[:, 1:].reshape(-1),
                                               expected, atol=2e-13, rtol=2e-11)

    def test_trace_reused_without_solves_scalar_tangents_or_mutation(self):
        trace = self.traces[-1]
        before = serializable(copy.deepcopy(trace))
        layer, _core = model.modules()
        with ExitStack() as context:
            guards = [context.enter_context(patch.object(model, name, side_effect=AssertionError("Trace must be reused")))
                      for name in ("forward", "jvp", "reverse", "checked", "modules")]
            guards.append(context.enter_context(patch.object(layer, "boundary_map", side_effect=AssertionError("New QVI solve"))))
            for shared, initial in self.modes:
                block.event_jacobian(trace, include_shared=shared, include_initial_state=initial)
            for guard in guards:
                guard.assert_not_called()
        self.assertEqual(serializable(trace), before)

    def test_mode_slices_and_unused_boundary_value_agree(self):
        trace = self.traces[-1]
        joint = block.event_jacobian(trace)
        calibration = block.event_jacobian(trace, include_shared=False)
        known = block.event_jacobian(trace, include_initial_state=False)
        np.testing.assert_allclose(joint["jacobian"][:, :5], known["jacobian"], atol=2e-13, rtol=2e-11)
        np.testing.assert_allclose(joint["jacobian"][:, 5:], calibration["jacobian"], atol=2e-13, rtol=2e-11)
        self.assertEqual(joint["columns"], known["columns"] + calibration["columns"])
        changed = copy.deepcopy(trace)
        changed["b"][:, 2] += 3.
        np.testing.assert_array_equal(block.event_jacobian(changed)["jacobian"], joint["jacobian"])

    def test_known_initial_state_can_lie_on_simplex_boundary(self):
        config, inputs, initial, boundary = fixture(steps=5)
        offset = 0
        for cell in config["cells"]:
            size = cell["nodes"] + cell["queue_length"]
            initial[offset:offset + size] = 0.
            initial[offset] = 1.
            offset += size
        trace = model.forward(config, inputs, initial, boundary)
        actual = block.event_jacobian(trace, include_initial_state=False)
        expected = np.column_stack([model.jvp(trace, direction)["de"][:, 1:].reshape(-1)
                                    for direction in scalar_directions(trace, True, False)])
        np.testing.assert_allclose(actual["jacobian"], expected, atol=2e-13, rtol=2e-11)
        with self.assertRaisesRegex(ValueError, "strictly positive"):
            block.event_jacobian(trace)

    def test_different_bin_counts_and_single_slot_queue(self):
        config, inputs, _initial, _boundary = fixture(steps=3)
        node_counts, queue_lengths = (2, 3, 5), (1, 2, 3)
        sizes = [node_count + queue_length for node_count, queue_length in zip(node_counts, queue_lengths)]
        config["L"] = np.zeros((6, sum(sizes)))
        offset = 0
        for cell_index, (cell, physical, node_count, queue_length) in enumerate(
                zip(config["cells"], config["physics"], node_counts, queue_lengths)):
            reset = np.zeros(node_count)
            reset[1] = 1.
            cell.update(nodes=node_count, queue_length=queue_length, reset_distribution=reset)
            physical["refractory"] = queue_length * cell["step"]
            config["L"][2 * cell_index, offset:offset + node_count] = np.arange(1, node_count + 1) * cell["spacing"]
            config["L"][2 * cell_index + 1, offset + node_count:offset + node_count + queue_length] = 1.
            offset += node_count + queue_length
        initial, boundary = fitting.decode_state(np.r_[np.linspace(-.7, .9, sum(sizes) - 3), .45, .71], sizes)
        trace = model.forward(config, inputs, initial, boundary)
        for shared, latent in self.modes:
            with self.subTest(shared=shared, latent=latent):
                actual = block.event_jacobian(trace, include_shared=shared, include_initial_state=latent)
                expected = np.column_stack([model.jvp(trace, direction)["de"][:, 1:].reshape(-1)
                                            for direction in scalar_directions(trace, shared, latent)])
                np.testing.assert_allclose(actual["jacobian"], expected, atol=2e-13, rtol=2e-11)
                width = 5 * shared + (sum(sizes) - 1) * latent
                self.assertEqual(actual["jacobian"].shape, (6, width))
                self.assertEqual(actual["counts"]["local_tangent_steps"], 9 * width)
                self.assertEqual(actual["counts"]["batched_cell_steps"], 9)

    def test_unsupported_column_choices_and_trace_domains_are_rejected(self):
        trace = self.traces[0]
        for selectors in ({"include_shared": 1}, {"include_initial_state": "yes"},
                          {"include_shared": False, "include_initial_state": False}):
            with self.subTest(selectors=selectors), self.assertRaises(ValueError):
                block.event_jacobian(trace, **selectors)
        changed = copy.deepcopy(trace)
        changed["config"]["W"][0, 2] = .1
        with self.assertRaisesRegex(ValueError, "unobservable"):
            block.event_jacobian(changed)
        changed = copy.deepcopy(trace)
        changed["layout"] = changed["layout"][:2]
        with self.assertRaisesRegex(ValueError, "three cells"):
            block.event_jacobian(changed)
        changed = copy.deepcopy(trace)
        changed["rates"] = []
        with self.assertRaisesRegex(ValueError, "retain every"):
            block.event_jacobian(changed)
        with self.assertRaisesRegex(ValueError, "complete"):
            block.event_jacobian({})


if __name__ == "__main__":
    unittest.main()
