"""Read one existing exact witness; derive joint bounds without model evaluation."""
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import joint_radius as jr

EXPECTED = 'ff2aeaea248a7fdd30576efd758d1d82f6da72749cab97eb7a54d3e9d3dd1f80'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frac(obj):
    if set(obj) != {'n', 'd'} or any(type(v) is not str for v in obj.values()):
        raise ValueError('exact numerator/denominator strings required')
    n, d = int(obj['n']), int(obj['d'])
    if str(n) != obj['n'] or str(d) != obj['d'] or d <= 0:
        raise ValueError('noncanonical fraction representation')
    return F(n, d)


def logarithm_ratio_bounds(x, terms=160):
    x = F(x)
    low = 2*sum((x**(2*k+1)/(2*k+1) for k in range(terms)), F(0))
    return low, low+2*x**(2*terms+1)/((2*terms+1)*(1-x*x))


def main():
    started = time.perf_counter()
    witness_path, out = map(Path, sys.argv[1:3])
    public_path = out.with_name('JOINT_RADIUS_RESULTS.json')
    if out == public_path or out.exists() or public_path.exists():
        raise ValueError('distinct fresh private and public output paths required')
    root = Path(__file__).parent
    if Path(jr.__file__).resolve() != (root/'joint_radius.py').resolve():
        raise ValueError('unexpected mathematical module path')
    before = {n: sha(root/n) for n in ['joint_radius.py', 'run_joint_radius.py', 'JOINT_RADIUS_THEORY_ZH.md']}
    if sha(witness_path) != EXPECTED:
        raise ValueError('existing witness identity mismatch')
    w = json.loads(witness_path.read_text())
    intervals = {name: [frac(v) for v in pair] for name, pair in w['norm_intervals'].items()}
    for name, pair in intervals.items():
        value = frac(w['norm_squared'][name])
        if not 0 <= pair[0] <= pair[1] or not pair[0]**2 <= value <= pair[1]**2:
            raise ValueError('original norm enclosure failed: '+name)
    lip = frac(w['chosen_slope_upper'])
    if lip != F(113, 100) or frac(w['gelu_global_slope_upper_proof']) >= lip:
        raise ValueError('original slope bound mismatch')
    log2, log3 = logarithm_ratio_bounds(F(1, 3)), logarithm_ratio_bounds(F(1, 2))
    logs = {'log9': [2*x for x in log3], 'log54': [log2[i]+3*log3[i] for i in range(2)]}
    for name, bounds in logs.items():
        if bounds != [frac(v) for v in w['radii'][name]['margin_interval']]:
            raise ValueError('original logarithm interval mismatch')
    fixed = [intervals[n][1] for n in ['head', 'body_frobenius', 'feature_difference', 'body_feature_difference']]
    margins = {name: pair[0] for name, pair in logs.items()}
    margins['argmax_acceptance_1_over_1024'] = F(1, 1024)
    grid = [F(0), F(1, 100), F(1, 20), F(1, 10), F(1, 2), F(1), F(2), F(4)]
    results, tradeoff, public = {}, {}, {}
    for name, margin in margins.items():
        result = jr.joint_bounds(*fixed, margin, lip)
        results[name] = result
        tradeoff[name] = [{'head_relative_upper': x,
                          'body_relative_necessary_lower': jr.conditional_body_relative_lower(x, *fixed, margin, lip)} for x in grid]
        public[name] = {key: jr.decimal_interval(value) for key, value in result.items() if isinstance(value, F)}
    unchanged = sha(witness_path) == EXPECTED and before == {n: sha(root/n) for n in before}
    if not unchanged:
        raise ValueError('witness/source changed during the computation')
    record = {'schema': 'hepta.joint_radius.bound_result.v1', 'source_sha256': before,
              'input_witness_sha256': EXPECTED, 'original_norm_enclosures_reverified': True,
              'original_logarithm_intervals_recomputed_exactly': True,
              'input_and_source_unchanged': True, 'bounds_decimal_enclosures': public,
              'exact_rational_bounds': jr.record(results), 'conditional_tradeoff': jr.record(tradeoff),
              'scope': 'Known exact stored-real GELU graph; arbitrary full head/body and shared biases, fixed captured H1. Not native-floating, encoder, existence, optimality or quality proof.',
              'new_pair_selection': False, 'new_model_input_reads': 0, 'model_forwards': 0,
              'new_gelu_evaluations': 0, 'candidate_generations': 0,
              'wall_seconds': time.perf_counter()-started}
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(record, stream, indent=2)
        stream.write('\n')
    public_record = {k: v for k, v in record.items() if k not in ['exact_rational_bounds', 'conditional_tradeoff']}
    public_record['conditional_tradeoff'] = {name: [
        {'head_relative_upper': str(row['head_relative_upper']),
         'body_relative_necessary_lower_interval': jr.decimal_interval(row['body_relative_necessary_lower'])}
        for row in rows] for name, rows in tradeoff.items()}
    public_record['private_witness_sha256'] = sha(out)
    with public_path.open('x') as stream:
        json.dump(public_record, stream, indent=2)
        stream.write('\n')
    print(json.dumps({'public_sha256': sha(public_path), 'private_sha256': sha(out),
                      'bounds': public, 'wall_seconds': record['wall_seconds']}))


if __name__ == '__main__':
    main()
