import itertools
import unittest
from unittest.mock import patch

import numpy as np
import torch

from risk import ce_value_and_grad
from torch_objective import conditional_utility, selected_oce_losses


class TorchObjectiveTests(unittest.TestCase):
    def test_exact_value_and_gradients(self):
        for gamma in (0.0, 1.0, 5.0, 20.0):
            logits = torch.tensor([[0.3, -0.4, 0.8]], dtype=torch.float64, requires_grad=True)
            reward = torch.tensor([[0.1, 0.8, 0.45]], dtype=torch.float64, requires_grad=True)
            mass = logits.softmax(-1)
            value = conditional_utility(mass, reward, gamma)
            reward_grad, logits_grad = torch.autograd.grad(value.sum(), (reward, logits))
            expected, expected_reward, expected_logits = ce_value_and_grad(
                mass.detach().numpy(), reward.detach().numpy(), gamma)
            np.testing.assert_allclose(value.detach().numpy(), expected, atol=2e-14)
            np.testing.assert_allclose(reward_grad.numpy(), expected_reward, atol=2e-14)
            np.testing.assert_allclose(logits_grad.numpy(), expected_logits, atol=2e-14)

    def test_zero_mass_has_finite_backward(self):
        logits = torch.tensor([[0.3, -0.4]], dtype=torch.float64, requires_grad=True)
        mass = torch.cat((logits.softmax(-1), torch.zeros((1, 1), dtype=torch.float64)), -1)
        reward = torch.tensor([[0.1, 0.8, -500.0]], dtype=torch.float64, requires_grad=True)
        value = conditional_utility(mass, reward, 5.0)
        value.sum().backward()
        self.assertTrue(torch.isfinite(logits.grad).all())
        self.assertTrue(torch.isfinite(reward.grad).all())
        self.assertEqual(reward.grad[0, -1].item(), 0.0)

    def test_selected_shared_parameter_gradient_is_unbiased(self):
        for paths in (1, 2, 4):
            parameter = torch.tensor([0.1, -0.2, 0.7], dtype=torch.float64, requires_grad=True)
            critic = torch.tensor([0.2], dtype=torch.float64, requires_grad=True)
            mass = parameter.softmax(-1)[None, :]
            reward = parameter.flip(-1).sigmoid()[None, :]
            objective = critic - ((mass * torch.exp(-5 * (reward - critic[:, None]))).sum(-1) - 1) / 5
            exact_parameter, exact_critic = torch.autograd.grad(
                -objective.sum(), (parameter, critic), retain_graph=True)
            mean_parameter = torch.zeros_like(parameter)
            mean_critic = torch.zeros_like(critic)
            for choices_tuple in itertools.product(range(3), repeat=paths):
                choices = torch.tensor([choices_tuple], dtype=torch.int64)
                probability = mass.detach()[0, list(choices_tuple)].prod()
                with patch.object(torch, "multinomial", return_value=choices):
                    model_loss, critic_loss = selected_oce_losses(
                        mass, reward, critic, 5.0, paths, torch.Generator())
                parameter_grad = torch.autograd.grad(model_loss, parameter, retain_graph=True)[0]
                critic_grad = torch.autograd.grad(critic_loss, critic, retain_graph=True)[0]
                mean_parameter += probability * parameter_grad
                mean_critic += probability * critic_grad
            torch.testing.assert_close(mean_parameter, exact_parameter, atol=3e-14, rtol=3e-14)
            torch.testing.assert_close(mean_critic, exact_critic, atol=3e-14, rtol=3e-14)


if __name__ == "__main__":
    unittest.main()
