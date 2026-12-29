"""Independent arithmetic and shared-parameter checks for restricted actors."""

import argparse
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np

from restricted_actor import policy_backup, restricted_node, root_objective
from risk_kernel import soft_portfolio


def decimal_value(groups, actor, prior, eta, temperature):
    """Direct joint-event definition; no reuse of the NumPy backup algorithm."""
    def dec(x):
        return Decimal(str(float(x)))

    def probabilities(logits):
        terms = [x.exp() for x in logits]
        total = sum(terms)
        return [x / total for x in terms]

    with localcontext() as context:
        context.prec = 70
        e, t = dec(eta), dec(temperature)
        pa, p0 = probabilities([dec(x) for x in actor]), probabilities([dec(x) for x in prior])
        moment = Decimal(0)
        for a, (r, v, b, logits) in enumerate(zip(*groups)):
            event = probabilities([dec(x) for x in logits])
            cost = t * (pa[a] / p0[a]).ln()
            for j in range(len(r)):
                payoff = dec(r[j]) + dec(b[j]) * dec(v[j]) - cost
                moment += pa[a] * event[j] * (-e * payoff).exp()
        return float(-moment.ln() / e)


def directional_check(rng):
    records = []
    max_value_error = max_derivative_error = 0.0
    for eta in (1e-10, 0.03, 0.8, 2.0):
        for temperature in (0.0, 0.2, 0.7):
            for repetition in range(3):
                sizes = (1, 2, 4)
                groups = [[rng.normal(0, .5, n) for n in sizes] for _ in range(4)]
                groups[2] = [rng.uniform(.1, .9, n) for n in sizes]
                actor, prior = rng.normal(0, .4, (2, 3))
                node = restricted_node(*groups, actor, prior, eta=eta, temperature=temperature)
                reference = decimal_value(groups, actor, prior, eta, temperature)
                error = abs(node.value - reference)
                max_value_error = max(max_value_error, error)
                assert error < 2e-12
                channels = [node.reward_cotangent, node.continuation_cotangent,
                            node.discount_cotangent, node.event_logit_cotangent,
                            node.actor_logit_cotangent, node.prior_logit_cotangent]
                for channel in range(6):
                    plus = [[row.copy() for row in group] for group in groups]
                    minus = [[row.copy() for row in group] for group in groups]
                    actor_plus, actor_minus, prior_plus, prior_minus = [x.copy() for x in (actor, actor, prior, prior)]
                    step = 2e-5
                    if channel < 4:
                        directions = [rng.normal(0, .2, n) for n in sizes]
                        for a, direction in enumerate(directions):
                            plus[channel][a] += step * direction
                            minus[channel][a] -= step * direction
                        analytic = sum(float(c @ d) for c, d in zip(channels[channel], directions))
                    else:
                        direction = rng.normal(0, .2, 3)
                        if channel == 4:
                            actor_plus += step * direction
                            actor_minus -= step * direction
                        else:
                            prior_plus += step * direction
                            prior_minus -= step * direction
                        analytic = float(channels[channel] @ direction)
                    numeric = (decimal_value(plus, actor_plus, prior_plus, eta, temperature) -
                               decimal_value(minus, actor_minus, prior_minus, eta, temperature)) / (2 * step)
                    difference = abs(analytic - numeric)
                    max_derivative_error = max(max_derivative_error, difference)
                    assert difference < 3e-9, (eta, temperature, channel, analytic, numeric)
                records.append(dict(eta=eta, temperature=temperature, repetition=repetition,
                                    value=node.value, value_reference=reference))
    return dict(cases=len(records), directional_derivatives=6 * len(records),
                max_value_error=max_value_error, max_derivative_error=max_derivative_error,
                records=records)


def shared_tree_check(rng):
    dimensions = 9
    terminal_matrix = rng.normal(0, .3, (4, dimensions))

    def make_spec():
        sizes = (1, 2, 3)
        return dict(sizes=sizes, matrices=[[rng.normal(0, .2, (n, dimensions)) for n in sizes]
                                          for _ in range(3)],
                    actor=rng.normal(0, .2, (3, dimensions)),
                    prior=rng.normal(0, .2, (3, dimensions)),
                    successors=[np.zeros(1, dtype=int), np.array([0, 1]), np.array([1, 0, 1])])

    child_specs = [make_spec() for _ in range(2)]
    root_specs = [make_spec() for _ in range(3)]

    def evaluate_node(theta, spec, values, jacobians):
        reward = [np.tanh(m @ theta) for m in spec['matrices'][0]]
        discount = [1 / (1 + np.exp(-(m @ theta))) for m in spec['matrices'][1]]
        discount[0][:] = 0.0  # STOP has no continuation.
        event = [m @ theta for m in spec['matrices'][2]]
        continuation = [values[index] for index in spec['successors']]
        node = restricted_node(reward, continuation, discount, event,
                               spec['actor'] @ theta, spec['prior'] @ theta,
                               eta=.9, temperature=.25)
        derivative = node.actor_logit_cotangent @ spec['actor'] + node.prior_logit_cotangent @ spec['prior']
        for a, indices in enumerate(spec['successors']):
            derivative += (node.reward_cotangent[a] * (1 - reward[a] ** 2)) @ spec['matrices'][0][a]
            derivative += (node.discount_cotangent[a] * discount[a] * (1 - discount[a])) @ spec['matrices'][1][a]
            derivative += node.event_logit_cotangent[a] @ spec['matrices'][2][a]
            derivative += node.continuation_cotangent[a] @ jacobians[indices]
        return node.value, derivative

    def evaluate(theta):
        terminal = np.tanh(terminal_matrix @ theta)
        terminal_jacobian = (1 - terminal ** 2)[:, None] * terminal_matrix
        child = [evaluate_node(theta, spec, terminal, terminal_jacobian) for spec in child_specs]
        child_values, child_jacobians = np.array([x[0] for x in child]), np.array([x[1] for x in child])
        roots = [evaluate_node(theta, spec, child_values, child_jacobians) for spec in root_specs]
        root = root_objective([x[0] for x in roots], [-.7, .1, .3], eta=1.3)
        return root.value, root.pullback([x[1] for x in roots])

    max_error = 0.0
    for _ in range(12):
        theta = rng.normal(0, .6, dimensions)
        _, analytic = evaluate(theta)
        for i in range(dimensions):
            delta = np.zeros(dimensions)
            delta[i] = 1e-5
            numeric = (evaluate(theta + delta)[0] - evaluate(theta - delta)[0]) / 2e-5
            max_error = max(max_error, abs(numeric - analytic[i]))
    assert max_error < 2e-8
    return dict(shared_parameter_coordinates=12 * dimensions, max_abs_error=max_error,
                includes=['shared successors', 'STOP', 'six derivative channels', 'fixed-context global CE'])


def policy_checks(rng):
    max_envelope_error = 0.0
    max_actor_residual = 0.0
    for eta in (.02, .8, 3.0):
        for temperature in (.1, .5):
            values, prior = rng.normal(0, .4, (2, 4))
            optimal = soft_portfolio(values, prior, temperature)
            actual = policy_backup(values, np.log(optimal.action_cotangent), prior,
                                   eta=eta, temperature=temperature)
            max_envelope_error = max(max_envelope_error, abs(actual.value - optimal.value),
                                     float(np.max(np.abs(actual.action_cotangent - optimal.action_cotangent))))
            max_actor_residual = max(max_actor_residual, float(np.max(np.abs(actual.actor_logit_cotangent))))
    assert max_envelope_error < 2e-12 and max_actor_residual < 2e-12
    actual = policy_backup([-.6, .5], [.4, -.2], [0., 0.], eta=.8, temperature=.2)
    assert np.linalg.norm(actual.actor_logit_cotangent) > .1
    root = root_objective([0., 2.], [0., 0.], eta=1.)
    actual_root_gradient = float(root.pullback([[1.], [-2.]])[0])
    assert actual_root_gradient > 0 and .5 * (1 - 2) < 0
    largest = np.finfo(np.float64).max
    extreme = root_objective([largest] * 11, [0.] * 11, eta=1.)
    assert extreme.value == largest and extreme.mean_conditional_value == largest
    return dict(optimal_actor_cases=6, max_envelope_error=max_envelope_error,
                max_optimal_actor_gradient=max_actor_residual,
                off_optimum_actor_gradient=actual.actor_logit_cotangent.tolist(),
                root_gradient=actual_root_gradient, mean_conditional_gradient=-.5,
                finite_extreme_mean=True)


def rejection_checks():
    examples = [lambda: policy_backup([0], [0], [0], eta=0, temperature=.2),
                lambda: policy_backup([0], [0], [0], eta=1, temperature=-1),
                lambda: policy_backup([0, 1], [0], [0], eta=1, temperature=.2),
                lambda: policy_backup([0, 1], [0, -1000], [0, 0], eta=1, temperature=.2),
                lambda: restricted_node([[0]], [[0]], [[2]], [[0]], [0], [0], eta=1, temperature=.2),
                lambda: restricted_node([[0]], [[0, 1]], [[1]], [[0]], [0], [0], eta=1, temperature=.2),
                lambda: restricted_node([[]], [[]], [[]], [[]], [0], [0], eta=1, temperature=.2),
                lambda: root_objective([0, float('nan')], [0, 0], eta=1),
                lambda: root_objective([0, 1], [0, 0], eta=1).pullback([[1]]),
                lambda: restricted_node([[0.], [0., 0.]], [[0.], [0., 0.]],
                                        [[1.], [1., 1.]], [[0.], [0., -460.]],
                                        [0., -460.], [0., 0.], eta=1., temperature=0.),
                lambda: restricted_node([[0.], [0.]], [[0.], [0.]],
                                        [[1.], [1e-200]], [[0.], [0.]],
                                        [0., -460.], [0., 0.], eta=1., temperature=0.),
                lambda: root_objective([0., 0.], [0., -460.], eta=1.).pullback([[0.], [1e-200]])]
    for example in examples:
        try:
            example()
        except (ValueError, FloatingPointError):
            continue
        raise AssertionError('invalid contract was accepted')
    return dict(expected_rejections=len(examples))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    start = time.perf_counter()
    rng = np.random.default_rng(20261225)
    result = dict(scope='Finite numerical research qualification, not natural-media training or production adoption.',
                  seed=20261225, python=platform.python_version(), numpy=np.__version__,
                  one_node=directional_check(rng), shared_tree=shared_tree_check(rng),
                  policy=policy_checks(rng), contracts=rejection_checks())
    result['elapsed_seconds'] = time.perf_counter() - start
    result['sources'] = {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                         for name in ('risk_kernel.py', 'restricted_actor.py', Path(__file__).name)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: value for key, value in result.items() if key != 'one_node'} | {
        'one_node': {key: value for key, value in result['one_node'].items() if key != 'records'}}, indent=2))


if __name__ == '__main__':
    main()
