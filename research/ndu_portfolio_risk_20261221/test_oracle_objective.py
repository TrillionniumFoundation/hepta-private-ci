import itertools
import unittest
from unittest.mock import patch

import torch

from torch_objective import conditional_utility, selected_oce_losses


class OracleObjectiveTests(unittest.TestCase):
    def test_oracle_expected_gradient_matches_entropic_gradient(self):
        for draws in (1, 2, 4):
            parameter = torch.tensor([0.1, -0.2, 0.7], dtype=torch.float64, requires_grad=True)
            mass = parameter.softmax(-1)[None, :]
            reward = parameter.flip(-1).sigmoid()[None, :]
            utility = conditional_utility(mass, reward, 5)
            exact = torch.autograd.grad(-utility.mean(), parameter, retain_graph=True)[0]
            expected = torch.zeros_like(parameter)
            for choices_tuple in itertools.product(range(3), repeat=draws):
                choices = torch.tensor([choices_tuple], dtype=torch.int64)
                probability = mass.detach()[0, list(choices_tuple)].prod()
                with patch.object(torch, "multinomial", return_value=choices):
                    objective, _ = selected_oce_losses(
                        mass, reward, utility.detach(), 5, draws, torch.Generator())
                gradient = torch.autograd.grad(objective, parameter, retain_graph=True)[0]
                expected += probability * gradient
            torch.testing.assert_close(expected, exact, atol=3e-14, rtol=3e-14)


if __name__ == "__main__":
    unittest.main()
