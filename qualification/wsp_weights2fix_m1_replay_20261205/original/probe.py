"""Unlabelled byte-parity and fixed synthetic-shape resource qualification; zero accuracy scoring."""
from pathlib import Path
import copy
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


def main():
    os.umask(0o077)
    root = Path(__file__).resolve().parent
    raw_plan = (root / 'PROBE_PLAN.json').read_bytes()
    assert len(sys.argv) == 2 and common.sha(raw_plan) == sys.argv[1]
    plan = json.loads(raw_plan)
    output = root / 'probe'
    output.mkdir(mode=0o700, exist_ok=False)
    start, cpu = time.perf_counter(), time.process_time()
    result = {'status': 'RUNNING', 'plan_sha256': common.sha(raw_plan),
              'quality_scores_computed': 0, 'label_images_decoded': 0,
              'synthetic_image_forward_calls': 0, 'real_image_forward_calls': 0,
              'synthetic_image_forward_calls_completed': 0,
              'training_steps': 0, 'unlabelled_preprocessing_checks': [], 'edit_attempts': []}
    context = None
    def on_alarm(*_):
        raise BudgetExpired('probe wall')
    signal.signal(signal.SIGALRM, on_alarm)
    signal.signal(signal.SIGXCPU, lambda *_: (_ for _ in ()).throw(BudgetExpired('probe CPU')))
    resource.setrlimit(resource.RLIMIT_CPU, (plan['cpu_seconds'], plan['cpu_seconds'] + 10))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    def remaining_timer():
        signal.signal(signal.SIGALRM, on_alarm)
        seconds = plan['wall_seconds'] - (time.perf_counter() - start)
        assert seconds > 0
        signal.setitimer(signal.ITIMER_REAL, seconds)

    def forward(label, model, image):
        ordinal = result['synthetic_image_forward_calls']
        result['synthetic_image_forward_calls'] += 1
        with (output / 'FORWARD_JOURNAL.jsonl').open('ab') as handle:
            handle.write((json.dumps({'ordinal': ordinal, 'label': label, 'status': 'STARTED'}, sort_keys=True) + '\n').encode())
            handle.flush(); os.fsync(handle.fileno())
        t = time.perf_counter()
        value = model(image)
        elapsed = time.perf_counter() - t
        result['synthetic_image_forward_calls_completed'] += 1
        with (output / 'FORWARD_JOURNAL.jsonl').open('ab') as handle:
            handle.write((json.dumps({'ordinal': ordinal, 'label': label, 'status': 'RETURNED', 'wall_seconds': elapsed}, sort_keys=True) + '\n').encode())
            handle.flush(); os.fsync(handle.fileno())
        return value, elapsed

    try:
        remaining_timer()
        mem = {line.split(':')[0]: int(line.split()[1]) * 1024
               for line in Path('/proc/meminfo').read_text().splitlines()}
        psi = Path('/proc/pressure/memory').read_text()
        full = next(line for line in psi.splitlines() if line.startswith('full '))
        full10 = float(dict(part.split('=') for part in full.split()[1:])['avg10'])
        used = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
        result['admission'] = {'available_memory_bytes': mem['MemAvailable'], 'full_psi_avg10': full10,
                               'free_disk_bytes': shutil.disk_usage(root).free, 'retained_bytes': used}
        assert mem['MemAvailable'] >= plan['minimum_available_memory_bytes']
        assert full10 <= plan['maximum_full_psi_avg10']
        assert used + plan['additional_retained_reserve_bytes'] <= plan['total_retained_cap_bytes']
        context = common.bind_inputs(root, plan)
        np, torch = context['np'], context['torch']
        before_import = time.perf_counter() - start
        # The unchanged author sandbox replaces and cancels SIGALRM. Its finally
        # is followed by ours after each edit, restoring handler and remaining time.
        model, edited, editing = common.make_models(context, remaining_timer, result['edit_attempts'])
        remaining_timer()
        result['model_build_and_edit'] = editing
        for split in ('val', 'test'):
            data = common.ZipSplit(context, split)
            try:
                images = []
                for index in range(8):
                    raw = data.bytes(data.pairs[index][0])
                    temp = output / (split + '-' + str(index) + Path(data.pairs[index][0]).suffix)
                    with temp.open('xb') as handle:
                        handle.write(raw); handle.flush(); os.fsync(handle.fileno())
                    original = context['author_data'].load_image(str(temp), 448)
                    streamed = data.image(index)
                    assert np.array_equal(original, streamed), 'ZIP imdecode differs from author imread'
                    images.append(streamed)
                expected = context['core'].shift_images(np.stack(images), 'lowlight', context['core'].SPLIT_SEED[split])
                for index, image in enumerate(images):
                    actual = common.lowlight(context, image, split, index)
                    assert np.array_equal(actual, expected[index])
                    a = context['author_data'].normalize(actual)
                    b = context['author_data'].normalize(expected[index])
                    assert np.array_equal(a.view(np.uint32), b.view(np.uint32))
                    result['unlabelled_preprocessing_checks'].append({'split': split, 'index': index,
                        'clean_resized_rgb_sha256': common.sha(image.tobytes()),
                        'lowlight_rgb_sha256': common.sha(actual.tobytes()), 'normalized_f32_sha256': common.sha(a.tobytes())})
            finally:
                data.close()
        x = torch.zeros((1, 3, 448, 448), dtype=torch.float32, device='cpu')
        times = []
        with torch.no_grad():
            for index in range(8):
                logits, elapsed = forward('baseline-' + str(index), model, x)
                assert logits.shape == (1, 1, 448, 448) and torch.isfinite(logits).all()
                if index >= 3:
                    times.append(elapsed)
            noop = copy.deepcopy(model)
            check, _ = forward('noop-copy', noop, x)
            assert torch.equal(check.view(torch.int32), logits.view(torch.int32))
            changed, edited_seconds = forward('fixed-edited', edited, x)
            assert changed.shape == logits.shape and torch.isfinite(changed).all()
        assert common.state_manifest(model) == editing['original']
        assert common.state_manifest(edited) == editing['edited']
        result.update(status='PASS_UNLABELLED_PREPROCESSING_AND_SYNTHETIC_SHAPE',
            baseline_timed_forward_seconds=times, edited_single_forward_seconds=edited_seconds,
            source_library_versions=plan['versions'], batch_size=1, image_shape=[1, 3, 448, 448],
            pre_forward_import_binding_seconds=before_import,
            memory_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except BaseException as error:
        result.update(status='FAIL', error=repr(error), traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        try:
            assert (root / 'PROBE_PLAN.json').read_bytes() == raw_plan
            for pin in plan['inputs']:
                common.check_pin(pin)
            if context is not None:
                common.recheck(context)
            result['inputs_unchanged'] = True
        except BaseException as error:
            result.update(status='FAIL_INPUT_RECHECK', inputs_unchanged=False, recheck_error=repr(error))
        result.update(wall_seconds=time.perf_counter() - start, cpu_seconds=time.process_time() - cpu,
                      maximum_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        with (output / 'RESULT.json').open('xb') as handle:
            handle.write(common.enc(result)); handle.flush(); os.fsync(handle.fileno())
        assert sum(p.stat().st_size for p in root.rglob('*') if p.is_file()) <= plan['total_retained_cap_bytes']
        print(json.dumps({key: result.get(key) for key in ('status', 'error', 'wall_seconds', 'cpu_seconds',
            'maximum_rss_kib', 'synthetic_image_forward_calls', 'synthetic_image_forward_calls_completed', 'real_image_forward_calls', 'quality_scores_computed',
            'baseline_timed_forward_seconds', 'edited_single_forward_seconds')}, sort_keys=True), flush=True)
    return 0 if result['status'].startswith('PASS_') else 1


if __name__ == '__main__':
    raise SystemExit(main())
