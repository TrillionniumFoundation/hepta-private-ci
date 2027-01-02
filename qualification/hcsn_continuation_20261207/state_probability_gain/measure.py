"""Exact frozen-table/head composition; no encoder, optimizer or task data reads."""
import argparse
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
NEW, ROOT = HERE.parent, HERE.parents[2]
OLD = ROOT/'qualification/hcsn_rollover_audit_20261206/robustness_results'
REPAIR = NEW/'raw_norm_repair/artifacts'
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


def read(path):
    return json.loads(path.read_text())


def rational(value):
    return Fraction(float(value))


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def table_digest(archive, key):
    tables = {}
    for name in archive.files:
        if name.startswith(key+'__'):
            group, field = name[len(key)+2:].split('__')
            require(group in ('geo', 'attr') and field not in tables, 'table names')
            tables[field] = archive[name]
    digest = hashlib.sha256()
    for name, value in sorted(tables.items()):
        digest.update(name.encode()+str(value.shape).encode()+value.dtype.str.encode()+value.tobytes())
    return digest.hexdigest()


def composite(table, coefficients):
    return [[sum((rational(row[j])*coefficients[3*i+j] for j in range(3)), Fraction(0))
             for row in table] for i in range(8)]


def measures(values):
    low, high = [min(v) for v in values], [max(v) for v in values]
    gains = [(hi-lo)/2 for lo, hi in zip(low, high)]
    midpoint = [(hi+lo)/2 for lo, hi in zip(low, high)]
    unrestricted = [max(abs(lo), abs(hi)) for lo, hi in zip(low, high)]
    return gains, midpoint, unrestricted


def inputs():
    files = [NEW/'frozen_tables.npz', NEW/'TABLES.json', REPAIR/'candidates_cap_1000.npz',
             REPAIR/'CANDIDATES_SEAL.json', OLD/'candidates.npz', OLD/'CANDIDATES_SEAL.json',
             ROOT/'qualification/hcsn_rollover_audit_20261206/operators.py']
    table_seal, prior_seal, cap_seal = read(NEW/'TABLES.json'), read(OLD/'CANDIDATES_SEAL.json'), read(REPAIR/'CANDIDATES_SEAL.json')
    require(sha(files[0]) == table_seal['sha256'], 'frozen table archive')
    require(sha(REPAIR/'candidates_cap_1000.npz') == cap_seal['sha256']['candidates_cap_1000.npz'], 'selected head seal')
    require(sha(OLD/'candidates.npz') == prior_seal['sha256']['candidates.npz'] == cap_seal['parent_input_sha256']['candidates.npz'], 'prior head seal')
    require(table_seal['tables'] == prior_seal['table_sha256'], 'inherited frozen table identities')
    archives = {variant: np.load(path, allow_pickle=False) for variant, path in zip(VARIANTS, (REPAIR/'candidates_cap_1000.npz', OLD/'candidates.npz'))}
    tables = np.load(NEW/'frozen_tables.npz', allow_pickle=False)
    require(set(table_seal['tables']) == {f'{arm}:{dt}' for arm, dt in itertools.product(ARMS, CLOCKS)}, '36 frozen tables')
    for key, expected in table_seal['tables'].items():
        require(table_digest(tables, key) == expected, 'complete table digest '+key)
    return archives, tables, {str(p.relative_to(ROOT)): sha(p) for p in files}


def run(output):
    require(not output.exists(), 'refusing to overwrite measurement')
    archives, tables, source_inputs = inputs()
    rows, demonstrations = [], []
    for variant, seed, arm in itertools.product(VARIANTS, SEEDS, ARMS):
        archive, key = archives[variant], f'{seed}_{arm}'
        weights, scale, center = (archive[key+'__'+n] for n in ('weights', 'scale', 'center'))
        for a, shape in ((weights, (25,)), (scale, (24,)), (center, (24,))):
            require(a.dtype == np.float32 and a.shape == shape and np.isfinite(a).all(), 'head representation')
        require(np.all(scale > 0), 'positive normalization scales')
        coefficients = [rational(w)/rational(s) for w, s in zip(weights[:-1], scale)]
        norm_squared = sum((a*a for a in coefficients), Fraction(0))
        base_values, base_measures = None, None
        for dt in CLOCKS:
            table = tables[f'{arm}:{dt}__attr__features']
            state_size = 28 if arm == 'tanh' else 26+round(.05/dt)
            require(table.shape == (state_size, 3) and table.dtype == np.float32 and np.isfinite(table).all(), 'feature table geometry')
            values = composite(table, coefficients)
            current = measures(values)
            if base_values is None:
                base_values, base_measures = values, current
            else:
                require(current == base_measures, 'four-clock gains differ; expand output schema before reporting')
            if arm != 'tanh':
                require(np.array_equal(table[:26], tables[f'{arm}:0.025__attr__features'][:26]), 'common active observable rows')
                require(np.all(table[26:] == table[26]), 'constant refractory observable')
        gains, midpoints, unrestricted = base_measures
        global_gain = max(gains)
        cell = gains.index(global_gain)
        minimum_index = base_values[cell].index(min(base_values[cell]))
        maximum_index = base_values[cell].index(max(base_values[cell]))
        # Exact Dirac-law difference attains the operator norm on the simplex.
        witness_change = base_values[cell][maximum_index]-base_values[cell][minimum_index]
        require(witness_change/2 == global_gain, 'sharp zero-sum witness')
        table = tables[f'{arm}:0.025__attr__features']
        scaled_table = table*8
        require(scaled_table.dtype == np.float32 and np.isfinite(scaled_table).all(), 'exact power-of-two rescaling')
        require(composite(scaled_table, [a/8 for a in coefficients]) == base_values, 'feature-rescaling invariance')
        shift = [Fraction(1, 8), Fraction(-3, 4), Fraction(2)]
        shifted_values = [[sum(((rational(row[j])+shift[j])*coefficients[3*i+j] for j in range(3)), Fraction(0)) for row in table] for i in range(8)]
        require(measures(shifted_values)[0] == gains, 'constant-observable-shift invariance')
        rows.append({'variant': variant, 'seed': seed, 'arm': arm,
            'state_semantics': 'unconstrained_signed_tanh' if arm == 'tanh' else 'per_cell_probability_law',
            'raw_feature_head_norm': float(np.sqrt(float(norm_squared))),
            'per_cell_zero_sum_l1_gains': [float(v) for v in gains],
            'per_cell_midpoints': [float(v) for v in midpoints],
            'per_cell_unrestricted_l1_gains': [float(v) for v in unrestricted],
            'probability_total_l1_gain': None if arm == 'tanh' else float(global_gain),
            'hypothetical_zero_sum_total_l1_gain': float(global_gain) if arm == 'tanh' else None,
            'unrestricted_total_l1_gain': float(max(unrestricted)),
            'exact_zero_sum_global_gain': pair(global_gain),
            'all_four_clock_gains_exactly_equal': True,
            'sharp_witness': {'cell': cell, 'minus_state': minimum_index, 'plus_state': maximum_index,
                              'total_l1': 2, 'output_difference': float(witness_change)},
            'rescaling_by_8_and_constant_shift_verified_exactly': True})
        if seed == SEEDS[0] and arm == 'hcsn':
            demonstrations.append({'variant': variant, 'seed': seed, 'arm': arm, 'feature_scale': 8,
                'raw_norm_before': float(np.sqrt(float(norm_squared))),
                'raw_norm_after': float(np.sqrt(float(norm_squared/64))),
                'raw_norm_squared_ratio_exact': ['1', '64'],
                'composite_table_unchanged_exactly': True, 'gain_before_and_after': float(global_gain)})
    summary = []
    for variant, arm in itertools.product(VARIANTS, ARMS):
        selected = [r for r in rows if r['variant'] == variant and r['arm'] == arm]
        item = {'variant': variant, 'arm': arm, 'seeds': 6}
        for field in ('raw_feature_head_norm', 'probability_total_l1_gain', 'unrestricted_total_l1_gain'):
            numbers = [r[field] for r in selected]
            item[field+'_min_median_max'] = None if numbers[0] is None else [float(min(numbers)), float(np.median(numbers)), float(max(numbers))]
        summary.append(item)
    result = {'schema': 1, 'source_sha256': {n: sha(HERE/n) for n in ('measure.py', 'verify.py', 'PROOF.md')},
        'input_sha256': source_inputs, 'no_training_or_task_population_access': True,
        'arithmetic': 'Exact rational composition of stored FP32 features, head weights and normalization scales; JSON displays nearest Python float values plus exact global fractions.',
        'clocks': CLOCKS, 'seeds': SEEDS, 'arms': ARMS, 'variants': VARIANTS,
        'state_sizes_per_cell': {'probability': [28, 30, 34, 42], 'tanh': [28, 28, 28, 28]},
        'head_count': 108, 'head_clock_compositions': 432, 'probability_head_clock_compositions': 384,
        'metric': 'sum_i ||delta p_i||_1; each probability-cell perturbation sums to zero; not the average over cells',
        'scope': 'Instantaneous mathematical head sensitivity to a supplied law difference. No input, trajectory, time-discretization or FP32 arithmetic robustness claim. Tanh probability gain is undefined.',
        'rows': rows, 'summary': summary, 'rescaling_demonstrations': demonstrations}
    output.write_text(json.dumps(result, separators=(',', ':'), allow_nan=False)+'\n')
    print(json.dumps({'output': str(output), 'sha256': sha(output), 'heads': 108, 'compositions': 432,
                      'rescaling_demonstrations': demonstrations}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    run(parser.parse_args().output)
