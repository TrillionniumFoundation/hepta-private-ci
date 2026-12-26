"""Bounded exact-arithmetic qualification; entirely artificial finite fixtures."""
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import resource
import signal
import time
import paired_ndu_bounds as m


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    signal.alarm(15)
    started = time.monotonic()
    cpu = time.process_time()
    grid = tuple(F(i) for i in range(-1, 4))
    error = m.grid_error(grid)
    atoms = [F(-1), F(-19, 20), F(0), F(1), F(3)]
    pmfs = []
    for counts in itertools.product(range(5), repeat=5):
        if sum(counts) == 4:
            pmfs.append({'payoff': {-x: F(k, 4) for x, k in zip(atoms, counts) if k}, 'calls': F(1)})
    pmfs += [{'payoff': {-F(i, 20): F(1)}, 'calls': F(1)} for i in range(-20, 61)]
    gaps = []
    for row in pmfs:
        gap = m.objective(row) - max(m.score(row, eta) for eta in grid)
        assert 0 <= gap <= error
        gaps.append(gap)
    assert max(gaps) == error == F(19, 80)

    matrix_count = 0
    for a in itertools.product((F(-1), F(0), F(1)), repeat=3):
        for b in itertools.product((F(-1), F(0), F(1)), repeat=3):
            target = max(a) - max(b)
            bounds = [[{'lo': x-y-F((i+2*j+matrix_count) % 4, 8),
                        'hi': x-y+F((2*i+j+matrix_count) % 5, 9)}
                       for j, y in enumerate(b)] for i, x in enumerate(a)]
            lo, hi = m.separate_max_difference(bounds)
            assert lo <= target <= hi
            exact = [[{'lo': x-y, 'hi': x-y} for y in b] for x in a]
            assert m.separate_max_difference(exact) == (target, target)
            matrix_count += 1

    variance_count = 0
    for values in itertools.product((F(-3), F(-1), F(0), F(2)), repeat=4):
        mean, variance = m.sample_moments(values)
        pairwise = sum(((x-y)**2 for i, x in enumerate(values) for y in values[i+1:]), F(0))/12
        assert variance == pairwise
        shifted = m.sample_moments(tuple(x+7 for x in values))
        scaled = m.sample_moments(tuple(-3*x for x in values))
        assert shifted == (mean+7, variance)
        assert scaled == (-3*mean, 9*variance)
        variance_count += 1
    for i in range(64):
        value = F(i, 17)
        upper = m.sqrt_upper(value)
        assert upper**2 >= value
        if upper:
            assert (upper-F(1, 1<<80))**2 < value
    k, partial = m.log_upper(F(4*25)/F(1, 20))
    assert partial >= 2000

    baseline = {'payoff': {F(1): F(1)}, 'calls': F(1)}
    bad = {'payoff': {F(-3): F(1)}, 'calls': F(7)}
    constant = m.first_switch_lipschitz_constant()
    assert constant == F(1203, 50)
    rare_checks = []
    for p in [F(0), F(1, 1000), F(1, 100), F(1, 20), F(1, 10), F(1)]:
        mixture = m.exact_mixture([baseline, bad], [1-p, p])
        difference = m.objective(mixture) - m.objective(baseline)
        assert abs(difference) <= constant*p
        if p <= m.TAIL:
            assert difference == -constant*p
        rare_checks.append({'switch_probability': p, 'delta_J': difference,
                            'coupling_bound': constant*p})

    # A sample containing only the common world is empirically identical.
    # The independent population can still contain the rare adverse world.
    identical = m.paired_bound([baseline]*4, [baseline]*4, grid, 25)
    rare_delta = rare_checks[1]['delta_J']
    assert rare_delta == -F(1203, 50000)
    assert identical['lo'] < 0 < identical['hi']
    assert identical['lo'] <= rare_delta <= identical['hi']

    # Enumerate one SMALL finite sampling experiment exactly. This is a
    # functional example, not a replacement for the concentration theorem.
    p = F(1, 4)
    true_delta = m.objective(m.exact_mixture([baseline, bad], [1-p, p])) - m.objective(baseline)
    failure_mass = F(0)
    for bits in itertools.product((0, 1), repeat=4):
        candidate = [bad if bit else baseline for bit in bits]
        interval = m.paired_bound(candidate, [baseline]*4, grid, 25)
        sample_probability = p**sum(bits)*(1-p)**(4-sum(bits))
        if not interval['lo'] <= true_delta <= interval['hi']:
            failure_mass += sample_probability
    assert failure_mass <= F(1, 20)

    invalid = 0
    for fn in [lambda: m.grid_check([F(-1), F(0), F(2)]),
               lambda: m.grid_check([F(-1), F(0), F(0), F(3)]),
               lambda: m.sample_moments([F(1)]),
               lambda: m.checked({'payoff': {F(2): F(1)}, 'calls': F(1)}),
               lambda: m.paired_bound([baseline]*2, [baseline]*2, grid, 24),
               lambda: m.paired_bound([baseline]*2, [baseline]*3, grid, 25)]:
        try:
            fn()
        except AssertionError:
            invalid += 1
        else:
            raise AssertionError('invalid fixture accepted')
    assert invalid == 6
    root = Path(__file__).resolve().parent
    result = {'schema': 'hepta-paired-ndu-bound-qualification-v1',
              'artificial_only': True, 'checkpoints_read': 0, 'Actor_calls': 0,
              'training_worlds_generated': 0, 'test_worlds_generated': 0,
              'fit_calls': 0, 'native_calls': 0,
              'grid_bound_distributions': len(pmfs), 'tight_grid_error': error,
              'separable_matrix_examples': matrix_count,
              'variance_examples': variance_count, 'outward_sqrt_examples': 64,
              'log_upper': {'k': k, 'partial': partial, 'required': 2000},
              'rare_switch_examples': rare_checks,
              'same_observed_outcomes_interval': identical,
              'finite_sampling_fixture': {'samples_enumerated': 16,
                  'true_delta_J': true_delta, 'exact_failure_probability': failure_mass,
                  'interpretation': 'functional example only, not proof of universal coverage'},
              'invalid_inputs_rejected': invalid,
              'source_sha256': {name: hashlib.sha256((root/name).read_bytes()).hexdigest()
                  for name in ['paired_ndu_bounds.py', Path(__file__).name]},
              'CPU_seconds': time.process_time()-cpu,
              'wall_seconds': time.monotonic()-started,
              'maxrss_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    signal.alarm(0)
    print(json.dumps(result, indent=2, default=str))


if __name__ == '__main__':
    main()
