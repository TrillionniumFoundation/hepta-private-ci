"""Audit original video identities, selection and complete reported scalar metrics."""
import hashlib
import io
import json
import math
from pathlib import Path
import zipfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def identity(path):
    data = path.read_bytes()
    return {'bytes': len(data), 'sha256': sha(data)}


def check_metrics(row, windows, captures):
    assert row['windows'] == windows and row['frames'] == 4 * windows
    assert row['pixels'] == windows * 4 * 3 * 32 * 32
    assert list(row['per_capture']) == sorted(captures)
    assert len(row['per_horizon']) == 4
    assert [x['horizon'] for x in row['per_horizon']] == [1, 2, 3, 4]
    assert math.isclose(sum(x['mse'] for x in row['per_horizon']) / 4, row['mse'], abs_tol=1e-14)
    assert sum(x['windows'] for x in row['per_capture'].values()) == windows
    weighted = sum(x['mse'] * x['windows'] for x in row['per_capture'].values()) / windows
    assert math.isclose(weighted, row['mse'], abs_tol=1e-14)
    assert math.isclose(-10 * math.log10(max(row['mse'], 1e-30)), row['psnr_from_global_mse_db'], abs_tol=1e-12)
    for key in ('mse', 'mae', 'per_window_p90_mse', 'temporal_delta_mse',
                'target_temporal_mean_absolute_delta', 'predicted_temporal_mean_absolute_delta'):
        assert math.isfinite(row[key]) and row[key] >= 0


def main():
    stage = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/video_state_actual_rog_v1')
    source = stage / 'public_review'
    aggregate_path = source / 'results/AGGREGATE.json'
    assert identity(aggregate_path) == {'bytes': 138098, 'sha256': 'e264ae2f986fe37928db17b480482394a44862205b97dff385ded999b3017815'}
    aggregate = load(aggregate_path)
    receipt = load(source / 'RUN_RECEIPT.json')
    outer = load(stage / 'ROG_RUN_RECEIPT.json')
    artifacts = load(stage / 'ARTIFACT_REVIEW.json')
    assert artifacts['passed'] is True and artifacts['source_count'] == 15
    assert receipt['execution_passed'] is False and outer['exit_code'] == 1
    assert receipt['phase_results']['train']['exit_code'] == 0
    assert aggregate['completed'] is True
    assert aggregate['configuration'] == {'steps': 100, 'eval_every': 50, 'seed': 2973, 'batch': 8, 'lr': .001, 'threads': 2}
    assert [x['kind'] for x in aggregate['runs']] == ['hcsn_state', 'mlp']
    assert len({x['training_batch_index_sha256'] for x in aggregate['runs']}) == 1
    all_rows = []
    logical_tensor_prefix_bytes = 8 * 4 * 3 * 32 * 32 * 4 * 5
    with zipfile.ZipFile(stage / 'video_private_weights_refs.zip') as weights, zipfile.ZipFile(stage / 'video_private_predictions.zip') as predictions:
        assert weights.testzip() is None and predictions.testzip() is None
        for row in aggregate['runs']:
            kind = row['kind']
            qpath = source / 'results' / (kind + '.qualification.json')
            q = load(qpath)
            config_path = source / 'results' / row['config']['file']
            assert identity(config_path) == {key: row['config'][key] for key in ('bytes', 'sha256')}
            config = load(config_path)
            assert q['kind'] == kind and q['configuration_sha256'] == row['config']['sha256']
            assert q['checkpoint_sha256'] == row['checkpoint']['sha256'] == config['checkpoint']['sha256']
            assert q['reference_sha256'] == row['reload_reference']['sha256']
            assert q['subset_sha256'] == config['subset_sha256'] == aggregate['subset_sha256']
            assert q['passed'] == all(q['gates'].values())
            assert q['trained_parameter_changes'] == row['selected_parameter_changes']
            assert row['first_update_gradient']['passed'] is True
            assert row['train_window_presentations'] == 800 and row['train_target_frames'] == 3200
            assert row['train_rgb_target_values'] == 9830400 and config['steps_executed'] == 100
            history = row['validation_history']
            assert [x['step'] for x in history] == [0, 50, 100]
            assert row['selected_step'] == min(history, key=lambda x: x['validation']['mse'])['step']
            assert row['selected_step'] == config['selected_step']
            for h in history: check_metrics(h['validation'], 34, ('boat', 'hockey'))
            for metric in row['test'].values(): check_metrics(metric, 34, ('camel', 'goat'))
            for key in ('checkpoint', 'reload_reference'):
                item = row[key]; raw = weights.read('results/' + item['file'])
                assert len(raw) == item['bytes'] and sha(raw) == item['sha256']
            item = row['private_test_outputs']; raw = predictions.read('results/' + item['file'])
            assert len(raw) == item['bytes'] and sha(raw) == item['sha256']
            with zipfile.ZipFile(io.BytesIO(raw)) as tensors:
                storage_sizes = [info.file_size for info in tensors.infolist() if '/data/' in info.filename]
            unit = 34 * 4 * 3 * 32 * 32 * 4
            assert storage_sizes == [2 * unit, unit, unit, unit]
            normal = row['test']['normal']
            last = aggregate['baselines']['test']['last_observed_frame']
            mean = aggregate['baselines']['test']['training_mean_future_frames']
            all_rows.append({**row, 'qualification': q, 'qualification_identity': identity(qpath),
                'failed_gates': sorted(key for key, value in q['gates'].items() if not value),
                'normal_mse_ratio_to_last_frame': normal['mse'] / last['mse'],
                'normal_mse_difference_to_train_mean': normal['mse'] - mean['mse'],
                'swapped_minus_normal_mse': row['test']['cyclic_swapped_initial_state']['mse'] - normal['mse'],
                'zero_minus_normal_mse': row['test']['zero_initial_state']['mse'] - normal['mse'],
                'private_tensor_serialization': {'logical_first_eight_payload_bytes': logical_tensor_prefix_bytes,
                    'actual_torch_storage_sizes': storage_sizes, 'all_34_windows_backing_storage_retained': True,
                    'file_bytes': item['bytes'], 'exceeds_private_cloud_4MiB_file_cap': item['bytes'] > 4 * 1024 * 1024}})
    for split, expected in (('validation', ('boat', 'hockey')), ('test', ('camel', 'goat'))):
        for metric in aggregate['baselines'][split].values(): check_metrics(metric, 34, expected)
    hcsn, mlp = all_rows
    report = {'schema': 'hepta.video-independent-results-review.v1', 'audit_passed': True,
        'science_and_qualification_passed': False, 'aggregate_identity': identity(aggregate_path),
        'original_run_receipt_identity': identity(source / 'RUN_RECEIPT.json'),
        'outer_receipt_identity': identity(stage / 'ROG_RUN_RECEIPT.json'),
        'artifact_review_identity': identity(stage / 'ARTIFACT_REVIEW.json'),
        'configuration': aggregate['configuration'], 'environment': aggregate['environment'],
        'subset_sha256': aggregate['subset_sha256'], 'baselines': aggregate['baselines'], 'runs': all_rows,
        'scientific_elapsed_seconds': receipt['scientific_elapsed_seconds'], 'phase_results': receipt['phase_results'],
        'hcsn_to_mlp_train_and_validation_wall_ratio': hcsn['train_and_validation_seconds'] / mlp['train_and_validation_seconds'],
        'hcsn_to_mlp_dense_mac_ratio': hcsn['parameters']['dense_forward_macs_per_context_and_four_outputs'] / mlp['parameters']['dense_forward_macs_per_context_and_four_outputs'],
        'original_failure_preserved': True, 'new_training_runs': 0, 'model_imported': False,
        'metric_check_scope': 'Original scalar metrics are retained and arithmetic/identity consistency checked; no pixel metrics recomputed and no model rerun.',
        'interpretation': ['HCSN selected step zero; selected checkpoint is untrained despite 100 optimizer steps having executed.',
            'MLP selected trained step fifty, but fixed graph qualification has zero context-input gradient and zero input/swap effects.',
            'Both selected candidates lose to last-frame repetition on held-out RGB MSE; no useful motion-prediction claim.',
            'Original tensor slices retain all 34-window backing storages. Private byte splitting preserves them without rerunning science; unchanged tensor files exceed the private cloud per-file cap.',
            'Eight captures, one seed and overlapping windows; no same-context four-modality or globally optimal NDU policy claim.'],
        'review_revision': {'prior_audit_job': '1a2c193cd3c-49c7-1524e',
            'prior_review_source_sha256': 'bbd0f21bf6a3c1f866fc845f1a83baa57940dedd823dcaf98985c7d4d3c8aa18',
            'correction': 'Original context and target views share one 34-window eight-frame storage, plus three separate generated storages. The original five-storage audit assumption was wrong; actual four storage records and all original bytes are retained.',
            'scientific_inputs_results_or_gates_changed': False},
        'review_source_sha256': sha(Path(__file__).read_bytes())}
    target = stage / 'INDEPENDENT_REVIEW.json'
    assert not target.exists()
    target.write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'path': str(target), 'identity': identity(target),
        'failed_gates': {r['kind']: r['failed_gates'] for r in all_rows},
        'wall_ratio': report['hcsn_to_mlp_train_and_validation_wall_ratio'],
        'mac_ratio': report['hcsn_to_mlp_dense_mac_ratio'], 'new_training_runs': 0}), flush=True)


if __name__ == '__main__':
    main()
