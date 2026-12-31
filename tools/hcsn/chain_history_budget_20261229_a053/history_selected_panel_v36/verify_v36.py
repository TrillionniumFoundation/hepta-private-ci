"""Independent exact readback of the frozen retained-heldout experiment."""
from collections import defaultdict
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
ACTUAL = ROOT / 'actual-v36-v1'
SCIENCE = ACTUAL / 'science'
EXTRAS = ('unknown_bayes', 'clock_gate', 'majority', 'last')
SCENARIOS = ('static_iid', 'markov_iid', 'forced_iid', 'static_long_shift', 'markov_high_hazard', 'double_switch')
KINDS = ('static', 'markov', 'forced', 'static', 'markov', 'forced')
LENGTHS = (64, 64, 64, 128, 64, 96)
CHECKS = 0
PINS = {}


def require(value, label):
    global CHECKS
    CHECKS += 1
    if not value:
        raise ValueError(label)


def fingerprint(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= (4 << 20), 'bounded ordinary file')
    raw = path.read_bytes()
    current = fingerprint(raw)
    require(str(path) not in PINS or PINS[str(path)] == current, 'unchanged repeated read')
    PINS[str(path)] = current
    return raw


def doc(path):
    return json.loads(read(path))


def rational(value):
    x = float(value)
    require(math.isfinite(x), 'finite binary value')
    return Fraction(*x.as_integer_ratio())


def outward_up(value):
    answer = float(value)
    if Fraction(*answer.as_integer_ratio()) < value:
        answer = math.nextafter(answer, math.inf)
    return answer


def check_identity(rows):
    require(len(rows) == 1536 and len({r['row_id'] for r in rows}) == 1536, '1536 unique heldout records')
    pairs = defaultdict(list)
    for row in rows:
        index = SCENARIOS.index(row['scenario'])
        require(row['split'] == 'heldout' and row['kind'] == KINDS[index], 'fixed split and family')
        require(row['scenario_index'] == index and 0 <= row['pair'] < 128, 'fixed scenario and pair')
        require(row['seed'] == 14010000 + 100000 * index + row['pair'], 'original seed formula')
        require(row['mirror'] in (-1, 1) and type(row['label']) is int and row['label'] in (-1, 1), 'binary mirror and label')
        require(row['row_id'] == 2 * row['seed'] + (row['mirror'] == -1), 'original unique row identity')
        pairs[(index, row['pair'])].append(row)
    require(len(pairs) == 768, '768 independent pairs')
    for pair in pairs.values():
        require(len(pair) == 2 and [r['mirror'] for r in pair] == [1, -1], 'ordered mirror pair')
        require(pair[0]['label'] == -pair[1]['label'], 'opposite terminal labels')
        require(pair[0]['distractor_f64le_sha256'] == pair[1]['distractor_f64le_sha256'], 'shared distractor digest')
        for key in ('observations', 'latent_evaluation_path'):
            require(all(len(r[key]) == LENGTHS[SCENARIOS.index(r['scenario'])] and set(r[key]) <= {'+', '-'} for r in pair), 'original scenario-length binary symbols')
            require(pair[0][key].translate(str.maketrans('+-', '-+')) == pair[1][key], 'mirrored symbol sequence')
        require(all(r['label'] == (1 if r['latent_evaluation_path'][-1] == '+' else -1) for r in pair), 'terminal evaluation label')


def check_representation(name, rows, fields, old_fields, v32, previous, actual, selected):
    candidate = fields[name + '_augmented']
    old = old_fields[name + '_prior']
    padded = fields[name + '_prior']
    require(candidate.dtype == padded.dtype == old.dtype == np.dtype('<f4'), 'stored F32 fields')
    require(candidate.shape == padded.shape == (2, 28) and old.shape == (2, 24), 'fixed dimensions')
    require(all(np.isfinite(a).all() and np.array_equal(a[0], -a[1]) for a in (candidate, padded, old)), 'finite centered fields')
    require(padded.tobytes() == np.column_stack((old, np.zeros((2, 4), dtype='<f4'))).tobytes(), 'original prior with zero added coordinates')
    source = v32['probes'][name]
    require(source['stored_check']['accepted_fixed_training_problem'] is True
            and previous['accepted_fixed_training_problem'] is True, 'independently verified TRAIN candidate')
    require(source['features'] == 28 and source['extra_columns'] == list(EXTRAS), 'original TRAIN feature order')
    candidate_sha = hashlib.sha256(candidate.tobytes()).hexdigest()
    require(candidate_sha == source['stored_check']['field_sha256'] == actual['candidate_field_sha256'], 'fixed actual candidate bytes')
    require(actual['representation'] == name and actual['extra_columns'] == list(EXTRAS), 'fixed representation and added order')
    old_sha = hashlib.sha256(old.tobytes()).hexdigest()
    require(actual['original_prior_2x24_sha256'] == old_sha == selected['original_prior_2x24_sha256']
            and actual['padded_prior_2x28_sha256'] == hashlib.sha256(padded.tobytes()).hexdigest(), 'original and padded prior bytes')
    weights = [[rational(x) for x in row] for row in candidate]
    effective = [weights[1][j] - weights[0][j] for j in range(28)]
    prior = [rational(padded[1, j]) - rational(padded[0, j]) for j in range(28)]
    scales = [rational(x) for x in source['scale']]
    require(len(scales) == 28 and all(x > 0 for x in scales), 'unchanged TRAIN scales')
    require(prior == [rational(x) for x in source['effective_prior']], 'unchanged effective prior')
    require(actual['TRAIN_scale'] == source['scale'], 'reported TRAIN scales')
    cost = sum(s * abs(x - y) for s, x, y in zip(scales, effective, prior))
    require(cost == Fraction(source['stored_check']['exact_weighted_l1_cost'])
            == Fraction(previous['actual_F32_cost']) == Fraction(actual['exact_TRAIN_weighted_l1_cost']), 'exact real F32 budget')
    require(actual['TRAIN_weighted_l1_cost_rounded_up'] == outward_up(cost) and actual['budget_four_pass'] is (cost <= 4), 'outward cost and budget predicate')
    row_file = read(SCIENCE / (name + '.ROWS.json'))
    require({k: actual['readout_rows'][k] for k in ('bytes', 'sha256')} == fingerprint(row_file), 'full per-row file binding')
    retained = json.loads(row_file)
    require(retained['schema'] == 'a053.v36.heldout-row-readouts'
            and retained['feature_order'] == ['original_24_' + name] + list(EXTRAS), 'readout schema and exact feature order')
    require(retained['representation'] == name and retained['row_count'] == 1536 and retained['independent_pairs'] == 768, 'per-row metadata')
    records = retained['rows']
    require(len(records) == 1536, 'complete per-row roster')
    unit = Fraction(1, 1 << 53)
    gamma = 59 * unit / (1 - 59 * unit)
    tiny = Fraction(112, 1 << 1074)
    local = []
    old_features = np.asarray([r['features'][name] for r in rows], dtype=np.float64)
    require(old_features.shape == (1536, 24) and np.isfinite(old_features).all(), 'fixed finite old feature matrix')
    old_logits = np.matmul(old_features, old.astype(np.float64).T)
    old_scores = old_logits[:, 1] - old_logits[:, 0]
    extra_features = np.asarray([[r['scores'][column] for column in EXTRAS] for r in rows], dtype=np.float64)
    require(extra_features.shape == (1536, 4) and np.isfinite(extra_features).all(), 'fixed finite four original extra features')
    candidate_features = np.column_stack((old_features, extra_features))
    candidate_logits = np.matmul(candidate_features, candidate.astype(np.float64).T)
    candidate_scores = candidate_logits[:, 1] - candidate_logits[:, 0]
    require(np.isfinite(candidate_scores).all(), 'finite independent F64 candidate readout')
    for i, (row, stored) in enumerate(zip(rows, records)):
        require(stored['row_index'] == i and all(stored[k] == row[k] for k in
                ('row_id', 'scenario', 'kind', 'seed', 'pair', 'mirror', 'label')), 'per-row original identity')
        values = list(row['features'][name]) + [row['scores'][column] for column in EXTRAS]
        require(len(values) == 28, 'exact row width')
        x = [rational(value) for value in values]
        exact = sum(a * b for a, b in zip(x, effective))
        mass = sum(abs(x[j] * weights[k][j]) for k in (0, 1) for j in range(28))
        error = gamma * mass + tiny
        observed = rational(stored['observed_score'])
        require(stored['observed_score'] == candidate_scores[i], 'independently reconstructed F64 two-dot and subtraction')
        baseline_score = rational(row['scores'][name + '_fast'])
        baseline = 1 if baseline_score > 0 else -1
        prediction = 1 if observed > 0 else -1
        exact_prediction = 1 if exact > 0 else -1
        old_prediction = 1 if old_scores[i] > 0 else -1
        tie = mass == 0 and exact == 0 and observed == 0
        resolved = tie or exact > error or exact < -error
        in_bound = abs(observed - exact) <= error
        matching = prediction == exact_prediction
        prior_matching = old_prediction == baseline
        require(Fraction(stored['exact_score']) == exact and Fraction(stored['error_bound_exact']) == error, 'independent exact score and error envelope')
        require(stored['error_upper'] == outward_up(error) and Fraction(stored['observed_absolute_error_exact']) == abs(observed - exact), 'outward envelope and actual error')
        require(stored['baseline_score'] == row['scores'][name + '_fast'] and stored['prior_score'] == old_scores[i], 'actual old baselines')
        require(stored['prediction'] == prediction and stored['exact_prediction'] == exact_prediction
                and stored['baseline_prediction'] == baseline and stored['prior_prediction'] == old_prediction, 'four recorded predictions')
        checks = {'all_products_zero': mass == 0, 'resolved_zero_tie': tie,
                  'sign_resolved': resolved, 'observed_error_in_bound': in_bound,
                  'exact_sign_matches_observed': matching, 'prior_prediction_matches_baseline': prior_matching}
        require(all(stored[k] is value for k, value in checks.items()), 'exact row predicates')
        local.append(dict(row, prediction=prediction, baseline=baseline, resolved=resolved,
                          in_bound=in_bound, matching=matching, prior_matching=prior_matching, tie=tie))
    numerical = actual['numerical']
    predicates = {'all_signs_resolved': all(r['resolved'] for r in local),
        'all_observed_errors_in_bound': all(r['in_bound'] for r in local),
        'all_exact_signs_match_observed': all(r['matching'] for r in local),
        'all_prior_predictions_match_fast_baseline': all(r['prior_matching'] for r in local)}
    require(all(numerical[k] is value for k, value in predicates.items()), 'four numerical aggregates')
    for key, condition in (('unresolved_row_ids', 'resolved'), ('error_bound_failure_row_ids', 'in_bound'),
                           ('exact_sign_mismatch_row_ids', 'matching'), ('prior_baseline_mismatch_row_ids', 'prior_matching')):
        require(numerical[key] == [r['row_id'] for r in local if not r[condition]], 'complete failure identity roster')
    require(numerical['resolved_zero_ties'] == sum(r['tie'] for r in local)
            and numerical['gamma_n'] == 59 and numerical['absolute_subnormal_units'] == 112, 'fixed arithmetic contract')
    task_flags = []
    counts = {}
    require(set(actual['scenarios']) == set(SCENARIOS), 'all and only six original scenarios')
    for scenario in SCENARIOS:
        group = [r for r in local if r['scenario'] == scenario]
        saved = actual['scenarios'][scenario]
        require(saved['unknown_bayes_correct'] == sum((r['scores']['unknown_bayes'] > 0) == (r['label'] == 1) for r in group), 'original history baseline count')
        require(len(group) == 256 and saved['rows'] == 256 and saved['independent_pairs'] == 128, 'scenario denominator')
        old_correct = sum(r['baseline'] == r['label'] for r in group)
        new_correct = sum(r['prediction'] == r['label'] for r in group)
        delta = Fraction(new_correct - old_correct, 256)
        threshold = Fraction(1, 20) if scenario in ('static_iid', 'static_long_shift') else Fraction(-1, 50)
        repairs = sum(r['baseline'] != r['label'] and r['prediction'] == r['label'] for r in group)
        losses = sum(r['baseline'] == r['label'] and r['prediction'] != r['label'] for r in group)
        expected = {'baseline_correct': old_correct, 'candidate_correct': new_correct,
            'correct_count_difference': new_correct - old_correct, 'repairs': repairs, 'losses': losses,
            'changed_predictions': sum(r['prediction'] != r['baseline'] for r in group)}
        require(all(saved[k] == value for k, value in expected.items()), 'independent scenario counts')
        require(Fraction(saved['baseline_accuracy_exact']) == Fraction(old_correct, 256)
                and Fraction(saved['candidate_accuracy_exact']) == Fraction(new_correct, 256)
                and Fraction(saved['accuracy_difference_exact']) == delta
                and Fraction(saved['required_change_exact']) == threshold, 'exact task accuracy and threshold')
        passed = delta >= threshold
        require(saved['task_gate_pass'] is passed, 'original per-task gate')
        task_flags.append(passed)
        require(len(saved['paired_differences']) == 128, '128 independent pair records')
        for pair, record in enumerate(saved['paired_differences']):
            members = [r for r in group if r['pair'] == pair]
            a = sum(r['baseline'] == r['label'] for r in members)
            b = sum(r['prediction'] == r['label'] for r in members)
            require(record['pair'] == pair and record['seed'] == members[0]['seed']
                    and record['row_ids'] == [r['row_id'] for r in members], 'pair membership')
            require(record['baseline_correct'] == a and record['candidate_correct'] == b
                    and record['correct_count_difference'] == b - a
                    and Fraction(record['paired_accuracy_difference_exact']) == Fraction(b - a, 2), 'independent paired counts')
        counts[scenario] = dict(expected, accuracy_difference_exact=str(delta), gate_pass=passed)
    numeric_pass = all(predicates.values())
    task_pass = all(task_flags)
    eligible = numeric_pass and task_pass and cost <= 4
    require(actual['numerical_qualification_pass'] is numeric_pass
            and actual['original_task_heldout_gate_pass'] is task_pass
            and actual['finite_panel_qualified'] is eligible, 'separate numerical and task decisions')
    reasons = [k for k, passed in predicates.items() if not passed]
    reasons += ['task_gate:' + scenario for scenario, passed in zip(SCENARIOS, task_flags) if not passed]
    if cost > 4:
        reasons.append('original_TRAIN_budget_four')
    require(actual['rejection_reasons'] == reasons, 'complete finite-panel failure reasons')
    require(selected['candidate_eligible_for_next_stage'] is True and selected['selected'] == 'candidate', 'original CAL choice unchanged')
    require(selected['selected_field_array'] == 'hcsn_augmented' and selected['selected_field_sha256'] == candidate_sha, 'same CAL-selected actual field bytes')
    return {'finite_panel_qualified': eligible, 'exact_TRAIN_cost': str(cost),
            'numerical_pass': numeric_pass, 'task_gate_pass': task_pass, 'scenarios': counts,
            'selected': selected['selected'], 'rejection_reasons': reasons}


def main():
    plan_raw = read(ROOT / 'RUN_PLAN_V36.json')
    require(read(ACTUAL / 'PLAN.original.json') == plan_raw, 'original frozen plan unchanged')
    plan = json.loads(plan_raw)
    require(plan['scope'] == 'one CAL-selected HCSN field on retained subsequent panel; zero solver or trajectories'
            and plan['candidate_evaluations'] == 1 and plan['budget'] == 4, 'fixed heldout scope')
    planned = {row['path']: row['pin'] for row in plan['inputs']}
    require(len(planned) == len(plan['inputs']), 'unique frozen input roster')
    require({'evaluate_v36.py', 'verify_v36.py', 'run_bounded_v36.py', 'run_verifier_bounded_v36.py',
             'FROZEN_PROTOCOL_V36_ZH.md', 'source/qualify.py', 'source/editing.py', 'source/tasks.py',
             'inputs/TASK_EDIT_RESULTS.zip', 'inputs/V32_FIELDS.npz', 'inputs/V32_RESULTS.json',
             'inputs/V32_INDEPENDENT_VERIFICATION.json', 'inputs/V34_SELECTION.json', 'inputs/V34_RESULTS.json',
             'inputs/V34_INDEPENDENT_VERIFICATION.json', 'inputs/V34_TERMINAL.json',
             'inputs/V34_VERIFICATION_TERMINAL.json'} <= set(planned), 'complete implementation and input coverage')
    terminal = doc(ACTUAL / 'TERMINAL.json')
    require(terminal['schema'] == 'a053.v36.bounded-actual' and terminal['execution_complete'] is True
            and terminal['exit_code'] == 0 and terminal['direct_child_reaped'] is True
            and terminal['group_empty'] is True and terminal['signals'] == []
            and terminal['timed_out'] is False and terminal['automatic_retry'] is False, 'complete one-shot execution')
    actual_inputs = {item['path']: item for item in terminal['input_checks']}
    require(len(actual_inputs) == len(terminal['input_checks']) and set(actual_inputs) == set(planned), 'full before-after input coverage')
    for path, expected in planned.items():
        require(not Path(path).is_absolute() and '..' not in Path(path).parts, 'relative input')
        item = actual_inputs[path]
        require(item['before'] == item['after'] == expected and item['unchanged'] is True, 'frozen input before-after equality')
        require(fingerprint(read(ROOT / path)) == expected, 'current original input pin')
    for item in terminal['outputs_before_terminal']:
        require(fingerprint(read(ACTUAL / item['path'])) == item['pin'], 'complete retained output pin')
    require(not (SCIENCE / 'FAILURE.json').exists(), 'no concealed partial execution')
    archive = read(ROOT / 'inputs/TASK_EDIT_RESULTS.zip')
    require(fingerprint(archive) == {'bytes': 1369222, 'sha256': '7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9'}, 'original R2 archive')
    fields_raw = read(ROOT / 'inputs/V32_FIELDS.npz')
    v32 = doc(ROOT / 'inputs/V32_RESULTS.json')
    prior_verification = doc(ROOT / 'inputs/V32_INDEPENDENT_VERIFICATION.json')
    require(prior_verification['verification_pass'] is True and v32['experiment_complete'] is True
            and v32['field_archive_sha256'] == fingerprint(fields_raw)['sha256'], 'actual verified V32 fields')
    require(prior_verification['verified_dimensions'] == 28
            and prior_verification['verified_extra_columns'] == list(EXTRAS)
            and prior_verification['exact_budget'] == 4, 'unchanged independently verified TRAIN contract')
    for suffix, raw in (('/actual-v32-v1/science/RESULTS.json', read(ROOT / 'inputs/V32_RESULTS.json')),
                        ('/actual-v32-v1/science/FIELDS.npz', fields_raw),
                        ('/history_feature_probe_v32/inputs/TASK_EDIT_RESULTS.zip', archive)):
        matches = [value for path, value in prior_verification['read_original_pins'].items() if path.endswith(suffix)]
        require(matches == [fingerprint(raw)], 'V32 independent verifier binds original ' + suffix)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        cal = z.read('results/HELDOUT_EPISODES.jsonl.gz')
        old_fields_raw = z.read('results/FIELDS.npz')
    rows = [json.loads(line) for line in gzip.decompress(cal).splitlines()]
    check_identity(rows)
    preflight = doc(SCIENCE / 'PREFLIGHT.json')
    require(preflight['heldout_member_pin'] == fingerprint(cal)
            and preflight['original_fields_member_pin'] == fingerprint(old_fields_raw)
            and preflight['candidate_readouts_started'] == 0
            and preflight['rows'] == 1536 and preflight['independent_pairs'] == 768, 'original preflight before candidates')
    summary = doc(SCIENCE / 'RESULTS.json')
    require(summary['schema'] == 'a053.v36.retained-post-calibration-panel' and summary['experiment_complete'] is True, 'complete actual result identity')
    require(summary['heldout_rows'] == 1536 and summary['independent_pairs'] == 768
            and summary['candidate_readout_evaluations'] == 1 and summary['stored_row_readouts'] == 1536, 'retained row denominators')
    require(summary['decoded_members'] == ['results/HELDOUT_EPISODES.jsonl.gz', 'results/FIELDS.npz']
            and summary['heldout_decoded'] is True and summary['training_decoded'] is False and summary['calibration_decoded'] is False, 'fixed decoded members')
    require(all(summary[k] == 0 for k in ('new_model_calls', 'new_Stem_steps', 'new_observer_calls',
            'new_bayes_replays', 'new_solver_calls', 'new_seeds')), 'zero new model and solver work')
    require(all(summary[k] is False for k in ('automatic_retry', 'ordinary_adoption',
            'new_unseen_panel_claimed', 'population_noninferiority_claimed')), 'unchanged scientific scope')
    selection_raw = read(SCIENCE / 'SELECTION.original.json')
    selection = json.loads(selection_raw)
    require(fingerprint(selection_raw) == {k: summary['frozen_selection'][k] for k in ('bytes', 'sha256')}, 'actual selection bytes')
    require(selection['calibration_only'] is True and selection['heldout_used_for_selection'] is False
            and selection['candidates_per_representation'] == 1, 'single candidate per representation')
    require(selection['schema'] == 'a053.v34.retained-calibration-selection'
            and selection['field_archive_sha256'] == fingerprint(fields_raw)['sha256'], 'selection binds fixed field archive')
    require(selection_raw == read(ROOT / 'inputs/V34_SELECTION.json'), 'prior CAL selection unchanged in exact bytes')
    cal_result = doc(ROOT / 'inputs/V34_RESULTS.json')
    cal_verified = doc(ROOT / 'inputs/V34_INDEPENDENT_VERIFICATION.json')
    require(cal_result['experiment_complete'] is True and cal_verified['verification_pass'] is True, 'previous actual CAL stage')
    require(cal_result['representations']['hcsn']['candidate_eligible_for_next_stage'] is True
            and cal_verified['representations']['hcsn']['candidate_eligible_for_next_stage'] is True, 'CAL approval independently established')
    for filename in ('V34_TERMINAL.json', 'V34_VERIFICATION_TERMINAL.json'):
        original_terminal = doc(ROOT / 'inputs' / filename)
        require(original_terminal['execution_complete'] is True and original_terminal['exit_code'] == 0
                and original_terminal['group_empty'] is True, 'previous CAL terminal complete')
    for suffix, filename in (('/science/SELECTION.json', 'V34_SELECTION.json'), ('/science/RESULTS.json', 'V34_RESULTS.json')):
        matches = [value for path, value in cal_verified['read_original_pins'].items() if path.endswith(suffix)]
        require(matches == [fingerprint(read(ROOT / 'inputs' / filename))], 'CAL independent input chain')
    require(summary['selection_unchanged'] is True and summary['EWMA_candidate_evaluated'] is False
            and selection['representations']['ewma']['selected'] == 'prior', 'one frozen selected field only')
    require(set(summary['representations']) == {'hcsn'} and set(selection['representations']) == {'hcsn', 'ewma'}, 'one readout and both original CAL choices')
    verified = {}
    with np.load(io.BytesIO(fields_raw), allow_pickle=False) as fields, np.load(io.BytesIO(old_fields_raw), allow_pickle=False) as old_fields:
        require(set(fields.files) == {'hcsn_augmented', 'hcsn_prior', 'ewma_augmented', 'ewma_prior'}, 'only fixed fields')
        for name in ('hcsn',):
            verified[name] = check_representation(name, rows, fields, old_fields, v32,
                prior_verification['representations'][name], summary['representations'][name], selection['representations'][name])
    for name, expected in PINS.items():
        require(fingerprint(Path(name).read_bytes()) == expected, 'all originals unchanged through independent verification')
    return {'verification_pass': True, 'representations': verified, 'verified_heldout_rows': 1536,
            'verified_independent_pairs': 768, 'verified_candidate_readouts': 1536,
            'new_solver_calls_by_verifier': 0, 'new_model_calls_by_verifier': 0,
            'heldout_decoded_by_verifier': True, 'ordinary_adoption': False,
            'new_unseen_panel_claimed': False, 'read_original_pins': PINS}


if __name__ == '__main__':
    began = time.monotonic_ns()
    try:
        result = main()
    except BaseException as error:
        result = {'verification_pass': False, 'error_type': type(error).__name__, 'error': str(error),
                  'traceback': traceback.format_exc(), 'automatic_retry': False,
                  'new_solver_calls_by_verifier': 0, 'new_model_calls_by_verifier': 0}
    result.update(schema='a053.v36.independent-post-calibration-verification', checks=CHECKS,
                  verification_seconds=(time.monotonic_ns() - began) / 1e9,
                  predicate_count_is_not_experiment_count=True)
    with (ACTUAL / 'INDEPENDENT_VERIFICATION_V36.json').open('x') as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write('\n')
        handle.flush()
        os.fsync(handle.fileno())
    print(json.dumps({k: result[k] for k in ('verification_pass', 'checks', 'verification_seconds')}), flush=True)
    raise SystemExit(0 if result['verification_pass'] else 1)
