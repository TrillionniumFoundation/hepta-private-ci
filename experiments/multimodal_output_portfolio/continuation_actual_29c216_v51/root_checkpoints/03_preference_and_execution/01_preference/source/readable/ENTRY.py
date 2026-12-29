"""Root-only two new strict values; no model, native, codec or target-body work."""
import argparse
from pathlib import Path
import os
import resource
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'source'))
import pc_contract as C
import pc_io as io
from pc_budget import Budget
from pc_retention import Sink

def main():
    budget = Budget()
    resource.setrlimit(resource.RLIMIT_CPU, (C.CPU_SOFT, C.CPU_HARD))
    resource.setrlimit(resource.RLIMIT_AS, (C.AS_BYTES, C.AS_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    parser = argparse.ArgumentParser()
    for n in ('source-sha', 'binding', 'binding-sha', 'review', 'review-sha', 'output'):
        parser.add_argument('--' + n, required=True)
    args = parser.parse_args()
    sink = None; error = None; closing_errors = []; before = None; tracked = {}
    result_pin = None; archive = None; calls = 0; returns = 0; consumer_calls = 0
    cut_summaries = {}; new_raw = {}; constructed = None; history = None
    started = resource.getrusage(resource.RUSAGE_SELF)
    try:
        io.need(str(ROOT) == C.SOURCE and args.output == C.OUTPUT, 'Fixed source and new execution namespace')
        affinity = os.sched_getaffinity(0)
        io.need(affinity, 'One available CPU for the single-thread exact evaluator')
        selected_cpu = min(affinity); os.sched_setaffinity(0, {selected_cpu})
        io.need(os.sched_getaffinity(0) == {selected_cpu}, 'Fixed one-CPU affinity')
        sink = Sink(Path(args.output), budget)
        sink.put('REQUEST.json', io.encode({'argv': sys.argv, 'key': C.KEY + '-first',
            'source_manifest_sha256': args.source_sha, 'selected_cpu': selected_cpu,
            'native_model_codec_target_calls': 0}), 65536)
        before = io.source(ROOT, args.source_sha, budget.work)
        sink.put('SOURCE_BEFORE.json', io.encode(before), 65536)
        source_values = {n: (ROOT / n, p) for n, p in before['files'].items()}
        source_name = 'SOURCE_ORIGINALS.zip'
        sink.attempts[source_name] = {'expected': None, 'completed': False, 'account': 'metadata'}
        sink.meta_bytes += C.SOURCE_CAP  # Reserve full size even if creation fails.
        source_zip = io.archive_files(sink.root / source_name, source_values, budget.work)
        # Source bundle is an independently fsynced original, accounted before any evaluator.
        source_pin = {k: source_zip[k] for k in ('bytes', 'sha256')}
        io.need(source_pin['bytes'] <= C.SOURCE_CAP, 'Complete bounded source bundle')
        sink.files[source_name] = source_pin
        sink.attempts[source_name] = {'expected': source_pin, 'completed': True, 'account': 'metadata'}
        sink.meta_bytes += source_pin['bytes'] - C.SOURCE_CAP
        for name in ('binding', 'review'):
            path = Path(getattr(args, name)); raw = io.read(path, 65536, budget.work)
            io.need(io.pin(raw)['sha256'] == io.sha(getattr(args, name + '_sha')), 'Exact root ' + name)
            tracked[name] = (path, raw)
            sink.put(name.upper() + '.original.json', raw, 65536)
        from pc_admission import admit
        references = admit(args.source_sha, tracked['binding'][1], tracked['review'][1])
        review_sources = []
        for index, desc in enumerate(references):
            path = Path(desc['path']); raw = io.read(path, 1 << 20, budget.work)
            io.need(io.pin(raw) == {k: desc[k] for k in ('bytes', 'sha256')}, 'Whole actual root review original')
            tracked['origin.%02d' % index] = (path, raw)
            name = 'ORIGIN_%02d.original' % index
            sink.put(name, raw, 1 << 20); review_sources.append({'role': desc['role'], 'file': name, **io.pin(raw)})
        from pc_history import admit as admit_history
        history = admit_history(ROOT, budget.work)
        sink.put('HISTORY_ADMISSION.json', io.encode(history['report']), 65536)
        sink.put('BASELINE_LITERAL5.original.json', history['baseline'], 65536)
        sink.put('TRIAL_LITERAL5.original.json', history['trial'], 65536)
        for name, raw in history['corners'].items():
            sink.put('HISTORICAL_' + name + '.original.json', raw, 65536)
        sys.path.insert(0, str(ROOT / 'dependencies/method'))
        from preference_cut import build_jpriority_inputs
        constructed = build_jpriority_inputs(history['baseline'], history['trial'],
            source_manifest_sha256=args.source_sha, root_origin_admission_sha256=args.review_sha)
        io.need(constructed['constructed_inputs'] == 2 and constructed['new_value_evaluations'] == 0,
                'Constructor only declares the two new inputs')
        maps = {}; inputs = {}
        for index, item in enumerate(constructed['outputs']):
            name = C.CUTS[index]
            io.need(item['label'] == name and io.pin(item['input_original_bytes']) == item['input_pin'], 'New input exact identity')
            inputs[name] = item['input_original_bytes']
            maps[name] = {k: v for k, v in item.items() if k != 'input_original_bytes'}
            sink.put('cut%d/INPUT.original.json' % index, inputs[name], 65536)
            sink.put('cut%d/DERIVATION.json' % index, io.encode(maps[name]), 65536)
        sink.put('ADMISSION.json', io.encode({'schema': C.PROFILE + '.admission',
            'root_review': io.pin(tracked['review'][1]), 'original_reviews': review_sources,
            'history': io.pin(io.encode(history['report'])), 'kernel_manifest_sha256': C.KERNEL_SHA,
            'new_inputs': {k: io.pin(v) for k, v in inputs.items()}, 'old_corner_calls': 0,
            'actual_model_endpoints_claimed': False, 'candidate_adoption': False}), 65536)
        from kernel_load import load
        kernel = load()  # Exact ten original files, after full source/origin admission.
        for index, name in enumerate(C.CUTS):
            cut = 'cut%d' % index
            sink.put(cut + '/EVALUATE_REQUEST.json', io.encode({'function': 'strict_n2.evaluate.evaluate',
                'input': io.pin(inputs[name]), 'label': name, 'records': C.MAX_RECORDS,
                'record_bytes': C.RECORD_TOTAL, 'single_record_bytes': C.RECORD_CAP,
                'kernel_manifest_sha256': C.KERNEL_SHA}), 65536)
            budget.begin(name); calls += 1
            result = kernel['evaluate'].evaluate(inputs[name],
                retain=lambda seq, label, raw, cut=cut: sink.retain(cut, seq, label, raw), guard=budget.work)
            returns += 1
            raw = kernel['records'].encoded(result)
            sink.put(cut + '/RESULT.original.json', raw, 65536)
            new_raw[name] = raw
            cut_summaries[name] = sink.verify_cut(cut, inputs[name], raw)
            budget.end()
        sink.put('CONSUMER_REQUEST.json', io.encode({'function': 'pc_consumer.consume',
            'three_historical_results': {k: io.pin(v) for k, v in history['corners'].items()},
            'two_new_results': {k: io.pin(v) for k, v in new_raw.items()},
            'all_five_columns': list(C.COLUMNS), 'exact_rational_only': True}), 65536)
        from pc_consumer import consume
        budget.work(); consumer_calls = 1
        analysis = consume(history['corners'], new_raw, inputs, history['baseline'], history['trial'], maps)
        budget.work()
        analysis_pin = sink.put('EXACT_RATIONAL_CONSUMER.json', io.encode(analysis), 262144)
        result_pin = sink.put('RESULT.json', io.encode({'schema': C.PROFILE + '.result',
            'source_manifest_sha256': args.source_sha, 'root_review': io.pin(tracked['review'][1]),
            'history_admission': io.pin(io.encode(history['report'])),
            'new_complete_results': {k: {'file': 'cut%d/RESULT.original.json' % i, **io.pin(new_raw[k]),
                'complete_evaluator_result': io.parse(new_raw[k])} for i, k in enumerate(C.CUTS)},
            'new_inputs': {k: io.pin(v) for k, v in inputs.items()}, 'retention': cut_summaries,
            'analysis': analysis, 'analysis_original': analysis_pin,
            'new_strict_evaluator_calls': calls, 'completed_evaluations': returns,
            'old_evaluations_repeated': 0, 'new_model_native_codec_target_calls': 0,
            'scientific_result_valid_only_with_successful_normal_and_receipt': True,
            'old_acceptance_changed': False, 'adoption_authorized': False}), 524288)
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc)[:4096], 'traceback': traceback.format_exc()[-16384:]}
    finally:
        work_end = time.monotonic(); budget.close()
        if sink is not None:
            def preserve(stage, action):
                budget.check()
                try:
                    action()
                except BaseException as exc:
                    closing_errors.append({'stage': stage, 'type': type(exc).__name__, 'message': str(exc)[:2048]})
            if error is not None:
                preserve('primary', lambda: sink.put('ERROR.json', io.encode(error), 32768))
            for cut in ('cut0', 'cut1'):
                preserve(cut + '.index', lambda cut=cut: sink.put(cut + '/RECORD_INDEX.json', io.encode(sink.cut[cut]), 131072))
            def after():
                observed = io.source(ROOT, args.source_sha, budget.check)
                io.need(observed == before, 'Every source original unchanged')
                sink.put('SOURCE_AFTER.json', io.encode(observed), 65536)
                pins = {}
                for label, (path, raw) in tracked.items():
                    actual, _, _ = io.scan(path, 1 << 20, budget.check)
                    io.need(actual == io.pin(raw), 'Every actual input remains identical')
                    pins[label] = actual
                sink.put('INPUT_AFTER.json', io.encode(pins), 65536)
            preserve('after', after)
            def close_record():
                r = resource.getrusage(resource.RUSAGE_SELF)
                sink.put('PROCESS.json', io.encode({'error': error, 'closing_errors': closing_errors,
                    'new_strict_evaluator_calls': calls, 'completed_evaluations': returns,
                    'exact_rational_consumer_calls': consumer_calls, 'old_corner_evaluations_repeated': 0,
                    'evaluator_phases': budget.phases, 'work_expired': budget.work_expired,
                    'work_wall_seconds': work_end - budget.entry,
                    'user_CPU_seconds': r.ru_utime - started.ru_utime,
                    'system_CPU_seconds': r.ru_stime - started.ru_stime, 'maxRSS_KiB': r.ru_maxrss,
                    'closing_deadline_from_entry': budget.deadline - budget.entry,
                    'math_calls_do_not_imply_model_adoption': True}), 65536)
                sink.put('FILE_ATTEMPTS.json', io.encode(sink.attempts), 262144)
                # Split the complete index into finite metadata pages, never trim an entry.
                names = sorted(sink.files)
                pages = []
                for index, start in enumerate(range(0, len(names), 100)):
                    value = {n: sink.files[n] for n in names[start:start + 100]}
                    name = 'FILE_INDEX_%03d.json' % index
                    pages.append({'file': name, **sink.put(name, io.encode(value), 65536)})
                sink.put('FILE_INDEX.json', io.encode({'pages': pages, 'indexed_files': len(names)}), 65536)
            preserve('process_and_indexes', close_record)
            try:
                budget.check(); archive = sink.archive()
            except BaseException as exc:
                closing_errors.append({'stage': 'archive', 'type': type(exc).__name__, 'message': str(exc)[:2048]})
        passed = (error is None and not closing_errors and not budget.work_expired and calls == returns == 2
                  and consumer_calls == 1 and result_pin is not None and archive is not None)
        receipt = {'schema': C.PROFILE + '.receipt', 'passed': passed,
            'source_manifest_sha256': args.source_sha, 'binding_sha256': args.binding_sha,
            'root_review_sha256': args.review_sha, 'result': result_pin, 'archive': archive,
            'new_strict_evaluator_calls': calls, 'completed_evaluations': returns,
            'old_corner_evaluations_repeated': 0, 'exact_rational_consumer_calls': consumer_calls,
            'error': error, 'preservation_errors': closing_errors,
            'adoption_authorized': False, 'old_decisions_changed': False,
            'hard_deadline_or_CPU_kill_preserves_only_already_durable_prefix': True}
        raw = io.encode(receipt)
        budget.check()
        if sink is not None:
            io.write(sink.output / 'RECEIPT.json', raw, 65536, budget.check)
        budget.check(); sys.stdout.buffer.write(raw); sys.stdout.buffer.flush()
        budget.check(); os._exit(0 if passed else 1)

if __name__ == '__main__':
    main()
