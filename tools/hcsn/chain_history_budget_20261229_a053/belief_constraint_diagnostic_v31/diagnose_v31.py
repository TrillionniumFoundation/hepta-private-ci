"""Finite exact diagnostic of retained duals; no solver, model, or observer calls."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import gzip
import hashlib
import io
import json
import math
import os
import time
import zipfile
import numpy as np

ROOT = Path(__file__).resolve().parent
V30 = ROOT.parent / 'belief_margin_probe_v30'
COLUMNS = ('clock_gate', 'majority', 'last')


def q(x):
    assert math.isfinite(float(x))
    return Fraction.from_float(float(x))


def outward(value, direction):
    x = float(value)
    if direction < 0 and q(x) > value:
        return math.nextafter(x, -math.inf)
    if direction > 0 and q(x) < value:
        return math.nextafter(x, math.inf)
    return x


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    clock = time.monotonic_ns()
    plan = json.loads((ROOT / 'RUN_PLAN_V31.json').read_bytes())
    observed = {}
    for row in plan['inputs']:
        path = (ROOT / row['path']).resolve()
        raw = path.read_bytes()
        assert pin(raw) == row['pin']
        observed[str(path)] = row['pin']
    assert len(observed) == len(plan['inputs'])
    required = [V30 / 'actual-v30-v1/INDEPENDENT_VERIFICATION_V30.json',
                V30 / 'actual-v30-v1/science/RESULTS.json',
                V30 / 'inputs/TASK_EDIT_RESULTS.zip']
    assert all(str(path) in observed for path in required)
    checked = json.loads((V30 / 'actual-v30-v1/INDEPENDENT_VERIFICATION_V30.json').read_bytes())
    assert checked['verification_pass'] is True
    for path in required[1:]:
        assert observed[str(path)] == checked['read_original_pins'][str(path)]
    stored = json.loads((V30 / 'actual-v30-v1/science/RESULTS.json').read_bytes())
    with zipfile.ZipFile(V30 / 'inputs/TASK_EDIT_RESULTS.zip') as archive:
        train = archive.read('results/TRAIN_EPISODES.jsonl.gz')
    rows = [json.loads(line) for line in gzip.decompress(train).splitlines()]
    assert len(rows) == 384 and all(row['split'] == 'train' for row in rows)
    assert len({row['row_id'] for row in rows}) == 384
    results = {}
    for name in ('hcsn', 'ewma'):
        source = stored['probes'][name]
        indices, signs = source['row_indices'], source['signs']
        factors = source['exact_original_margin_dual']
        normalization = Fraction(factors['normalization_exact'])
        multipliers = [q(v) / normalization for v in factors['raw_nonnegative_multipliers']]
        assert len(multipliers) == len(indices) == len(signs) == 354
        assert all(v >= 0 for v in multipliers)
        assert len(set(indices)) == 354 and all(type(i) is int and 0 <= i < 384 for i in indices)
        assert all(s in (-1, 1) for s in signs)
        assert all(len(row['features'][name]) == 24 for row in rows)
        x = [[q(v) for v in row['features'][name]] + [q(row['scores']['unknown_bayes'])] for row in rows]
        a = [[sgn * value for value in x[index]] for index, sgn in zip(indices, signs)]
        prior = [q(v) for v in source['effective_prior']]
        scales = [q(v) for v in source['scale']]
        assert len(prior) == len(scales) == 25 and all(s > 0 for s in scales)
        assert len(source['required_margins']) == 354
        rhs = [q(mu) - sum(v * w for v, w in zip(arow, prior))
               for mu, arow in zip(source['required_margins'], a)]
        assert all(abs(sum(a[i][j] * multipliers[i] for i in range(354))) <= scales[j] for j in range(25))
        bound = sum(value * r for value, r in zip(multipliers, rhs))
        assert bound == Fraction(factors['lower_bound_exact']) and bound > 4
        support = []
        for i, value in enumerate(multipliers):
            if value:
                row = rows[indices[i]]
                role = ('repair' if row['kind'] == 'static' and row['seed'] in (12010000,12010004,12010007,12010010)
                        else 'protected')
                support.append({'constraint_index': i, 'row_index': indices[i], 'row_id': row['row_id'],
                                'kind': row['kind'], 'seed': row['seed'], 'label': row['label'], 'role': role,
                                'normalized_multiplier_exact': str(value),
                                'rhs_contribution_exact': str(value * rhs[i])})
        assert sum(Fraction(row['rhs_contribution_exact']) for row in support) == bound
        columns = {}
        ratios = {}
        for column in COLUMNS + ('unknown_bayes',):
            values = np.array([row['scores'][column] for row in rows], dtype=np.float64)
            assert np.isfinite(values).all()
            scale = math.sqrt(max(float(np.mean(values * values)), 1e-12))
            projection = sum(lam * sgn * q(values[index]) for lam, sgn, index in zip(multipliers, signs, indices))
            ratio = abs(projection) / q(scale)
            factor = max(Fraction(1), ratio)
            lower = bound / factor
            ratios[column] = ratio
            columns[column] = {'train_scale_F64': scale, 'dual_projection_exact': str(projection),
                               'normalized_projection_exact': str(ratio), 'normalized_projection_rounded_up': outward(ratio, 1),
                               'rescaled_lower_bound_exact': str(lower), 'lower_bound_rounded_down': outward(lower, -1),
                               'original_dual_still_excludes_budget_four': lower > 4,
                               'feasibility_proven': False}
        assert ratios['unknown_bayes'] <= 1 and q(columns['unknown_bayes']['train_scale_F64']) == scales[-1]
        factor = max([Fraction(1)] + [ratios[column] for column in COLUMNS])
        all_lower = bound / factor
        results[name] = {'old_lower_bound_exact': str(bound), 'minimum_projection_to_escape_this_bound_exact': str(bound/4),
                         'support': support, 'support_count': len(support),
                         'support_roles': dict(Counter(row['role'] for row in support)),
                         'support_kinds': dict(Counter(row['kind'] for row in support)),
                         'support_alone_excludes_budget_four': True,
                         'support_is_minimal_or_unique': False, 'columns': columns,
                         'all_three_new_columns': {'rescaled_lower_bound_exact': str(all_lower),
                                                  'lower_bound_rounded_down': outward(all_lower, -1),
                                                  'original_dual_still_excludes_budget_four': all_lower > 4,
                                                  'feasibility_proven': False},
                         'duplicate_belief_control': True}
    assert all(pin(Path(path).read_bytes()) == expected for path, expected in observed.items())
    report = {'schema': 'a053.retained-dual-feature-screen.v31', 'results': results,
              'diagnostic_seconds': (time.monotonic_ns()-clock)/1e9,
              'fixed_columns': list(COLUMNS), 'train_rows': 384,
              'new_LP_calls': 0, 'new_model_calls': 0, 'new_bayes_replays': 0,
              'new_seeds': 0, 'calibration_or_heldout_decoded': False,
              'all_inputs_unchanged': True, 'input_pins': observed,
              'causal_scope': 'reviewed original source dependencies; no observer replay or ordinary deployment qualification'}
    with (ROOT / 'RESULTS_V31.json').open('x') as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write('\n'); f.flush(); os.fsync(f.fileno())
    print(json.dumps({'success': True, 'new_LP_calls': 0, 'new_model_calls': 0,
          'seconds': report['diagnostic_seconds'],
          'support_counts': {k:v['support_count'] for k,v in results.items()},
          'all_three_lower': {k:v['all_three_new_columns']['lower_bound_rounded_down'] for k,v in results.items()}}), flush=True)


if __name__ == '__main__':
    main()
