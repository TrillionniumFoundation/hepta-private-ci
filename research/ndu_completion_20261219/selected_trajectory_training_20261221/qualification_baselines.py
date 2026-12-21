"""Small independent analytic laws exercising the actual stop-gradient APIs."""
import torch
from estimators import ARMS, SPAN, objective, path_surrogate
from path_math import FEE, score


def _derivative(value, parameter):
    return torch.autograd.grad(value, parameter, retain_graph=True)[0]


def baseline_checks(checks):
    theta = torch.tensor(1/3, dtype=torch.float64, requires_grad=True)
    probabilities = (theta, 1-theta)
    target = torch.zeros((1, 64), dtype=torch.float64)
    label = torch.zeros(1, dtype=torch.int64)
    paths = []
    for index, p in enumerate(probabilities):
        # Uniform image gives F=(theta,1-theta)-6080*fee under the real scorer.
        image = (1-theta if index == 0 else theta).sqrt().expand(1, 64)
        paths.append(dict(image=image, token=torch.zeros(1, dtype=torch.int64),
            inference_macs=torch.full((1,), 6080, dtype=torch.int64), pi_logp=p.log().reshape(1),
            agrees_with_greedy=torch.tensor([index == 1])))
    values = [score(path, target, label)['value'] for path in paths]
    checks.numeric('baseline/real_scorer', torch.cat(values),
                   torch.stack((theta, 1-theta))-6080*FEE, 2e-12)
    means = {arm: torch.zeros((), dtype=torch.float64) for arm in ARMS}
    biased = torch.zeros((), dtype=torch.float64)
    pair_records = []
    for first in range(2):
        for second in range(2):
            pair = dict(paths=[paths[first], paths[second]])
            mass = (probabilities[first]*probabilities[second]).detach()
            observed = {}
            for arm in ARMS:
                result = objective(pair, target, label, arm)
                gradient = _derivative(-result['loss'], theta)
                means[arm] = means[arm]+mass*gradient
                observed[arm] = float(gradient)
                checks.numeric(f'baseline/{first}{second}/{arm}/loss_sign',
                               result['loss'], -result['ascent'].mean(), 0)
            self_mean = (values[first]+values[second])/2
            wrong = (path_surrogate(paths[first], values[first], self_mean)
                     +path_surrogate(paths[second], values[second], self_mean)).mean()/2
            wrong_gradient = _derivative(wrong, theta)
            biased = biased+mass*wrong_gradient
            pair_records.append(dict(first=first, second=second, probability=float(mass),
                gradients=observed, self_including_gradient=float(wrong_gradient)))
    expected = 4*theta.detach()-2
    for arm in ARMS:
        checks.numeric('baseline/expected/'+arm, means[arm], expected-(SPAN if arm == 'event_bound_loo' else 0), 2e-12)
    checks.numeric('baseline/self_including_bias', biased, torch.tensor(-0.5, dtype=torch.float64), 2e-12)
    checks.numeric('baseline/whole_estimator_scaling_is_wrong', 2*biased, torch.tensor(-1., dtype=torch.float64), 2e-12)
    checks.condition('baseline/bias_differs_from_correct', abs(float(biased-expected)) > 0.1)
    checks.record(dict(kind='two_replica_analytic_law', theta=1/3, pairs=pair_records,
        expected_gradient=float(expected), event_gradient=float(expected-SPAN),
        synthetic_score_cost_macs=6080, no_model_or_optimizer=True))
    cancellation = _cancellation(checks)
    return dict(ordered_pairs=4, actual_pair_arm_gradients=12, cancellation=cancellation, optimizer_updates=0)


def _cancellation(checks):
    theta = torch.tensor(0.5, dtype=torch.float64, requires_grad=True)
    c = torch.tensor(0.125, dtype=torch.float64)
    p = torch.stack((theta, 1-theta))
    values = torch.stack((1-theta-c, theta-c))
    paths = [dict(pi_logp=p[i].log(), agrees_with_greedy=torch.tensor(False)) for i in range(2)]
    direct = torch.stack([_derivative(values[i], theta) for i in range(2)])
    scores = torch.stack([_derivative(paths[i]['pi_logp'], theta) for i in range(2)])
    raw = direct+values.detach()*scores
    best = (p.detach()*raw*scores).sum()/(p.detach()*scores.square()).sum()
    checks.numeric('cancellation/optimal_constant', best, -c, 2e-12)
    records = []
    for name, baseline, expected_variance in (
        ('zero', torch.zeros_like(c), 1/16), ('value', (p*values).sum(), 1.), ('joint_optimal', best, 0.)):
        g = torch.stack([_derivative(path_surrogate(paths[i], values[i], baseline), theta) for i in range(2)])
        mean = (p.detach()*g).sum()
        variance = (p.detach()*(g-mean).square()).sum()
        checks.numeric('cancellation/'+name+'/mean', mean, torch.zeros_like(mean), 2e-12)
        checks.numeric('cancellation/'+name+'/variance', variance, torch.tensor(expected_variance, dtype=torch.float64), 2e-12)
        records.append(dict(baseline=name, value=float(baseline.detach()), gradients=g.detach().tolist(),
                            mean=float(mean), variance=float(variance)))
    checks.record(dict(kind='joint_pathwise_score_cancellation', theta=0.5, c=0.125, records=records,
                       event_gradient_at_tie_was_not_tested=True))
    return records
