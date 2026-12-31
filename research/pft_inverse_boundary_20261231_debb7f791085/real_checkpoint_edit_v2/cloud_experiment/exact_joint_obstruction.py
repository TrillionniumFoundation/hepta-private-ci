"""Exact necessary-budget comparison for the declared anchored real suffix.

Integer/rational arithmetic verifies the bound after selecting a pair from
an earlier float64 diagnostic. This is not a theorem about all FP32 LoRA
executions or about editing the complete model.
"""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np


def rational(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError('Finite stored numbers required')
    return Fraction.from_float(value)


def record(value):
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator),
            'approximation': float(value)}


def sqrt_upper(squared, denominator=1 << 40):
    """Smallest m/denominator whose square is at least squared, exactly."""
    if squared < 0 or denominator < 1:
        raise ValueError('Nonnegative squared norm and positive denominator required')
    numerator = squared.numerator*denominator*denominator
    divisor = squared.denominator
    m = math.isqrt(numerator//divisor)
    if m*m*divisor < numerator:
        m += 1
    upper = Fraction(m, denominator)
    assert upper*upper >= squared
    assert m == 0 or Fraction(m-1, denominator)**2 < squared
    return upper


def vector_norm_upper(values):
    values = list(values)
    squared = sum((value*value for value in values), Fraction(0))
    return sqrt_upper(squared)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extraction', required=True)
    parser.add_argument('--pair-selection', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    root, output = Path(args.extraction), Path(args.output)
    if output.exists():
        raise ValueError('Use a fresh evidence output path')
    terminal_raw = (root/'terminal.private.json').read_bytes()
    terminal = json.loads(terminal_raw)
    assert terminal['status'] == 'COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION'
    identities = {}
    for item in terminal['artifacts']:
        raw = (root/item['name']).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        assert len(raw) == item['bytes'] and digest == item['sha256']
        identities[item['name']] = digest
    selection_raw = Path(args.pair_selection).read_bytes()
    selection = json.loads(selection_raw)
    heads = np.load(root/'head_weights.private.npz', allow_pickle=False)
    reports = {}
    for parent in ('configured_parent', 'latest_retained'):
        pair = max(selection[parent], key=lambda row:
            row['required_increase']-row['budget_envelope']['upper'])
        i, y, k = (pair[key] for key in ('construction_index', 'correct_choice', 'rival_choice'))
        prefix = parent+'__'
        data = np.load(root/(parent+'.features.private.npz'), allow_pickle=False)
        assert i in range(32) and y in range(7) and k in range(7) and y != k
        assert int(data['training_labels'][i]) == y
        uy, uk = [list(map(rational, data['training_scorer1_input'][i, j])) for j in (y, k)]
        hy, hk = [list(map(rational, data['training_features'][i, j])) for j in (y, k)]
        factor = rational(heads[prefix+'scorer3_B'][0, 0])
        w = [rational(heads['base_scorer3_weight'][0, j])+
             factor*rational(heads[prefix+'scorer3_A'][0, j]) for j in range(4)]
        norms = list(map(rational, heads[prefix+'parent_layer_base_squared']))
        layer_coefficient, global_coefficient = rational(.005), rational(.0025)
        squared_caps = [layer_coefficient**2*norms[0],
                        layer_coefficient**2*norms[1],
                        global_coefficient**2*sum(norms, Fraction(0))]
        r1 = sqrt_upper(squared_caps[0], 100)
        r3 = sqrt_upper(squared_caps[1], 10000)
        radius = sqrt_upper(squared_caps[2], 100)
        alpha, beta = min(r1, radius), min(r3, radius)
        assert all(cap*cap >= squared for cap, squared in zip((r1, r3, radius), squared_caps))
        s = vector_norm_upper(uy)+vector_norm_upper(uk)
        d = vector_norm_upper(a-b for a, b in zip(hy, hk))
        wnorm = vector_norm_upper(w)
        lipschitz = Fraction(113, 100)
        first = lipschitz*wnorm*s*alpha
        last = d*beta
        cross = lipschitz*s*alpha*beta
        upper = first+last+cross
        actual_margin = rational(data['training_logits'][i, y])-rational(data['training_logits'][i, k])
        required = rational(.01-1e-5)-actual_margin
        gap = required-upper
        reports[parent] = {
            'construction_index': i, 'correct_choice': y, 'rival_choice': k,
            'target_margin': record(rational(.01-1e-5)),
            'actual_parent_margin': record(actual_margin),
            'required_increase': record(required),
            'enlarged_exact_radii': {'first_layer': record(r1), 'final_row': record(r3), 'joint': record(radius)},
            'radii_enclose_reference_real_budget': True,
            'upper_terms': {'first_layer': record(first), 'final_row': record(last), 'coupling': record(cross)},
            'exact_upper': record(upper), 'exact_positive_gap': record(gap),
            'strict_inequality_verified_by_integers': gap > 0,
            'real_suffix_target_excluded_within_declared_enlarged_budget': gap > 0,
            'full_fp32_program_excluded': False,
        }
        data.close()
    heads.close()
    result = {'schema': 'pft.exact-joint-real-suffix-obstruction.v1',
        'status': 'EXACT_RATIONAL_COMPARISON_COMPLETE', 'parents': reports,
        'feature_extraction_identity': hashlib.sha256(terminal_raw).hexdigest(),
        'input_sha256': identities,
        'pair_selection_sha256': hashlib.sha256(selection_raw).hexdigest(),
        'pair_selection_role': 'select only; exact comparison independently recomputes all stored values',
        'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'scope': 'anchored real GELU; four first-layer rows and one final row; fixed encoder and biases',
        'rational_gelu_lipschitz_upper': record(Fraction(113, 100)),
        'norm_upper_denominator': 1 << 40,
        'no_svd_rank_threshold_or_optimizer_used': True,
        'independent_evaluation_qualified': False,
        'production_adopted': False,
        'cost': {'wall_seconds': time.perf_counter()-started_wall,
                 'cpu_seconds': time.process_time()-started_cpu,
                 'scope': 'input hashing, exact comparison and report construction before serialization; excludes imports',
                 'model_loads': 0, 'model_forwards': 0}}
    output.write_text(json.dumps(result, indent=2, allow_nan=False))
    print(json.dumps({'status': result['status'], 'cost': result['cost'], 'parents': {
        parent: {'required': row['required_increase']['approximation'],
                 'upper': row['exact_upper']['approximation'],
                 'positive_gap': row['exact_positive_gap']['approximation'],
                 'exact_inequality': row['strict_inequality_verified_by_integers']}
        for parent, row in reports.items()}}, allow_nan=False))


if __name__ == '__main__':
    main()
