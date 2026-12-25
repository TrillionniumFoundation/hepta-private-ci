import itertools
import math
import unittest

import torch

from stratified_objective import estimator_variances, loss_from_selection, stratified_draws


def enumerate_iid_variance(probabilities, contributions, draw_count):
    population_mean = math.fsum(
        probability * contribution
        for probability, contribution in zip(probabilities, contributions)
    )
    variance_terms = []
    for selected_leaves in itertools.product(range(len(probabilities)), repeat=draw_count):
        selection_probability = math.prod(probabilities[leaf] for leaf in selected_leaves)
        estimate = math.fsum(contributions[leaf] for leaf in selected_leaves) / draw_count
        variance_terms.append(selection_probability * (estimate - population_mean) ** 2)
    return math.fsum(variance_terms)


def enumerate_stratified_variance(probabilities, contributions, family_sizes):
    population_mean = math.fsum(
        probability * contribution
        for probability, contribution in zip(probabilities, contributions)
    )
    family_supports = []
    family_masses = []
    family_start = 0
    for family_size in family_sizes:
        family_end = family_start + family_size
        family_supports.append(range(family_start, family_end))
        family_masses.append(math.fsum(probabilities[family_start:family_end]))
        family_start = family_end
    variance_terms = []
    for selected_leaves in itertools.product(*family_supports):
        selection_probability = math.prod(
            probabilities[leaf] / family_mass
            for leaf, family_mass in zip(selected_leaves, family_masses)
        )
        estimate = math.fsum(
            family_mass * contributions[leaf]
            for leaf, family_mass in zip(selected_leaves, family_masses)
        )
        variance_terms.append(selection_probability * (estimate - population_mean) ** 2)
    return math.fsum(variance_terms)


class StratifiedObjectiveTests(unittest.TestCase):
    def test_enumerated_shared_parameter_gradients_match_population_oce(self):
        for risk_aversion in (0.7, 5.0):
            with self.subTest(risk_aversion=risk_aversion):
                parameters = torch.tensor(
                    [[0.2, -0.4, 0.9, -0.1], [-0.3, 0.6, 0.1, -0.7]],
                    dtype=torch.float64,
                    requires_grad=True,
                )
                mass = parameters.softmax(-1)
                reward = (parameters.flip(-1) + 0.3 * parameters).sigmoid()
                critic = torch.tensor([0.35, 0.7], dtype=torch.float64, requires_grad=True)
                family_masses = torch.stack(
                    (mass[:, :2].sum(-1), mass[:, 2:].sum(-1)), dim=-1
                )
                population_oce = critic - (
                    mass * torch.expm1(-risk_aversion * (reward - critic[:, None]))
                ).sum(-1) / risk_aversion
                exact_model_gradient, exact_critic_gradient = torch.autograd.grad(
                    -population_oce.mean(), (parameters, critic), retain_graph=True
                )
                expected_model_gradient = torch.zeros_like(parameters)
                expected_critic_gradient = torch.zeros_like(critic)
                expected_critic_loss = torch.zeros((), dtype=torch.float64)
                total_selection_probability = torch.zeros((), dtype=torch.float64)
                row_selections = tuple(itertools.product(range(2), range(2, 4)))
                for batch_selection in itertools.product(row_selections, repeat=2):
                    selected = torch.tensor(batch_selection, dtype=torch.long)
                    selection_probability = (
                        mass.detach().gather(-1, selected) / family_masses.detach()
                    ).prod()
                    model_loss, critic_loss = loss_from_selection(
                        mass, reward, critic, risk_aversion, selected, family_masses
                    )
                    with torch.no_grad():
                        selected_reward = reward.gather(-1, selected)
                        exponent = -risk_aversion * (selected_reward - critic[:, None])
                        reference_model_loss = -(
                            family_masses
                            * (
                                exponent.exp() * selected_reward
                                - exponent.expm1()
                                / risk_aversion
                                * mass.gather(-1, selected).log()
                            )
                        ).sum(-1).mean()
                        reference_critic_loss = -(
                            family_masses
                            * (critic[:, None] - exponent.expm1() / risk_aversion)
                        ).sum(-1).mean()
                    torch.testing.assert_close(
                        model_loss, reference_model_loss, atol=2e-13, rtol=2e-13
                    )
                    torch.testing.assert_close(
                        critic_loss, reference_critic_loss, atol=2e-13, rtol=2e-13
                    )
                    model_gradients = torch.autograd.grad(
                        model_loss,
                        (parameters, critic, family_masses),
                        retain_graph=True,
                        allow_unused=True,
                    )
                    critic_gradients = torch.autograd.grad(
                        critic_loss,
                        (parameters, critic, family_masses),
                        retain_graph=True,
                        allow_unused=True,
                    )
                    self.assertIsNotNone(model_gradients[0])
                    self.assertIsNotNone(critic_gradients[1])
                    for unrelated_gradient, reference in (
                        (model_gradients[1], critic),
                        (model_gradients[2], family_masses),
                        (critic_gradients[0], parameters),
                        (critic_gradients[2], family_masses),
                    ):
                        if unrelated_gradient is not None:
                            torch.testing.assert_close(
                                unrelated_gradient,
                                torch.zeros_like(reference),
                                atol=0.0,
                                rtol=0.0,
                            )
                    expected_model_gradient += selection_probability * model_gradients[0]
                    expected_critic_gradient += selection_probability * critic_gradients[1]
                    expected_critic_loss += selection_probability * critic_loss.detach()
                    total_selection_probability += selection_probability
                torch.testing.assert_close(
                    total_selection_probability,
                    torch.ones((), dtype=torch.float64),
                    atol=2e-13,
                    rtol=2e-13,
                )
                torch.testing.assert_close(
                    expected_model_gradient, exact_model_gradient, atol=2e-13, rtol=2e-13
                )
                torch.testing.assert_close(
                    expected_critic_gradient, exact_critic_gradient, atol=2e-13, rtol=2e-13
                )
                torch.testing.assert_close(
                    expected_critic_loss, -population_oce.detach().mean(), atol=2e-13, rtol=2e-13
                )

    def test_zero_mass_families_have_zero_weight_and_finite_backward(self):
        active_logits = torch.tensor(
            [[0.2, -0.1], [-0.6, 0.4]], dtype=torch.float64, requires_grad=True
        )
        active_mass = active_logits.softmax(-1)
        zero_mass = torch.zeros_like(active_mass)
        mass = torch.stack(
            (
                torch.cat((zero_mass[0], active_mass[0])),
                torch.cat((active_mass[1], zero_mass[1])),
            )
        )
        reward = torch.tensor(
            [[-0.07, 0.9, 0.25, 0.85], [0.3, 0.7, -0.07, 0.95]],
            dtype=torch.float64,
            requires_grad=True,
        )
        critic = torch.tensor([0.4, 0.6], dtype=torch.float64, requires_grad=True)
        selected, draw_weights = stratified_draws(
            mass, (2, 2), torch.Generator().manual_seed(4103)
        )
        torch.testing.assert_close(
            draw_weights,
            torch.tensor([[0.0, 1.0], [1.0, 0.0]], dtype=torch.float64),
            atol=2e-15,
            rtol=2e-15,
        )
        self.assertFalse(draw_weights.requires_grad)
        self.assertTrue(bool(((selected[:, 0] >= 0) & (selected[:, 0] < 2)).all()))
        self.assertTrue(bool(((selected[:, 1] >= 2) & (selected[:, 1] < 4)).all()))
        model_loss, critic_loss = loss_from_selection(
            mass, reward, critic, 5.0, selected, draw_weights
        )
        model_gradient, reward_gradient = torch.autograd.grad(
            model_loss, (active_logits, reward), retain_graph=True
        )
        critic_gradient, critic_reward_gradient = torch.autograd.grad(
            critic_loss, (critic, reward), allow_unused=True
        )
        for result in (model_loss, critic_loss, model_gradient, reward_gradient, critic_gradient):
            self.assertTrue(bool(torch.isfinite(result).all()))
        torch.testing.assert_close(
            reward_gradient[mass.detach() == 0],
            torch.zeros(4, dtype=torch.float64),
            atol=0.0,
            rtol=0.0,
        )
        if critic_reward_gradient is not None:
            torch.testing.assert_close(
                critic_reward_gradient, torch.zeros_like(reward), atol=0.0, rtol=0.0
            )
        contributions = torch.tensor(
            [[-0.9, 0.9, 0.4, 0.4], [0.7, 0.7, -0.9, 0.9]], dtype=torch.float64
        )
        iid_variance, stratified_variance = estimator_variances(
            mass.detach(), contributions, (2, 2)
        )
        for variance in (iid_variance, stratified_variance):
            torch.testing.assert_close(
                variance, torch.zeros(2, dtype=torch.float64), atol=2e-14, rtol=0.0
            )

    def test_sampler_respects_families_conditional_frequencies_and_detached_weights(self):
        probabilities = torch.tensor(
            [0.10, 0.15, 0.20, 0.05, 0.30, 0.20],
            dtype=torch.float64,
            requires_grad=True,
        )
        sample_count = 4096
        mass = probabilities.unsqueeze(0).expand(sample_count, -1)
        family_sizes = (2, 1, 3)
        selected, draw_weights = stratified_draws(
            mass, family_sizes, torch.Generator().manual_seed(5207)
        )
        repeated_selected, repeated_weights = stratified_draws(
            mass, family_sizes, torch.Generator().manual_seed(5207)
        )
        self.assertEqual(selected.dtype, torch.long)
        self.assertEqual(tuple(selected.shape), (sample_count, 3))
        self.assertEqual(tuple(draw_weights.shape), (sample_count, 3))
        self.assertFalse(draw_weights.requires_grad)
        self.assertIsNone(draw_weights.grad_fn)
        torch.testing.assert_close(selected, repeated_selected, atol=0, rtol=0)
        torch.testing.assert_close(draw_weights, repeated_weights, atol=0.0, rtol=0.0)
        expected_weights = torch.tensor(
            [0.25, 0.20, 0.55], dtype=torch.float64
        ).expand(sample_count, -1)
        torch.testing.assert_close(draw_weights, expected_weights, atol=2e-15, rtol=2e-15)
        family_start = 0
        for family_index, family_size in enumerate(family_sizes):
            family_end = family_start + family_size
            family_draws = selected[:, family_index]
            self.assertTrue(bool((family_draws >= family_start).all()))
            self.assertTrue(bool((family_draws < family_end).all()))
            frequencies = torch.bincount(
                family_draws - family_start, minlength=family_size
            ).to(torch.float64) / sample_count
            family_probabilities = probabilities.detach()[family_start:family_end]
            conditional_probabilities = family_probabilities / family_probabilities.sum()
            torch.testing.assert_close(
                frequencies, conditional_probabilities, atol=0.04, rtol=0.0
            )
            family_start = family_end

    def test_variances_match_exact_enumeration_and_can_increase_with_stratification(self):
        probability_rows = (
            (0.1, 0.2, 0.3, 0.4),
            (0.495, 0.495, 0.005, 0.005),
            (0.1, 0.4, 0.25, 0.25),
        )
        contribution_rows = (
            (-0.6, 0.8, 0.2, 1.3),
            (-1.0, 1.0, 0.0, 0.0),
            (-0.5, -0.5, 0.7, 0.7),
        )
        family_sizes = (2, 2)
        iid_variance, stratified_variance = estimator_variances(
            torch.tensor(probability_rows, dtype=torch.float64),
            torch.tensor(contribution_rows, dtype=torch.float64),
            family_sizes,
        )
        expected_iid = torch.tensor(
            [
                enumerate_iid_variance(probabilities, contributions, len(family_sizes))
                for probabilities, contributions in zip(probability_rows, contribution_rows)
            ],
            dtype=torch.float64,
        )
        expected_stratified = torch.tensor(
            [
                enumerate_stratified_variance(probabilities, contributions, family_sizes)
                for probabilities, contributions in zip(probability_rows, contribution_rows)
            ],
            dtype=torch.float64,
        )
        self.assertEqual(tuple(iid_variance.shape), (3,))
        self.assertEqual(tuple(stratified_variance.shape), (3,))
        torch.testing.assert_close(iid_variance, expected_iid, atol=2e-13, rtol=2e-13)
        torch.testing.assert_close(
            stratified_variance, expected_stratified, atol=2e-13, rtol=2e-13
        )
        self.assertAlmostEqual(float(iid_variance[1]), 0.495, places=13)
        self.assertAlmostEqual(float(stratified_variance[1]), 0.9801, places=13)
        self.assertGreater(float(stratified_variance[1]), float(iid_variance[1]))
        self.assertAlmostEqual(float(stratified_variance[2]), 0.0, places=13)
        self.assertGreater(float(iid_variance[2]), float(stratified_variance[2]))

    def test_invalid_family_partitions_are_rejected_by_sampling_and_variance(self):
        mass = torch.tensor([[0.1, 0.2, 0.3, 0.4]], dtype=torch.float64)
        contributions = torch.tensor([[-0.4, 0.3, 0.6, 0.9]], dtype=torch.float64)
        invalid_partitions = ((), (0, 4), (-1, 5), (1, 2), (3, 2), (2.0, 2), (True, 3))
        for family_sizes in invalid_partitions:
            with self.subTest(operation="sampling", family_sizes=family_sizes):
                with self.assertRaises(ValueError):
                    stratified_draws(mass, family_sizes, torch.Generator().manual_seed(6301))
            with self.subTest(operation="variance", family_sizes=family_sizes):
                with self.assertRaises(ValueError):
                    estimator_variances(mass, contributions, family_sizes)

    def test_input_dependent_critic_scaling_can_reverse_the_mean_model_gradient(self):
        parameter = torch.tensor(0.0, dtype=torch.float64, requires_grad=True)
        mass = torch.ones((2, 1), dtype=torch.float64)
        reward = torch.stack((0.5 + parameter, 0.5 - 0.9 * parameter)).unsqueeze(-1)
        critic = torch.tensor(
            [0.5 + math.log(0.1) / 5.0, 0.5],
            dtype=torch.float64,
            requires_grad=True,
        )
        exact_utility = -torch.logsumexp(mass.log() - 5.0 * reward, dim=-1) / 5.0
        true_gradient = torch.autograd.grad(
            exact_utility.mean(), parameter, retain_graph=True
        )[0]
        population_oce = critic - (
            mass * torch.expm1(-5.0 * (reward - critic[:, None]))
        ).sum(-1) / 5.0
        population_partial_gradient = torch.autograd.grad(
            population_oce.mean(), parameter, retain_graph=True
        )[0]
        model_loss, critic_loss = loss_from_selection(
            mass,
            reward,
            critic,
            5.0,
            torch.zeros((2, 1), dtype=torch.long),
            torch.ones((2, 1), dtype=torch.float64),
        )
        selected_partial_gradient = -torch.autograd.grad(model_loss, parameter)[0]
        self.assertTrue(bool(torch.isfinite(critic_loss)))
        self.assertAlmostEqual(float(true_gradient), 0.05, places=14)
        self.assertAlmostEqual(float(population_partial_gradient), -0.4, places=14)
        self.assertAlmostEqual(float(selected_partial_gradient), -0.4, places=14)
        self.assertGreater(float(true_gradient), 0.0)
        self.assertLess(float(selected_partial_gradient), 0.0)


if __name__ == "__main__":
    unittest.main()
