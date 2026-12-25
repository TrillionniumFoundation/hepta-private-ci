"""Independent direct composition of all 432 frozen head/clock combinations."""
import argparse
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT, NEW = HERE.parents[2], HERE.parent
SEEDS = (860201, 860203, 860209, 860213, 860221, 860239)
ARMS = ('hcsn', 'financial_polynomial', 'generic_financial', 'generic_polynomial',
        'affine_financial', 'affine_polynomial', 'quadratic_financial',
        'quadratic_polynomial', 'tanh')
CLOCKS = (.025, .0125, .00625, .003125)
VARIANTS = ('cap_1000', 'prior_ridge')


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(measurement, output):
    require(not output.exists(), 'refusing to overwrite verification')
    result = json.loads(measurement.read_text())
    require(result['no_training_or_task_population_access'] is True, 'measurement scope')
    for name, expected in result['source_sha256'].items():
        require(sha(HERE/name) == expected, 'changed source '+name)
    for name, expected in result['input_sha256'].items():
        require(sha(ROOT/name) == expected, 'changed frozen input '+name)
    require(result['clocks'] == list(CLOCKS) and result['arms'] == list(ARMS) and result['seeds'] == list(SEEDS), 'coordinate declarations')
    require(result['variants'] == list(VARIANTS) and result['head_count'] == 108 and result['head_clock_compositions'] == 432, 'coverage declarations')
    rows = {(r['variant'], r['seed'], r['arm']): r for r in result['rows']}
    require(len(rows) == len(result['rows']) == 108 and set(rows) == set(itertools.product(VARIANTS, SEEDS, ARMS)), 'complete candidate coverage')
    archives = {'cap_1000': np.load(NEW/'raw_norm_repair/artifacts/candidates_cap_1000.npz', allow_pickle=False),
                'prior_ridge': np.load(ROOT/'qualification/hcsn_rollover_audit_20261206/robustness_results/candidates.npz', allow_pickle=False)}
    tables = np.load(NEW/'frozen_tables.npz', allow_pickle=False)
    maximum_error, maximum_bound, count = 0., 0., 0
    gamma = 16*2.**-53/(1-16*2.**-53)
    for variant, seed, arm in itertools.product(VARIANTS, SEEDS, ARMS):
        row, archive, key = rows[variant, seed, arm], archives[variant], f'{seed}_{arm}'
        weights, scales = archive[key+'__weights'][:-1], archive[key+'__scale']
        a = (weights.astype(float)/scales.astype(float)).reshape(8, 3)
        require(np.isclose(np.linalg.norm(a), row['raw_feature_head_norm'], rtol=3e-15, atol=1e-14), 'raw coordinate norm')
        exact_max = Fraction(int(row['exact_zero_sum_global_gain'][0]), int(row['exact_zero_sum_global_gain'][1]))
        for dt in CLOCKS:
            c = tables[f'{arm}:{dt}__attr__features'].astype(float)
            h = np.einsum('sj,ij->is', c, a, optimize=False)
            lower, upper = h.min(1), h.max(1)
            gains, midpoint = (upper-lower)/2, (upper+lower)/2
            unrestricted = np.maximum(abs(lower), abs(upper))
            # Three products, one quotient and reductions; gamma16 covers the
            # FP64 reference and rounding of stored displayed exact gains.
            bound = gamma*np.einsum('sj,ij->is', abs(c), abs(a), optimize=False).max(1)
            for measured, recorded in ((gains, row['per_cell_zero_sum_l1_gains']),
                                       (midpoint, row['per_cell_midpoints']),
                                       (unrestricted, row['per_cell_unrestricted_l1_gains'])):
                error = abs(measured-np.asarray(recorded))
                require(np.all(error <= bound), 'independent composite outside FP64 envelope')
                maximum_error, maximum_bound = max(maximum_error, float(error.max())), max(maximum_bound, float(bound.max()))
            require(abs(float(exact_max)-gains.max()) <= bound.max(), 'global sharp gain')
            witness = row['sharp_witness']
            i, lo, hi = witness['cell'], witness['minus_state'], witness['plus_state']
            exact_difference = sum(((Fraction(float(c[hi, j]))-Fraction(float(c[lo, j]))) * Fraction(float(weights[3*i+j]))/Fraction(float(scales[3*i+j])) for j in range(3)), Fraction(0))
            require(exact_difference == 2*exact_max, 'exact zero-sum Dirac witness')
            require(witness['total_l1'] == 2 and witness['output_difference'] == float(exact_difference), 'witness record')
            if arm == 'tanh':
                require(row['probability_total_l1_gain'] is None and row['state_semantics'] == 'unconstrained_signed_tanh', 'tanh has no probability metric claim')
                require(row['hypothetical_zero_sum_total_l1_gain'] == float(exact_max), 'hypothetical tanh value')
            else:
                require(row['probability_total_l1_gain'] == float(exact_max) and row['hypothetical_zero_sum_total_l1_gain'] is None, 'probability gain semantics')
                require(len(c) == 26+round(.05/dt) and np.all(c[26:] == c[26]), 'age aggregation semantics')
            require(abs(row['unrestricted_total_l1_gain']-unrestricted.max()) <= bound.max(), 'general signed-state L1 gain')
            require(np.allclose(np.einsum('sj,ij->is', c*8, a/8, optimize=False), h, rtol=0, atol=0), 'rescaling keeps composite unchanged')
            count += 1
    require(count == 432 and result['probability_head_clock_compositions'] == 384, 'complete independent composition count')
    summary = {(r['variant'], r['arm']): r for r in result['summary']}
    require(len(summary) == len(result['summary']) == 18, 'summary coverage')
    for variant, arm in itertools.product(VARIANTS, ARMS):
        selected = [rows[variant, seed, arm] for seed in SEEDS]
        for field in ('raw_feature_head_norm', 'probability_total_l1_gain', 'unrestricted_total_l1_gain'):
            numbers = [r[field] for r in selected]
            expected = None if numbers[0] is None else [float(min(numbers)), float(np.median(numbers)), float(max(numbers))]
            require(summary[variant, arm][field+'_min_median_max'] == expected, 'summary replay')
    report = {'passed': True, 'measurement_sha256': sha(measurement), 'verifier_sha256': sha(Path(__file__)),
              'independent_compositions': count, 'probability_compositions': 384,
              'maximum_absolute_reference_error': maximum_error, 'maximum_fp64_envelope': maximum_bound,
              'exact_global_witnesses_checked': count, 'training_or_task_population_access': False,
              'tanh_separated_from_probability_laws': True}
    output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--measurement', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    main(args.measurement, args.output)
