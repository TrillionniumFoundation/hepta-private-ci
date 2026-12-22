import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import torch

import test_selected_risk as support
from dense_risk import dense_batch
from selected_risk import complete_zero_gradients, oce_from_paths, selected_batch


class SelectedRiskAdversarialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.SelectedRiskTests.setUpClass()
        cls.fixtures = support.SelectedRiskTests()

    def inputs(self, count=5):
        return tuple(self.fixtures.data[name][:count] for name in ("x", "target", "label"))

    def test_scripted_categorical_order_including_empty_continuation(self):
        scenarios = (
            (([1, 2, 3, 4, 5], [0, 1, 1, 2, 2], [6, 7], [0, 2, 0, 1], [8]),
             [(5, 10), (5, 3), (2, 10), (4, 3), (1, 10)],
             [1, 36, 147, 214, 278], [0, 1, 2, 3, 4]),
            (([1, 2, 3, 4, 5], [0, 0, 0, 0, 0]),
             [(5, 10), (5, 3)], [1, 2, 3, 4, 5], [0, 0, 0, 0, 0]),
        )
        for scripted, shapes, leaves, routes in scenarios:
            records = []
            for backend in (selected_batch, dense_batch):
                probabilities = []
                stream = torch.Generator().manual_seed(881)
                def categorical(probability, count, replacement, generator):
                    self.assertEqual((count, replacement), (1, True))
                    self.assertIs(generator, stream)
                    self.assertFalse(probability.requires_grad)
                    indices = torch.tensor(scripted[len(probabilities)], dtype=torch.int64)[:, None]
                    self.assertTrue(bool((probability.gather(-1, indices) > 0).all()))
                    probabilities.append(probability.clone())
                    return indices
                with patch("torch.multinomial", side_effect=categorical):
                    batch = backend(self.fixtures.model(True), *self.inputs(), 1, stream)
                self.assertEqual([tuple(value.shape) for value in probabilities], shapes)
                self.assertEqual(batch["leaf"][:, 0].tolist(), leaves)
                self.assertEqual(batch["route"][:, 0].tolist(), routes)
                records.append((batch, probabilities))
            for field in ("reward", "log_probability"):
                self.fixtures.assert_tensor_close(records[0][0][field], records[1][0][field])
            for actual, expected in zip(records[0][1], records[1][1]):
                self.fixtures.assert_tensor_close(actual, expected)

    def test_both_backends_reject_legal_actor_probability_underflow(self):
        for backend in (selected_batch, dense_batch):
            with self.subTest(backend=backend.__name__):
                model = self.fixtures.model(True)
                with torch.no_grad():
                    model.beta[2] = -1000.0
                with self.assertRaisesRegex(ValueError, "underflow|probability"):
                    backend(model, *self.inputs(2), 1, torch.Generator().manual_seed(19))

    def test_oce_detaches_coefficients_and_separates_critic_gradients(self):
        for draws in (1, 3):
            reward = torch.tensor([[-0.1, 0.2, 0.7], [0.3, 0.6, 0.8]],
                                  dtype=torch.float64, requires_grad=True)[:, :draws]
            log_probability = torch.full_like(reward, -0.5, requires_grad=True)
            critic = torch.tensor([0.1, 0.4], dtype=torch.float64, requires_grad=True)
            model_loss, critic_loss = oce_from_paths(reward, log_probability, critic)
            model_gradients = torch.autograd.grad(
                model_loss, (reward, log_probability, critic), allow_unused=True)
            critic_gradients = torch.autograd.grad(
                critic_loss, (reward, log_probability, critic), allow_unused=True)
            weight = (-5 * (reward.detach() - critic.detach()[:, None])).exp()
            coefficient = (1 - weight) / 5
            baseline = ((coefficient.sum(-1, keepdim=True) - coefficient) / (draws - 1)
                        if draws > 1 else torch.zeros_like(coefficient))
            self.fixtures.assert_tensor_close(model_gradients[0], -weight / reward.numel())
            self.fixtures.assert_tensor_close(
                model_gradients[1], -(coefficient - baseline) / reward.numel())
            self.assertIsNone(model_gradients[2])
            self.assertIsNone(critic_gradients[0])
            self.assertIsNone(critic_gradients[1])
            self.fixtures.assert_tensor_close(critic_gradients[2], (weight.mean(-1) - 1) / 2)

    def test_frozen_parameter_keeps_value_and_adam_clock_after_zero_completion(self):
        parameter = torch.nn.Parameter(torch.tensor(1.0, dtype=torch.float64))
        optimizer = torch.optim.Adam([parameter], lr=0.1, foreach=False, fused=False)
        parameter.grad = torch.ones_like(parameter)
        optimizer.step()
        optimizer.zero_grad(set_to_none=True)
        parameter.requires_grad_(False)
        value = parameter.detach().clone()
        clock = optimizer.state[parameter]["step"].clone()
        complete_zero_gradients([parameter])
        optimizer.step()
        self.assertTrue(torch.equal(parameter.detach(), value))
        self.assertTrue(torch.equal(optimizer.state[parameter]["step"], clock))
        self.assertIsNone(parameter.grad)

    def test_tree_failure_restores_original_method_lookup(self):
        model = self.fixtures.model()
        original_keys, original = set(vars(model)), model.linear
        with patch.object(model, "tree", side_effect=RuntimeError("injected tree failure")):
            with self.assertRaisesRegex(RuntimeError, "injected tree failure"):
                dense_batch(model, *self.inputs(1), 1, torch.Generator().manual_seed(23))
        self.assertEqual(model.linear, original)
        self.assertEqual(set(vars(model)), original_keys)

    def test_overlapping_failed_dense_calls_do_not_leave_a_stale_wrapper(self):
        model = self.fixtures.model()
        original = model.linear
        first_entered, second_entered, first_finished = (threading.Event() for _ in range(3))
        def failing_tree(inputs):
            if not first_entered.is_set():
                first_entered.set()
                if not second_entered.wait(10):
                    raise TimeoutError("Second call never entered")
            else:
                second_entered.set()
                if not first_finished.wait(10):
                    raise TimeoutError("First call never restored its method")
            raise RuntimeError("injected overlapping tree failure")
        def invoke(first):
            try:
                dense_batch(model, *self.inputs(1), 1, None)
            except RuntimeError as error:
                return str(error)
            finally:
                if first:
                    first_finished.set()
        with patch.object(model, "tree", side_effect=failing_tree):
            with ThreadPoolExecutor(max_workers=2) as pool:
                first_future = pool.submit(invoke, True)
                self.assertTrue(first_entered.wait(10))
                second_future = pool.submit(invoke, False)
                outcomes = [first_future.result(timeout=15), second_future.result(timeout=15)]
        self.assertEqual(outcomes, ["injected overlapping tree failure"] * 2)
        self.assertEqual(model.linear, original)


if __name__ == "__main__":
    unittest.main()
