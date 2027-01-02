"""Complete presealed fixed-program replay on the public validation and test splits."""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import os
import resource
import shutil
import signal
import sys
import time
import traceback

import replay_common as common


class BudgetExpired(BaseException):
    pass


def line(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def ratio(counts, metric):
    tp, ps, gs = counts['intersection_pixels'], counts['predicted_positive_pixels'], counts['target_positive_pixels']
    assert 0 <= tp <= ps <= counts['pixels'] and 0 <= tp <= gs <= counts['pixels']
    if ps + gs == 0:
        return Fraction(1)
    return Fraction(2 * tp, ps + gs) if metric == 'dice' else Fraction(tp, ps + gs - tp)


def main():
    os.umask(0o077)
    root = Path(__file__).resolve().parent
    raw_plan = (root / 'QUALITY_PLAN.json').read_bytes()
    assert len(sys.argv) == 2 and common.sha(raw_plan) == sys.argv[1]
    plan = json.loads(raw_plan)
    output = root / 'quality'
    output.mkdir(mode=0o700, exist_ok=False)
    start, cpu_start = time.perf_counter(), time.process_time()
    result = {'status': 'RUNNING', 'plan_sha256': common.sha(raw_plan), 'training_steps': 0,
              'agent_search_calls': 0, 'new_quality_selected_parameters': 0,
              'real_image_forward_calls_started': 0, 'real_image_forward_calls_completed': 0,
              'per_forward_ledger_rows': 0, 'preprocessing_image_parity_checks': 0,
              'preprocessing_mask_parity_checks': 0, 'samples_fully_completed': 0,
              'edit_attempts': [], 'metrics': [], 'paired_comparisons': []}
    context = None
    journal = ledger = None
    active_split = None
    source_pins = list(plan['inputs'])

    def on_alarm(*_):
        raise BudgetExpired('quality wall budget')

    def restore_budget():
        signal.signal(signal.SIGALRM, on_alarm)
        remaining = plan['wall_seconds'] - (time.perf_counter() - start)
        assert remaining > 0
        signal.setitimer(signal.ITIMER_REAL, remaining)

    signal.signal(signal.SIGXCPU, lambda *_: (_ for _ in ()).throw(BudgetExpired('quality CPU budget')))
    resource.setrlimit(resource.RLIMIT_CPU, (plan['cpu_seconds'], plan['cpu_seconds'] + 15))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    def retained():
        total = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
        if context is None:
            return total, total
        dependency_bytes = sum(item['bytes'] for item in context['dependency']['files'])
        dependency_bytes += context['dependency']['wheel_bytes_downloaded']
        return total, total - dependency_bytes

    def budget(reserve=0):
        total, evidence = retained()
        assert total + reserve <= plan['total_retained_cap_bytes'], 'total retention cap'
        assert evidence + reserve <= plan['data_source_evidence_cap_bytes'], 'data/source/evidence subcap'
        assert time.perf_counter() - start < plan['wall_seconds']

    def append(handle, record):
        handle.write(line(record)); handle.flush(); os.fsync(handle.fileno())

    try:
        restore_budget()
        for pin in source_pins:
            common.check_pin(pin)
        probe = json.loads(common.check_pin(plan['probe_result']))
        assert probe['status'] == 'PASS_UNLABELLED_PREPROCESSING_AND_SYNTHETIC_SHAPE'
        assert probe['quality_scores_computed'] == probe['real_image_forward_calls'] == probe['label_images_decoded'] == 0
        assert probe['synthetic_image_forward_calls'] == probe['synthetic_image_forward_calls_completed'] == 10
        assert len(probe['unlabelled_preprocessing_checks']) == 16
        largest_timing = max(probe['baseline_timed_forward_seconds'] + [probe['edited_single_forward_seconds']])
        projection = largest_timing * plan['real_image_forward_budget'] * plan['timing_safety_multiplier'] + plan['preprocessing_cpu_allowance_seconds']
        result['pre_forward_resource_projection_seconds'] = projection
        assert projection <= plan['cpu_seconds'], 'whole fixed menu exceeds predeclared resource projection'
        mem = {row.split(':')[0]: int(row.split()[1]) * 1024
               for row in Path('/proc/meminfo').read_text().splitlines()}
        psi = Path('/proc/pressure/memory').read_text()
        full = next(row for row in psi.splitlines() if row.startswith('full '))
        full10 = float(dict(part.split('=') for part in full.split()[1:])['avg10'])
        result['admission'] = {'memory_available_bytes': mem['MemAvailable'], 'full_psi_avg10': full10,
                               'free_disk_bytes': shutil.disk_usage(root).free}
        assert mem['MemAvailable'] >= plan['minimum_available_memory_bytes']
        assert full10 <= plan['maximum_full_psi_avg10']
        assert result['admission']['free_disk_bytes'] >= plan['minimum_free_disk_bytes']
        context = common.bind_inputs(root, plan)
        np, cv2, torch = context['np'], context['cv2'], context['torch']
        experiment = context['yaml'].safe_load((context['data_root'] / 'author/code/crack500/configs/experiment.yaml').read_bytes())
        assert experiment['protocol']['image_size'] == 448 and experiment['protocol']['threshold'] == 0.5
        tuning = json.loads((context['data_root'] / 'author/edit_logs/crack500/w2f_adapt/m1_single_v3_t02__lowlight__threshold_tune/result.json').read_bytes())
        assert tuning['threshold'] == tuning['info']['threshold'] == 0.95
        assert plan['thresholds'] == {'original': [0.5, 0.95], 'fixed_author_edited': [0.5]}
        assert plan['splits'] == ['val', 'test'] and plan['conditions'] == ['clean', 'lowlight']
        assert torch.get_default_dtype() == torch.float32
        model, edited, editing = common.make_models(context, restore_budget, result['edit_attempts'])
        assert editing['original'] == probe['model_build_and_edit']['original']
        assert editing['edited'] == probe['model_build_and_edit']['edited']
        result['model_build_and_edit'] = editing
        budget(plan['final_result_reserve_bytes'])
        candidate_path = output / 'FIXED_EDITED_STATE.pt'
        with candidate_path.open('xb') as handle:
            torch.save(edited.state_dict(), handle); handle.flush(); os.fsync(handle.fileno())
        loaded = torch.load(candidate_path, map_location='cpu', weights_only=True)
        assert set(loaded) == set(edited.state_dict())
        for name, tensor in edited.state_dict().items():
            assert torch.equal(loaded[name].view(torch.int32), tensor.view(torch.int32))
        result['serialized_public_candidate'] = {'bytes': candidate_path.stat().st_size,
            'sha256': common.sha(candidate_path.read_bytes()), 'state_manifest_sha256': editing['edited']['sha256']}
        models = [('original', model), ('fixed_author_edited', edited)]
        metrics, counts = {}, {}
        for split in plan['splits']:
            for condition in plan['conditions']:
                for label, _ in models:
                    for threshold in plan['thresholds'][label]:
                        key = (split, condition, label, threshold)
                        metrics[key] = context['author_metrics'].SegMetrics(threshold)
                        counts[key] = []
        journal = (output / 'FORWARD_JOURNAL.jsonl').open('xb')
        ledger = (output / 'PREDICTION_COUNTS.jsonl').open('xb')
        sample_ledger = (output / 'PREPROCESSING.jsonl').open('xb')
        with torch.no_grad(), sample_ledger:
            for split in plan['splits']:
                data = common.ZipSplit(context, split)
                active_split = data
                assert len(data.pairs) == plan['expected_split_pairs'][split]
                for index, (image_name, mask_name) in enumerate(data.pairs):
                    if index % 32 == 0:
                        budget(plan['final_result_reserve_bytes'])
                    # Qualify every decoded source against the author's actual
                    # imread helpers; only two bounded temporary files are used.
                    raw_image, raw_mask = data.bytes(image_name), data.bytes(mask_name)
                    assert len(raw_image) + len(raw_mask) <= plan['temporary_pair_cap_bytes']
                    image_path = output / ('source-image' + Path(image_name).suffix)
                    mask_path = output / ('source-mask' + Path(mask_name).suffix)
                    image_path.write_bytes(raw_image); mask_path.write_bytes(raw_mask)
                    image = context['author_data'].load_image(str(image_path), 448)
                    streamed_image = data.image(index)
                    assert np.array_equal(image, streamed_image)
                    result['preprocessing_image_parity_checks'] += 1
                    mask = context['author_data'].load_mask(str(mask_path), 448)
                    streamed_mask = data.mask(index)
                    assert np.array_equal(mask, streamed_mask)
                    result['preprocessing_mask_parity_checks'] += 1
                    assert image.shape == (448, 448, 3) and mask.shape == (448, 448)
                    assert set(np.unique(mask).tolist()) <= {0, 1}
                    transformed = {'clean': image, 'lowlight': common.lowlight(context, image, split, index)}
                    sample_record = {'split': split, 'index': index, 'image': image_name, 'mask': mask_name,
                                     'source_image_sha256': common.sha(raw_image), 'source_mask_sha256': common.sha(raw_mask),
                                     'resized_rgb_sha256': common.sha(image.tobytes()),
                                     'resized_binary_mask_sha256': common.sha(mask.tobytes()),
                                     'lowlight_rgb_sha256': common.sha(transformed['lowlight'].tobytes()),
                                     'target_positive_pixels': int(mask.sum())}
                    append(sample_ledger, sample_record)
                    for condition in plan['conditions']:
                        array = np.stack([context['author_data'].normalize(transformed[condition]).transpose(2, 0, 1)])
                        assert array.dtype == np.float32 and np.isfinite(array).all()
                        image_tensor = torch.from_numpy(array)
                        input_hash = common.sha(array.tobytes())
                        for label, network in models:
                            ordinal = result['real_image_forward_calls_started']
                            assert ordinal < plan['real_image_forward_budget']
                            result['real_image_forward_calls_started'] += 1
                            identity = {'ordinal': ordinal, 'split': split, 'condition': condition,
                                        'index': index, 'model': label, 'input_f32_sha256': input_hash}
                            append(journal, {**identity, 'status': 'STARTED'})
                            t, c = time.perf_counter(), time.process_time()
                            with torch.autocast(device_type='cpu', enabled=False):
                                logits = network(image_tensor)
                            forward_seconds, forward_cpu = time.perf_counter() - t, time.process_time() - c
                            result['real_image_forward_calls_completed'] += 1
                            append(journal, {**identity, 'status': 'RETURNED', 'wall_seconds': forward_seconds,
                                             'cpu_seconds': forward_cpu})
                            assert logits.shape == (1, 1, 448, 448) and torch.isfinite(logits).all()
                            probability = torch.sigmoid(logits.float()).cpu().numpy()[0, 0]
                            assert np.isfinite(probability).all()
                            row = {**identity, 'image': image_name, 'pixels': mask.size,
                                   'logits_f32_sha256': common.sha(logits.detach().cpu().contiguous().numpy().tobytes()),
                                   'probability_f32_sha256': common.sha(probability.tobytes()),
                                   'forward_wall_seconds': forward_seconds, 'forward_cpu_seconds': forward_cpu,
                                   'thresholds': []}
                            for threshold in plan['thresholds'][label]:
                                key = (split, condition, label, threshold)
                                met = metrics[key]
                                met.update(probability, mask, image_name)
                                prediction, truth = probability >= threshold, mask.astype(bool)
                                record = {'pixels': mask.size, 'threshold': threshold,
                                          'intersection_pixels': int((prediction & truth).sum()),
                                          'predicted_positive_pixels': int(prediction.sum()),
                                          'target_positive_pixels': int(truth.sum()),
                                          'prediction_bits_sha256': common.sha(np.packbits(prediction).tobytes())}
                                assert met.dice[-1] == float(ratio(record, 'dice'))
                                assert met.iou[-1] == float(ratio(record, 'iou'))
                                counts[key].append(record)
                                row['thresholds'].append(record)
                            append(ledger, row)
                            result['per_forward_ledger_rows'] += 1
                    result['samples_fully_completed'] += 1
                    if result['samples_fully_completed'] % 64 == 0:
                        print(json.dumps({'phase': 'complete_fixed_quality_menu',
                            'samples_completed': result['samples_fully_completed'],
                            'forward_calls_completed': result['real_image_forward_calls_completed'],
                            'wall_seconds': time.perf_counter() - start}), flush=True)
                data.close(); active_split = None
        assert result['real_image_forward_calls_started'] == result['real_image_forward_calls_completed'] == plan['real_image_forward_budget']
        assert result['per_forward_ledger_rows'] == plan['real_image_forward_budget']
        assert result['samples_fully_completed'] == sum(plan['expected_split_pairs'].values())
        assert result['preprocessing_image_parity_checks'] == result['preprocessing_mask_parity_checks'] == result['samples_fully_completed']
        sys.set_int_max_str_digits(100000)
        for key, met in metrics.items():
            split, condition, label, threshold = key
            n = len(counts[key]); assert n == plan['expected_split_pairs'][split]
            exact_dice = 100 * sum((ratio(row, 'dice') for row in counts[key]), Fraction(0)) / n
            exact_iou = 100 * sum((ratio(row, 'iou') for row in counts[key]), Fraction(0)) / n
            observed = met.result()
            assert abs(observed['mds'] - float(exact_dice)) <= plan['metric_display_tolerance']
            assert abs(observed['miou'] - float(exact_iou)) <= plan['metric_display_tolerance']
            result['metrics'].append({'split': split, 'condition': condition, 'model': label,
                'threshold': threshold, 'author_metric': observed, 'mean_dice_percent_exact': str(exact_dice),
                'mean_iou_percent_exact': str(exact_iou), 'intersection_pixels': met.tp,
                'false_positive_pixels': met.fp, 'false_negative_pixels': met.fn})
        for split in plan['splits']:
            for condition in plan['conditions']:
                after = counts[split, condition, 'fixed_author_edited', 0.5]
                for threshold in plan['thresholds']['original']:
                    before = counts[split, condition, 'original', threshold]
                    deltas = [100 * (ratio(b, 'dice') - ratio(a, 'dice')) for a, b in zip(before, after)]
                    mean = sum(deltas, Fraction(0)) / len(deltas)
                    result['paired_comparisons'].append({'split': split, 'condition': condition,
                        'contrast': 'fixed_author_edited@0.5-minus-original@' + str(threshold),
                        'n_images': len(deltas), 'mean_dice_gain_percentage_points_exact': str(mean),
                        'mean_dice_gain_percentage_points': float(mean),
                        'improved_images': sum(v > 0 for v in deltas), 'declined_images': sum(v < 0 for v in deltas),
                        'exact_tied_images': sum(v == 0 for v in deltas),
                        'population_confidence_claimed': False})
        assert common.state_manifest(model) == editing['original']
        assert common.state_manifest(edited) == editing['edited']
        assert common.sha(candidate_path.read_bytes()) == result['serialized_public_candidate']['sha256']
        result.update(status='COMPLETE_FIXED_PUBLIC_REPLAY', actual_improvement_required_for_completion=False,
                      source_environment_versions=plan['versions'], model_states_unchanged_through_evaluation=True)
    except BaseException as error:
        result.update(status='FAILED_INCOMPLETE_OR_INVALID', error=repr(error), traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if active_split is not None:
            active_split.close()
        for handle in (journal, ledger):
            if handle is not None:
                handle.flush(); os.fsync(handle.fileno()); handle.close()
        try:
            assert (root / 'QUALITY_PLAN.json').read_bytes() == raw_plan
            for pin in source_pins:
                common.check_pin(pin)
            if context is not None:
                common.recheck(context)
            result['inputs_unchanged'] = True
        except BaseException as error:
            result.update(status='FAILED_INPUT_RECHECK', inputs_unchanged=False, recheck_error=repr(error))
        result.update(wall_seconds=time.perf_counter() - start, cpu_seconds=time.process_time() - cpu_start,
                      maximum_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        result['retained_before_result_bytes'], result['data_source_evidence_before_result_bytes'] = retained()
        for name in ('FORWARD_JOURNAL.jsonl', 'PREDICTION_COUNTS.jsonl', 'PREPROCESSING.jsonl'):
            path = output / name
            if path.is_file():
                result[name] = {'bytes': path.stat().st_size, 'sha256': common.sha(path.read_bytes())}
        raw = common.enc(result)
        assert len(raw) <= plan['final_result_reserve_bytes']
        with (output / 'RESULT.json').open('xb') as handle:
            handle.write(raw); handle.flush(); os.fsync(handle.fileno())
        total, evidence = retained()
        assert total <= plan['total_retained_cap_bytes'] and evidence <= plan['data_source_evidence_cap_bytes']
        print(json.dumps({'status': result['status'], 'error': result.get('error'),
            'forward_started': result['real_image_forward_calls_started'],
            'forward_completed': result['real_image_forward_calls_completed'],
            'samples_completed': result['samples_fully_completed'], 'wall_seconds': result['wall_seconds'],
            'cpu_seconds': result['cpu_seconds'], 'maximum_rss_kib': result['maximum_rss_kib'],
            'result_bytes': len(raw), 'result_sha256': common.sha(raw),
            'metrics': [{k: v for k, v in item.items() if not k.endswith('_exact')} for item in result['metrics']],
            'paired_comparisons': [{k: v for k, v in item.items() if not k.endswith('_exact')} for item in result['paired_comparisons']]}, sort_keys=True), flush=True)
    return 0 if result['status'] == 'COMPLETE_FIXED_PUBLIC_REPLAY' else 1


if __name__ == '__main__':
    raise SystemExit(main())
