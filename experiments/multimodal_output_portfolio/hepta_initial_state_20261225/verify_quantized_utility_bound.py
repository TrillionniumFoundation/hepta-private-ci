"""Exact quantizer constants and synthetic joint-law checks, without any data rows."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

import numpy as np


def rne_fraction(value):
    quotient, remainder = divmod(value.numerator, value.denominator)
    twice = 2 * remainder
    return quotient + int(twice > value.denominator or
                          (twice == value.denominator and quotient % 2 == 1))


def quantize(value):
    return F(rne_fraction(255 * value), 255)


def ce(rewards, probabilities, eta):
    if eta == 0:
        return np.sum(probabilities * rewards)
    anchor = np.min(rewards)
    return anchor - np.log(np.sum(probabilities * np.exp(-eta * (rewards-anchor)))) / eta


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    e = F(1, 510)
    lower, upper = -e/2, e/2-e*e/4
    ranking = upper-lower
    epsilon = F(1, 10**12)
    points = [F(0), F(1)]
    ties = 0
    for index in range(255):
        midpoint = F(2*index+1, 510)
        points.extend((midpoint-epsilon, midpoint, midpoint+epsilon))
        expected = index if index % 2 == 0 else index+1
        assert quantize(midpoint) == F(expected, 255)
        ties += 1
    maximum_pixel_error, maximum_squared_error = F(0), F(0)
    for value in points:
        quantized = quantize(value)
        error = abs(value-quantized)
        assert error <= e
        maximum_pixel_error = max(maximum_pixel_error, error)
        for target in (F(0), F(1)):
            change = abs((quantized-target)**2-(value-target)**2)
            assert change <= 2*e-e*e
            maximum_squared_error = max(maximum_squared_error, change)
    visible_changes = [(quantize(F(k, 16))-F(k, 16))**2 for k in range(17)]
    assert max(visible_changes) == e*e

    e_bytes = e+F(1, 2**46*255)
    e_array = e_bytes+F(1, 2**53)
    floating_checks, ideal_exceedances = 0, 0
    maximum_ideal_excess, maximum_array_error = F(0), F(0)
    for index in range(255):
        middle = float(F(2*index+1, 510))
        for x in (np.nextafter(middle, -np.inf), middle, np.nextafter(middle, np.inf)):
            exact_x = F.from_float(float(x))
            integer = int(np.rint(float(x)*255.))
            byte_error = abs(F(integer, 255)-exact_x)
            array_error = abs(F.from_float(float(integer)/255.)-exact_x)
            assert byte_error <= e_bytes and array_error <= e_array
            ideal_exceedances += int(byte_error > e)
            maximum_ideal_excess = max(maximum_ideal_excess, byte_error-e)
            maximum_array_error = max(maximum_array_error, array_error)
            floating_checks += 1
    assert ideal_exceedances > 0, 'the real-arithmetic bound must not be mislabeled as F64 exact'

    rng = np.random.Generator(np.random.PCG64(202612259))
    visible = np.array([(i//8+i%8) % 2 == 0 for i in range(64)])
    checks, maximum_ce_change, maximum_ranking_change = 0, 0., 0.
    for _ in range(128):
        target = rng.integers(0, 17, (37, 64))/16.
        masses = rng.uniform(.01, 1., 37)
        masses /= masses.sum()
        token = rng.integers(0, 2, 37)
        costs = rng.integers(3, 72, 37)*.0005
        pairs = []
        for _policy in range(2):
            continuous = rng.uniform(0., 1., (37, 64))
            continuous[:, visible] = target[:, visible]
            quantized = np.rint(255*continuous)/255.
            rewards = .5*token+.5*(1-np.mean((continuous-target)**2, axis=1))-costs
            rounded = .5*token+.5*(1-np.mean((quantized-target)**2, axis=1))-costs
            assert np.min(rounded-rewards) >= float(lower)-1e-14
            assert np.max(rounded-rewards) <= float(upper)+1e-14
            pairs.append((rewards, rounded))
        for eta in (0., .01, 1., 4., 40., 400.):
            deltas = []
            for original, rounded in pairs:
                change = float(ce(rounded, masses, eta)-ce(original, masses, eta))
                assert float(lower)-2e-12 <= change <= float(upper)+2e-12
                maximum_ce_change = max(maximum_ce_change, abs(change))
                deltas.append(change)
                checks += 1
            difference = abs(deltas[0]-deltas[1])
            assert difference <= float(ranking)+4e-12
            maximum_ranking_change = max(maximum_ranking_change, difference)
    result = {
        'schema': 'hepta.quantized-utility-bound.v2',
        'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'exact_arithmetic': {'quantizer_points': len(points), 'ties_checked': ties,
                            'visible_levels': 17, 'maximum_pixel_error': str(maximum_pixel_error),
                            'maximum_squared_error_change_observed': str(maximum_squared_error)},
        'proved_constants': {'payoff_lower': str(lower), 'payoff_upper': str(upper),
                             'absolute_ce_bound': str(e/2), 'ranking_bound': str(ranking),
                             'ranking_bound_float': float(ranking)},
        'f64_pixel_representation': {'assumptions': 'correctly rounded binary64 multiplication, '
                                    'division, and ties-to-even integer rounding; input in [0,1]',
                                    'points': floating_checks, 'ideal_bound_exceedances': ideal_exceedances,
                                    'maximum_ideal_excess': str(maximum_ideal_excess),
                                    'maximum_ideal_excess_float': float(maximum_ideal_excess),
                                    'maximum_array_error': str(maximum_array_error),
                                    'e_bytes': str(e_bytes), 'e_array': str(e_array),
                                    'array_payoff_lower': str(-e_array/2),
                                    'array_payoff_upper': str(e_array/2-e_array*e_array/4),
                                    'excluded_error': 'MSE accumulation, exp, log, and final CE arithmetic'},
        'synthetic_checks': {'ce_comparisons': checks, 'maximum_abs_ce_change': maximum_ce_change,
                             'maximum_abs_ranking_change': maximum_ranking_change,
                             'eta_values': [0., .01, 1., 4., 40., 400.]},
        'dataset_rows_read': 0, 'trained_effect_claim': None, 'passed': True,
        'qualification_scope': 'Finite exact boundary checks and synthetic-law comparisons; '
                               'the accompanying algebraic proof establishes the uniform bound.'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
