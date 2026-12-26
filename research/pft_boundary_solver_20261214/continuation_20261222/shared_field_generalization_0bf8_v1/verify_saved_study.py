"""Separate-process replay of the eight closed v2 study artifacts; no fitting."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True
import numpy as np
import independent_study as independent


FROZEN_STUDY_COMMIT = 'ae7387d5e6c811cf54493c712963b6f3dcb35213'
EXPECTED_SOURCES = {
    'PROTOCOL.json': {'bytes': 6614, 'sha256': 'eac2c41acb6d68961b2519aedb6d7dcaea792db875620e6da405c2bea468c303'},
    'data_model.py': {'bytes': 5843, 'sha256': '523a3b71faf623c9170f729d2321ba9a9321f04e9441d32653b3dd1708b02c91'},
    'fit.py': {'bytes': 5401, 'sha256': '6b34971911390523263f888f3f7ff95aeaaa37fe0a8913418d37114b74dde6f2'},
    'independent_study.py': {'bytes': 13148, 'sha256': 'b8514052088a10dba5439229b67866512008457fc73d6492158b2fd49c0d76f9'},
    'objective.py': {'bytes': 5200, 'sha256': '511d83527a6f0a20293b9ce5a1bce9b07eca890f08c2251f62b39041442f47e0'},
    'run_study.py': {'bytes': 22219, 'sha256': 'abe95fcad8eb7187196c47eba63c22d1a768afc1a04f3ee94389e06025f62f1e'}}
PROTOCOL_CANONICAL_SHA256 = '3966122ad347801afd6192b29d3574a24b8e8eee2d4c22d4cd0a976d9adf0402'
ARTIFACTS = ('RESULTS.json', 'SELECTION.json', 'SOURCE_MANIFEST.json', 'COEFFICIENTS.npz',
             'FIT_INPUTS.npz', 'OBSERVATIONS.npz', 'INDEPENDENT.json', 'COMPLETION.json')
COUNTS = {'train': 32, 'protection': 16, 'development': 16, 'test': 32}
REFERENCE_KEYS = ('shared_mu_0.1', 'autodiff_mu_0.1')
RESIDUAL_LIMIT, KL_LIMIT = 1e-5, .01


def file_identity(path):
    content = path.read_bytes()
    return {'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()}


def coefficient_identity(array):
    return {'shape': list(array.shape), 'dtype': str(array.dtype),
            'sha256': hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()}


def read_json(path):
    def invalid(value):
        raise ValueError('Non-finite JSON literal: ' + value)
    return json.loads(path.read_text(), parse_constant=invalid)


def verify_records(root, audit, report):
    identities = {name: file_identity(root / name) for name in ARTIFACTS}
    report['artifact_identities'] = identities
    records = {name[:-5]: read_json(root / name) for name in ARTIFACTS if name.endswith('.json')}
    result, selection, original = records['RESULTS'], records['SELECTION'], records['INDEPENDENT']
    completion, sources = records['COMPLETION'], records['SOURCE_MANIFEST']
    expected_files = set(ARTIFACTS) - {'COMPLETION.json'}
    audit.check('completion_file_set', set(completion['files']) == expected_files, 'closed artifact set')
    for name in expected_files:
        audit.check('artifact_identity', identities[name] == completion['files'].get(name), name)
    audit.check('artifact_byte_count', sum(identities[n]['bytes'] for n in expected_files)
                == completion['known_total_bytes_excluding_completion'], 'excluding completion')
    audit.check('artifact_budget', sum(v['bytes'] for v in identities.values()) <= 33554432
                and completion['declared_maximum_bytes'] == 33554432, '32 MiB')
    for data, label in ((result, 'result'), (completion, 'completion')):
        audit.check('execution_delivery_status', data['status'] == data['scientific_execution_status'] == 'completed'
                    and data['delivery_status'] == 'complete', label)
    audit.check('completion_contract', completion['missing_expected_artifacts'] == []
                and completion['automatic_reruns'] == 0, 'complete without automatic reruns')
    audit.check('source_identity', sources == EXPECTED_SOURCES == result['source_manifest'], 'six frozen source identities')
    audit.check('independent_source_identity', file_identity(Path(independent.__file__)) == EXPECTED_SOURCES['independent_study.py']
                and original['source_sha256'] == EXPECTED_SOURCES['independent_study.py']['sha256'], 'checker implementation')
    audit.check('protocol_identity', original['protocol_canonical_sha256'] == PROTOCOL_CANONICAL_SHA256, 'frozen protocol')
    audit.check('original_independent_status', original['completed'] and original['all_checks_passed']
                and original['failed_check_count'] == 0, 'original in-process check')
    audit.check('original_tolerances', original['absolute_comparison_tolerance'] == independent.ABSOLUTE_TOLERANCE
                and original['relative_comparison_tolerance'] == independent.RELATIVE_TOLERANCE, 'same tolerances')
    audit.check('selection_identity', result['selection_sha256'] == identities['SELECTION.json']['sha256'], 'selection bytes')
    audit.check('selection_records', selection['candidate_information'] == result['candidates']
                and selection['selected'] == result['selection'], 'preserved candidate and selection records')
    audit.check('pretest_flags', selection['test_download_started'] is False
                and selection['test_observations_started'] is False, 'recorded flags only')
    events = result['events']
    selection_events = [i for i, e in enumerate(events) if e['event'] == 'selection_fsynced']
    test_events = [i for i, e in enumerate(events) if e['event'] == 'read_dataset_test']
    audit.check('recorded_event_order', len(selection_events) == len(test_events) == 1
                and selection_events[0] < test_events[0], 'record consistency; not fresh timing evidence')
    for name, value in result['artifact_identities_before_results'].items():
        audit.check('early_artifact_identity', identities.get(name) == value, name)
    return result, selection, original


def verify_selection(result, selection, audit, report):
    candidates, metrics = result['candidates'], result['evaluations']
    expected = {'parent', 'autodiff_mu_0.1'} | {family + '_mu_' + mu for family in ('shared', 'bias')
                                                 for mu in ('0.01', '0.1', '1')}
    audit.check('candidate_set', set(candidates) == set(metrics) == expected, 'all eight outcomes')
    for key, data in selection['pretest_evaluations'].items():
        audit.check('pretest_metric_snapshot', set(data) == {'train', 'protection', 'development'}
                    and data == {s: metrics[key][s] for s in data}, key)
    chosen = {}
    for family in ('shared', 'bias'):
        eligible = ['parent']
        for key, info in candidates.items():
            if info['family'] != family:
                continue
            fit, values = info['fit'], metrics[key]
            numbers = [fit['gradient_l2'], values['development']['nll'],
                       values['development']['kl'], values['protection']['kl']]
            audit.check('finite_selection_inputs', all(math.isfinite(x) for x in numbers), key)
            audit.check('fit_contract', fit['mu'] in (.01, .1, 1.) and fit['gamma'] == 1.
                        and fit['method'] == 'analytic_gradient_scipy_lbfgsb', key)
            if numbers[0] <= RESIDUAL_LIMIT and numbers[2] <= KL_LIMIT and numbers[3] <= KL_LIMIT:
                eligible.append(key)
        chosen[family] = min(eligible, key=lambda key: (metrics[key]['development']['nll'],
                                                       0 if key == 'parent' else 1, key))
        audit.check('pretest_selector', chosen[family] == selection['selected'][family], family)
        audit.check('selected_coefficient_identity', selection['coefficient_identities'][family]
                    == candidates[chosen[family]]['coefficient'], family)
    shared, bias = metrics[chosen['shared']]['test'], metrics[chosen['bias']]['test']
    gates = {'shared_test_delta_nll': shared['delta_nll'], 'shared_test_kl': shared['kl'],
             'shared_test_primary_pass': shared['delta_nll'] <= -.01 and shared['kl'] <= .01,
             'feature_gain_over_selected_bias': bias['nll'] - shared['nll'],
             'feature_gain_pass': bias['nll'] - shared['nll'] >= .005}
    for key, value in gates.items():
        if isinstance(value, bool):
            audit.check('test_gate_arithmetic', value == result['empirical_gates'][key], key)
        else:
            audit.close('test_gate_arithmetic', value, result['empirical_gates'][key], key)
    audit.close('test_delta_arithmetic', shared['nll'] - shared['parent_nll'], shared['delta_nll'], 'selected shared')
    report['reconstructed_selection'] = chosen
    report['record_arithmetic_only_test_gates'] = gates


def load_saved_arrays(root, result, selection, original, audit):
    datasets, matrices = {}, {}
    with np.load(root / 'FIT_INPUTS.npz', allow_pickle=False) as saved:
        expected = {split + '_' + name for split in ('train', 'protection') for name in ('z', 'phi', 'y', 'task')}
        audit.check('fit_archive_keys', set(saved.files) == expected, 'fit inputs')
        for split in ('train', 'protection'):
            data = {name: saved[split + '_' + name].copy() for name in ('z', 'phi', 'y', 'task')}
            audit.check('fit_shape_dtype', data['z'].shape == (2 * COUNTS[split], 50304)
                        and data['phi'].shape == (2 * COUNTS[split], 9)
                        and data['y'].shape == data['task'].shape == (2 * COUNTS[split],)
                        and data['z'].dtype == np.float32 and data['phi'].dtype == np.float64
                        and np.issubdtype(data['y'].dtype, np.integer)
                        and np.issubdtype(data['task'].dtype, np.integer), split)
            groups = independent._task_groups(data['task'])
            audit.check('task_weight_contract', len(groups) == COUNTS[split]
                        and all(len(rows) == 2 for rows in groups.values()), split)
            audit.check('finite_input_contract', np.all(np.isfinite(data['z'])) and np.all(np.isfinite(data['phi']))
                        and np.max(np.linalg.norm(data['phi'], axis=1)) <= 1 + 1e-12
                        and np.all((data['y'] >= 0) & (data['y'] < 50304)), split)
            for name, value in data.items():
                audit.check('original_array_identity', independent._hash_array(value)
                            == original['array_identities'][split + '/' + name], split + '/' + name)
            datasets[split] = data
    archive = selection['coefficient_archive']
    needed = (set(selection['selected'].values()) | set(REFERENCE_KEYS)) - {'parent'}
    audit.check('coefficient_archive_coverage', set(archive) == needed
                and all(value == 'matrix__' + key for key, value in archive.items()), 'selected and fixed references')
    with np.load(root / 'COEFFICIENTS.npz', allow_pickle=False) as saved:
        audit.check('coefficient_archive_keys', set(saved.files) == set(archive.values()) | {'basis'}, 'unique matrices')
        basis = saved['basis'].copy()
        audit.check('basis_shape', basis.shape == (128, 8) and basis.dtype == np.float64
                    and np.all(np.isfinite(basis)), 'saved basis')
        for key, name in archive.items():
            matrices[key] = saved[name].copy()
    recipe = selection['parent_recipe']
    if recipe != {'shape': [50304, 9], 'dtype': 'float64', 'fill': 0.0}:
        raise ValueError('Unexpected parent reconstruction recipe')
    matrices['parent'] = np.zeros((50304, 9), dtype=np.float64)
    for key, matrix in matrices.items():
        columns = 1 if result['candidates'][key]['family'] == 'bias' else 9
        audit.check('coefficient_shape_finite', matrix.shape == (50304, columns)
                    and matrix.dtype == np.float64 and np.all(np.isfinite(matrix)), key)
        audit.check('coefficient_identity', coefficient_identity(matrix) == result['candidates'][key]['coefficient'], key)
        audit.check('original_coefficient_identity', independent._hash_array(matrix)
                    == original['array_identities']['matrix/' + key], key)
    with np.load(root / 'OBSERVATIONS.npz', allow_pickle=False) as saved:
        for split in COUNTS:
            for name in ('phi', 'y', 'task'):
                value = saved[split + '_' + name]
                audit.check('observation_identity', independent._hash_array(value)
                            == original['array_identities'][split + '/' + name], split + '/' + name)
                if split in datasets:
                    audit.check('fit_observation_equal', np.array_equal(value, datasets[split][name]), split + '/' + name)
    return datasets, matrices


def replay_arrays(datasets, matrices, result, original, audit, report):
    replayed, gradients = {}, {}
    for key, matrix in matrices.items():
        replayed[key] = {}
        for split, data in datasets.items():
            value = independent._replay_metrics(data, matrix, result['evaluations'][key][split], audit, key + '/' + split)
            replayed[key][split] = value
            for metric in ('nll', 'parent_nll', 'delta_nll', 'kl', 'ideal_f64_nll', 'ideal_f64_kl'):
                audit.close('original_independent_metric', value[metric],
                            original['recomputed_metrics'][key][split][metric], [key, split, metric])
    for key in REFERENCE_KEYS:
        info = result['candidates'][key]
        expected_method = 'torch_autodiff_lbfgs' if key.startswith('autodiff') else 'analytic_gradient_scipy_lbfgsb'
        audit.check('reference_fit_contract', info['fit']['mu'] == .1 and info['fit']['gamma'] == 1.
                    and info['fit']['method'] == expected_method, key)
        gradients[key] = independent._replay_gradient(datasets['train'], datasets['protection'],
                                                     matrices[key], info, audit, key)
        for metric in ('objective', 'gradient_l2', 'data_cross_entropy', 'parent_protection_kl', 'regularization',
                       'formal_parameter_error_bound', 'formal_objective_gap_bound'):
            audit.close('original_independent_gradient', gradients[key][metric],
                        original['recomputed_gradients'][key][metric], [key, metric])
    comparison = result['same_objective_comparison']
    for label, key in zip(('direct', 'autodiff'), REFERENCE_KEYS):
        audit.check('reference_comparison_key', comparison[label + '_key'] == key, label)
        for metric in ('gradient_l2', 'formal_objective_gap_bound'):
            audit.close('comparison_residual', gradients[key][metric], comparison[label + '_' + metric], label + '/' + metric)
        audit.close('recorded_fit_timing', result['candidates'][key]['fit']['full_call_wall_seconds'],
                    comparison[label + '_full_call_seconds'], label)
    both = all(gradients[key]['gradient_l2'] <= RESIDUAL_LIMIT for key in REFERENCE_KEYS)
    audit.check('residual_qualification', both == comparison['both_residual_qualified']
                and comparison['speed_comparison_requires_both_residual_qualified'] is True, 'qualification may be false')
    audit.close('reference_coefficient_difference', float(np.max(np.abs(matrices[REFERENCE_KEYS[0]] - matrices[REFERENCE_KEYS[1]]))),
                comparison['coefficient_max_difference'], 'same saved matrices')
    report.update({'recomputed_train_protection_metrics': replayed, 'recomputed_reference_gradients': gradients,
                   'recomputed_both_residual_qualified': both})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--artifacts', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    root, destination = Path(args.artifacts).resolve(), Path(args.out).resolve()
    try:
        destination.relative_to(root)
    except ValueError:
        pass
    else:
        raise ValueError('Replay JSON must be outside the closed artifact directory')
    if destination.exists():
        raise FileExistsError(destination)
    started, cpu_started = time.perf_counter(), time.process_time()
    audit = independent._Audit()
    report = {'schema': 'pft.shared-field.saved-replay.20261222.v1', 'completed': False,
              'frozen_study_commit': FROZEN_STUDY_COMMIT, 'artifact_directory': str(root),
              'verifier_sha256': file_identity(Path(__file__))['sha256'], 'numpy': np.__version__,
              'model_calls': 0, 'fitting_calls': 0, 'sample_draws': 0,
              'absolute_comparison_tolerance': independent.ABSOLUTE_TOLERANCE,
              'relative_comparison_tolerance': independent.RELATIVE_TOLERANCE,
              'limits': ['Separate process reuses the frozen independent row-wise implementation; no third gradient algorithm.',
                         'Only archived train/protection logits are used to recompute probabilities and gradients.',
                         'Development/test probabilities and original model inference are not rerun; their gates use saved numbers.',
                         'Source identities match the predeclared study manifest; source execution and timing are not re-observed.',
                         'Ordinary F64 comparisons are numerical diagnostics, not outward-rounded interval proofs.',
                         'Negative empirical gates are retained and do not cause replay failure.']}
    try:
        result, selection, original = verify_records(root, audit, report)
        verify_selection(result, selection, audit, report)
        datasets, matrices = load_saved_arrays(root, result, selection, original, audit)
        replay_arrays(datasets, matrices, result, original, audit, report)
        for name, expected in report['artifact_identities'].items():
            audit.check('closed_artifacts_unchanged', file_identity(root / name) == expected, name)
        report['completed'] = True
    except Exception as exc:
        audit.check('replay_exception', False, type(exc).__name__ + ': ' + str(exc))
        report['error'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    report.update({'all_checks_passed': report['completed'] and audit.failed_count == 0,
                   'failed_check_count': audit.failed_count, 'failed_check_examples': audit.failures,
                   'check_count': sum(audit.counts.values()), 'checks_by_group': audit.counts,
                   'wall_through_report_preparation_seconds': time.perf_counter() - started,
                   'cpu_through_report_preparation_seconds': time.process_time() - cpu_started})
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')
    print(json.dumps({'completed': report['completed'], 'all_checks_passed': report['all_checks_passed'],
                      'checks': report['check_count'], 'output': str(destination)}))
    raise SystemExit(0 if report['all_checks_passed'] else 1)


if __name__ == '__main__':
    main()
