"""One bounded role per fresh process; reader never imports the producer."""
import argparse
import os
from pathlib import Path
import resource
import sys
import time
from ng_io import (TASK, PART, META, Clock, Writer, need, read, pin, parse, encode,
                   same, separate, sync_dir, source_snapshot, inventory)
from ng_trace import Trace, load_trace


def arguments():
    p = argparse.ArgumentParser()
    p.add_argument('--mode', choices=('producer', 'reader'), required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--request', required=True)
    p.add_argument('--request-sha', required=True)
    return p.parse_args()


def admit(args, source):
    out, request_path = Path(args.out), Path(args.request)
    need(out.is_absolute() and out == out.resolve() and not out.exists(), 'NEW_OUTPUT')
    separate(out, source)
    need(out not in request_path.parents and out != request_path, 'REQUEST_OUTSIDE_OUTPUT')
    raw, _ = read(request_path, META)
    need(pin(raw)['sha256'] == args.request_sha, 'REQUEST_PIN')
    req = parse(raw)
    need(type(req) is dict and set(req) == {'schema', 'task', 'mode', 'source_manifest_sha256',
         'root_review', 'producer', 'authorization'} and req['schema'] == 'ng.role-request.v1'
         and req['task'] == TASK and req['mode'] == args.mode
         and req['authorization'] == 'root_preapproved_exact_mechanical_rule', 'ROLE_REQUEST')
    review = req['root_review']
    need(type(review) is dict and set(review) == {'path', 'pin'}, 'REVIEW_DESCRIPTOR')
    review_raw, _ = read(Path(review['path']), META)
    need(same(pin(review_raw), review['pin']), 'REVIEW_PIN')
    from ng_owner import review_check
    plan = review_check(review_raw, source, req['source_manifest_sha256'])
    if args.mode == 'producer':
        need(req['producer'] is None, 'NO_PARENT_PRODUCER')
    else:
        parent = req['producer']
        need(type(parent) is dict and set(parent) == {'path', 'index', 'receipt', 'lifecycle'}, 'PRODUCER_BINDING')
        producer = Path(parent['path'])
        need(producer.is_absolute() and producer == producer.resolve(), 'CANONICAL_PRODUCER')
        separate(producer, source)
        separate(producer, out)
    snap = source_snapshot(source, req['source_manifest_sha256'])
    return out, raw, req, review_raw, plan, snap


def fixed_data(raw):
    need(pin(raw) == {'bytes': 9572,
         'sha256': '881bd61a9b53f559013ef37f061bc27326c3f0b29214773f5b1fbccb0437b5f3'},
         'FROZEN_JUMP_INPUT_BYTES')
    data = parse(raw)
    need(data['schema'] == 'ndu.jump-risk.finite-cases.v1' and data['actual'] is None
         and type(data['cases']) is list and len(data['cases']) == 4
         and [s['id'] for s in data['cases']] == ['zero_jump_parent_regression', 'controlled_birth',
              'joint_fee_budget', 'paid_noop_beta0']
         and all(type(s['max_splits']) is int for s in data['cases'])
         and [s['max_splits'] for s in data['cases']] == [2048, 128, 512, 128]
         and type(data['diagnostics']) is list and len(data['diagnostics']) == 6, 'FIXED_JUMP_INPUTS')
    return data


def produce(source, writer, clock, traces):
    sys.path.insert(0, str(source / 'core'))
    import jump_allocator as kernel
    from ng_mutations import qualification_negatives
    raw, _ = read(source / 'core/FIXED_INPUTS.json', META)
    data = fixed_data(raw)
    writer.put('FIXED_INPUTS.original.json', raw)
    domains = qualification_negatives(kernel.qualify, data['cases'])
    writer.json('DOMAIN_NEGATIVES.json', domains, cap=PART)
    need(all(row['rejected_as_registered'] is True for row in domains), 'PRODUCER_DOMAIN_NEGATIVE_ACCEPTED')
    results = []
    for i, spec in enumerate(data['cases']):
        trace = Trace(writer, i)
        traces.append(trace)
        started = time.monotonic_ns()
        deadline = min(clock.work_end - 5 * 10**9, started + 35 * 10**9)
        writer.json('case%02d/CLOCK.json' % i, {'started_ns': started, 'requested_deadline_ns': deadline,
                    'semantics': 'soft boundary deadline; external work alarm can fail a partial refinement'})
        final = kernel.solve(spec, trace.emit, deadline_ns=deadline)
        trace.close()
        results.append(final)
    diagnostics = []
    def emit_diagnostic(row):
        i = len(diagnostics)
        need(i < 6 and type(row) is dict and row.get('id') == data['diagnostics'][i]['id'],
             'DIAGNOSTIC_EMIT_ORDER')
        name = 'diagnostic/d%02d.json' % i
        body = encode(row)
        writer.put(name, body, cap=PART)
        reread, token = read(writer.root / name, PART)
        need(reread == body, 'DIAGNOSTIC_WHOLE_READBACK')
        diagnostics.append({'index': i, 'id': row['id'], 'name': name, 'pin': pin(body), 'token': token})
    diagnostic_result = kernel.produce_diagnostics(data['diagnostics'], data['cases'], emit_diagnostic,
                                                   deadline_ns=clock.work_end - 5 * 10**9)
    need(len(diagnostics) == 6 and same(diagnostic_result,
         {'ids': [s['id'] for s in data['diagnostics']], 'records': 6,
          'root_constructions': 3, 'actual_scope': 'finite exact algebra'}), 'ALL_DIAGNOSTICS')
    writer.json('DIAGNOSTICS_INDEX.json', {'schema': 'jr.diagnostic-index.v1', 'complete': True,
                'files': diagnostics, 'result': diagnostic_result})
    roots = sum(r['counts']['root_constructions'] for r in results) + diagnostic_result['root_constructions']
    need(type(roots) is int and 3 <= roots <= 5655, 'REGISTERED_ROOT_UPPER')
    return {'passed': True, 'cases': results, 'registered_cases': 4,
            'diagnostics': diagnostic_result, 'registered_diagnostics': 6,
            'producer_domain_negative_calls': 8, 'root_constructions': roots,
            'physical_model_calls': 0, 'training_updates': 0, 'root_actual_admission': None}


def saved_diagnostics(root, data):
    raw, token = read(root / 'DIAGNOSTICS_INDEX.json', META)
    value = parse(raw)
    need(type(value) is dict and set(value) == {'schema', 'complete', 'files', 'result'}
         and value['schema'] == 'jr.diagnostic-index.v1' and value['complete'] is True
         and type(value['files']) is list and len(value['files']) == 6
         and same(value['result'], {'ids': [s['id'] for s in data['diagnostics']], 'records': 6,
             'root_constructions': 3, 'actual_scope': 'finite exact algebra'}), 'DIAGNOSTIC_INDEX')
    records = []
    for i, descriptor in enumerate(value['files']):
        need(type(descriptor) is dict and set(descriptor) == {'index', 'id', 'name', 'pin', 'token'}
             and type(descriptor['index']) is int and descriptor['index'] == i
             and descriptor['id'] == data['diagnostics'][i]['id']
             and descriptor['name'] == 'diagnostic/d%02d.json' % i, 'DIAGNOSTIC_DESCRIPTOR')
        body, current_token = read(root / descriptor['name'], PART)
        need(same(descriptor['pin'], pin(body)) and same(descriptor['token'], current_token),
             'DIAGNOSTIC_ORIGINAL_PIN_TOKEN')
        row = parse(body)
        need(encode(row) == body, 'CANONICAL_DIAGNOSTIC')
        records.append(row)
    return records, {'index': pin(raw), 'index_token': token, 'files': value['files']}


def consume(source, req, writer, clock):
    from ng_owner import role_gate
    parent = req['producer']
    root = Path(parent['path'])
    life_raw, _ = read(Path(parent['lifecycle']['path']), META)
    need(same(pin(life_raw), parent['lifecycle']['pin']), 'LIFECYCLE_PIN')
    gate = role_gate(root, source, 'producer', parse(life_raw), req['source_manifest_sha256'])
    need(same(gate['index'], parent['index']) and same(gate['receipt'], parent['receipt']), 'PRODUCER_ROOT_JOIN')
    writer.json('PRODUCER_ALL_FILES.json', gate)
    sys.path.insert(0, str(source / 'core'))
    import verify_jump_saved as independent
    from ng_mutations import run
    raw, _ = read(root / 'FIXED_INPUTS.original.json', META)
    need(raw == read(source / 'core/FIXED_INPUTS.json', META)[0], 'ORIGINAL_FIXED_INPUTS')
    data = fixed_data(raw)
    specs = data['cases']
    all_records, descriptors, results = {}, {}, []
    for i, spec in enumerate(specs):
        records, descriptor = load_trace(root, i, record_cap=9 + 7 * spec['max_splits'])
        checked = independent.verify(records, spec, deadline_ns=clock.work_end)
        writer.json('case%02d.VERIFIED.json' % i, checked)
        all_records[spec['id']] = records
        descriptors[spec['id']] = descriptor
        results.append(checked)
    diagnostics, diagnostic_descriptor = saved_diagnostics(root, data)
    producer_result = parse(read(root / 'RESULT.json', META)[0])
    need(same(producer_result['cases'], [all_records[s['id']][-1] for s in specs])
         and type(producer_result['root_constructions']) is int
         and producer_result['root_constructions'] ==
             3 + sum(all_records[s['id']][-1]['counts']['root_constructions'] for s in specs),
         'PRODUCER_RESULT_COMPLETE_TRACE_JOIN')
    diagnostic_check = independent.verify_diagnostics(diagnostics, data['diagnostics'], specs,
                                                       deadline_ns=clock.work_end)
    writer.json('DIAGNOSTICS.VERIFIED.json', diagnostic_check)
    domains = parse(read(root / 'DOMAIN_NEGATIVES.json', PART)[0])
    negative = run(independent, all_records, specs, descriptors, diagnostics, diagnostic_descriptor,
                   data['diagnostics'], writer, clock.work_end, domains)
    need('jump_allocator' not in sys.modules and 'global_allocator' not in sys.modules, 'NO_PRODUCER_IMPORT')
    need(same(gate['files'], inventory(root)), 'PARENT_ALL_BYTES_AND_TOKENS_UNCHANGED')
    return {'passed': True, 'registered_cases': 4, 'cases': results,
            'registered_diagnostics': 6, 'diagnostics': diagnostic_check, 'mutations': negative,
            'new_square_roots': 0, 'producer_imports': 0, 'physical_model_calls': 0,
            'root_actual_admission': None}


def main():
    clock, writer, before, req, args = None, None, None, None, None
    source = Path(__file__).resolve().parent
    passed, result, errors, traces = False, None, [], []
    try:
        clock = Clock.__new__(Clock)
        Clock.__init__(clock)
        args = arguments()
        out, request_raw, req, review_raw, _plan, before = admit(args, source)
        out.mkdir(mode=0o700)
        sync_dir(out.parent)
        writer = Writer(out, 30 << 20 if args.mode == 'producer' else 2 << 20, 2 << 20, names=64)
        writer.put('REQUEST.original.json', request_raw)
        writer.put('ROOT_REVIEW.original.json', review_raw)
        writer.json('SOURCE_BEFORE.json', before)
        result = produce(source, writer, clock, traces) if args.mode == 'producer' else consume(source, req, writer, clock)
        passed = True
    except BaseException as exc:
        if clock is None or not hasattr(clock, 'signals'):
            os._exit(124)
        clock.close()
        errors.append({'stage': 'work', 'type': type(exc).__name__, 'message': str(exc)[:4096],
                       'message_truncated': len(str(exc)) > 4096})
    finally:
        if clock is not None and hasattr(clock, 'signals'):
            clock.close()
        if writer is not None:
            for trace in traces:
                try:
                    trace.close()
                except BaseException as exc:
                    passed = False
                    errors.append({'stage': 'trace_close', 'type': type(exc).__name__, 'message': str(exc)[:4096]})
            try:
                after = source_snapshot(source, req['source_manifest_sha256'])
                writer.json('SOURCE_AFTER.json', after, closing=True)
                need(same(before, after), 'SOURCE_BEFORE_AFTER')
            except BaseException as exc:
                passed = False
                errors.append({'stage': 'source_after', 'type': type(exc).__name__, 'message': str(exc)[:4096]})
            try:
                if result is not None:
                    writer.json('RESULT.json', result, closing=True)
                if not passed:
                    writer.json('FAILURE_PREFIX.json', {'passed': False, 'errors': errors,
                                'complete_trace_flags': [t.complete for t in traces]}, closing=True)
                usage = resource.getrusage(resource.RUSAGE_SELF)
                ended = time.monotonic_ns()
                process = {'schema': 'ng.role-process.v1', 'task': TASK, 'mode': args.mode,
                           'passed': passed, 'pid': os.getpid(), 'ppid': os.getppid(),
                           'started_ns': clock.started, 'ended_ns': ended, 'elapsed_ns': ended-clock.started,
                           'work_end_ns': clock.work_end, 'absolute_end_ns': clock.absolute_end,
                           'close_deadline_ns': clock.state[1], 'alarm': clock.alarm, 'errors': errors,
                           'rusage_user_ns_approx': int(usage.ru_utime * 10**9),
                           'rusage_system_ns_approx': int(usage.ru_stime * 10**9),
                           'maxrss_kib': usage.ru_maxrss,
                           'actual_limits': {n: list(resource.getrlimit(k)) for n, k in
                               [('CPU', resource.RLIMIT_CPU), ('AS', resource.RLIMIT_AS),
                                ('FSIZE', resource.RLIMIT_FSIZE), ('NOFILE', resource.RLIMIT_NOFILE),
                                ('CORE', resource.RLIMIT_CORE)]},
                           'affinity': sorted(os.sched_getaffinity(0)),
                           'nice': os.getpriority(os.PRIO_PROCESS, 0),
                           'source_manifest_sha256': req['source_manifest_sha256'],
                           'reserved_before_process': list(writer.state[:2]), 'reservation_refunds': 0,
                           'root_actual_admission': None}
                writer.json('PROCESS.json', process, closing=True)
                writer.finish()
                rows = inventory(writer.root)
                index = {'schema': 'ng.role-index.v1', 'files': rows,
                         'scope': 'all original files except this index and its receipt'}
                writer.json('FILE_INDEX.json', index, closing=True)
                receipt = {'schema': 'ng.role-receipt.v1', 'task': TASK, 'mode': args.mode, 'passed': passed,
                           'source_manifest_sha256': req['source_manifest_sha256'],
                           'index': pin(encode(index)), 'process': pin(encode(process)),
                           'result': None if result is None else pin(encode(result)),
                           'root_actual_admission': None}
                raw = encode(receipt)
                writer.put('RECEIPT.json', raw, closing=True)
                writer.finish()
                sys.stdout.buffer.write(raw)
                sys.stdout.buffer.flush()
            except BaseException as exc:
                passed = False
                print('ROLE_CLOSE_FAILURE:' + type(exc).__name__ + ':' + str(exc)[:4096], file=sys.stderr, flush=True)
        else:
            print(encode({'passed': False, 'errors': errors, 'scope': 'no role output admitted'}).decode(),
                  file=sys.stderr, flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
