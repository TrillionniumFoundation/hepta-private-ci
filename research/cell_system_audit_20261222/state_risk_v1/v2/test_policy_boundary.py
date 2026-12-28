"""Causal policy/evaluator boundary checks using fixed synthetic fixtures."""
import inspect
import unittest
import numpy as np

from belief_kernel import Q
from original.observations import A, MU
from v2.data import world_data
from v2.evaluate import evaluate_actions
from v2.policies import rollout


def fixture():
    weight = MU @ A.T
    bias = -.5 * np.sum(weight ** 2, axis=1)
    head = {"weight_q24": np.rint(weight * Q).astype(np.int64),
            "bias_q24": np.rint(bias * Q).astype(np.int64)}
    model = {"means": weight, "sensor_variance": 1 / 12,
             "nuisance_grid": np.array([-1 / 3, 0., 1 / 3]),
             "nuisance_direction_prior": np.array([1., 1., -1., -1.]),
             "temperature": 1., "event_prior": np.array([.7, .25, .05])}
    return head, model


class BoundaryChecks(unittest.TestCase):
    def test_no_privileged_first_step_write(self):
        data = world_data(970033, "hold_suffix_shared", 64, 8)
        self.assertTrue(np.any(data["event"][:, 0] == 0))
        self.assertTrue(np.any(data["event"][:, 0] == 1))
        self.assertTrue(np.all(data["event"][:, 1:] == 0))
        self.assertEqual(list(inspect.signature(rollout).parameters),
                         ["observation_q24", "payload_code", "affine_head", "observer_model", "margins"])

    def test_rollout_suffix_mutation_preserves_prefix(self):
        data = world_data(970034, "mixed_shared", 4, 12)
        head, model = fixture()
        first = rollout(data["observation_q24"], data["payload_code"], head, model, [.0, .2])
        changed_obs, changed_payload = data["observation_q24"].copy(), data["payload_code"].copy()
        changed_obs[:, 5:] *= -1
        changed_payload[:, 5:] *= -1
        second = rollout(changed_obs, changed_payload, head, model, [.0, .2])
        np.testing.assert_array_equal(first["actions"][:, :5], second["actions"][:, :5])
        evaluation = evaluate_actions(first["actions"], data["payload_code"], data["event"],
                                      first["projected_mem_calls"])
        self.assertTrue(np.isfinite(evaluation["metrics"]).all())

    def test_zero_payload_has_distinct_validity_loss(self):
        events = np.array([[1, 0]], dtype=np.uint8)
        payload = np.array([[0, 0]], dtype=np.int16)
        actions = np.array([[[0, 1], [0, 0]]], dtype=np.uint8)
        result = evaluate_actions(actions, payload, events)["metrics"][0]
        self.assertEqual(result[0, 2], 0.)  # zero numeric error for both arms
        self.assertEqual(result[1, 2], 0.)
        self.assertEqual(result[0, 3], 1.)  # HOLD missed both valid zero slots
        self.assertEqual(result[1, 3], 0.)
        self.assertAlmostEqual(result[0, 1], .2)
        self.assertEqual(result[1, 1], 0.)


if __name__ == "__main__":
    unittest.main(verbosity=2)
