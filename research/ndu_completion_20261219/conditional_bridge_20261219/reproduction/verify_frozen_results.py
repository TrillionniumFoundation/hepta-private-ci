"""Independent dense-state DP and score aggregation for immutable bridge results."""
import argparse
import csv
from datetime import datetime
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import time
from zoneinfo import ZoneInfo
import numpy as np


def load(path):
    return json.loads(path.read_text())


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def distance(a, b):
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j-1] + 1, previous[j-1] + (x != y)))
        previous = current
    return previous[-1]


def independent_dp(prob, mask, reference):
    """Global context indices, shared scaling; no bridge topology/partition code."""
    alphabet = ''.join(chr(i) for i in range(32, 127) if i != 95)
    k, s = len(alphabet), len(alphabet) + 1
    mass, risk, first = np.zeros(s*s), np.zeros(s*s), np.zeros(s*s)
    mass[-1] = risk[-1] = 1.0
    log_z, log_reference, context, holes = 0.0, 0.0, s*s-1, mask.count('_')
    for character, target in zip(mask, reference):
        target_id = alphabet.index(target)
        allowed = np.array([i for i, c in enumerate(alphabet) if c != ' '] if character == '_'
                           else [alphabet.index(character)], dtype=np.int64)
        active = np.flatnonzero(mass)
        weights = prob[active[:, None], allowed[None, :]]
        destination = ((active % s)[:, None] * s + allowed[None, :]).ravel()
        reward = (allowed == target_id).astype(float) / holes if character == '_' else np.zeros(len(allowed))
        following = np.bincount(destination, (mass[active, None] * weights).ravel(), minlength=s*s)
        following_risk = np.bincount(destination, (risk[active, None] * weights * np.exp(-2 * reward)).ravel(), minlength=s*s)
        following_first = np.bincount(destination, ((first[active, None] + mass[active, None] * reward) * weights).ravel(), minlength=s*s)
        scale = float(following.sum())
        check(scale > 0, 'independent DP lost mass')
        mass, risk, first = following/scale, following_risk/scale, following_first/scale
        log_z += math.log(scale)
        log_reference += math.log(prob[context, target_id])
        context = (context % s) * s + target_id
    return {'log_z_valid': log_z, 'log_risk_ratio': math.log(float(risk.sum())),
            'expected_missing_accuracy': float(first.sum()),
            'conditional_reference_probability': math.exp(log_reference-log_z)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument('--target-dir', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    check(not args.out.exists(), 'new verification destination required')
    base = args.base.resolve()
    output, root = base / 'scores_20261219', base.parents[2]
    run = base / 'run'
    started, wall, cpu = datetime.now(ZoneInfo('America/New_York')).isoformat(), time.perf_counter(), time.process_time()
    fixed = load(run / 'FIXED_BEFORE_SCORING.json')
    for artifact in fixed['artifacts']:
        path = run / artifact['path']
        check(path.stat().st_size == artifact['bytes'] and sha(path) == artifact['sha256'], 'immutable artifact changed')
    summary = load(output / 'SUMMARY.json')
    check(sha(base/'score_bridge.py') == summary['identities']['scorer']['sha256'], 'scorer source changed')
    selection_path = root/'research/ndu_completion_20261219/generative_controller/new_cohort/runtime_v2/selection/SELECTION_MANIFEST.json'
    check(sha(selection_path) == summary['identities']['selection']['sha256'], 'selection changed')
    selection = load(selection_path)
    target_root = args.target_dir or base / 'reproduction/scoring_only'
    targets = {}
    for split in ('train', 'calibration', 'sealed_test'):
        path = target_root / ('TARGETS_' + split + '.json')
        frozen = next(a for a in selection['artifacts'] if a['name'] == 'scoring_only/' + path.name)
        check(sha(path) == frozen['sha256'] and path.stat().st_size == frozen['bytes'], 'target changed')
        targets.update({(split, row['packet_index']): row for row in load(path)['packets']})
    inputs = {(split, row['packet_index']): row['damaged_text'] for split, rows in load(run/'INPUTS.json').items() for row in rows}
    with (output/'ACTUAL_OUTPUT_METRICS.csv').open() as stream:
        actual = list(csv.DictReader(stream))
    raw = load(run/'OUTPUTS.json')['rows']
    check(len(actual) == len(raw) == 2016, 'actual outputs incomplete')
    for row, original in zip(actual, raw):
        key = row['split'], int(row['packet_index'])
        text, mask, reference = original['text'], inputs[key], targets[key]['target_text']
        check(row['text'] == text and row['arm'] == original['arm'] and row['mode'] == original['mode'], 'CSV output binding differs')
        holes = [i for i, char in enumerate(mask) if char == '_']
        correct = sum(i < len(text) and text[i] == reference[i] for i in holes)
        value = Fraction(correct, len(holes))
        check(Fraction(row['missing_accuracy']) == value, 'missing accuracy differs')
        edit = Fraction(1) - Fraction(distance(text.encode(), reference.encode()), max(1, len(text.encode()), len(reference.encode())))
        check(Fraction(row['byte_edit_quality']) == edit, 'byte edit differs')
        check((row['exact_caption'] == 'True') == (text == reference), 'whole caption differs')
        check(row['constraint_valid'] == 'True' and len(text) == len(mask) and all(
            32 <= ord(x) <= 126 and x != '_' and (x != ' ' if c == '_' else x == c) for x, c in zip(text, mask)), 'constraint differs')
    aggregate_checks = 0
    for group in summary['actual_groups']:
        rows = [r for r in actual if r['arm'] == group['arm'] and r['split'] == group['split'] and r['mode'] == group['mode']
                and (group['participant_id'] == 'all' or r['participant_id'] == group['participant_id'])
                and (group['base_seed'] == 'all_draws' or int(r['base_seed']) == group['base_seed'])]
        check(len(rows) == group['output_draws'], 'actual group count differs')
        for name, source in (('mean_missing_accuracy', 'missing_accuracy'), ('mean_byte_edit_quality', 'byte_edit_quality')):
            check(Fraction(group[name]) == sum(Fraction(r[source]) for r in rows)/len(rows), 'actual aggregate differs')
        with localcontext() as ctx:
            ctx.prec = 80
            rewards = [Fraction(r['missing_accuracy']) for r in rows]
            ratio = sum((-2 * Decimal(r.numerator)/Decimal(r.denominator)).exp() for r in rewards)/len(rewards)
            ce = float(-ratio.ln()/2)
        check(abs(ce-group['empirical_ce_missing_rho_2']) < 2e-14, 'high precision actual CE differs')
        aggregate_checks += 1
    with (output/'EXACT_CONDITIONAL_CONTEXTS.csv').open() as stream:
        exact = list(csv.DictReader(stream))
    probs = {}
    for arm in ('initial', 'conditional_nll', 'ndu'):
        with np.load(run/'models'/f'{arm}.npz', allow_pickle=False) as checkpoint:
            values = checkpoint['logits']
        exponent = np.exp(values - np.max(values, axis=1, keepdims=True))
        probs[arm] = exponent/np.sum(exponent, axis=1, keepdims=True)
    maximum = {name: 0.0 for name in ('log_z_valid', 'log_risk_ratio', 'expected_missing_accuracy', 'conditional_reference_probability')}
    for row in exact:
        key = row['split'], int(row['packet_index'])
        independent = independent_dp(probs[row['arm']], inputs[key], targets[key]['target_text'])
        for name, observed in independent.items():
            error = abs(observed-float(row[name]))
            check(error < 5e-12, 'independent DP differs: ' + name)
            maximum[name] = max(maximum[name], error)
    for group in summary['exact_groups']:
        rows = [r for r in exact if r['arm'] == group['arm'] and r['split'] == group['split']
                and (group['participant_id'] == 'all' or r['participant_id'] == group['participant_id'])]
        check(len(rows) == group['contexts'], 'exact group count differs')
        with localcontext() as ctx:
            ctx.prec = 80
            ratio = sum(Decimal(r['log_risk_ratio']).exp() for r in rows)/len(rows)
            ce = float(-ratio.ln()/2)
        check(abs(ce-group['conditional_ce_rho_2']) < 2e-14, 'high precision exact CE differs')
        check(abs(math.fsum(float(r['expected_missing_accuracy']) for r in rows)/len(rows)-group['expected_missing_accuracy']) < 2e-14, 'exact first moment aggregate differs')
    result = {'passed': True, 'started_at': started, 'finished_at': datetime.now(ZoneInfo('America/New_York')).isoformat(),
              'source_sha256': sha(Path(__file__)), 'input_summary_sha256': sha(output/'SUMMARY.json'),
              'actual_outputs_checked': len(actual), 'independent_edit_distance_algorithm': 'two-row DP',
              'actual_groups_checked': aggregate_checks, 'exact_groups_checked': len(summary['exact_groups']),
              'high_precision_aggregation_digits': 80, 'independent_dense_context_dp_checks': len(exact),
              'maximum_absolute_dp_errors': maximum, 'wall_seconds': time.perf_counter()-wall,
              'cpu_seconds': time.process_time()-cpu, 'model_or_outputs_modified': False}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as stream:
        stream.write(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
