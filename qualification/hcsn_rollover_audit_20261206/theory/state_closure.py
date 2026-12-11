"""Two identical call/risk moments need not imply the same future spike flow."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.special import ndtr


def run():
    # Fixed before computing the null vector; no task fitting or population data.
    points = np.array([.05, .2, .6, 1.2])
    mu, sigma, discount, kappa, delay, reset, horizon = -.2, .6, .4, 1., .25, .8, .1
    beta = (mu+np.sqrt(mu*mu+2*discount*sigma*sigma))/(sigma*sigma)
    risk = np.exp(-beta*points)
    call = kappa/discount*(points+np.expm1(-beta*points)/beta)
    matrix = np.vstack([np.ones_like(points), points, risk])
    # Cofactor identity A n=0 is exact in real arithmetic. Floating point only
    # evaluates this explicit witness and records its numerical residual.
    direction = np.array([(-1.)**j*np.linalg.det(np.delete(matrix, j, axis=1)) for j in range(4)])
    direction /= np.max(abs(direction))
    if direction[0] < 0:
        direction *= -1
    plus, minus = .25+.2*direction, .25-.2*direction
    denominator = sigma*np.sqrt(horizon)
    cdf = ndtr((-points-mu*horizon)/denominator)
    cdf += np.exp(-2*mu*points/(sigma*sigma))*ndtr((-points+mu*horizon)/denominator)
    moments = np.vstack([np.ones_like(points), call, risk])
    error = float(np.max(abs(moments@plus-moments@minus)))
    difference = float(cdf@plus-cdf@minus)
    if plus.min() < 0 or minus.min() < 0 or error > 1e-13 or abs(difference) < 1e-3:
        raise AssertionError('counterexample witness failed')
    # A positive reset cost makes zero the actual QVI boundary for this family.
    b0 = -mu/discount-1/beta  # c=0, boundary=0.
    value_at_boundary = -kappa*b0/discount
    value_at_reset = value_at_boundary+kappa/discount*(reset+np.expm1(-beta*reset)/beta)
    cost = np.exp(-discount*delay)*value_at_reset-value_at_boundary
    if cost <= 0 or horizon >= delay:
        raise AssertionError('QVI reset or one-event horizon assumptions failed')
    return {'passed': True, 'points': points.tolist(), 'positive_distribution': plus.tolist(),
            'negative_distribution': minus.tolist(), 'cofactor_direction': direction.tolist(),
            'shared_boundary': 0., 'shared_empty_refractory_state': True,
            'mu': mu, 'sigma': sigma, 'discount': discount, 'kappa': kappa, 'c': 0.,
            'delay': delay, 'reset': reset, 'compatible_reset_cost': float(cost),
            'horizon': horizon, 'beta': float(beta), 'moments_plus': (moments@plus).tolist(),
            'moments_minus': (moments@minus).tolist(), 'maximum_moment_residual': error,
            'next_horizon_hit_plus': float(cdf@plus), 'next_horizon_hit_minus': float(cdf@minus),
            'expected_spike_count_difference': difference,
            'scope': 'population law with only mass, call and risk moments retained',
            'not_a_counterexample_to': ['single-particle Markov state', 'full density and age state',
                                      'continuous channels used only for intercell communication'],
            'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    result = run()
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps(result, indent=2))
