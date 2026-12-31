"""Independently verify retained V32 TRAIN-only LP proposals. No solver import.

This program reads the original inputs and completed ordinary files. It never
imports the proposal module, runs a model, decodes CAL/HELDOUT, or changes a
candidate. A verified negative/undecided result is not scientific acceptance.
"""
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
import gzip
import hashlib
import io
import json
import math
import os
import sys
import time
import traceback
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parent
ACTUAL = ROOT / 'actual-v32-v1'
SCIENCE = ACTUAL / 'science'
OUTPUT = ACTUAL / 'INDEPENDENT_VERIFICATION_V32.json'
TRAIN_PIN = (1369222, '7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9')
R3_PIN = (95551, '9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4')
SEEDS = (12010000, 12010004, 12010007, 12010010)
EXTRA_COLUMNS = ('unknown_bayes', 'clock_gate', 'majority', 'last')
DIMENSION = 28
OPTIONS = {'presolve': True, 'maxiter': 10000, 'time_limit': 10.,
           'dual_feasibility_tolerance': 1e-9, 'primal_feasibility_tolerance': 1e-9}
READ_PINS = {}
CHECKS = 0


def require(condition, message):
    global CHECKS
    CHECKS += 1
    if not condition:
        raise ValueError(message)


def fingerprint(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path, expected=None, maximum=4 << 20):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'ordinary retained file: ' + str(path))
    require(path.stat().st_size <= maximum, 'bounded retained file: ' + str(path))
    blob = path.read_bytes()
    info = fingerprint(blob)
    if expected is not None:
        require((info['bytes'], info['sha256']) == expected, 'original complete pin: ' + str(path))
    key = str(path)
    require(key not in READ_PINS or READ_PINS[key] == info, 'input changed between reads: ' + key)
    READ_PINS[key] = info
    return blob


def document(path):
    return json.loads(read(path))


def rational(value):
    x = float(value)
    require(math.isfinite(x), 'finite stored binary number')
    return Fraction(*x.as_integer_ratio())


def round_out(value, upward):
    x = float(value)
    represented = Fraction(*x.as_integer_ratio())
    if upward and represented < value:
        x = math.nextafter(x, math.inf)
    elif not upward and represented > value:
        x = math.nextafter(x, -math.inf)
    return x


def finite_array(value, shape):
    a = np.asarray(value, dtype=np.float64)
    require(a.shape == shape and np.isfinite(a).all(), 'finite array with fixed shape')
    return a


def statistics(rows, truth, old_prediction, new_prediction):
    answer = {}
    for kind in ('static', 'markov', 'forced'):
        ids = np.array([i for i, row in enumerate(rows) if row['kind'] == kind], dtype=int)
        require(len(ids) == 128, 'each original kind has 128 rows')
        before = old_prediction[ids] == truth[ids]
        after = new_prediction[ids] == truth[ids]
        answer[kind] = {'rows': 128, 'independent_pairs': 64,
                        'prior_correct': int(before.sum()), 'candidate_correct': int(after.sum()),
                        'changed_prior_predictions': int(np.sum(new_prediction[ids] != old_prediction[ids])),
                        'repairs': int(np.sum(~before & after)), 'losses': int(np.sum(before & ~after))}
    return answer


def rebuild(name, rows, prior, original):
    h = finite_array([r['features'][name] for r in rows], (384, 24))
    require(prior.shape == (2, 24) and prior.dtype == np.dtype('<f4'), 'original 2x24 F32 prior')
    require(np.isfinite(prior).all() and np.array_equal(prior[0], -prior[1]), 'centered original prior')
    scores_by_class = np.matmul(h, prior.astype(np.float64).T)
    old_score = scores_by_class[:, 1] - scores_by_class[:, 0]
    require(np.isfinite(old_score).all(), 'finite original readout')
    old_prediction = np.where(old_score > 0, 1, -1)
    truth = np.array([r['label'] for r in rows], dtype=np.int64)
    static = np.array([r['kind'] == 'static' for r in rows])
    targets = [i for i, r in enumerate(rows) if r['kind'] == 'static' and r['seed'] in SEEDS]
    protected_static = static & (old_prediction == truth)
    require(len(targets) == 8 and np.all(old_prediction[targets] != truth[targets]), 'eight original repair rows')
    require(int(protected_static.sum()) == 90 and int((~static).sum()) == 256, '90 static and 256 dynamic protections')
    chosen = []
    signs = []
    margins = []
    for i in range(len(rows)):
        repair = i in targets
        if repair or not static[i] or protected_static[i]:
            chosen.append(i)
            signs.append(int(truth[i] if repair else old_prediction[i]))
            margins.append(0.0001 if repair else max(0.05 * abs(float(old_score[i])), 0.0001))
    require(len(chosen) == len(set(chosen)) == len(signs) == len(margins) == 354, '354 unique aligned original constraints')
    require(chosen == original['constraint_row_indices'], 'original 354 row indices')
    require(signs == original['constraint_signs'] and margins == original['required_margins'], 'original signs and exact saved margin binaries')
    require([rows[i]['row_id'] for i in chosen] == original['constraint_row_ids'], 'original constrained row identities')
    require(targets == original['selected_target_row_indices'] and list(SEEDS) == original['selected_seeds'], 'original selected repair seeds')
    old_scale = np.sqrt(np.maximum(np.mean(h * h, axis=0), 1e-12))
    require(old_scale.shape == (24,) and np.asarray(original['rms']).shape == (24,), '24 original RMS coordinates')
    require(np.array_equal(old_scale, original['rms']), 'unchanged 24 old RMS coordinates')
    belief = finite_array([r['scores']['unknown_bayes'] for r in rows], (384,))
    require(np.max(np.abs(belief)) <= 1, 'stored belief bounded by one')
    extras = finite_array([[r['scores'][column] for column in EXTRA_COLUMNS] for r in rows], (384, 4))
    extra_scales = [math.sqrt(max(float(np.mean(extras[:, j] * extras[:, j])), 1e-12)) for j in range(4)]
    scales = np.concatenate((old_scale, extra_scales))
    require(scales.shape == (28,) and np.isfinite(scales).all() and np.all(scales > 0), 'positive finite 28 exact budget coefficients')
    x = np.column_stack((h, extras))
    w0 = np.concatenate((prior[1].astype(np.float64) - prior[0].astype(np.float64), np.zeros(4)))
    require(x.shape == (384, 28) and w0.shape == (28,), 'fixed 24+4 representation dimensions')
    require(np.array_equal(x[:, 24], belief) and np.array_equal(w0[24:], np.zeros(4)), 'unknown_bayes first and four zero added priors')
    exact_x = [[rational(v) for v in row] for row in x]
    exact_a = [[sign * v for v in exact_x[i]] for i, sign in zip(chosen, signs)]
    exact_w0 = [rational(v) for v in w0]
    rhs = [rational(mu) - sum(a * w for a, w in zip(row, exact_w0))
           for mu, row in zip(margins, exact_a)]
    return {'x': x, 'exact_x': exact_x, 'a': exact_a, 'rhs': rhs, 'scale': scales,
            'scale_q': [rational(s) for s in scales], 'w0': w0, 'w0_q': exact_w0,
            'prior': prior, 'chosen': chosen, 'signs': signs, 'margins': margins,
            'targets': targets, 'static': static, 'protected_static': protected_static,
            'truth': truth, 'old_prediction': old_prediction, 'belief': belief}


def verify_certificate(problem, optimizer, stated):
    multipliers = finite_array(optimizer['ineqlin']['marginals'], (354,))
    proposed = [max(-float(v), 0.) for v in multipliers]
    require(proposed == stated['raw_nonnegative_multipliers'], 'retained multiplier proposal matches original solver result')
    lam = [rational(v) for v in proposed]
    projections = [sum(problem['a'][i][j] * lam[i] for i in range(354)) for j in range(28)]
    factor = max([Fraction(1)] + [abs(v) / s for v, s in zip(projections, problem['scale_q'])])
    require(Fraction(stated['normalization_exact']) == factor, 'exact common dual normalization')
    normalized = [v / factor for v in lam]
    require(all(v >= 0 for v in normalized), 'all normalized multipliers nonnegative')
    slacks = [s - abs(v / factor) for s, v in zip(problem['scale_q'], projections)]
    require(len(slacks) == len(projections) == len(problem['scale_q']) == 28, 'dual has every fixed coordinate')
    require(all(s >= 0 for s in slacks), 'all 28 dual coordinates feasible exactly')
    bound = sum(v * rhs for v, rhs in zip(normalized, problem['rhs']))
    require(Fraction(stated['minimum_exact_dual_slack']) == min(slacks), 'reported exact minimum dual slack')
    require(Fraction(stated['lower_bound_exact']) == bound, 'original-margin exact lower bound')
    require(stated['lower_bound_rounded_down'] == round_out(bound, False), 'outward-rounded lower bound')
    require(stated['all_dual_constraints_exact'] is True, 'dual feasibility is separately reported')
    require(stated['budget_four_excluded_for_fixed_augmented_problem'] is (bound > 4), 'strict budget exclusion direction')
    require(stated['margin_problem'] == 'original required margins, not 1.1 construction margins', 'no mismatched-margin dual gap claim')
    return bound


def verify_field(problem, field, optimizer, stated, rows):
    require(field.dtype == np.dtype('<f4') and field.shape == (2, 28), 'actual stored 2x28 F32 field')
    require(np.isfinite(field).all() and np.array_equal(field[0], -field[1]), 'stored field finite and centered')
    proposal = finite_array(optimizer['x'], (56,))
    effective_proposal = problem['w0'] + (proposal[:28] - proposal[28:]) / problem['scale']
    quantized = np.array([-effective_proposal / 2, effective_proposal / 2], dtype='<f4')
    require(field.tobytes() == quantized.tobytes(), 'stored field is the original one-shot proposal after F32 rounding')
    require(stated['field_sha256'] == hashlib.sha256(field.tobytes()).hexdigest(), 'actual F32 field byte hash')
    require(stated['shape'] == [2, 28] and stated['dtype'] == '<f4', 'reported stored field format')
    weights = [[rational(v) for v in row] for row in field]
    effective = [weights[1][j] - weights[0][j] for j in range(28)]
    cost = sum(s * abs(v - old) for s, v, old in zip(problem['scale_q'], effective, problem['w0_q']))
    require(Fraction(stated['exact_weighted_l1_cost']) == cost, 'exact budget uses actual quantized effective difference')
    require(stated['weighted_l1_cost_rounded_up'] == round_out(cost, True), 'outward-rounded actual cost')
    actual_logits = np.matmul(problem['x'], field.astype(np.float64).T)
    actual_score = actual_logits[:, 1] - actual_logits[:, 0]
    require(np.isfinite(actual_score).all(), 'finite observed F64 dot and subtraction')
    u = Fraction(1, 1 << 53)
    gamma = 59 * u / (1 - 59 * u)
    absolute_tiny = Fraction(112, 1 << 1074)
    require(len(stated['row_checks']) == 354, 'complete saved per-row strict check roster')
    all_margin = all_error = True
    for position, (i, sign, mu) in enumerate(zip(problem['chosen'], problem['signs'], problem['margins'])):
        hx = problem['exact_x'][i]
        exact_score = sum(a * b for a, b in zip(hx, effective))
        magnitude = sum(abs(hx[j] * weights[k][j]) for k in range(2) for j in range(28))
        envelope = gamma * magnitude + absolute_tiny
        signed_lower = sign * exact_score - envelope
        good_margin = signed_lower >= rational(mu)
        good_error = abs(rational(actual_score[i]) - exact_score) <= envelope
        record = stated['row_checks'][position]
        require(record['row_index'] == i and record['required_margin'] == mu, 'unaltered per-row target')
        require(record['signed_lower_rounded_down'] == round_out(signed_lower, False), 'per-row conservative lower endpoint')
        require(record['strict_margin_pass'] is good_margin and record['observed_dot_error_in_bound'] is good_error, 'per-row exact and actual-dot predicates')
        all_margin &= good_margin
        all_error &= good_error
    budget_ok = cost <= 4
    accepted = bool(all_margin and all_error and budget_ok)
    require(stated['all_strict_margins_pass'] is all_margin and stated['all_observed_errors_in_bound'] is all_error, 'all-row aggregate predicates')
    require(stated['budget_four_pass'] is budget_ok and stated['accepted_fixed_training_problem'] is accepted, 'final acceptance separates exact cost and margins')
    prediction = np.where(actual_score > 0, 1, -1)
    require(stated['training'] == statistics(rows, problem['truth'], problem['old_prediction'], prediction), 'all training diagnostic counts')
    require(stated['selected_errors_after'] == int(np.sum(prediction[problem['targets']] != problem['truth'][problem['targets']])), 'repair error count')
    require(stated['old_correct_static_lost'] == int(np.sum(prediction[problem['protected_static']] != problem['old_prediction'][problem['protected_static']])), 'old correct static preservation count')
    require(stated['dynamic_predictions_changed'] == int(np.sum(prediction[~problem['static']] != problem['old_prediction'][~problem['static']])), 'dynamic prediction change count')
    return cost, accepted


def main():
    plan_blob = read(ACTUAL / 'PLAN.original.json')
    plan = json.loads(plan_blob)
    require(read(ROOT / 'RUN_PLAN_V32.json') == plan_blob, 'current frozen plan equals actual archived plan')
    require(plan['scope'] == 'two frozen TRAIN-only LP calls; zero model calls and no cloud allocation'
            and plan['max_lp_calls'] == 2 and plan['budget'] == 4, 'original two-LP scope and budget fixed')
    planned_inputs = {row['path']: row['pin'] for row in plan['inputs']}
    require(len(planned_inputs) == len(plan['inputs'])
            and all(not Path(name).is_absolute() and '..' not in Path(name).parts for name in planned_inputs),
            'unique in-package frozen input paths')
    require({'inputs/TASK_EDIT_RESULTS.zip', 'inputs/REACHABILITY_RESULT.original.json',
             'probe_v32.py', 'verify_v32.py', 'run_bounded_v32.py', 'FROZEN_PROTOCOL_V32_ZH.md'} <= set(planned_inputs),
            'frozen plan covers both original data and all directly relevant implementations')
    terminal = document(ACTUAL / 'TERMINAL.json')
    require(terminal['schema'] == 'a053.v32.bounded-actual', 'V32 parent terminal identity')
    actual_inputs = {row['path']: row for row in terminal['input_checks']}
    require(len(actual_inputs) == len(terminal['input_checks']) and set(actual_inputs) == set(planned_inputs),
            'all frozen inputs covered by unique actual before-after checks')
    require(all(actual_inputs[name]['before'] == pin for name, pin in planned_inputs.items()),
            'actual input preimage pins equal original frozen plan')
    require(terminal['execution_complete'] is True and terminal['exit_code'] == 0
            and terminal['direct_child_reaped'] is True and terminal['group_empty'] is True
            and terminal['timed_out'] is False and terminal['signals'] == []
            and terminal['automatic_retry'] is False, 'complete bounded parent terminal')
    for row in terminal['input_checks']:
        require(row['unchanged'] is True and row['before'] == row['after'], 'parent source/input before-after equality')
        require(fingerprint(read(ROOT / row['path'])) == row['after'], 'current input equals actual parent pin')
    for row in terminal['outputs_before_terminal']:
        require(fingerprint(read(ACTUAL / row['path'])) == row['pin'], 'complete source output retained under terminal pin')
    require(not (SCIENCE / 'FAILURE.json').exists(), 'no hidden scientific failure in complete experiment')
    archive = read(ROOT / 'inputs/TASK_EDIT_RESULTS.zip', TRAIN_PIN)
    r3 = json.loads(read(ROOT / 'inputs/REACHABILITY_RESULT.original.json', R3_PIN))
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        train = z.read('results/TRAIN_EPISODES.jsonl.gz')
        priors_raw = z.read('results/FIELDS.npz')
    require(hashlib.sha256(train).hexdigest() == r3['training_member_sha256'], 'original TRAIN member exact SHA')
    rows = [json.loads(line) for line in gzip.decompress(train).splitlines()]
    require(len(rows) == 384 and all(r['split'] == 'train' for r in rows), '384 TRAIN rows only')
    require(len({r['row_id'] for r in rows}) == 384, 'unique original row identities')
    pairs = defaultdict(list)
    for row in rows:
        pairs[(row['kind'], row['seed'])].append(row['label'])
    require(len(pairs) == 192 and all(sorted(v) == [-1, 1] for v in pairs.values()), '192 actual opposite-label mirror pairs')
    require(Counter(r['kind'] for r in rows) == {'static': 128, 'markov': 128, 'forced': 128}, 'original kind denominators')
    summary = document(SCIENCE / 'RESULTS.json')
    require(summary['schema'] == 'a053.augmented-causal-history-training-budget.v32', 'correct scientific schema')
    require(summary['input_archive_sha256'] == TRAIN_PIN[1] and summary['original_r3_sha256'] == R3_PIN[1], 'reported original full input pins')
    require(summary['source_snapshot'] == '262c60a466afea693a9f62fbd78ac3e319be8752', 'reported source snapshot')
    require(summary['actual_lp_calls'] == 2 and summary['experiment_complete'] is True, 'exactly two completed reported LP calls')
    require(summary['training_rows'] == 384 and summary['independent_pairs'] == 192, 'actual training denominators')
    preflight = document(SCIENCE / 'PREFLIGHT.json')
    require(preflight['all_original_constraints_match'] is True
            and preflight['input_archive_sha256'] == TRAIN_PIN[1]
            and preflight['original_r3_sha256'] == R3_PIN[1]
            and preflight['training_rows'] == 384 and preflight['constraints_each'] == 354
            and preflight['lp_attempts_before_preflight'] == 0 and preflight['new_model_calls'] == 0,
            'both original problems preflighted before the first LP attempt')
    require(summary['decoded_members'] == ['results/TRAIN_EPISODES.jsonl.gz', 'results/FIELDS.npz']
            and summary['decoded_calibration_or_heldout'] is False, 'declared decode scope')
    require(all(summary[k] == 0 for k in ('new_model_calls', 'new_bayes_replays', 'new_seeds'))
            and summary['ordinary_adoption'] is False and summary['unseen_retention'] is False, 'reported scope boundaries')
    require(set(summary['probes']) == {'hcsn', 'ewma'}, 'only two prespecified representations')
    require(sorted(p.name for p in SCIENCE.glob('*.LP_STARTED.json')) == ['ewma.LP_STARTED.json', 'hcsn.LP_STARTED.json'], 'two retained start identities')
    require(sorted(p.name for p in SCIENCE.glob('*.LP_RETURNED.json')) == ['ewma.LP_RETURNED.json', 'hcsn.LP_RETURNED.json'], 'two retained returned solver records')
    field_bytes = read(SCIENCE / 'FIELDS.npz')
    require(hashlib.sha256(field_bytes).hexdigest() == summary['field_archive_sha256'], 'actual field archive SHA')
    verified = {}
    expected_fields = set()
    with np.load(io.BytesIO(priors_raw), allow_pickle=False) as old_fields, np.load(io.BytesIO(field_bytes), allow_pickle=False) as fields:
        for ordinal, name in enumerate(('hcsn', 'ewma'), 1):
            problem = rebuild(name, rows, old_fields[name + '_prior'], r3['probes'][name])
            stated = summary['probes'][name]
            require(document(SCIENCE / (name + '.STRICT_CHECKS.json')) == stated, 'retained per-probe result equals final summary')
            started = document(SCIENCE / (name + '.LP_STARTED.json'))
            returned = document(SCIENCE / (name + '.LP_RETURNED.json'))
            require(started['name'] == returned['name'] == name and started['lp_attempt_number'] == returned['lp_attempt_number'] == ordinal, 'fixed one-shot ordinal and identity')
            require(started['method'] == 'highs-ds' and started['options'] == OPTIONS == stated['solver_options'], 'frozen solver settings')
            fit = returned['optimizer_result']
            require(stated['lp_status'] == fit['status'] and stated['lp_success'] is fit['success']
                    and stated['lp_message'] == fit['message'] and stated['lp_iterations'] == fit['nit'], 'raw solver status reported unchanged')
            require(stated['lp_calls'] == 1 and stated['lp_seconds'] == returned['lp_seconds']
                    and math.isfinite(float(stated['lp_seconds'])) and stated['lp_seconds'] >= 0, 'single LP time and count')
            require(stated['name'] == name + '+stored_causal_history' and stated['features'] == 28 and stated['constraints'] == 354, 'fixed augmentation dimensions')
            require(stated['extra_columns'] == list(EXTRA_COLUMNS), 'exact four-column order retained')
            require(stated['row_indices'] == problem['chosen'] and stated['row_ids'] == [rows[i]['row_id'] for i in problem['chosen']]
                    and stated['signs'] == problem['signs'] and stated['required_margins'] == problem['margins'], 'full original constraint roster in output')
            require(np.array_equal(stated['scale'], problem['scale']) and np.array_equal(stated['effective_prior'], problem['w0']), 'actual coefficients and original prior')
            require(stated['standalone_belief_training'] == statistics(rows, problem['truth'], problem['old_prediction'], np.where(problem['belief'] > 0, 1, -1)), 'standalone belief diagnostic counts')
            if fit['success']:
                require(fit['status'] == 0 and math.isfinite(float(fit['fun'])), 'successful raw proposal finite objective')
                require(stated['construction_margin_float_objective'] == fit['fun'], 'construction objective is unchanged raw float')
                expected_fields.update((name + '_augmented', name + '_prior'))
                field = fields[name + '_augmented']
                separate = np.load(io.BytesIO(read(SCIENCE / (name + '.PROPOSED_FIELD.npy'))), allow_pickle=False)
                require(separate.dtype == field.dtype and separate.shape == field.shape and separate.tobytes() == field.tobytes(), 'immediate candidate bytes equal final archived candidate')
                padded_prior = np.column_stack((problem['prior'], np.zeros((2, 4), dtype='<f4')))
                require(fields[name + '_prior'].dtype == np.dtype('<f4')
                        and fields[name + '_prior'].shape == padded_prior.shape
                        and fields[name + '_prior'].tobytes() == padded_prior.tobytes(), 'unchanged padded F32 prior')
                bound = verify_certificate(problem, fit, stated['exact_original_margin_dual'])
                cost, accepted = verify_field(problem, field, fit, stated['stored_check'], rows)
                require(not (accepted and bound > 4), 'strict feasible certificate cannot contradict strict exclusion')
                verified[name] = {'status': fit['status'], 'exact_original_margin_lower_bound': str(bound),
                                  'actual_F32_cost': str(cost), 'accepted_fixed_training_problem': accepted,
                                  'budget_four_excluded_for_fixed_augmented_problem': bound > 4}
            else:
                require(stated['stored_check'] is None and stated['exact_original_margin_dual'] is None
                        and stated['strict_budget_infeasibility_claimed'] is False, 'failed float proposal makes no exact infeasibility claim')
                require(not (SCIENCE / (name + '.PROPOSED_FIELD.npy')).exists(), 'failed proposal does not invent a candidate')
                verified[name] = {'status': fit['status'], 'accepted_fixed_training_problem': False,
                                  'strict_budget_infeasibility_claimed': False, 'scope': 'float proposal did not succeed'}
        require(set(fields.files) == expected_fields, 'complete field archive has only the prespecified retained arrays')
    for filename, expected in READ_PINS.items():
        require(Path(filename).stat().st_size == expected['bytes'], 'bounded final original size')
        require(fingerprint(Path(filename).read_bytes()) == expected, 'all read originals unchanged through independent verification')
    return {'verification_pass': True, 'representations': verified, 'verified_training_rows': 384,
            'verified_mirror_pairs': 192, 'verified_constraints_per_representation': 354,
            'verified_dimensions': 28, 'verified_extra_columns': list(EXTRA_COLUMNS),
            'exact_budget': 4, 'dot_error_gamma_n': 59, 'absolute_subnormal_units': 112,
            'reported_LP_calls_reconciled': 2, 'new_solver_calls_by_verifier': 0,
            'new_model_calls_by_verifier': 0, 'new_bayes_replays_by_verifier': 0,
            'decoded_original_members': ['results/TRAIN_EPISODES.jsonl.gz', 'results/FIELDS.npz'],
            'ordinary_adoption_or_unseen_retention_certified': False,
            'scope': 'independent original-data and retained numerical certificate reconciliation; parent/source evidence binds execution scope'}


if __name__ == '__main__':
    began = time.monotonic_ns()
    try:
        report = main()
    except BaseException as error:
        report = {'verification_pass': False, 'error_type': type(error).__name__,
                  'error': str(error), 'traceback': traceback.format_exc(),
                  'new_solver_calls_by_verifier': 0, 'new_model_calls_by_verifier': 0,
                  'automatic_retry': False, 'scientific_acceptance_claimed': False}
    report.update(schema='a053.v32.independent-retained-data-verification.v1',
                  checks=CHECKS, verification_seconds=(time.monotonic_ns() - began) / 1e9,
                  predicate_count_is_not_test_or_model_count=True,
                  verifier_numpy_version=np.__version__, read_original_pins=READ_PINS)
    if not ACTUAL.is_dir():
        raise SystemExit('No actual execution directory; verification was not recorded.')
    with OUTPUT.open('x') as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write('\n')
        handle.flush()
        os.fsync(handle.fileno())
    print(json.dumps({k: report[k] for k in ('verification_pass', 'checks', 'verification_seconds')}, sort_keys=True), flush=True)
    raise SystemExit(0 if report['verification_pass'] else 1)
