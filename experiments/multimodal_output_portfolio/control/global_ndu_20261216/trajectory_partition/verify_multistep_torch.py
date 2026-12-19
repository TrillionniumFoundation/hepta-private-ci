"""Frozen supplied-base engineering for one root input, not a training trial."""
import argparse
import hashlib
import itertools
import json
import math
from decimal import Decimal as D, localcontext
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np
import torch

CONTROL = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(CONTROL))
from renewal.initial_gap_20261217 import torch_initial_gap as bridge
from global_ndu_20261216.trajectory_partition.partition_utility import entropic_partition_utility
from global_ndu_20261216.trajectory_partition import partition_utility as utility_source
from global_ndu_20261216.polynomial_cotangent import torch_polynomial, polynomial_cotangent


torch.set_num_threads(1)
F64 = torch.float64


def tensor(value, grad=False):
    return torch.tensor(value, dtype=F64, requires_grad=grad)


def require_close(actual, expected, atol=2e-12, rtol=2e-11):
    torch.testing.assert_close(actual, expected, atol=atol, rtol=rtol)
    return float((actual.detach() - expected.detach()).abs().max())


def density_and_sampling():
    count = torch.tensor([0, 1, 2], dtype=torch.int64)
    gap = tensor([.4, .8, 1.2])
    physical = (tensor([.7, .6, .5], True), tensor(.1, True), tensor(.8, True),
                tensor(1., True), tensor(.9, True))
    passed = torch.autograd.gradcheck(
        lambda *p: bridge.initial_gap_log_density(count, gap, *p), physical,
        eps=1e-6, atol=3e-6, rtol=3e-5, check_undefined_grad=False)
    assert passed
    h, barrier = tensor(-50., True), tensor(1., True)
    tiny_gap = torch.nn.functional.softplus(h)
    logp = bridge.initial_gap_log_density(torch.tensor(0), tensor(.5), tiny_gap,
                                        tensor(0.), tensor(1.), barrier, tensor(1.))
    dh, db = torch.autograd.grad(logp, (h, barrier))
    assert math.isfinite(float(dh)) and abs(float(dh) - 1.) < 1e-10 and float(db) == 0.
    sample = bridge.sample_initial_gap_from_base(
        tensor([0.]), tensor([1e-40]), tensor(1e-20, True), tensor(1., True),
        tensor(1., True), tensor(1., True), tensor(1., True))
    assert sample['count'].tolist() == [1] and float(sample['gap'][0]) == 1e-20
    assert not sample['gap'].requires_grad and not sample['count'].requires_grad
    return {'broadcast_density_gradcheck': True, 'tiny_initial_gap': float(tiny_gap.detach()),
            'softplus_score': float(dh), 'zero_count_barrier_score': float(db),
            'retained_terminal_gap': float(sample['gap'][0]), 'sample_detached': True}


def finite_root_partition():
    rows = []
    for p_text, beta_text, eta_text in itertools.product(('.25', '.4'), ('.2', '.6'), ('0', '.7', '3')):
        observed_value = 0.
        observed_grad = torch.zeros(3, dtype=F64)
        with localcontext() as context:
            context.prec = 80
            p, q, beta, eta, center = map(D, (p_text, '.3', beta_text, eta_text, '.5'))
            expected_value, expected_grad = D(0), [D(0)] * 3
            for x, y in itertools.product((0, 1), repeat=2):
                qx = q + D('.1') * x
                probability = (p if x else 1-p) * (qx if y else 1-qx)
                reward = D('.1') + D('.2')*x + D('.3')*y + D('.1')*beta*x*y
                offset = reward-center
                weight = (-eta*offset).exp() if eta else D(1)
                transformed = (1-weight)/eta if eta else offset
                score = (D(x)/p-D(1-x)/(1-p), D(y)/qx-D(1-y)/(1-qx), D(0))
                derivative = (D(0), D(0), D('.1')*x*y)
                expected_value += probability*transformed
                for j in range(3):
                    expected_grad[j] += probability*(weight*derivative[j]+transformed*score[j])
                theta = tensor([float(p), float(q), float(beta)], True)
                px, qy = theta[0], theta[1] + .1*x
                logp = torch.log(px if x else 1-px) + torch.log(qy if y else 1-qy)
                r = (.1+.2*x+.3*y+.1*theta[2]*x*y).reshape(1)
                value = entropic_partition_utility(r, logp.reshape(1), float(eta), bounds=(0., 1.))
                gradient = torch.autograd.grad(value, theta)[0]
                observed_value += float(probability)*float(value.detach())
                observed_grad += float(probability)*gradient
            error = max(abs(observed_value-float(expected_value)),
                        require_close(observed_grad, tensor([float(z) for z in expected_grad])))
            assert error < 2e-12
            rows.append({'p': p_text, 'beta': beta_text, 'eta': eta_text, 'worlds': 4,
                         'replicas_per_world': 1, 'value': observed_value,
                         'gradient': observed_grad.tolist(), 'oracle_value': str(expected_value),
                         'oracle_gradient': list(map(str, expected_grad)), 'max_error': error})
    return {'cases': rows, 'max_error': max(row['max_error'] for row in rows),
            'scope': 'Exact finite complete-trajectory expectation; no sampled expectation'}


NORMALS = ((-.5, .5, 1.5, 2.5), (.1, -.8, 1.7, .4), (.7, 1.1, -.4, 2.))
EXPONENTIALS = ((.2, .7, 1.5, 2.), (.8, .3, 1.2, .6), (.4, 1.1, .7, 1.6))
THETA = (.15, -.2, .3, .1, .05, -.07, .2, -.1, .12, .25, -.15, .18,
         .08, -.22, -.1, .05, .12, -.07, .2, -.3, .25, -.15, .1)


def neural_trajectory(theta):
    encoded = torch.tanh(tensor([-.4, .7]) @ theta[:4].reshape(2, 2) + theta[4:6])
    barrier = .9 + .1*torch.sigmoid(encoded[1])
    gap = torch.nn.functional.softplus(encoded[0]-.7).expand(4)
    hidden = encoded.expand(4, 2)
    total = torch.zeros(4, dtype=F64)
    logp = torch.zeros(4, dtype=F64)
    multiplier = 1.
    steps = []
    for k in range(3):
        voltage = barrier-gap
        drift = .3*torch.tanh(hidden @ theta[18:20]+.05*voltage)
        sigma = .65+.03*torch.sigmoid(hidden @ theta[20:22])
        duration = .8+.05*torch.sigmoid(theta[22]+.2*hidden[:, 1])
        physical = (gap, drift, sigma, barrier, duration)
        sample = bridge.sample_initial_gap_from_base(tensor(NORMALS[k]), tensor(EXPONENTIALS[k]), *physical)
        conditional = bridge.initial_gap_log_density(sample['count'], sample['gap'], *physical)
        logp = logp+conditional
        total = total-multiplier*.01*(drift.square()+sigma.square()+duration)
        steps.append({'physical': physical, 'sample': sample, 'log_density': conditional})
        voltage = barrier-sample['gap']
        hidden = torch.tanh(hidden+.08*torch.stack((sample['count'].to(F64), voltage), dim=-1))
        gap = sample['gap']
        multiplier *= .9
    quality = torch.sigmoid(hidden @ theta[6:14].reshape(2, 4)+theta[14:18])
    terminal = .55*quality.mean(-1)+.45*quality.prod(-1)
    return total+multiplier*terminal, logp, steps, barrier


def multistep_neural_graph():
    rows = []
    for eta in (0., .7, 3.):
        theta = tensor(THETA, True)
        reward, logp, steps, barrier = neural_trajectory(theta)
        value = entropic_partition_utility(reward, logp, eta, bounds=(-.1, 1.))
        observed = torch.autograd.grad(value, theta, retain_graph=True)[0]
        payoff = torch.stack([torch.autograd.grad(r, theta, retain_graph=True)[0] for r in reward])
        score = torch.zeros(4, len(THETA), dtype=F64)
        step_norms = []
        for k, step in enumerate(steps):
            physical, sample = step['physical'], step['sample']
            local_score = bridge.reference.initial_gap_log_density_score(
                sample['count'].numpy(), sample['gap'].numpy(),
                *[x.detach().numpy() for x in physical])['score']
            contribution = torch.zeros_like(score)
            for i in range(4):
                for j, parameter in enumerate(physical):
                    component = parameter if parameter.ndim == 0 else parameter[i]
                    if component.requires_grad:
                        jacobian = torch.autograd.grad(component, theta, retain_graph=True)[0]
                        contribution[i] += float(local_score[i, j])*jacobian
            score += contribution
            step_norms.append(float(contribution.norm()))
            assert k == 0 or not physical[0].requires_grad
        fixed_reward = reward.detach()
        offset = fixed_reward-.45
        weight = torch.exp(-eta*offset) if eta else torch.ones_like(offset)
        transformed = -torch.expm1(-eta*offset)/eta if eta else offset
        expected = (weight[:, None]*payoff+transformed[:, None]*score).mean(0)
        value_error = require_close(value.detach(), transformed.mean())
        gradient_error = require_close(observed, expected)
        nonzero = int((observed.abs() > 1e-12).sum())
        assert nonzero == len(THETA) and all(x > 0 for x in step_norms)
        law_component = (transformed[:, None]*score).mean(0)
        duplicate_change = 3*law_component.norm()
        assert float(duplicate_change) > 1e-8
        rows.append({'eta': eta, 'parameters': len(THETA), 'nonzero_gradients': nonzero,
                     'minimum_absolute_gradient': float(observed.abs().min()),
                     'value': float(value.detach()), 'value_error': value_error,
                     'gradient': observed.tolist(), 'independent_gradient': expected.tolist(),
                     'max_gradient_error': gradient_error,
                     'counts_by_step': [s['sample']['count'].tolist() for s in steps],
                     'conditional_score_norms': step_norms,
                     'joint_score_owners_per_step': [1, 1, 1],
                     'duplicate_four_head_score_gradient_change_norm': float(duplicate_change),
                     'later_initial_gaps_have_zero_parameter_jacobian': True,
                     'shared_barrier': float(barrier.detach())})
    return {'cases': rows, 'fixed_root_input': [-.4, .7], 'replicas': 4, 'intervals': 3,
            'discounts': [.9, .9, .9], 'heads': 4,
            'scope': 'Fixed supplied-base graph; no population estimate or quality trial'}


def reductions_and_analytic_payoff():
    reward = tensor([[.1, .3, .7, .9], [.2, .4, .6, .8]], True).T
    logp = torch.zeros_like(reward, requires_grad=True)
    value = entropic_partition_utility(reward, logp, .7, bounds=(0., 1.), sample_dim=-2)
    dr, dl = torch.autograd.grad(value.sum(), (reward, logp))
    transformed = -torch.expm1(-.7*(reward.detach()-.5))/.7
    error = max(require_close(value.detach(), transformed.mean(0)),
                require_close(dr, torch.exp(-.7*(reward.detach()-.5))/4),
                require_close(dl, transformed/4))
    r = tensor([50.], True)
    extreme = entropic_partition_utility(r, tensor([0.]), 1., bounds=(-1., 60.), center=0.)
    gradient = torch.autograd.grad(extreme, r)[0]
    require_close(gradient, tensor([math.exp(-50.)]), atol=0., rtol=5e-15)
    assert float(gradient[0]) > 0.
    return {'noncontiguous': not reward.is_contiguous(), 'conditional_branches': 2,
            'max_error': error, 'negative_50_payoff_derivative': float(gradient[0]),
            'negative_50_forward_rounded_value': float(extreme.detach()),
            'note': 'Analytic payoff derivative uses exp directly, not rounded expm1+1'}


def rejections():
    r, l = tensor([.2, .8]), tensor([0., 0.])
    def utility(**kwargs):
        return entropic_partition_utility(kwargs.pop('reward', r), kwargs.pop('logp', l),
            kwargs.pop('eta', .7), bounds=kwargs.pop('bounds', (0., 1.)), **kwargs)
    cases = [lambda: utility(eta=-1.), lambda: utility(eta=math.nan),
             lambda: utility(eta=tensor(.7)), lambda: utility(bounds=(1., 0.)),
             lambda: utility(bounds=(0., tensor(1.))), lambda: utility(center=tensor(0.)),
             lambda: utility(reward=tensor([2., .8])), lambda: utility(reward=r.float()),
             lambda: utility(logp=tensor([0.])), lambda: utility(sample_dim=3),
             lambda: utility(eta=1e-308), lambda: utility(eta=3000.),
             lambda: bridge.initial_gap_log_density(torch.tensor(0), tensor(.5, True),
                 tensor(.5), tensor(0.), tensor(1.), tensor(1.), tensor(1.)),
             lambda: bridge.sample_initial_gap_from_base(tensor([0.], True), tensor([1.]),
                 tensor(.5), tensor(0.), tensor(1.), tensor(1.), tensor(1.)),
             lambda: bridge.initial_gap_log_density(tensor(0.), tensor(.5),
                 tensor(.5), tensor(0.), tensor(1.), tensor(1.), tensor(1.))]
    count = 0
    for case in cases:
        try:
            case()
        except (ValueError, TypeError, ArithmeticError):
            count += 1
        else:
            raise AssertionError('invalid input was accepted')
    for target in ('utility', 'density'):
        x = tensor(.7, True)
        if target == 'utility':
            value = entropic_partition_utility(x.reshape(1), tensor([0.]), .7, bounds=(0., 1.))
        else:
            value = bridge.initial_gap_log_density(torch.tensor(0), tensor(.4), x,
                tensor(.1), tensor(.8), tensor(1.), tensor(.9))
        try:
            torch.autograd.grad(value, x, create_graph=True)
        except RuntimeError as error:
            assert 'first-order' in str(error)
        else:
            raise AssertionError('higher-order request was accepted')
    return {'invalid_inputs_rejected': count, 'higher_order_requests_rejected': 2}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError('preserve the prior engineering result')
    started = time.perf_counter()
    checks = []
    paths = [Path(__file__), Path(bridge.__file__), Path(utility_source.__file__),
             Path(torch_polynomial.__file__), Path(polynomial_cotangent.__file__),
             Path(bridge.__file__).with_name('initial_gap_kernel.py')]
    result = {'status': 'running', 'scope': 'CPU F64 three-interval root-partition engineering',
              'python': platform.python_version(), 'numpy': np.__version__, 'torch': torch.__version__,
              'threads': torch.get_num_threads(), 'wall_seconds': time.perf_counter()-started,
              'training_updates': 0, 'random_draws': 0, 'scientific_trial': False,
              'gpu_requested': False, 'checks': checks,
              'source_sha256': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
    try:
        for function in (density_and_sampling, finite_root_partition, multistep_neural_graph,
                         reductions_and_analytic_payoff, rejections):
            metrics = function()
            checks.append({'name': function.__name__, 'status': 'passed', 'metrics': metrics})
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
        result['status'] = 'passed'
    except Exception as error:
        checks.append({'name': function.__name__, 'status': 'failed',
                       'exception_type': type(error).__name__, 'message': str(error)})
        result['status'] = 'failed'
        traceback.print_exc()
    result['wall_seconds'] = time.perf_counter()-started
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
