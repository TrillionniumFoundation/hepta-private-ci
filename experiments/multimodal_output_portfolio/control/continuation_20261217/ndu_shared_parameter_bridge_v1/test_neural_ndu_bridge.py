import importlib.util
import unittest

import numpy as np

from neural_ndu_bridge import BranchSpec, GraphSpec, contract_shared_parameters
from neural_ndu_bridge import evaluate_outputs, make_torch_objective
from recursive_ndu_adjoint import Profile

PROFILE = Profile(alpha=0.2, beta=0.3, cubic=0.8, dt=0.125)
METRICS = {'shared_gradient_cases': []}
SPEC = GraphSpec(
    ('l0', 'l1', 'r0', 'r1'),
    (BranchSpec('left', ('l0', 'l1'), PROFILE),
     BranchSpec('root', ('left', 'right'), PROFILE),
     BranchSpec('right', ('r0', 'r1'), PROFILE)), 'root')


def synthetic_shared_network(theta):
    """Analytic 24-parameter Jacobian fixture; not a media-model benchmark."""
    theta = np.asarray(theta, dtype=float)
    eye = np.eye(24)
    encoder = theta[:8].reshape(2, 4), eye[:8].reshape(2, 4, 24)
    flow = theta[8:12].reshape(2, 2), eye[8:12].reshape(2, 2, 24)
    decoder = theta[12:20].reshape(4, 2), eye[12:20].reshape(4, 2, 24)
    policy = theta[20:].reshape(2, 2), eye[20:].reshape(2, 2, 24)

    def linear(matrix, point):
        weight, weight_jacobian = matrix
        value, jacobian = point
        return weight @ value, np.einsum('ijk,j->ik', weight_jacobian, value) + weight @ jacobian

    def tanh(point, shift=0.0):
        value, jacobian = point
        result = np.tanh(value + shift)
        return result, (1 - result * result)[:, None] * jacobian

    def probabilities(point):
        logits, jacobian = linear(policy, point)
        exponential = np.exp(logits - logits.max())
        p = exponential / exponential.sum()
        floor, scale = 1 / 16, 7 / 8
        return floor + scale * p, scale * (np.diag(p) - np.outer(p, p)) @ jacobian

    # Four synthetic numeric channels exercise every encoder column. They do
    # not represent raw text/audio/pixel/video decoding or model-quality data.
    h0 = tanh(linear(encoder, (np.array([0.2, -0.4, 0.5, 0.3]), np.zeros((4, 24)))))
    left = tanh(linear(flow, h0), np.array([0.15, -0.2]))
    right = tanh(linear(flow, h0), np.array([-0.25, 0.1]))
    target = np.array([0.1, -0.2, 0.3, -0.15])
    values, value_jacobians = [], []
    for history in (left, right):
        for sign in (-1, 1):
            output, jacobian = linear(decoder, tanh(history, sign * np.array([0.1, -0.2])))
            error = output - target
            mse = float(error @ error) / 4
            value = 1 / (1 + mse)
            values.append(value)
            value_jacobians.append(-value * value * (2 / 4) * (error @ jacobian))
    laws = [probabilities(history) for history in (left, h0, right)]
    return (np.array(values), np.concatenate([law[0] for law in laws]),
            np.array(value_jacobians), np.concatenate([law[1] for law in laws]))


def objective(theta):
    values, weights, _, _ = synthetic_shared_network(theta)
    return evaluate_outputs(SPEC, values, weights).value


class SharedBridgeTests(unittest.TestCase):
    def test_shared_encoder_flow_decoder_policy_gradient(self):
        for seed in (7, 23, 101):
            with self.subTest(seed=seed):
                theta = np.random.default_rng(seed).normal(0, 0.3, 24)
                values, weights, value_jacobian, weight_jacobian = synthetic_shared_network(theta)
                result = evaluate_outputs(SPEC, values, weights)
                analytic = np.array(contract_shared_parameters(result, value_jacobian, weight_jacobian))
                numerical = np.empty(24)
                for index in range(24):
                    direction = np.zeros(24)
                    direction[index] = 1e-5
                    numerical[index] = (objective(theta + direction) - objective(theta - direction)) / 2e-5
                np.testing.assert_allclose(analytic, numerical, atol=3e-8, rtol=2e-5)
                for block in (analytic[:8], analytic[8:12], analytic[12:20], analytic[20:]):
                    self.assertGreater(float(np.linalg.norm(block)), 1e-8)
                for head in analytic[12:20].reshape(4, 2):
                    self.assertGreater(float(np.linalg.norm(head)), 1e-8)
                self.assertGreater(objective(theta + 1e-3 * analytic), result.value)
                METRICS['shared_gradient_cases'].append({
                    'seed': seed, 'parameters': 24,
                    'maximum_absolute_gradient_error': float(np.max(np.abs(analytic - numerical))),
                    'maximum_implicit_residual': result.max_implicit_residual,
                    'value_before': result.value,
                    'value_after_single_small_gradient_step': objective(theta + 1e-3 * analytic),
                    'gradient_norms_encoder_flow_decoder_policy': [float(np.linalg.norm(block))
                        for block in (analytic[:8], analytic[8:12], analytic[12:20], analytic[20:])],
                    'scope': 'synthetic numeric Jacobian fixture; not trained media-model quality',
                })

    def test_floor_mixture_requires_the_supplied_weight_chain(self):
        values = np.array([0.1, 0.8, 0.5])
        logits = np.array([-0.8, 0.2, 1.1])
        spec = GraphSpec(('a', 'b', 'c'), (BranchSpec('root', ('a', 'b', 'c'), PROFILE),), 'root')

        def law(x):
            p = np.exp(x - max(x))
            p /= p.sum()
            return p, 1 / 16 + (13 / 16) * p

        p, q = law(logits)
        result = evaluate_outputs(spec, values, q)
        dw = np.array(result.edge_weight_gradient)
        analytic = (13 / 16) * (np.diag(p) - np.outer(p, p)) @ dw
        wrong = (np.diag(q) - np.outer(q, q)) @ dw
        numerical = []
        for index in range(3):
            direction = np.zeros(3)
            direction[index] = 1e-5
            numerical.append((evaluate_outputs(spec, values, law(logits + direction)[1]).value
                              - evaluate_outputs(spec, values, law(logits - direction)[1]).value) / 2e-5)
        np.testing.assert_allclose(analytic, numerical, atol=3e-9, rtol=2e-6)
        self.assertGreater(float(np.linalg.norm(wrong - analytic)), 1e-4)
        METRICS['floor_mixture'] = {
            'maximum_absolute_gradient_error': float(np.max(np.abs(analytic - numerical))),
            'incorrect_softmax_chain_error_norm': float(np.linalg.norm(wrong - analytic)),
        }

    def test_repeated_dag_node_accumulates_and_unused_terminal_is_zero(self):
        spec = GraphSpec(('shared', 'a', 'b', 'unused'),
                         (BranchSpec('root', ('left', 'right'), PROFILE),
                          BranchSpec('left', ('shared', 'a'), PROFILE),
                          BranchSpec('right', ('shared', 'shared', 'b'), PROFILE)), 'root')
        values = np.array([0.45, 0.6, 0.2, 0.9])
        weights = (0.2, 0.8, 0.3, 0.7, 0.1, 0.3, 0.6)
        result = evaluate_outputs(spec, values, weights)
        direction = np.array([1e-5, 0, 0, 0])
        expected = (evaluate_outputs(spec, values + direction, weights).value
                    - evaluate_outputs(spec, values - direction, weights).value) / 2e-5
        self.assertAlmostEqual(result.terminal_gradient[0], expected, places=8)
        self.assertEqual(result.terminal_gradient[3], 0.0)

    def test_zero_weight_boundary_uses_one_sided_weight_derivative(self):
        spec = GraphSpec(('a', 'b'), (BranchSpec('root', ('a', 'b'), PROFILE),), 'root')
        result = evaluate_outputs(spec, (0.3, 0.8), (1, 0))
        changed = evaluate_outputs(spec, (0.3, 0.8), (1, 1e-7))
        self.assertEqual(result.terminal_gradient[1], 0.0)
        self.assertAlmostEqual(result.edge_weight_gradient[1], (changed.value - result.value) / 1e-7, places=6)

    def test_shape_domain_and_parameter_order_rejections(self):
        with self.assertRaises(ValueError):
            evaluate_outputs(SPEC, (0.2,), (1,) * 6)
        with self.assertRaises(ValueError):
            evaluate_outputs(SPEC, (0.2,) * 4, (-1,) * 6)
        with self.assertRaises(ValueError):
            evaluate_outputs(SPEC, (float('nan'),) * 4, (1,) * 6)
        with self.assertRaises(ValueError):
            evaluate_outputs(GraphSpec(('a', 'a'), (), 'a'), (0.2, 0.3), ())
        cycle = GraphSpec((), (BranchSpec('a', ('b',)), BranchSpec('b', ('a',))), 'a')
        with self.assertRaises(ValueError):
            evaluate_outputs(cycle, (), (1, 1))
        result = evaluate_outputs(GraphSpec(('a',), (), 'a'), (0.2,), ())
        with self.assertRaises(ValueError):
            contract_shared_parameters(result, (), ())

    def test_finite_inputs_with_overflowing_parameter_contraction_are_rejected(self):
        spec = GraphSpec(('a', 'b'), (BranchSpec('root', ('a', 'b')),), 'root')
        result = evaluate_outputs(spec, (0, 1), (2.0 ** -149, 2.0 ** -149))
        with self.assertRaises(ArithmeticError):
            contract_shared_parameters(result, ((0.0,), (0.0,)), ((1e308,), (1e308,)))

    @unittest.skipUnless(importlib.util.find_spec('torch') is not None, 'PyTorch is not installed in this runtime')
    def test_optional_torch_unrepresentable_float32_vjp_is_rejected(self):
        import torch
        spec = GraphSpec(('a', 'b'), (BranchSpec('root', ('a', 'b')),), 'root')
        operation = make_torch_objective(spec)
        values = torch.tensor([0.0, 1.0], dtype=torch.float32, requires_grad=True)
        weights = torch.tensor([2.0 ** -149, 2.0 ** -149], dtype=torch.float32, requires_grad=True)
        with self.assertRaises(ArithmeticError):
            operation(values, weights)

    @unittest.skipUnless(importlib.util.find_spec('torch') is not None, 'PyTorch is not installed in this runtime')
    def test_optional_torch_first_order_bridge(self):
        import torch
        operation = make_torch_objective(SPEC)
        values = torch.tensor([0.3, 0.5, 0.7, 0.4], dtype=torch.float64, requires_grad=True)
        weights = torch.tensor([0.4, 0.6, 0.3, 0.7, 0.2, 0.8], dtype=torch.float64, requires_grad=True)
        self.assertTrue(torch.autograd.gradcheck(operation, (values, weights), eps=1e-5, atol=1e-6, rtol=1e-4))


if __name__ == '__main__':
    unittest.main(verbosity=2)
