"""Independent verification of saved full256 anchors. No imported experiment code."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import io
import json
import math
import os
import resource
import signal
import struct
import sys
import time
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = Path('/workspace/scratch/3b67c274e91c')
RUN = Path('/tmp/hepta-wsp-3b67-act-full256-v1')
DATA = RUN / 'collected/results_v1'
PRIME = 65521


def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}


def q(x):
    assert isinstance(x, dict) and set(x) == {'numerator', 'denominator'}
    a, b = int(x['numerator']), int(x['denominator'])
    assert b > 0 and math.gcd(a, b) == 1
    return F(a, b)


def qs(xs):
    return [q(x) for x in xs]


def dot(x, y):
    assert len(x) == len(y)
    return sum((a*b for a, b in zip(x, y)), F())


def f32(raw):
    assert len(raw) % 4 == 0
    floats = struct.unpack('<' + str(len(raw)//4) + 'f', raw)
    assert all(math.isfinite(x) for x in floats)
    return [F.from_float(x) for x in floats]


def interval_check(record, squared):
    lo, hi = q(record['lower']), q(record['upper'])
    assert 0 <= lo <= hi and lo*lo <= squared <= hi*hi
    assert hi-lo <= F(1, 2**80)
    return {'lower_display': float(lo), 'upper_display': float(hi)}


def determinant_mod(matrix):
    # A nonzero determinant in this finite field proves a nonzero integer
    # determinant, independently of the original Bareiss/rank implementation.
    assert all(PRIME % k for k in range(2, math.isqrt(PRIME)+1))
    n = len(matrix)
    a = [[x % PRIME for x in row] for row in matrix]
    determinant = 1
    for j in range(n):
        pivot = next((i for i in range(j, n) if a[i][j]), None)
        if pivot is None:
            return 0
        if pivot != j:
            a[j], a[pivot] = a[pivot], a[j]
            determinant = -determinant
        value = a[j][j]
        determinant = determinant * value % PRIME
        inverse = pow(value, -1, PRIME)
        for i in range(j+1, n):
            multiplier = a[i][j] * inverse % PRIME
            for k in range(j+1, n):
                a[i][k] = (a[i][k] - multiplier*a[j][k]) % PRIME
            a[i][j] = 0
    return determinant % PRIME


def main():
    started, cpu = time.monotonic(), time.process_time()
    assert sys.flags.isolated and sys.flags.no_site
    sys.set_int_max_str_digits(100000)
    resource.setrlimit(resource.RLIMIT_AS, (512*2**20, 512*2**20))
    resource.setrlimit(resource.RLIMIT_CPU, (90, 95))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2**20, 2**20))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('bounded audit')))
    signal.alarm(120)
    protocol_raw = (HERE/'PROTOCOL.json').read_bytes()
    protocol = json.loads(protocol_raw)
    assert protocol['source'] == pin(Path(__file__).read_bytes())
    inputs = {}
    for name, record in protocol['inputs'].items():
        raw = Path(record['path']).read_bytes()
        assert pin(raw) == {k: record[k] for k in ['bytes', 'sha256']}, name
        inputs[name] = raw
    result, structure, witnesses, original_protocol, inherited = [json.loads(inputs[k]) for k in
         ['result', 'structure', 'witnesses', 'original_protocol', 'geometry']]
    assert result['status'] == 'completed_exact_anchor_analysis'
    assert result['structure'] == pin(inputs['structure']) == witnesses['structure']
    assert result['witnesses'] == pin(inputs['witnesses'])
    assert result['protocol'] == pin(inputs['original_protocol'])
    assert result['source'] == original_protocol['source_files']['SOURCE.py'] == pin(inputs['original_source'])
    assert structure['NOOP_archive'] == original_protocol['NOOP_archive'] == pin(inputs['NOOP_archive'])
    assert structure['geometry_certificate'] == original_protocol['geometry_certificate'] == pin(inputs['geometry'])
    with zipfile.ZipFile(io.BytesIO(inputs['NOOP_archive'])) as z:
        names = z.namelist()
        assert len(names) == len(set(names)) == 20
        manifest = json.loads(z.read('SOURCE_MANIFEST.json'))['files']
        assert set(names) == set(manifest) | {'SOURCE_MANIFEST.json'}
        members = {k: z.read(k) for k in manifest}
        assert all(pin(members[k]) == v for k, v in manifest.items())
    noop = json.loads(members['results/RESULT.json'])
    assert noop['status'] == 'passed' and noop['all_72_noop_word_equal'] and noop['parameter_words_unchanged']
    assert pin(members['results/RESULT.json']) == original_protocol['NOOP_result']
    arrays = {name: members['results/'+name] for name in noop['artifacts']}
    assert all(pin(arrays[name]) == value for name, value in noop['artifacts'].items())
    hidden, base, old_a, old_b = [f32(arrays[name]) for name in
         ['ACT256.private.f32le', 'BASE_LOGITS.private.f32le', 'CHILD_A.private.f32le', 'CHILD_B.private.f32le']]
    assert len(hidden) == 72*256 and len(base) == 144 and len(old_a) == 64 and len(old_b) == 2
    assert old_b[0] == -old_b[1] != 0 and qs(structure['fixed_B']) == old_b
    features = [hidden[256*i:256*(i+1)] for i in range(72)]
    base_gaps = [base[2*i]-base[2*i+1] for i in range(72)]
    old_v = [(old_b[0]-old_b[1])*x for x in old_a] + [F()]*192
    old_gaps = [c+dot(h, old_v) for c, h in zip(base_gaps, features)]
    assert qs(structure['saved_rounded_base_gaps']) == base_gaps
    assert qs(structure['old_v']) == old_v and qs(structure['inherited_ideal_child_gaps']) == old_gaps
    assert structure['original_F32_array'] == pin(arrays['ACT256.private.f32le'])
    targets = [None]*32 + [x['target'] for x in noop['v2_observations'][32:]]
    assert structure['targets'] == targets and targets[32:].count(0) == targets[32:].count(1) == 20
    temperature = q(inherited['temperature'])
    low = q(inherited['ideal_threshold_interval'][0])
    high = q(inherited['literal_threshold_interval'][1])
    assert q(structure['temperature']) == temperature
    assert q(structure['frozen_threshold_low']) == low and q(structure['frozen_threshold_high']) == high
    scales, rows = qs(structure['row_scales']), structure['primitive_K']
    assert len(scales) == len(rows) == 72
    for h, s, row in zip(features, scales, rows):
        assert s > 0 and len(row) == 256 and all(type(x) is int for x in row)
        assert [s*x for x in row] == h and math.gcd(*row) == 1
    gram = [[sum(a*b for a, b in zip(x, y)) for y in rows] for x in rows]
    assert witnesses['gram']['gram'] == gram
    det = determinant_mod(gram)
    assert det != 0, 'predeclared modulus inconclusive: preserve audit failure without new modulus'
    assert int(witnesses['gram']['determinant']) % PRIME == det
    # Full Gram rank proves all72 rows independent; PRICE32 is a row subset.
    assert result['full256_rank'] == structure['K_rank']['rank'] == 72
    assert structure['K_rank']['independent_rows'] == list(range(72))
    assert result['PRICE_rank'] == structure['PRICE32_rank'] == 32
    assert result['protected_ACT_response_dimension'] == structure['protected_ACT_response_dimension'] == 40
    assert structure['PRICE_null_dimension'] == 224
    zero = [j for j in range(256) if all(h[j] == 0 for h in features)]
    constant = [j for j in range(256) if all(h[j] == features[0][j] for h in features)]
    assert zero == structure['cache_only_zero_columns'] == result['cache_only_zero_columns']
    assert constant == structure['cache_only_constant_columns'] == result['cache_only_constant_columns']
    names = ['raw_only', 'ideal_v2_only', 'raw_and_ideal_v2']
    assert structure['anchor_names'] == names and [x['name'] for x in witnesses['anchors']] == names
    summaries = []
    for index, (name, witness) in enumerate(zip(names, witnesses['anchors'])):
        alpha, delta, new_v = [qs(witness[k]) for k in ['basis_coefficients', 'delta_v', 'new_v']]
        assert len(alpha) == 72 and len(delta) == len(new_v) == 256
        wanted = old_gaps[:]
        for i in range(32, 72):
            if targets[i] == 1 and name in ['raw_only', 'raw_and_ideal_v2']:
                wanted[i] = F(-1)
            if targets[i] == 0 and name in ['ideal_v2_only', 'raw_and_ideal_v2']:
                wanted[i] = high+1
        rhs = [g-old for g, old in zip(wanted, old_gaps)]
        assert qs(structure['exact_anchor_targets'][index]) == wanted
        assert qs(structure['target_deltas'][index]) == rhs
        scaled_rhs = [x/s for x, s in zip(rhs, scales)]
        assert all(dot(gram[i], alpha) == scaled_rhs[i] for i in range(72))
        assert [sum((row[j]*a for row, a in zip(rows, alpha)), F()) for j in range(256)] == delta
        responses = [s*dot(row, delta) for row, s in zip(rows, scales)]
        assert responses == rhs and not any(responses[:32])
        assert qs(witness['all72_residuals']) == [F()]*72 and witness['inconsistent_rows'] == []
        assert new_v == [v+d for v, d in zip(old_v, delta)]
        assert qs(witness['realized_ideal_gaps']) == wanted
        norm2 = dot(delta, delta)
        assert norm2 == dot(alpha, scaled_rhs) == q(witness['delta_v_norm_squared'])
        assert q(witness['ideal_head_increment_Frobenius_squared']) == norm2/2
        frobenius = interval_check(witness['ideal_head_increment_Frobenius'], norm2/2)
        raw = sum(g >= 0 if t == 0 else g < 0 for g, t in zip(wanted[32:], targets[32:]))
        v2 = sum(g >= high if t == 0 else g < low for g, t in zip(wanted[32:], targets[32:]))
        coverage = sum(-10*temperature <= g <= 10*temperature for g in wanted[32:])
        assert raw == witness['goal_checks']['raw_correct'] and v2 == witness['goal_checks']['ideal_v2_inner_correct']
        assert coverage == 40 == witness['goal_checks']['inclusive_ideal_coverage']
        assert name == 'ideal_v2_only' or raw == 40
        assert name == 'raw_only' or v2 == 40
        assert len(witnesses['references']) == len(inherited['cases']) == len(witness['budgets']) == 2
        budgets = []
        for ref, case, reported in zip(witnesses['references'], inherited['cases'], witness['budgets']):
            original = case['reference']
            center = qs(original['real_affine_center_v']) + [F()]*192
            assert qs(ref['center_v']) == center
            squared_reference = q(original['reference_squared'])
            residue = q(original['off_rank_one_residue_squared'])
            radius2 = q(original['exact_layer_radius_squared'])
            assert squared_reference == q(ref['reference_squared']) > 0
            assert residue == q(ref['perpendicular_residue_squared']) >= 0
            assert radius2 == q(ref['old_ideal_layer_radius_squared']) == q(inherited['limit'])**2*squared_reference
            displacement = [v-c for v, c in zip(new_v, center)]
            distance2 = dot(displacement, displacement)/2+residue
            assert distance2 == q(reported['ideal_weight_distance_squared'])
            assert distance2/squared_reference == q(reported['ideal_relative_distance_squared'])
            interval = interval_check(reported['ideal_relative_distance'], distance2/squared_reference)
            assert reported['reference'] == ref['name'] == original['name']
            assert reported['within_old_ideal_layer_ball'] == (distance2 <= radius2) == False
            budgets.append({'reference': original['name'], 'relative_distance_interval_display': interval,
                            'inside_old_ideal_ball': False})
        assert witness['status'] == 'proved_exact_anchor_feasible' and not witness['machine_parameter_candidate']
        summaries.append({'name': name, 'all72_residuals_zero': True, 'all256_row_span_components_equal': True,
                          'all72_Gram_equations_equal': True, 'minimum_norm_for_this_anchor': True,
                          'raw_correct': raw, 'ideal_v2_inner_correct': v2, 'coverage': coverage,
                          'head_increment_Frobenius_display': frobenius, 'reference_budgets': budgets})
    after = {name: pin(Path(record['path']).read_bytes()) for name, record in protocol['inputs'].items()}
    assert all(after[name] == {k: record[k] for k in ['bytes', 'sha256']} for name, record in protocol['inputs'].items())
    out = {'schema': 'hepta-root-independent-full256-audit.v1', 'passed': True,
           'source': protocol['source'], 'protocol': pin(protocol_raw), 'input_pins': after,
           'rank_proof': {'integer_Gram_rebuilt_from_F32': True, 'fixed_prime': PRIME,
                          'determinant_mod_prime': det, 'rank_K': 72, 'rank_PRICE': 32,
                          'protected_ACT_response_dimension': 40},
           'anchors': summaries, 'cache_only_zero_columns_count': len(zero),
           'scope': 'Exact saved affine anchors; no classification minimum, actual F32/norm gate, price forecasting, NDU or new-input claim.',
           'new_model_calls': 0, 'new_solvers': 0, 'new_candidates': 0,
           'original_scientific_code_imported': False, 'inputs_unchanged': True,
           'CPU_seconds': time.process_time()-cpu, 'wall_seconds': time.monotonic()-started,
           'max_RSS_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    with (HERE/'RESULT.json').open('x') as stream:
        stream.write(json.dumps(out, indent=2, ensure_ascii=False, sort_keys=True)+'\n')
    signal.alarm(0)
    print(json.dumps({'passed': True, 'rank': 72, 'anchors': 3, 'CPU_seconds': out['CPU_seconds'],
                      'wall_seconds': out['wall_seconds'], 'result': pin((HERE/'RESULT.json').read_bytes())}))


if __name__ == '__main__':
    main()
