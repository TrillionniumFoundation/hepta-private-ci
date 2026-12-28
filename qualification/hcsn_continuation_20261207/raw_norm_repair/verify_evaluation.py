"""Independent, read-only audit of the sealed raw-norm evaluation artifacts.

Run only AFTER the parent has collected the fresh remote evaluation.  Importing
this module or using --help reads no evaluation and generates no population.
The verifier does not import the evaluator, execute an encoder, fit a head or
select a cap.  It verifies immutable source/input seals, independently rebuilds
the declared data relationships, and checks every archived feature/head/loss.
Reports must be written outside the sealed remote results directory.
"""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import re
import subprocess
import sys
import time

import numpy as np


ARMS = ('hcsn', 'financial_polynomial', 'generic_financial', 'generic_polynomial',
        'affine_financial', 'affine_polynomial', 'quadratic_financial',
        'quadratic_polynomial', 'tanh')
SEEDS = (860201, 860203, 860209, 860213, 860221, 860239)
POPS = (870701, 870703)
CONDITIONS = ('id', 'amplitude', 'timing', 'distractor', 'half_step',
              'quarter_step', 'eighth_step')
LABELS = ('10', '100', '1000', '10000', 'unconstrained', 'prior_ridge')
STEPS = (.025, .025, .025, .025, .0125, .00625, .003125)
NEW = Path('qualification/hcsn_continuation_20261207')
OLD = Path('qualification/hcsn_rollover_audit_20261206')
F32 = np.dtype(np.float32)
U32 = 2.**-24


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def read_json(path):
    return json.loads(path.read_text(), parse_constant=lambda value:
                      (_ for _ in ()).throw(ValueError('nonfinite JSON: ' + value)))


def inside(base, name):
    relative = PurePosixPath(name)
    require(not relative.is_absolute() and '..' not in relative.parts,
            'unsafe manifest path: ' + name)
    path = base.joinpath(*relative.parts)
    require(path.resolve().is_relative_to(base.resolve()), 'path escapes root: ' + name)
    require(not path.is_symlink(), 'manifest entry is a symlink: ' + name)
    return path


def hash_mapping(base, mapping):
    require(isinstance(mapping, dict) and bool(mapping), 'empty hash mapping')
    for name, expected in mapping.items():
        require(re.fullmatch('[0-9a-f]{64}', expected) is not None, 'invalid SHA256')
        require(sha(inside(base, name)) == expected, 'hash mismatch: ' + name)


def close_scalar(actual, expected, label, rtol=2e-12, atol=2e-14):
    require(math.isfinite(float(actual)) and math.isfinite(float(expected)), label + ': nonfinite')
    require(abs(float(actual) - float(expected)) <= atol + rtol * abs(float(expected)),
            f'{label}: {actual!r} != {expected!r}')


def finite_array(array, shape, dtype, label):
    require(array.shape == shape, label + ': shape')
    require(array.dtype == np.dtype(dtype), label + ': dtype')
    require(bool(np.isfinite(array).all()), label + ': nonfinite')


def exact_norm_squared(weights, scale):
    """Exact rational norm of the mathematical stored raw coefficients."""
    return sum((Fraction.from_float(float(w)) / Fraction.from_float(float(s)))**2
               for w, s in zip(weights[:-1], scale, strict=True))


def check_prediction(feature, weights, center, scale, archived):
    """Check FP32 normalization and a conservative IEEE dot rounding envelope.

    Local BLAS bitwise equality is recorded, not required across providers.
    The gamma_25 bound covers the 24-term dot and final bias addition after
    reconstructing the pointwise FP32 normalization.  Float64 reference error
    and subnormal rounding allowance are included conservatively.
    """
    normalized = (feature - center) / scale
    require(normalized.dtype == F32 and np.isfinite(normalized).all(), 'invalid normalization')
    local = normalized @ weights[:-1] + weights[-1]
    z64, w64 = normalized.astype(np.float64), weights.astype(np.float64)
    reference = z64 @ w64[:-1] + w64[-1]
    absolute_sum = np.sum(np.abs(z64) * np.abs(w64[:-1]), axis=1) + abs(w64[-1])
    gamma = 25 * U32 / (1 - 25 * U32)
    tolerance = (gamma + 64 * np.finfo(np.float64).eps) * absolute_sum + 64 * 2.**-149
    error = np.abs(archived.astype(np.float64) - reference)
    require(bool(np.all(error <= tolerance)), 'prediction outside FP32 rounding envelope')
    # This uses the raw mathematical affine head, including normalization error.
    mathematical = ((feature.astype(np.float64) - center.astype(np.float64)) /
                    scale.astype(np.float64)) @ w64[:-1] + w64[-1]
    rounding = archived.astype(np.float64) - mathematical
    return {'bitwise_equal': bool(np.array_equal(archived, local)),
            'max_local_difference': float(np.max(np.abs(archived.astype(float) - local))),
            'max_error_over_envelope': float(np.max(np.divide(error, tolerance,
                out=np.zeros_like(error), where=tolerance > 0))),
            'raw_affine_rounding_rms': float(np.sqrt(np.mean(rounding * rounding)))}


def declared_population(seed):
    """Independent transcription of sealed input semantics; run only post-receipt."""
    count = 512
    rng = np.random.default_rng(seed)
    first_value, second_value = rng.uniform(-1, 1, (2, count))
    query = rng.choice([-1., 1.], count)
    start = rng.integers(14, 21, count)
    original = np.zeros((count, 40, 5), dtype=np.float64)
    original[:, :4, 0] = first_value[:, None]
    original[:, :4, 1] = 1.
    for i in range(count):
        original[i, start[i]:start[i] + 4, 2] = second_value[i]
        original[i, start[i]:start[i] + 4, 3] = 1.
    original[:, 30:, 4] = query[:, None]
    target = np.where(query < 0, first_value, second_value)

    amplitude = original.copy()
    amplitude[:, :, (0, 2)] *= 1.5
    timing = np.zeros_like(original)
    timing_rng = np.random.default_rng(seed + 1000000)
    begin_a = timing_rng.integers(0, 5, count)
    begin_b = timing_rng.integers(12, 25, count)
    begin_q = timing_rng.integers(29, 36, count)
    for i in range(count):
        timing[i, begin_a[i]:begin_a[i] + 4, 0] = first_value[i]
        timing[i, begin_a[i]:begin_a[i] + 4, 1] = 1.
        timing[i, begin_b[i]:begin_b[i] + 4, 2] = second_value[i]
        timing[i, begin_b[i]:begin_b[i] + 4, 3] = 1.
        timing[i, begin_q[i]:, 4] = query[i]
    distractor = original.copy()
    distractor[:, :, (0, 2)] += np.random.default_rng(seed + 2000000).normal(
        0, .03, (count, 40, 2))
    return {'id': (original, target), 'amplitude': (amplitude, 1.5 * target),
            'timing': (timing, target), 'distractor': (distractor, target)}


def check_launch(repo, results, launch_path, expected_commit):
    launch = read_json(launch_path)
    run_path = results / 'RUN_MANIFEST.json'
    run = read_json(run_path)
    require(re.fullmatch('[0-9a-f]{40}', expected_commit) is not None, 'expected immutable commit required')
    require(launch['commit'] == run['commit'] == expected_commit, 'commit mismatch')
    require(launch['task'] == run['task'], 'task mismatch')
    require(launch['files'] == run['source_files'], 'source/input manifest changed')
    require(run['phases_change_source_or_select_test'] is False, 'mutating phase declaration')
    hash_mapping(repo, launch['files'])
    require(sha(launch_path.with_suffix('.py')) == launch['launcher_sha256'], 'launcher hash mismatch')
    # Prove the checked working-tree files are the immutable committed bytes.
    # This permits a later documentation-only HEAD without weakening the pin.
    environment = {**os.environ, 'GIT_NO_LAZY_FETCH': '1'}
    for name, expected in launch['files'].items():
        completed = subprocess.run(['git', '-C', str(repo), 'show', expected_commit + ':' + name],
                                   check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   env=environment, timeout=30)
        require(hashlib.sha256(completed.stdout).hexdigest() == expected,
                'immutable commit does not contain pinned bytes: ' + name)
    actual_phases = {phase['label']: phase for phase in run['phases']}
    require(len(actual_phases) == len(run['phases']), 'duplicate launch phases')
    require(set(actual_phases) == {phase['label'] for phase in launch['phases']}, 'missing launch phases')
    for expected in launch['phases']:
        actual = actual_phases[expected['label']]
        require(not actual.get('skipped'), 'skipped launch phase: ' + expected['label'])
        command = actual['command']
        require(len(command) == 1 + len(expected['args']), 'changed phase argument count')
        for given, wanted in zip(command[1:], expected['args'], strict=True):
            if wanted.startswith('source:'):
                require(given.endswith('/source/' + wanted[7:]), 'changed phase source argument')
            elif wanted.startswith('result:'):
                require(given.endswith('/results/' + wanted[7:]), 'changed phase result argument')
            else:
                require(given == wanted, 'changed phase argument')
        require(math.isfinite(actual['seconds_including_process_start']) and
                actual['seconds_including_process_start'] >= 0, 'invalid phase timing')
    require(actual_phases['raw_norm_evaluation']['exit_code'] == 0, 'raw-norm phase failed')
    all_succeeded = all(phase['exit_code'] == 0 for phase in actual_phases.values())
    require(run['completed_all_phases'] is all_succeeded, 'inconsistent launch completion')
    hash_mapping(results, run['result_files'])
    present = {str(path.relative_to(results)) for path in results.rglob('*')
               if path.is_file() and path.name != 'RUN_MANIFEST.json'}
    require(present == set(run['result_files']), 'missing or unsealed remote result files')
    return launch, run, {'source_and_input_files': len(launch['files']),
                         'remote_result_files': len(run['result_files']),
                         'all_launch_phases_succeeded': all_succeeded,
                         'raw_norm_phase_succeeded': True,
                         'run_manifest_sha256': sha(run_path)}


def check_candidates(repo, fit_inputs, start, launch):
    directory = repo / NEW / 'raw_norm_repair/artifacts'
    seal_path = directory / 'CANDIDATES_SEAL.json'
    seal = read_json(seal_path)
    hash_mapping(directory, seal['sha256'])
    hash_mapping(fit_inputs, seal['parent_input_sha256'])
    hash_mapping(directory.parent, seal['source_sha256'])
    protocol = read_json(directory / 'PROTOCOL.json')
    selection = read_json(directory / 'SELECTION.json')
    require(protocol['input_sha256'] == seal['parent_input_sha256'], 'parent input pin mismatch')
    require(protocol['source_sha256'] == seal['source_sha256'], 'fit source pin mismatch')
    require(tuple(protocol['model_seeds']) == SEEDS and tuple(protocol['arms']) == ARMS,
            'training protocol arm/seed mismatch')
    require(protocol['finite_caps'] == [10., 100., 1000., 10000.], 'finite cap protocol changed')
    require(protocol['uncapped_diagnostic_eligible_for_selection'] is False,
            'uncapped control became selectable')
    require(selection['selection_uses_evaluation'] is False and
            selection['selected_cap'] == seal['selected_cap'] == start['selected_cap'] == 1000.,
            'selected cap changed or test selection declared')
    eligible = [r for r in selection['scores_by_cap'] if r['eligible']]
    require({r['cap'] for r in eligible} == {10., 100., 1000., 10000.}, 'selection eligibility changed')
    best = min(r['worst_validation_nmse'] for r in eligible)
    selected = min(r['cap'] for r in eligible if r['worst_validation_nmse'] <= best + 1e-12)
    require(selected == 1000., 'sealed validation scores do not select 1000')
    require(sha(directory / 'candidates.npz') == sha(directory / 'candidates_cap_1000.npz'),
            'selected bundle differs from fixed cap')
    require(start['candidate_seal_sha256'] == sha(seal_path), 'start candidate seal mismatch')
    require(start['source_sha256'] == sha(repo / NEW / 'evaluate_raw_norm.py'), 'start source mismatch')
    require(start['protocol_sha256'] == sha(repo / NEW / 'EVALUATION_PROTOCOL.md'), 'start protocol mismatch')
    require(tuple(start['population_seeds']) == POPS and start['new_fit_or_selection'] is False,
            'evaluation population or selection declaration changed')

    paths = {label: directory / f'candidates_cap_{label}.npz' for label in LABELS[:-1]}
    paths['prior_ridge'] = repo / OLD / 'robustness_results/candidates.npz'
    require(sha(paths['prior_ridge']) == seal['parent_input_sha256']['candidates.npz'],
            'prior comparator changed')
    require(start['candidate_sha256'] == {label: sha(path) for label, path in paths.items()},
            'start candidate bundle map mismatch')
    bundles = {label: np.load(path, allow_pickle=False) for label, path in paths.items()}
    hidden_shapes = {'input': (8, 5), 'bias': (8,), 'recurrent': (8, 24)}
    hidden_keys = {f'{seed}__hidden__{name}' for seed in SEEDS for name in hidden_shapes}
    head_keys = {f'{seed}_{arm}__{name}' for seed in SEEDS for arm in ARMS
                 for name in ('weights', 'center', 'scale')}
    heads, exact_checks = {}, 0
    max_norm = {label: 0. for label in LABELS}
    for label, bundle in bundles.items():
        require(set(bundle.files) == hidden_keys | head_keys, 'candidate schema mismatch: ' + label)
        for seed in SEEDS:
            for name, shape in hidden_shapes.items():
                key = f'{seed}__hidden__{name}'
                finite_array(bundle[key], shape, np.float32, key)
                require(np.array_equal(bundle[key], bundles['1000'][key]), 'unequal hidden parameters')
            for arm in ARMS:
                key = f'{seed}_{arm}'
                weights, center, scale = (bundle[key + '__' + name] for name in ('weights', 'center', 'scale'))
                for value, shape, name in ((weights, (25,), 'weights'),
                                          (center, (24,), 'center'), (scale, (24,), 'scale')):
                    finite_array(value, shape, np.float32, key + ':' + name)
                require(bool(np.all(scale > 0)), 'nonpositive normalizer')
                if label != 'prior_ridge':
                    require(np.array_equal(scale, np.ones(24, dtype=np.float32)), 'raw head has nonunit scale')
                norm = float(np.linalg.norm(weights[:-1].astype(float) / scale))
                max_norm[label] = max(max_norm[label], norm)
                if label in LABELS[:4]:
                    require(exact_norm_squared(weights, scale) <= int(label)**2,
                            'exact stored raw coefficient norm exceeds finite budget')
                    exact_checks += 1
                heads[(seed, arm, label)] = (weights, center, scale, norm)
    return heads, {'unique_heads': len(heads), 'finite_exact_norm_checks': exact_checks,
                   'maximum_raw_norm_by_cap': max_norm,
                   'candidate_seal_sha256': sha(seal_path),
                   'original_train_validation_input_files_hashed': len(seal['parent_input_sha256'])}


def feature_range_check(feature, table, arm):
    # A coarse necessary bound only. It is not an independent trajectory solve.
    n = table.shape[0]
    tolerance = (1e-4 + 2 * n * 1e-7 + n * U32 / (1 - n * U32)) * max(1., float(abs(table).max()))
    if arm == 'tanh':
        upper = np.sum(np.abs(table.astype(float)), axis=0)
        lower = -upper
    else:
        lower, upper = table.min(axis=0), table.max(axis=0)
    cells = feature.reshape(512, 8, 3)
    require(bool(np.all(cells >= lower - tolerance) and np.all(cells <= upper + tolerance)),
            'feature outside necessary state/table range')


def verify(args):
    began = time.perf_counter()
    repo, results = args.repo.resolve(), args.results.resolve()
    require(not args.output.resolve().is_relative_to(results), 'report would alter sealed result tree')
    require(not args.summary.resolve().is_relative_to(results), 'summary would alter sealed result tree')
    launch, run, seal_report = check_launch(repo, results, args.launch_manifest, args.expected_commit)
    directory = results / 'raw_norm_evaluation'
    start = read_json(directory / 'START.json')
    evaluation = read_json(directory / 'EVALUATION.json')
    compact = read_json(directory / 'SUMMARY.json')
    require(compact == {k: v for k, v in evaluation.items() if k not in ('rows', 'artifacts')},
            'SUMMARY does not match EVALUATION')
    require(evaluation['fit_performed'] is False and evaluation['evaluation_used_for_selection'] is False
            and evaluation['selected_cap'] == 1000, 'evaluation trained or reselected')
    require(evaluation['hidden_calls'] == 756 and evaluation['head_rows'] == 4536, 'declared row count')
    require(len(evaluation['rows']) == 4536, 'actual row count')
    hash_mapping(directory, evaluation['artifacts'])
    expected_artifacts = {f'population_{pop}.npz' for pop in POPS} | {
        f'predictions_{pop}_{seed}.npz' for pop in POPS for seed in SEEDS}
    require(set(evaluation['artifacts']) == expected_artifacts, 'incomplete prediction/input archive set')
    for name, digest in evaluation['artifacts'].items():
        require(run['result_files']['raw_norm_evaluation/' + name] == digest, 'nested output seals disagree')

    heads, head_report = check_candidates(repo, args.fit_inputs, start, launch)
    table_manifest = read_json(repo / NEW / 'TABLES.json')
    table_path = repo / NEW / 'frozen_tables.npz'
    require(sha(table_path) == table_manifest['sha256'] == start['tables_sha256'], 'geometry seal mismatch')
    tables = np.load(table_path, allow_pickle=False)
    rows = {}
    expected_keys = {(pop, seed, condition, arm, label) for pop in POPS for seed in SEEDS
                     for condition in CONDITIONS for arm in ARMS for label in LABELS}
    for row in evaluation['rows']:
        key = tuple(row[name] for name in ('population', 'seed', 'condition', 'arm', 'cap'))
        require(key not in rows, 'duplicate result row')
        rows[key] = row
    require(set(rows) == expected_keys, 'missing or extra factorial result rows')

    diagnostics = ('mass_error', 'minimum_state', 'mean_events_per_unit', 'drive_saturation_fraction',
                   'maximum_top_edge_mass', 'stored_state_scalars', 'mean_final_refractory')
    totals = {'features': 0, 'heads': 0, 'predicted_values': 0, 'bitwise_head_matches': 0,
              'max_local_prediction_difference': 0., 'max_FP32_error_over_envelope': 0.,
              'encoder_seconds': 0., 'setup_seconds': 0., 'head_seconds': 0.,
              'maximum_mass_error': 0., 'minimum_state': 0.}
    rounding_rms, clocks = {}, []
    population_hashes = {}
    for pop in POPS:
        raw_path = directory / f'population_{pop}.npz'
        raw = np.load(raw_path, allow_pickle=False)
        declared = declared_population(pop)
        require(set(raw.files) == {f'{condition}__{name}' for condition in CONDITIONS[:4]
                                  for name in ('x', 'y')}, 'raw population schema')
        for condition, (x, y) in declared.items():
            finite_array(raw[condition + '__x'], (512, 40, 5), np.float64, 'raw input')
            finite_array(raw[condition + '__y'], (512,), np.float64, 'raw target')
            require(np.array_equal(raw[condition + '__x'], x), 'seed/mask/input semantics mismatch')
            require(np.array_equal(raw[condition + '__y'], y), 'seed/target semantics mismatch')
        target_stack = np.asarray([declared[c if c in declared else 'id'][1] for c in CONDITIONS])
        population_hashes[str(pop)] = sha(raw_path)
        for seed in SEEDS:
            archive = np.load(directory / f'predictions_{pop}_{seed}.npz', allow_pickle=False)
            require(set(archive.files) == {'features', 'predictions', 'targets'}, 'prediction archive schema')
            features, predictions, targets = (archive[k] for k in ('features', 'predictions', 'targets'))
            finite_array(features, (7, 9, 512, 24), np.float32, 'all features')
            finite_array(predictions, (7, 9, 6, 512), np.float32, 'all predictions')
            finite_array(targets, (7, 512), np.float64, 'all targets')
            require(np.array_equal(targets, target_stack), 'view/seed targets differ from declared population')
            for ci, condition in enumerate(CONDITIONS):
                zero = float(np.mean(targets[ci]**2))
                require(zero > 0, 'nonpositive NMSE normalizer')
                dt = STEPS[ci]
                for ai, arm in enumerate(ARMS):
                    feature = features[ci, ai]
                    feature_range_check(feature, tables[f'{arm}:{dt}__attr__features'], arm)
                    totals['features'] += 1
                    shared = None
                    for li, label in enumerate(LABELS):
                        key = (pop, seed, condition, arm, label)
                        row = rows[key]
                        weights, center, scale, norm = heads[(seed, arm, label)]
                        prediction = predictions[ci, ai, li]
                        arithmetic = check_prediction(feature, weights, center, scale, prediction)
                        rounding_rms[key] = arithmetic['raw_affine_rounding_rms']
                        totals['heads'] += 1
                        totals['predicted_values'] += len(prediction)
                        totals['bitwise_head_matches'] += int(arithmetic['bitwise_equal'])
                        totals['max_local_prediction_difference'] = max(totals['max_local_prediction_difference'],
                                                                        arithmetic['max_local_difference'])
                        totals['max_FP32_error_over_envelope'] = max(totals['max_FP32_error_over_envelope'],
                                                                    arithmetic['max_error_over_envelope'])
                        mse = float(np.mean((prediction.astype(float) - targets[ci])**2))
                        close_scalar(row['mse'], mse, 'MSE')
                        close_scalar(row['zero_mse'], zero, 'zero predictor MSE')
                        close_scalar(row['nmse'], mse / zero, 'NMSE')
                        close_scalar(row['raw_norm'], norm, 'raw norm')
                        current = {name: row[name] for name in diagnostics}
                        require(shared is None or current == shared, 'heads do not share encoder diagnostics')
                        shared = current
                        for name in ('encoder_seconds', 'setup_seconds', 'head_seconds'):
                            require(math.isfinite(row[name]) and row[name] >= 0, 'invalid cost')
                            if label != '10' and name != 'head_seconds':
                                require(row[name] == 0., 'encoder cost duplicated across heads')
                            totals[name] += row[name]
                        expected_state = 224 if arm == 'tanh' else 8 * (26 + round(.05 / dt))
                        require(row['stored_state_scalars'] == expected_state, 'incorrect physical-clock state count')
                        require(0 <= row['drive_saturation_fraction'] <= 1, 'invalid saturation fraction')
                        require(row['mean_events_per_unit'] >= 0, 'negative event mass')
                        require(0 <= row['maximum_top_edge_mass'] <= 1.0002, 'invalid edge mass')
                        if arm == 'tanh':
                            require(row['mean_final_refractory'] is None, 'tanh has refractory diagnostic')
                        else:
                            require(0 <= row['mass_error'] <= 1e-4, 'mass invariant violation')
                            require(-1e-7 <= row['minimum_state'] <= 0, 'positivity invariant violation')
                            require(-1e-7 <= row['mean_final_refractory'] <= 1.0002,
                                    'invalid refractory mass')
                        totals['maximum_mass_error'] = max(totals['maximum_mass_error'], row['mass_error'])
                        totals['minimum_state'] = min(totals['minimum_state'], row['minimum_state'])
            # Finite-sample deterministic slope bound, with separately measured
            # floating-point error; it is not a population mesh guarantee.
            for ai, arm in enumerate(ARMS):
                for left, right in ((0, 4), (4, 5), (5, 6)):
                    difference = features[right, ai].astype(float) - features[left, ai].astype(float)
                    feature_rms = float(np.sqrt(np.mean(np.sum(difference * difference, axis=1))))
                    prediction_delta = (predictions[right, ai, 2].astype(float) -
                                        predictions[left, ai, 2].astype(float))
                    prediction_rms = float(np.sqrt(np.mean(prediction_delta * prediction_delta)))
                    arithmetic_rms = (rounding_rms[(pop, seed, CONDITIONS[left], arm, '1000')] +
                                      rounding_rms[(pop, seed, CONDITIONS[right], arm, '1000')])
                    admitted = 1000. * feature_rms + arithmetic_rms
                    require(prediction_rms <= admitted + 1e-11 * max(1., admitted),
                            'observed selected-head sensitivity inequality violated')
                    clocks.append({'population': pop, 'seed': seed, 'arm': arm,
                                   'pair': CONDITIONS[left] + '_to_' + CONDITIONS[right],
                                   'feature_rms': feature_rms, 'prediction_rms': prediction_rms,
                                   'admitted_slope_term': 1000. * feature_rms,
                                   'measured_arithmetic_rms_sum': arithmetic_rms})

    require(totals['features'] == 756 and totals['heads'] == 4536, 'verification coverage incomplete')
    close_scalar(totals['predicted_values'], 4536 * 512, 'prediction element coverage', 0, 0)
    require(totals['encoder_seconds'] + totals['setup_seconds'] + totals['head_seconds'] <=
            evaluation['seconds_after_imports'] * (1 + 1e-8) + 1e-6, 'cost sum exceeds elapsed phase')

    summaries = {(r['condition'], r['arm'], r['cap']): r for r in evaluation['summary']}
    require(len(evaluation['summary']) == len(summaries) == 7 * 9 * 6, 'summary coverage')
    for condition in CONDITIONS:
        for arm in ARMS:
            for label in LABELS:
                group = [rows[(pop, seed, condition, arm, label)] for pop in POPS for seed in SEEDS]
                summary = summaries[(condition, arm, label)]
                for name in ('mse', 'nmse'):
                    close_scalar(summary[name], np.mean([r[name] for r in group]), 'summary ' + name)

    contrasts = []
    for arm in ARMS:
        for condition in CONDITIONS:
            values = {label: float(summaries[(condition, arm, label)]['nmse'])
                      for label in ('1000', 'unconstrained', 'prior_ridge')}
            seed_deltas = {}
            for comparator in ('unconstrained', 'prior_ridge'):
                seed_deltas[comparator] = [float(np.mean([
                    rows[(pop, seed, condition, arm, '1000')]['nmse'] -
                    rows[(pop, seed, condition, arm, comparator)]['nmse'] for pop in POPS]))
                    for seed in SEEDS]
            contrasts.append({'arm': arm, 'condition': condition, 'mean_nmse': values,
                              'selected_minus_comparator_by_model_seed': seed_deltas,
                              'selected_minus_unconstrained': values['1000'] - values['unconstrained'],
                              'selected_minus_prior_ridge': values['1000'] - values['prior_ridge']})
    clock_summary = []
    for arm in ARMS:
        for pair in ('id_to_half_step', 'half_step_to_quarter_step', 'quarter_step_to_eighth_step'):
            group = [row for row in clocks if row['arm'] == arm and row['pair'] == pair]
            clock_summary.append({'arm': arm, 'pair': pair, 'paired_blocks': len(group),
                **{name + '_mean': float(np.mean([r[name] for r in group]))
                   for name in ('feature_rms', 'prediction_rms', 'admitted_slope_term',
                                'measured_arithmetic_rms_sum')}})
    result = {'pass': True, 'expected_commit': args.expected_commit,
              'selection_fixed_to_1000': True, 'fit_or_reselection_performed': False,
              'immutable_seals': seal_report, 'candidate_checks': head_report,
              'coverage_and_costs': totals, 'condition_comparisons': contrasts,
              'model_seed_order': SEEDS, 'population_seed_order': POPS,
              'latent_examples_total': 1024, 'population_sha256': population_hashes,
              'target_and_mask_checks': 'All four archived raw views match independent declared-seed reconstruction; all seven target views match across all six model seeds.',
              'prediction_check': 'Every archived head is checked against independently reconstructed FP32 normalization and the gamma_25 dot/bias rounding bound; local BLAS bitwise matches separately counted.',
              'feature_check_scope': 'All 756 stored feature matrices checked for schema, FP32, finiteness, necessary table ranges, shared use by six heads and artifact integrity. Encoder trajectories were not recomputed.',
              'observed_clock_bounds': clock_summary, 'observed_clock_blocks_checked': len(clocks),
              'bound_scope': 'Selected stored affine head on these measured feature pairs, with measured arithmetic discrepancy added. No uniform hidden-state, physical-time or population guarantee.',
              'statistical_scope': 'Descriptive paired contrasts. Model seeds, two populations and repeated nuisance views are not 4536 independent trials; no inferential confidence claim.',
              'evaluation_seconds_after_imports': evaluation['seconds_after_imports'],
              'verification_seconds': time.perf_counter() - began,
              'verifier_sha256': sha(Path(__file__)), 'versions': {'python': platform.python_version(),
                                                               'numpy': np.__version__}}
    lines = ['# Independent raw-norm evaluation verification', '',
             f"Pass: **{result['pass']}**. Immutable source commit: `{args.expected_commit}`.", '',
             'Checked 756 feature matrices, 4536 head rows (2,322,432 predictions), all losses, '
             '216 exact finite raw-norm bounds, source/input/output seals, targets and masks. '
             'Selected cap remains 1000; no fitting or test selection occurs.', '',
             'The encoder is not rerun. Feature checks establish archived data integrity and necessary '
             'range invariants; head arithmetic/losses are independently replayed.', '',
             '## HCSN and tanh: mean normalized squared error', '',
             'Means cover two populations and six shared model seeds. Lower is better. '
             'These repeated conditions are correlated comparisons.', '',
             '| Arm | Condition | Selected 1000 | Uncapped control | Prior ridge | Δ selected − uncapped | Δ selected − prior |',
             '|---|---|---:|---:|---:|---:|---:|']
    for row in contrasts:
        if row['arm'] in ('hcsn', 'tanh'):
            v = row['mean_nmse']
            lines.append(f"| {row['arm']} | {row['condition']} | {v['1000']:.9g} | "
                         f"{v['unconstrained']:.9g} | {v['prior_ridge']:.9g} | "
                         f"{row['selected_minus_unconstrained']:+.9g} | {row['selected_minus_prior_ridge']:+.9g} |")
    lines += ['', 'All nine arms and six paired model-seed contrasts are retained in the JSON report.', '',
              '## Verification scope', '',
              f"- Local BLAS bitwise head matches: {totals['bitwise_head_matches']} / 4536; "
              'all archived predictions must satisfy the predeclared FP32 rounding envelope.',
              f"- Finite observed mesh comparisons checked: {len(clocks)}. The slope term is "
              '`1000 × measured raw-feature RMS shift`, with arithmetic error added.',
              '- This does not establish a uniform feature-error bound or superior generalization.',
              f"- All launcher phases succeeded: {seal_report['all_launch_phases_succeeded']}; "
              'the raw-norm phase must have succeeded independently.',
              f"- Verifier runtime: {result['verification_seconds']:.3f} seconds.", '']
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    args.summary.write_text('\n'.join(lines))
    print(json.dumps({'pass': True, 'features_checked': totals['features'],
                      'head_rows_checked': totals['heads'],
                      'finite_exact_norm_checks': head_report['finite_exact_norm_checks'],
                      'selected_cap': 1000, 'seconds': result['verification_seconds'],
                      'output': str(args.output), 'summary': str(args.summary)}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True, help='Local checkout containing every pinned source/input asset')
    parser.add_argument('--results', type=Path, required=True, help='Collected remote results directory containing RUN_MANIFEST.json')
    parser.add_argument('--launch-manifest', type=Path, required=True)
    parser.add_argument('--expected-commit', required=True)
    parser.add_argument('--fit-inputs', type=Path, required=True, help='Original archived train/validation fit directory; only three sealed inputs are hashed')
    parser.add_argument('--output', type=Path, required=True, help='JSON report outside sealed results')
    parser.add_argument('--summary', type=Path, required=True, help='Markdown summary outside sealed results')
    args = parser.parse_args()
    verify(args)


if __name__ == '__main__':
    main()
