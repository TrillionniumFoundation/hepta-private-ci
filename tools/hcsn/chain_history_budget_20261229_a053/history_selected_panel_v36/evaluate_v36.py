"""One fixed post-CAL heldout readout of the retained V32 fields; no model/solver imports."""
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
import traceback
import zipfile
import numpy as np

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'actual-v36-v1' / 'science'
PLAN = ROOT / 'RUN_PLAN_V36.json'
EXTRAS = ('unknown_bayes', 'clock_gate', 'majority', 'last')
REPRESENTATIONS = ('hcsn',)
SCENARIOS = (('static_iid', 'static'), ('markov_iid', 'markov'), ('forced_iid', 'forced'), ('static_long_shift', 'static'), ('markov_high_hazard', 'markov'), ('double_switch', 'forced'))
LENGTHS = (64, 64, 64, 128, 64, 96)
DECODED_MEMBERS = ['results/HELDOUT_EPISODES.jsonl.gz', 'results/FIELDS.npz']
INPUT_PINS = {'inputs/TASK_EDIT_RESULTS.zip': (1369222, '7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9'), 'inputs/V32_FIELDS.npz': (1942, '715d0f2205d4563596202eb7e10667c95bdd277aba9616e67c0e40e00ea138e0'), 'inputs/V32_RESULTS.json': (254532, '9e0e92e1ccffaac171b0a397759cdc1b0c04e58a81f0090bbc9d34e8346a69b6'), 'inputs/V32_INDEPENDENT_VERIFICATION.json': (7089, 'bcb8612890269757dc4c87bc17c27f084173b48c0aea345bedc0fff2309cd17c'), 'inputs/V34_SELECTION.json': (1270, '4c7b68549d470686cdc6c4c0a9210dd1bace41ddf3206f11a06a8870b3539126'), 'inputs/V34_RESULTS.json': (149183, '74eb302293c8890da8a6c1953a01b98e0a1499bf762bc657b9c84718e64810b1'), 'inputs/V34_INDEPENDENT_VERIFICATION.json': (7654, 'b5e13950ca7c695c713b0ee2451ebc693073f8dcbf6aeeb3a2f905cb44b7a101'), 'inputs/V34_TERMINAL.json': (5994, '7abb321b83bcf5d41a26b4a3cee06e6d14833995cba7a4593b49a196aeabcb59'), 'inputs/V34_VERIFICATION_TERMINAL.json': (3116, 'eb78e3233dd6f11f6938f6c883883919f15fabbe3d080a5913416ce3756cad16')}
FIELD_HASHES = {
    'hcsn': 'e6e645cb60a8d5e6ba899f285800bd3d55cff0a5d60624157c95de4df7ee04b7',
    'ewma': 'f7699996babdb0b1cadb0fcb598599d9ac27933dc418c68241e78b9dc6ea81b4',
}
READ_PINS = {}
STAGE = 'not_started'
COMPLETED_REPRESENTATIONS = []


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(blob):
    return {'bytes': len(blob), 'sha256': hashlib.sha256(blob).hexdigest()}


def read(path, expected=None):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), 'ordinary input: ' + str(path))
    need(path.stat().st_size <= 4 * 1024**2, 'bounded input')
    blob = path.read_bytes()
    value = pin(blob)
    if expected is not None:
        need((value['bytes'], value['sha256']) == expected, 'original complete pin: ' + str(path))
    name = str(path)
    need(name not in READ_PINS or READ_PINS[name] == value, 'input changed between reads')
    READ_PINS[name] = value
    return blob


def retain(name, value):
    blob = (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()
    need(len(blob) <= 4 * 1024**2, 'bounded output')
    with (OUT / name).open('xb') as handle:
        handle.write(blob)
        handle.flush()
        os.fsync(handle.fileno())
    return pin(blob)


def q(value):
    x = float(value)
    need(math.isfinite(x), 'finite stored binary number')
    return Fraction(*x.as_integer_ratio())


def upper(value):
    x = float(value)
    return math.nextafter(x, math.inf) if q(x) < value else x


def numeric_array(value, shape):
    result = np.asarray(value, dtype=np.float64)
    need(result.shape == shape and np.isfinite(result).all(), 'finite fixed-shape array')
    return result


def original_pin_in_verifier(verification, suffix, expected):
    matches = [v for p, v in verification['read_original_pins'].items() if p.endswith(suffix)]
    need(len(matches) == 1 and matches[0] == expected, 'independent V32 verifier binds ' + suffix)


def validate_rows(rows):
    need(len(rows) == len({r['row_id'] for r in rows}) == 1536, '1536 unique original heldout rows')
    need(Counter(r['kind'] for r in rows) == {'static': 512, 'markov': 512, 'forced': 512}, 'fixed family denominators')
    pairs = set()
    invert = str.maketrans('+-', '-+')
    for scenario_index, (scenario, kind) in enumerate(SCENARIOS):
        for pair in range(128):
            seed = 14010000 + 100000 * scenario_index + pair
            offset = 256 * scenario_index + 2 * pair
            positive, negative = rows[offset:offset + 2]
            pairs.add((scenario, seed))
            for mirror, row in ((1, positive), (-1, negative)):
                need(row['split'] == 'heldout' and row['scenario'] == scenario and row['kind'] == kind, 'original split/scenario order')
                need(row['scenario_index'] == scenario_index and row['pair'] == pair and row['seed'] == seed, 'original seed/pair rule')
                need(row['mirror'] == mirror and row['row_id'] == 2 * seed + int(mirror == -1), 'original mirror/row ID rule')
                need(type(row['label']) is int and row['label'] in (-1, 1), 'original binary label')
                for key in ('observations', 'latent_evaluation_path'):
                    need(len(row[key]) == LENGTHS[scenario_index] and set(row[key]) <= {'+', '-'}, 'original scenario length')
                need(row['label'] == (1 if row['latent_evaluation_path'][-1] == '+' else -1), 'original terminal target')
                for key in ('observation_input_f64le_sha256', 'distractor_f64le_sha256'):
                    value = row[key]
                    need(len(value) == 64 and all(c in '0123456789abcdef' for c in value), 'stored input digest format')
            need(positive['label'] == -negative['label'], 'opposite-label mirror pair')
            need(positive['observations'].translate(invert) == negative['observations']
                 and positive['latent_evaluation_path'].translate(invert) == negative['latent_evaluation_path'], 'stored paths actually mirror')
            need(positive['distractor_f64le_sha256'] == negative['distractor_f64le_sha256'], 'shared mirror distractor input')
    need(len(pairs) == 768, '768 original mirror-pair units')


def prepare(name, rows, fields, original_fields, v32, verification):
    field, prior, padded = fields[name + '_augmented'], original_fields[name + '_prior'], fields[name + '_prior']
    need(field.dtype == np.dtype('<f4') and field.shape == (2, 28), 'fixed V32 candidate format')
    need(prior.dtype == np.dtype('<f4') and prior.shape == (2, 24), 'original R2 prior format')
    need(padded.dtype == np.dtype('<f4') and padded.shape == (2, 28), 'fixed V32 padded prior format')
    need(all(np.isfinite(a).all() and np.array_equal(a[0], -a[1]) for a in (field, prior, padded)), 'finite centered fields')
    need(padded.tobytes() == np.column_stack((prior, np.zeros((2, 4), dtype='<f4'))).tobytes(), 'unchanged prior and four zero extra columns')
    stated, certificate = v32['probes'][name], verification['representations'][name]
    need(stated['features'] == 28 and stated['extra_columns'] == list(EXTRAS), 'fixed V32 feature order')
    need(hashlib.sha256(field.tobytes()).hexdigest() == FIELD_HASHES[name] == stated['stored_check']['field_sha256'], 'single fixed candidate identity')
    need(stated['stored_check']['accepted_fixed_training_problem'] is True and certificate['accepted_fixed_training_problem'] is True, 'previous strictly verified training candidate')
    scales = numeric_array(stated['scale'], (28,))
    need(np.all(scales > 0), 'positive saved TRAIN scales')
    w0 = np.concatenate((prior[1].astype(np.float64) - prior[0].astype(np.float64), np.zeros(4)))
    need(np.array_equal(numeric_array(stated['effective_prior'], (28,)), w0), 'unchanged effective TRAIN prior')
    weights = [[q(v) for v in row] for row in field]
    effective = [weights[1][j] - weights[0][j] for j in range(28)]
    cost = sum(q(scales[j]) * abs(effective[j] - q(w0[j])) for j in range(28))
    need(cost == Fraction(stated['stored_check']['exact_weighted_l1_cost']) == Fraction(certificate['actual_F32_cost']), 'exact cost matches independent V32 certificate')
    need(cost <= 4, 'unchanged TRAIN budget four')
    h = numeric_array([r['features'][name] for r in rows], (1536, 24))
    extra = numeric_array([[r['scores'][column] for column in EXTRAS] for r in rows], (1536, 4))
    x = np.column_stack((h, extra))
    baseline = numeric_array([r['scores'][name + '_fast'] for r in rows], (1536,))
    prior_logits = np.matmul(h, prior.astype(np.float64).T)
    prior_score = prior_logits[:, 1] - prior_logits[:, 0]
    need(x.shape == (1536, 28) and np.isfinite(prior_score).all(), 'fixed-width finite old prior readout')
    return {'field': field, 'prior': prior, 'padded_prior': padded, 'x': x, 'weights': weights,
            'effective': effective, 'baseline': baseline, 'prior_score': prior_score, 'cost': cost, 'scale': scales}


def evaluate(name, problem, rows):
    logits = np.matmul(problem['x'], problem['field'].astype(np.float64).T)
    score = logits[:, 1] - logits[:, 0]
    need(np.isfinite(score).all(), 'finite actual F64 two-dot and subtraction')
    unit = Fraction(1, 2**53)
    gamma, tiny = 59 * unit / (1 - 59 * unit), Fraction(112, 2**1074)
    records = []
    for index, row in enumerate(rows):
        feature = [q(v) for v in problem['x'][index]]
        exact = sum(feature[j] * problem['effective'][j] for j in range(28))
        magnitude = sum(abs(feature[j] * problem['weights'][k][j]) for j in range(28) for k in range(2))
        error, observed = gamma * magnitude + tiny, q(score[index])
        prediction = 1 if score[index] > 0 else -1
        baseline = 1 if problem['baseline'][index] > 0 else -1
        prior = 1 if problem['prior_score'][index] > 0 else -1
        exact_prediction = 1 if exact > 0 else -1
        zero_tie = magnitude == 0 and exact == 0 and observed == 0
        resolved = bool(zero_tie or exact - error > 0 or exact + error < 0)
        records.append({'row_index': index, 'row_id': row['row_id'], 'scenario': row['scenario'],
            'kind': row['kind'], 'seed': row['seed'], 'pair': row['pair'], 'mirror': row['mirror'], 'label': row['label'],
            'exact_score': str(exact), 'observed_score': float(score[index]),
            'error_bound_exact': str(error), 'error_upper': upper(error),
            'observed_absolute_error_exact': str(abs(observed - exact)), 'prediction': prediction,
            'baseline_score': float(problem['baseline'][index]), 'baseline_prediction': baseline,
            'prior_score': float(problem['prior_score'][index]), 'prior_prediction': prior,
            'prior_prediction_matches_baseline': prior == baseline,
            'exact_prediction': exact_prediction, 'exact_sign_matches_observed': prediction == exact_prediction,
            'all_products_zero': magnitude == 0, 'resolved_zero_tie': zero_tie,
            'sign_resolved': resolved, 'observed_error_in_bound': abs(observed - exact) <= error})
    row_pin = retain(name + '.ROWS.json', {'schema': 'a053.v36.heldout-row-readouts', 'representation': name,
        'feature_order': ['original_24_' + name] + list(EXTRAS), 'row_count': 1536, 'independent_pairs': 768, 'rows': records})
    scenarios = {}
    for scenario, kind in SCENARIOS:
        current = [r for r in records if r['scenario'] == scenario]
        need(len(current) == 256, 'fixed scenario denominator')
        before = sum(r['baseline_prediction'] == r['label'] for r in current)
        after = sum(r['prediction'] == r['label'] for r in current)
        difference = after - before
        threshold = Fraction(1, 20) if kind == 'static' else Fraction(-1, 50)
        pairs = []
        for pair in range(128):
            pair_rows = [r for r in current if r['pair'] == pair]
            need(len(pair_rows) == 2 and [r['mirror'] for r in pair_rows] == [1, -1], 'two ordered original mirror records')
            old_correct = sum(r['baseline_prediction'] == r['label'] for r in pair_rows)
            new_correct = sum(r['prediction'] == r['label'] for r in pair_rows)
            pairs.append({'pair': pair, 'seed': pair_rows[0]['seed'], 'row_ids': [r['row_id'] for r in pair_rows],
                          'baseline_correct': old_correct, 'candidate_correct': new_correct,
                          'correct_count_difference': new_correct - old_correct,
                          'paired_accuracy_difference_exact': str(Fraction(new_correct - old_correct, 2))})
        need(sum(r['correct_count_difference'] for r in pairs) == difference, 'paired and row count change reconciliation')
        scenarios[scenario] = {'kind': kind, 'rows': 256, 'independent_pairs': 128,
            'baseline_correct': before, 'candidate_correct': after,
            'unknown_bayes_correct': sum((rows[r['row_index']]['scores']['unknown_bayes'] > 0) == (r['label'] == 1) for r in current),
            'baseline_accuracy_exact': str(Fraction(before, 256)), 'candidate_accuracy_exact': str(Fraction(after, 256)),
            'correct_count_difference': difference, 'accuracy_difference_exact': str(Fraction(difference, 256)),
            'required_change_exact': str(threshold), 'task_gate_pass': Fraction(difference, 256) >= threshold,
            'repairs': sum(r['baseline_prediction'] != r['label'] and r['prediction'] == r['label'] for r in current),
            'losses': sum(r['baseline_prediction'] == r['label'] and r['prediction'] != r['label'] for r in current),
            'changed_predictions': sum(r['prediction'] != r['baseline_prediction'] for r in current), 'paired_differences': pairs}
    numerical = {
        'all_signs_resolved': all(r['sign_resolved'] for r in records),
        'all_observed_errors_in_bound': all(r['observed_error_in_bound'] for r in records),
        'all_exact_signs_match_observed': all(r['exact_sign_matches_observed'] for r in records),
        'all_prior_predictions_match_fast_baseline': all(r['prior_prediction_matches_baseline'] for r in records),
        'unresolved_row_ids': [r['row_id'] for r in records if not r['sign_resolved']],
        'error_bound_failure_row_ids': [r['row_id'] for r in records if not r['observed_error_in_bound']],
        'exact_sign_mismatch_row_ids': [r['row_id'] for r in records if not r['exact_sign_matches_observed']],
        'prior_baseline_mismatch_row_ids': [r['row_id'] for r in records if not r['prior_prediction_matches_baseline']],
        'resolved_zero_ties': sum(r['resolved_zero_tie'] for r in records), 'gamma_n': 59, 'absolute_subnormal_units': 112}
    keys = ('all_signs_resolved', 'all_observed_errors_in_bound', 'all_exact_signs_match_observed', 'all_prior_predictions_match_fast_baseline')
    numerical_pass = all(numerical[k] for k in keys)
    task_pass = all(v['task_gate_pass'] for v in scenarios.values())
    budget_pass = problem['cost'] <= 4
    reasons = [key for key in keys if not numerical[key]]
    reasons += ['task_gate:' + scenario for scenario, values in scenarios.items() if not values['task_gate_pass']]
    if not budget_pass:
        reasons.append('original_TRAIN_budget_four')
    return {'representation': name, 'candidate_array': name + '_augmented', 'candidate_field_sha256': FIELD_HASHES[name],
        'candidate_shape': [2, 28], 'candidate_dtype': '<f4', 'extra_columns': list(EXTRAS),
        'original_prior_2x24_sha256': hashlib.sha256(problem['prior'].tobytes()).hexdigest(),
        'padded_prior_2x28_sha256': hashlib.sha256(problem['padded_prior'].tobytes()).hexdigest(),
        'TRAIN_scale': problem['scale'].tolist(), 'exact_TRAIN_weighted_l1_cost': str(problem['cost']),
        'TRAIN_weighted_l1_cost_rounded_up': upper(problem['cost']), 'budget_four_pass': budget_pass,
        'readout_rows': {'file': name + '.ROWS.json', **row_pin}, 'scenarios': scenarios, 'numerical': numerical,
        'numerical_qualification_pass': numerical_pass, 'original_task_heldout_gate_pass': task_pass,
        'finite_panel_qualified': bool(numerical_pass and task_pass and budget_pass), 'rejection_reasons': reasons}


def previous_selection(blobs):
    selected = json.loads(blobs['inputs/V34_SELECTION.json'])
    actual = json.loads(blobs['inputs/V34_RESULTS.json'])
    verified = json.loads(blobs['inputs/V34_INDEPENDENT_VERIFICATION.json'])
    need(actual['experiment_complete'] is True and verified['verification_pass'] is True, 'actual verified CAL stage')
    for key in ('inputs/V34_TERMINAL.json', 'inputs/V34_VERIFICATION_TERMINAL.json'):
        terminal = json.loads(blobs[key])
        need(terminal['execution_complete'] is True and terminal['exit_code'] == 0
             and terminal['group_empty'] is True and terminal['signals'] == [], 'original complete CAL terminal')
    need(pin(blobs['inputs/V34_SELECTION.json']) == {k: actual['selection'][k] for k in ('bytes', 'sha256')}, 'actual CAL selection byte binding')
    for suffix, key in (('/science/SELECTION.json', 'inputs/V34_SELECTION.json'),
                        ('/science/RESULTS.json', 'inputs/V34_RESULTS.json')):
        original_pin_in_verifier(verified, suffix, pin(blobs[key]))
    need(selected['schema'] == 'a053.v34.retained-calibration-selection'
         and selected['calibration_only'] is True and selected['heldout_used_for_selection'] is False,
         'original selection information boundary')
    h, e = selected['representations']['hcsn'], selected['representations']['ewma']
    need(h['selected'] == 'candidate' and h['candidate_eligible_for_next_stage'] is True
         and h['selected_field_sha256'] == FIELD_HASHES['hcsn'], 'fixed CAL-approved HCSN field')
    need(e['selected'] == 'prior' and e['candidate_eligible_for_next_stage'] is False, 'rejected EWMA candidate stays excluded')
    need(selected['field_archive_sha256'] == pin(blobs['inputs/V32_FIELDS.npz'])['sha256'], 'CAL selection binds fixed field archive')
    return selected


def main():
    global STAGE
    began = time.monotonic_ns()
    OUT.mkdir(exist_ok=False)
    STAGE = 'frozen_input_preflight'
    plan = json.loads(read(PLAN))
    planned = {row['path']: row['pin'] for row in plan['inputs']}
    need(len(planned) == len(plan['inputs']) and set(INPUT_PINS) <= set(planned), 'frozen input roster')
    for relative, expected in planned.items():
        need(not Path(relative).is_absolute() and '..' not in Path(relative).parts, 'relative frozen input')
        need(pin(read(ROOT / relative)) == expected, 'unchanged frozen input')
    blobs = {name: read(ROOT / name, expected) for name, expected in INPUT_PINS.items()}
    selected = previous_selection(blobs)
    v32 = json.loads(blobs['inputs/V32_RESULTS.json'])
    verification = json.loads(blobs['inputs/V32_INDEPENDENT_VERIFICATION.json'])
    need(v32['experiment_complete'] is True and verification['verification_pass'] is True
         and verification['verified_dimensions'] == 28 and verification['exact_budget'] == 4, 'verified TRAIN problem')
    for suffix, key in (('/actual-v32-v1/science/RESULTS.json', 'inputs/V32_RESULTS.json'),
                        ('/actual-v32-v1/science/FIELDS.npz', 'inputs/V32_FIELDS.npz'),
                        ('/history_feature_probe_v32/inputs/TASK_EDIT_RESULTS.zip', 'inputs/TASK_EDIT_RESULTS.zip')):
        original_pin_in_verifier(verification, suffix, pin(blobs[key]))
    STAGE = 'decode_only_original_heldout_and_priors'
    with zipfile.ZipFile(io.BytesIO(blobs['inputs/TASK_EDIT_RESULTS.zip'])) as archive:
        heldout_raw = archive.read(DECODED_MEMBERS[0])
        original_fields_raw = archive.read(DECODED_MEMBERS[1])
    rows = [json.loads(line) for line in gzip.decompress(heldout_raw).splitlines()]
    validate_rows(rows)
    with np.load(io.BytesIO(blobs['inputs/V32_FIELDS.npz']), allow_pickle=False) as fields, np.load(io.BytesIO(original_fields_raw), allow_pickle=False) as original_fields:
        need(set(fields.files) == {'hcsn_augmented', 'hcsn_prior', 'ewma_augmented', 'ewma_prior'}, 'original field archive membership')
        problem = prepare('hcsn', rows, fields, original_fields, v32, verification)
        retain('PREFLIGHT.json', {'schema': 'a053.v36.heldout-preflight',
            'heldout_member_pin': pin(heldout_raw), 'original_fields_member_pin': pin(original_fields_raw),
            'rows': 1536, 'independent_pairs': 768, 'candidate_readouts_started': 0,
            'candidate_field_sha256': FIELD_HASHES['hcsn'], 'selection_pin': pin(blobs['inputs/V34_SELECTION.json']),
            'exact_TRAIN_weighted_l1_cost': str(problem['cost']), 'new_solver_calls': 0, 'new_model_calls': 0})
        STAGE = 'single_fixed_heldout_HCSN_readout'
        assessed = evaluate('hcsn', problem, rows)
        COMPLETED_REPRESENTATIONS.append('hcsn')
    STAGE = 'retain_unchanged_selection_and_input_postcheck'
    with (OUT / 'SELECTION.original.json').open('xb') as handle:
        handle.write(blobs['inputs/V34_SELECTION.json'])
        handle.flush()
        os.fsync(handle.fileno())
    for filename, expected in READ_PINS.items():
        need(pin(Path(filename).read_bytes()) == expected, 'original input unchanged through heldout readout')
    result = {'schema': 'a053.v36.retained-post-calibration-panel', 'experiment_complete': True,
        'decoded_members': DECODED_MEMBERS, 'heldout_decoded': True, 'training_decoded': False, 'calibration_decoded': False,
        'heldout_rows': 1536, 'independent_pairs': 768, 'representations': {'hcsn': assessed},
        'frozen_selection': {'file': 'SELECTION.original.json', **pin(blobs['inputs/V34_SELECTION.json'])},
        'selection_unchanged': True, 'EWMA_candidate_evaluated': False,
        'input_pins': {n: pin(b) for n, b in blobs.items()}, 'read_original_pins': READ_PINS, 'originals_unchanged': True,
        'candidate_readout_evaluations': 1, 'stored_row_readouts': 1536,
        'new_model_calls': 0, 'new_Stem_steps': 0, 'new_observer_calls': 0, 'new_bayes_replays': 0,
        'new_solver_calls': 0, 'new_seeds': 0, 'automatic_retry': False, 'ordinary_adoption': False,
        'new_unseen_panel_claimed': False, 'population_noninferiority_claimed': False,
        'runtime_seconds': (time.monotonic_ns() - began) / 1e9,
        'scope': 'one fixed CAL-selected HCSN field on retained R2 subsequent task records; no selection update'}
    retain('RESULTS.json', result)
    STAGE = 'complete'
    print(json.dumps({'experiment_complete': True, 'seconds': result['runtime_seconds'],
        'finite_panel_qualified': assessed['finite_panel_qualified'], 'rejections': assessed['rejection_reasons'],
        'correct': {name: row['candidate_correct'] for name, row in assessed['scenarios'].items()},
        'selection_unchanged': True, 'new_solver_calls': 0, 'new_model_calls': 0}), flush=True)


if __name__ == '__main__':
    try:
        main()
    except BaseException as error:
        if OUT.is_dir():
            retain('FAILURE.json', {'schema': 'a053.v36.failure', 'stage': STAGE,
                'completed_representations': COMPLETED_REPRESENTATIONS, 'type': type(error).__name__,
                'error': str(error), 'traceback': traceback.format_exc(), 'read_original_pins': READ_PINS,
                'automatic_retry': False, 'selection_updated': False})
        raise

