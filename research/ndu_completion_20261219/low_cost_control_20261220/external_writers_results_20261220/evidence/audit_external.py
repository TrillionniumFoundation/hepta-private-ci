"""Independent retained-output audit. No model inference, fitting, selection, or networking."""
import collections
import csv
import datetime
import gzip
import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np

WORK = Path('/workspace/scratch/282018167c22')
RUN = WORK / 'external_writers_run'
OUT = Path(__file__).parent
SOURCE = WORK / 'hepta-private-ci/research/ndu_completion_20261219/low_cost_control_20261220/external_writers_20261220'
BUNDLE = WORK / 'prior_digits/hepta-ndu-joint-20261220'
SEEDS = (1103, 2207, 3301)
ARMS = ('confidence', 'state', 'blind', 'original', 'static')
FREEZE = 'a61efb2c179b4ad28afcc2c5d780bd807938190fee396951d2bdbd509d6de101'
CHECKED_FILES = {}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def arrays(path):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def manifest(directory):
    value = read(directory / 'manifest.json')
    assert value['source_freeze_sha256'] == FREEZE
    for name, digest in value['files'].items():
        assert sha(directory / name) == digest, (directory, name)
    CHECKED_FILES[str(directory.relative_to(RUN))] = dict(
        manifest_sha256=sha(directory / 'manifest.json'), file_count=len(value['files']))
    return value


def cohort_audit():
    assert sha(SOURCE / 'SOURCE_FREEZE.json') == FREEZE
    fixed = read(SOURCE / 'SOURCE_FREEZE.json')
    locations = {'source_sha256': SOURCE, 'parent_sha256': SOURCE.parent,
        'model_bundle_sha256': BUNDLE, 'reference_bundle_sha256': BUNDLE,
        'training_sha256': WORK / 'preconditioned_run/training'}
    checked = 0
    for group, location in locations.items():
        for name, digest in fixed[group].items():
            assert sha(location / name) == digest
            checked += 1
    assert sha(WORK / 'preconditioned_run/validation/selection.json') == fixed['selection_sha256']
    value = manifest(RUN / 'cohort')
    archive = RUN / 'acquisition/source.zip'
    assert sha(archive) == value['archive_sha256']
    official = {}
    with zipfile.ZipFile(archive) as z:
        for name, rows in [('optdigits.tra', 3823), ('optdigits.tes', 1797)]:
            raw = z.read(name)
            assert hashlib.sha256(raw).hexdigest() == value['member_sha256'][name]
            table = np.array(list(csv.reader(io.StringIO(raw.decode('ascii')))), dtype=np.int64)
            assert table.shape == (rows, 65)
            assert np.all((table[:, :64] >= 0) & (table[:, :64] <= 16))
            assert np.all((table[:, 64] >= 0) & (table[:, 64] < 10))
            official[name] = table
    original = np.zeros((1797, 65), dtype=np.int64)
    seen_ids = []
    for name in ('train.npz', 'validation_targets.npz', 'test_targets.npz'):
        data = arrays(BUNDLE / 'data' / name)
        original[data['id'], :64] = np.rint(data['target'] * 16).astype(np.int64)
        original[data['id'], 64] = data['label']
        assert np.array_equal(original[data['id'], :64] / 16, data['target'])
        seen_ids.extend(data['id'].tolist())
    assert sorted(seen_ids) == list(range(1797))
    assert np.array_equal(original, official['optdigits.tes'])
    old = {row.astype(np.uint8).tobytes() for row in original[:, :64]}
    raw = official['optdigits.tra']
    keys = [row.astype(np.uint8).tobytes() for row in raw[:, :64]]
    overlap = sum(key in old for key in keys)
    repeat = len(keys) - len(set(keys))
    assert overlap == value['original_overlap_rows'] == 0
    assert repeat == value['external_repeat_rows'] == 0
    mapping = read(RUN / 'cohort/row_mapping.json')
    assert len(mapping) == 3823
    for index, row in enumerate(mapping):
        assert row == dict(raw_row=index, id=1000000 + index, retained=True,
            reasons=[], original_ids=[], first_external_row=None,
            pixel_sha256=hashlib.sha256(keys[index]).hexdigest())
    inputs = arrays(RUN / 'cohort/inputs.npz')
    targets = arrays(RUN / 'cohort/targets.npz')
    corruption = arrays(RUN / 'cohort/corruption.npz')
    ids = np.arange(1000000, 1003823, dtype=np.int64)
    assert np.array_equal(inputs['id'], ids) and np.array_equal(targets['id'], ids)
    assert np.array_equal(corruption['raw_row'], np.arange(3823))
    assert np.array_equal(targets['target'], raw[:, :64] / 16)
    assert np.array_equal(targets['label'], raw[:, 64])
    for index, sample_id in enumerate(ids):
        rng = np.random.default_rng(np.random.SeedSequence([20261220, int(sample_id)]))
        sigma = (.05, .2, .4)[int(rng.integers(3))]
        noisy = np.clip(raw[index, :64] / 16 + rng.normal(0, sigma, 64), 0, 1)
        visible = rng.random(64) >= .3
        expected = np.concatenate((noisy * visible, visible)).astype(np.float32)
        assert np.array_equal(expected, inputs['x'][index])
        assert corruption['sigma'][index] == np.float32(sigma)
    return dict(original_1797_rows_exact=True, retained_rows=3823, excluded_rows=0,
        original_pixel_overlap=overlap, internal_pixel_repeats=repeat,
        corruption_all_rows_exact=True, fixed_hashes_checked=checked + 1,
        class_counts=np.bincount(targets['label'], minlength=10).tolist())


def statistics_audit(prefix):
    scores_dir, analysis_dir = RUN / (prefix + '_scores'), RUN / (prefix + '_analysis')
    score_manifest, result_manifest = manifest(scores_dir), manifest(analysis_dir)
    assert result_manifest['scores_manifest_sha256'] == sha(scores_dir / 'manifest.json')
    summary = read(analysis_dir / 'summary.json')
    scores = {str(seed): arrays(scores_dir / f'{seed}.npz') for seed in SEEDS}
    keys = set(scores['1103']) - {'id', 'label'}
    policies = sorted({key.split('::')[0] for key in keys} - {'reference'})
    for data in scores.values():
        assert np.array_equal(data['id'], np.arange(1000000, 1003823))
        assert np.array_equal(data['label'], scores['1103']['label'])
        for policy in policies:
            np.testing.assert_allclose(data[policy+'::utility'],
                data[policy+'::G'] - .000005 * data[policy+'::macs'], rtol=0, atol=2e-12)
            fee = 0 if policy.startswith('static_') else (1536 if policy == 'original_greedy' else 288)
            expected_cost, total_mass = np.zeros(3823), np.zeros(3823)
            for route in ('STOP', 'T', 'I', 'TI', 'IT'):
                probability = data[policy+'::route_probability_'+route]
                assert (probability >= -1e-13).all()
                base = 5792 + 3200 * (route in ('T', 'TI', 'IT')) + 4928 * (route in ('I', 'TI', 'IT'))
                expected_cost += probability * (base + fee * (1 if route == 'STOP' else 2))
                total_mass += probability
            np.testing.assert_allclose(total_mass, 1, rtol=0, atol=2e-13)
            np.testing.assert_allclose(data[policy+'::macs'], expected_cost, rtol=0, atol=2e-8)
    averaged = {key: np.add.reduce([scores[str(seed)][key] for seed in SEEDS]) / 3 for key in keys}
    errors, checked = [], [0]

    def compare(expected, actual):
        if isinstance(expected, dict):
            assert set(expected) == set(actual)
            for key in expected:
                compare(expected[key], actual[key])
        elif isinstance(expected, int):
            assert expected == actual
            checked[0] += 1
        else:
            error = abs(expected - actual)
            assert error < 2e-11, (expected, actual, error)
            errors.append(error)
            checked[0] += 1

    def group(data, mask, observed):
        n = int(mask.sum())
        expected = dict(sample_count=n, policies={}, paired_vs_static_T={}, classifier_reference={})
        for policy in policies:
            expected['policies'][policy] = {key.split('::')[1]: float(data[key][mask].sum() / n)
                for key in keys if key.startswith(policy + '::')}
            if policy == 'static_T':
                continue
            paired = {}
            for metric in ('utility', 'G', 'macs'):
                difference = data[policy+'::'+metric][mask] - data['static_T::'+metric][mask]
                paired[metric] = dict(mean=float(difference.sum() / n),
                    positive=int(np.count_nonzero(difference > 0)),
                    negative=int(np.count_nonzero(difference < 0)),
                    zero=int(np.count_nonzero(difference == 0)),
                    positive_at_1e_12=int(np.count_nonzero(difference > 1e-12)),
                    negative_at_1e_12=int(np.count_nonzero(difference < -1e-12)),
                    zero_at_1e_12=int(np.count_nonzero(abs(difference) <= 1e-12)))
            expected['paired_vs_static_T'][policy] = paired
        expected['classifier_reference'] = {key.split('::')[1]: float(data[key][mask].sum() / n)
            for key in keys if key.startswith('reference::')}
        compare(expected, observed)
        return expected

    all_rows = np.ones(3823, dtype=bool)
    aggregate = group(averaged, all_rows, summary['aggregate'])
    seed_results, class_results = {}, {}
    for seed, data in scores.items():
        seed_results[seed] = group(data, all_rows, summary['seeds'][seed]['overall'])
        for label in range(10):
            group(data, data['label'] == label, summary['seeds'][seed]['by_label_class'][str(label)])
    for label in range(10):
        class_results[str(label)] = group(averaged, scores['1103']['label'] == label,
                                         summary['by_label_class'][str(label)])
    model_mean = arrays(analysis_dir / 'per_input_model_mean.npz')
    differences = arrays(analysis_dir / 'paired_input_differences.npz')
    for key in keys:
        np.testing.assert_array_equal(model_mean[key], averaged[key])
    for key in set(differences) - {'id', 'label'}:
        metric = key.split('::')[1]
        np.testing.assert_array_equal(differences[key], averaged[key] - averaged['static_T::'+metric])
    return dict(scope=summary['scope'], summary_scalar_checks=checked[0],
        maximum_summary_absolute_error=max(errors), policies=len(policies),
        input_count=3823, aggregate=aggregate, seeds=seed_results, classes=class_results)


def path_audit():
    directory = RUN / 'path_export'
    exported = manifest(directory)
    assert exported['executed_paths'] == 57345 and exported['parameter_updates'] == 0
    assert exported['terminal_tree_enumerated'] is False
    assert exported['evaluation_targets_read'] is False
    target = arrays(RUN / 'cohort/targets.npz')
    evaluator = arrays(directory / 'evaluator.npz')
    total_paths, linear_calls, total_macs = 0, 0, 0
    route_counts, per_arm = collections.Counter(), {}
    maximum_quality_error = 0.
    for seed in SEEDS:
        scores = arrays(RUN / 'path_scores' / f'{seed}.npz')
        for arm in ARMS:
            output = arrays(directory / f'{seed}_{arm}.npz')
            name = 'static_T' if arm == 'static' else arm + '_greedy'
            actor_cost = 0 if arm == 'static' else (1536 if arm == 'original' else 288)
            stats = collections.Counter()
            with gzip.open(directory / f'{seed}_{arm}.jsonl.gz', 'rt') as stream:
                for index, line in enumerate(stream):
                    record = json.loads(line)
                    assert record['id'] == 1000000 + index and record['training_seed'] == seed
                    assert record['selected_policy'] == name
                    draw = np.random.SeedSequence([20261220, seed, record['id']]).generate_state(1, dtype=np.uint64)[0]
                    assert record['random_seed'] == str(draw)
                    for key in ('token', 'route', 'macs', 'forced_stop'):
                        assert record[key] == output[key][index]
                    np.testing.assert_array_equal(record['image'], output['image'][index])
                    route = record['route']
                    assert route in ('', 'T', 'I', 'TI', 'IT')
                    assert record['forced_stop'] == (len(route) == 2)
                    expected = 5792 + 3200 * ('T' in route) + 4928 * ('I' in route)
                    expected += actor_cost * (1 if not route else 2)
                    assert expected == record['macs'] == record['spent'] == record['measured_macs']
                    assert expected <= 18000 and record['last_candidate_preserved']
                    actual = 0
                    for call in record['linear_calls']:
                        a, b = call['input_shape'], call['output_shape']
                        w = call['weight_shape']
                        assert len(a) == len(b) == len(w) == 2 and a[0] == b[0] == 1
                        assert w == ([b[1], a[1]] if call['weight_layout'] == 'out_in' else [a[1], b[1]])
                        assert call['macs'] == a[0] * a[1] * b[1]
                        actual += call['macs']
                    assert actual == expected and record['independent_mac_check']
                    total_paths += 1
                    linear_calls += len(record['linear_calls'])
                    total_macs += actual
                    stats[route or 'STOP'] += 1
                    route_counts[route or 'STOP'] += 1
                assert index + 1 == 3823
            per_arm[f'{seed}_{arm}'] = dict(stats)
            clean = target['target'].astype(np.float64)
            weight = 1 + 3 * clean
            mse = np.sum(weight * np.square(output['image'] - clean), axis=1) / weight.sum(axis=1)
            correct = output['token'] == target['label']
            classification = np.argmax(output['image'] @ evaluator['coef'].T + evaluator['intercept'], axis=1)
            calculated = dict(G=correct * (1 - mse), weighted_mse=mse, text_accuracy=correct,
                image_classifier_accuracy=classification == target['label'],
                text_image_consistency=classification == output['token'],
                joint_success=correct & (classification == target['label']) & (mse <= .08))
            for key, values in calculated.items():
                error = float(np.max(np.abs(values.astype(float) - scores[name+'::'+key])))
                assert error < 2e-12
                maximum_quality_error = max(maximum_quality_error, error)
    assert total_paths == 57345
    return dict(paths_checked=total_paths, linear_calls_checked=linear_calls,
        summed_macs=total_macs, route_counts=dict(route_counts), per_seed_arm_routes=per_arm,
        all_paths_within_budget=True, all_payloads_equal_export_npz=True,
        all_path_scores_recomputed=True, maximum_path_quality_error=maximum_quality_error)


if __name__ == '__main__':
    result = dict(schema='hepta.ndu.external-writers.independent-audit.v1',
        started_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        audit_source_sha256=sha(__file__), frozen_evaluation_source_sha256=FREEZE,
        model_inference=False, parameter_updates=0, external_selection=False,
        bootstrap_performed=False, writer_ids_available=False)
    try:
        result['cohort'] = cohort_audit()
        print('Cohort and frozen identities verified', flush=True)
        manifest(RUN / 'law_export')
        result['law'] = statistics_audit('law')
        print('Exact-law aggregates/seeds/classes verified', flush=True)
        result['path'] = statistics_audit('path')
        print('Path aggregates/seeds/classes verified', flush=True)
        result['path_ledger'] = path_audit()
        print('57345 actual path ledgers and scores verified', flush=True)
        result['passed'] = True
    except Exception as error:
        result['passed'] = False
        result['error'] = {'type': type(error).__name__, 'message': str(error)}
        raise
    finally:
        result['checked_manifests'] = CHECKED_FILES
        result['ended_at_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with (OUT / 'AUDIT.json').open('x') as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write('\n')
