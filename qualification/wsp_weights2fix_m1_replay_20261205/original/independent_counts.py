"""Independent standard-library count/coverage audit; no producer import or pixel/model replay."""
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
import hashlib
import json
import math
import os
import re
import resource
import signal
import sys
import time
import traceback


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    os.umask(0o077)
    sys.set_int_max_str_digits(100000)
    root = Path(__file__).resolve().parent
    raw_plan = (root / 'INDEPENDENT_PLAN.json').read_bytes()
    assert len(sys.argv) == 2 and sha(raw_plan) == sys.argv[1]
    plan = json.loads(raw_plan)
    source = Path(__file__).read_bytes()
    assert sha(source) == plan['source_sha256']
    output = root / 'independent'
    output.mkdir(mode=0o700, exist_ok=False)
    start = time.perf_counter()
    resource.setrlimit(resource.RLIMIT_CPU, (plan['cpu_seconds'], plan['cpu_seconds'] + 10))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('independent audit budget')))
    signal.alarm(plan['wall_seconds'])
    checks = 0
    pinned = {}
    result = {'status': 'RUNNING', 'new_model_calls': 0, 'new_gradients': 0, 'new_samples': 0,
              'prediction_pixels_independently_recomputed': False, 'mask_pixels_independently_decoded': False}

    def ck(value):
        nonlocal checks
        checks += 1
        assert value, checks

    def pin_file(path, size, expected):
        path = Path(path)
        ck(path.is_relative_to(root) and path.is_file() and path.stat().st_size == size)
        digest = hashlib.sha256()
        with path.open('rb') as handle:
            for raw in iter(lambda: handle.read(1048576), b''):
                digest.update(raw)
        ck(digest.hexdigest() == expected)
        item = {'path': str(path), 'bytes': size, 'sha256': expected}
        if str(path) in pinned:
            ck(pinned[str(path)] == item)
        pinned[str(path)] = item

    def pin_object(item):
        pin_file(item['path'], item['bytes'], item['sha256'])

    def read_json(path):
        ck(Path(path).stat().st_size <= plan['maximum_json_bytes'])
        return json.loads(Path(path).read_bytes())

    def hexhash(value):
        ck(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None)

    def dice(row):
        tp, ps, gs = [row[k] for k in ('intersection_pixels', 'predicted_positive_pixels', 'target_positive_pixels')]
        return Q(1) if ps + gs == 0 else Q(2*tp, ps+gs)

    def iou(row):
        tp, ps, gs = [row[k] for k in ('intersection_pixels', 'predicted_positive_pixels', 'target_positive_pixels')]
        return Q(1) if ps + gs == 0 else Q(tp, ps+gs-tp)

    try:
        for item in plan['inputs']:
            pin_object(item)
        producer = read_json(root / 'quality/RESULT.json')
        protocol = read_json(root / 'QUALITY_PLAN.json')
        capture = read_json(root / 'capture_v3/RESULT.json')
        dependency = read_json(root / 'dependency/RESULT.json')
        probe = read_json(root / 'probe/RESULT.json')
        ck(producer['status'] == 'COMPLETE_FIXED_PUBLIC_REPLAY' and producer['inputs_unchanged'])
        ck(producer['agent_search_calls'] == producer['training_steps'] == producer['new_quality_selected_parameters'] == 0)
        ck(len(producer['edit_attempts']) == 10)
        ck(producer['edit_attempts'] == producer['model_build_and_edit']['edits'])
        for ordinal, edit in enumerate(producer['edit_attempts']):
            ck(edit['ordinal'] == ordinal and edit['status'] == 'RETURNED')
            ck(edit['result']['ok'] is True and edit['result']['error'] is None)
        ck(producer['plan_sha256'] == sha((root / 'QUALITY_PLAN.json').read_bytes()))
        ck(protocol['splits'] == ['val', 'test'] and protocol['conditions'] == ['clean', 'lowlight'])
        ck(protocol['expected_split_pairs'] == {'val': 348, 'test': 1124})
        ck(protocol['real_image_forward_budget'] == 5888)
        ck(protocol['thresholds'] == {'original': [0.5, 0.95], 'fixed_author_edited': [0.5]})
        ck(probe['quality_scores_computed'] == probe['real_image_forward_calls'] == probe['label_images_decoded'] == 0)
        ck(probe['synthetic_image_forward_calls'] == probe['synthetic_image_forward_calls_completed'] == 10)
        ck(producer['model_build_and_edit']['original'] == probe['model_build_and_edit']['original'])
        ck(producer['model_build_and_edit']['edited'] == probe['model_build_and_edit']['edited'])
        ck(producer['model_build_and_edit']['new_f32_parameters'] == 6)
        ck(producer['model_states_unchanged_through_evaluation'])
        for item in protocol['inputs']:
            pin_object(item)
        for item in capture['members']:
            pin_file(root / 'capture_v3' / item['retained_name'], item['bytes'], item['sha256'])
        for item in capture['sources']:
            path = root / 'capture_v3/author' / item['path']
            pin_file(path, item['bytes'], item['sha256'])
            raw = path.read_bytes()
            ck(hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == item['git_blob_sha'])
        for item in dependency['files']:
            pin_file(root / item['path'], item['bytes'], item['sha256'])
        checkpoint = producer['serialized_public_candidate']
        pin_file(root / 'quality/FIXED_EDITED_STATE.pt', checkpoint['bytes'], checkpoint['sha256'])
        ck(checkpoint['state_manifest_sha256'] == producer['model_build_and_edit']['edited']['sha256'])
        for name in ('FORWARD_JOURNAL.jsonl', 'PREDICTION_COUNTS.jsonl', 'PREPROCESSING.jsonl'):
            pin_file(root / 'quality' / name, producer[name]['bytes'], producer[name]['sha256'])
        lists = {}
        for split, count in [('val', 348), ('test', 1124)]:
            raw = (root / 'capture_v3' / (split + '.txt')).read_bytes()
            pairs = [line.split() for line in raw.decode().splitlines() if line.split()]
            ck(len(pairs) == count and all(len(pair) == 2 for pair in pairs))
            ck(len({pair[0] for pair in pairs}) == count)
            observed = capture['split_lists'][split]
            ck(sha(raw) == observed['raw_sha256'])
            ordered = (json.dumps(pairs, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
            ck(sha(ordered) == observed['ordered_pairs_sha256'])
            lists[split] = pairs
        members = {(item['split'], item['name']): item for item in capture['zip_members']}
        preprocessing = {}
        with (root / 'quality/PREPROCESSING.jsonl').open('rb') as handle:
            for raw in handle:
                ck(len(raw) <= 8192)
                row = json.loads(raw); key = row['split'], row['index']
                ck(key not in preprocessing and key[0] in lists and 0 <= key[1] < len(lists[key[0]]))
                ck([row['image'], row['mask']] == lists[key[0]][key[1]])
                ck(row['source_image_sha256'] == members[key[0], row['image']]['sha256'])
                ck(row['source_mask_sha256'] == members[key[0], row['mask']]['sha256'])
                for name in ('resized_rgb_sha256', 'resized_binary_mask_sha256', 'lowlight_rgb_sha256'):
                    hexhash(row[name])
                ck(type(row['target_positive_pixels']) is int and 0 <= row['target_positive_pixels'] <= 448*448)
                preprocessing[key] = row
        expected = [(split, index, condition, model)
                    for split in ('val', 'test') for index in range(len(lists[split]))
                    for condition in ('clean', 'lowlight') for model in ('original', 'fixed_author_edited')]
        ck(len(expected) == len(set(expected)) == 5888 and len(preprocessing) == 1472)
        journals = []
        with (root / 'quality/FORWARD_JOURNAL.jsonl').open('rb') as handle:
            for raw in handle:
                ck(len(raw) <= 8192); journals.append(json.loads(raw))
        ck(len(journals) == 2 * len(expected) == 11776)
        grouped, input_hashes, observed_tuples = {}, {}, []
        with (root / 'quality/PREDICTION_COUNTS.jsonl').open('rb') as handle:
            for ordinal, raw in enumerate(handle):
                ck(len(raw) <= 16384 and ordinal < len(expected))
                row = json.loads(raw)
                split, index, condition, model = current = (row['split'], row['index'], row['condition'], row['model'])
                ck(current == expected[ordinal] and row['ordinal'] == ordinal)
                observed_tuples.append(current)
                ck(row['image'] == lists[split][index][0] and row['pixels'] == 448*448)
                for name in ('input_f32_sha256', 'logits_f32_sha256', 'probability_f32_sha256'):
                    hexhash(row[name])
                key = split, index, condition
                if key in input_hashes:
                    ck(input_hashes[key] == row['input_f32_sha256'])
                input_hashes[key] = row['input_f32_sha256']
                for status, entry in zip(('STARTED', 'RETURNED'), journals[2*ordinal:2*ordinal+2]):
                    ck(entry['status'] == status and entry['ordinal'] == ordinal)
                    ck((entry['split'], entry['index'], entry['condition'], entry['model']) == current)
                    ck(entry['input_f32_sha256'] == row['input_f32_sha256'])
                    if status == 'RETURNED':
                        ck(entry['wall_seconds'] == row['forward_wall_seconds'] and entry['cpu_seconds'] == row['forward_cpu_seconds'])
                        ck(math.isfinite(entry['wall_seconds']) and entry['wall_seconds'] >= 0)
                        ck(math.isfinite(entry['cpu_seconds']) and entry['cpu_seconds'] >= 0)
                thresholds = [0.5, 0.95] if model == 'original' else [0.5]
                ck([item['threshold'] for item in row['thresholds']] == thresholds)
                for item in row['thresholds']:
                    ck(all(type(item[name]) is int for name in ('pixels', 'intersection_pixels', 'predicted_positive_pixels', 'target_positive_pixels')))
                    tp, ps, gs = [item[name] for name in ('intersection_pixels', 'predicted_positive_pixels', 'target_positive_pixels')]
                    ck(item['pixels'] == row['pixels'] and 0 <= tp <= ps <= row['pixels'] and 0 <= tp <= gs <= row['pixels'])
                    ck(gs == preprocessing[split, index]['target_positive_pixels'])
                    hexhash(item['prediction_bits_sha256'])
                    gkey = split, condition, model, item['threshold']
                    grouped.setdefault(gkey, []).append(item)
                if model == 'original':
                    low, high = row['thresholds']
                    ck(high['predicted_positive_pixels'] <= low['predicted_positive_pixels'])
                    ck(high['intersection_pixels'] <= low['intersection_pixels'])
                    ck(high['predicted_positive_pixels'] - high['intersection_pixels'] <= low['predicted_positive_pixels'] - low['intersection_pixels'])
                    if high['predicted_positive_pixels'] == low['predicted_positive_pixels']:
                        ck(high['prediction_bits_sha256'] == low['prediction_bits_sha256'])
        ck(observed_tuples == expected and len(grouped) == 12)
        ck(producer['real_image_forward_calls_started'] == producer['real_image_forward_calls_completed'] == 5888)
        ck(producer['per_forward_ledger_rows'] == 5888 and producer['samples_fully_completed'] == 1472)
        ck(producer['preprocessing_image_parity_checks'] == producer['preprocessing_mask_parity_checks'] == 1472)
        metric_summaries = []
        reported = {(row['split'], row['condition'], row['model'], row['threshold']): row for row in producer['metrics']}
        ck(len(reported) == len(producer['metrics']) == 12 and set(reported) == set(grouped))
        for key, rows in grouped.items():
            ck(len(rows) == len(lists[key[0]]))
            mds = 100 * sum(map(dice, rows), Q()) / len(rows)
            miou = 100 * sum(map(iou, rows), Q()) / len(rows)
            report = reported[key]
            ck(Q(report['mean_dice_percent_exact']) == mds and Q(report['mean_iou_percent_exact']) == miou)
            tp = sum(row['intersection_pixels'] for row in rows)
            fp = sum(row['predicted_positive_pixels'] - row['intersection_pixels'] for row in rows)
            fn = sum(row['target_positive_pixels'] - row['intersection_pixels'] for row in rows)
            ck((tp, fp, fn) == (report['intersection_pixels'], report['false_positive_pixels'], report['false_negative_pixels']))
            metrics = {'mds': mds, 'miou': miou, 'global_dice': Q(200*tp, max(2*tp+fp+fn, 1)),
                       'global_iou': Q(100*tp, max(tp+fp+fn, 1)), 'precision': Q(100*tp, max(tp+fp, 1)),
                       'recall': Q(100*tp, max(tp+fn, 1))}
            for name, value in metrics.items():
                ck(abs(report['author_metric'][name] - float(value)) <= protocol['metric_display_tolerance'])
            ck(report['author_metric']['n_images'] == len(rows) and report['author_metric']['threshold'] == key[3])
            metric_summaries.append({'split': key[0], 'condition': key[1], 'model': key[2], 'threshold': key[3],
                                     'mean_dice_percent': float(mds), 'mean_iou_percent': float(miou),
                                     'tp': tp, 'fp': fp, 'fn': fn})
        paired_summaries = []
        ck(len(producer['paired_comparisons']) == 8)
        expected_contrasts = {(split, condition, 'fixed_author_edited@0.5-minus-original@' + str(threshold))
                              for split in ('val', 'test') for condition in ('clean', 'lowlight')
                              for threshold in (0.5, 0.95)}
        ck({(r['split'], r['condition'], r['contrast']) for r in producer['paired_comparisons']} == expected_contrasts)
        for report in producer['paired_comparisons']:
            split, condition = report['split'], report['condition']
            threshold = float(report['contrast'].rsplit('@', 1)[1])
            ck(threshold in (0.5, 0.95))
            before, after = grouped[split, condition, 'original', threshold], grouped[split, condition, 'fixed_author_edited', 0.5]
            differences = [100*(dice(b)-dice(a)) for a, b in zip(before, after)]
            mean = sum(differences, Q()) / len(differences)
            ck(Q(report['mean_dice_gain_percentage_points_exact']) == mean)
            ck(report['mean_dice_gain_percentage_points'] == float(mean))
            ck(report['n_images'] == len(differences))
            ck(report['improved_images'] == sum(d > 0 for d in differences))
            ck(report['declined_images'] == sum(d < 0 for d in differences))
            ck(report['exact_tied_images'] == sum(d == 0 for d in differences))
            ck(report['population_confidence_claimed'] is False)
            paired_summaries.append({key: value for key, value in report.items() if not key.endswith('_exact')})
        ck(len({(r['split'], r['condition'], r['contrast']) for r in paired_summaries}) == 8)
        result.update(status='PASS', complete_forward_tuples=5888, complete_journal_records=11776,
                      complete_source_image_mask_pairs=1472, metric_groups=metric_summaries,
                      paired_comparisons=paired_summaries, audit_scope='Exact count/coverage/provenance contract only; output hashes bind but do not reconstruct prediction pixels')
    except BaseException as error:
        result.update(status='FAIL', error=repr(error), traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        try:
            for item in list(pinned.values()):
                pin_object(item)
            ck((root / 'INDEPENDENT_PLAN.json').read_bytes() == raw_plan and Path(__file__).read_bytes() == source)
            result['inputs_unchanged'] = True
        except BaseException as error:
            result.update(status='FAIL_INPUT_RECHECK', inputs_unchanged=False, recheck_error=repr(error))
        result.update(checks=checks, wall_seconds=time.perf_counter()-start, source_sha256=sha(source),
                      plan_sha256=sha(raw_plan), unique_files_rechecked=len(pinned))
        raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
        with (output / 'RESULT.json').open('xb') as handle:
            handle.write(raw); handle.flush(); os.fsync(handle.fileno())
        print(json.dumps({'status': result['status'], 'error': result.get('error'), 'checks': checks,
                          'wall_seconds': result['wall_seconds'], 'result_bytes': len(raw),
                          'result_sha256': sha(raw), 'new_model_calls': 0}, sort_keys=True), flush=True)
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
