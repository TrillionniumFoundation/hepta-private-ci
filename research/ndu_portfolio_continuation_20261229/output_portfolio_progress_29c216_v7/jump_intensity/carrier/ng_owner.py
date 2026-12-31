"""Sequential owned subprocesses and mechanical saved binding; no mathematical import."""
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import time
from ng_io import (TASK, FLAGS, META, PART, need, same, parse, encode, pin, read,
                   inventory, source_snapshot)

OWNED = None


def review_check(raw, source, manifest_sha):
    value = parse(raw)
    need(type(value) is dict and set(value) == {'schema', 'task', 'approved', 'flags', 'route',
         'account', 'profile', 'source_manifest_sha256', 'source_archive', 'future_actual'}, 'ROOT_REVIEW_SCHEMA')
    need(value['schema'] == 'ng.root-review.v1' and value['task'] == TASK
         and value['approved'] is True and type(value['flags']) is dict
         and set(value['flags']) == set(FLAGS) and all(value['flags'][k] is True for k in FLAGS)
         and value['source_manifest_sha256'] == manifest_sha and value['future_actual'] is None,
         'ROOT_REVIEW_APPROVAL')
    need(value['route'] in ('root_local_process', 'colab_private_cpu600'), 'EXACT_ROUTE')
    if value['route'] == 'root_local_process':
        need(value['account'] is None and value['profile'] == 'jr-local-480-60-540-v1', 'LOCAL_ROUTE')
    else:
        need(value['account'] in ('qiqian', 'sunfo', 'tomas')
             and value['profile'] == 'private-ml-cpu600-as16g-art96m-v1', 'CLOUD_ROUTE')
    source_snapshot(source, manifest_sha)
    return value


def kill_owned():
    if OWNED is not None:
        try:
            os.killpg(OWNED.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def child(writer, clock, mode, source, out, request_path, request_raw):
    global OWNED
    argv = [sys.executable, '-E', '-s', '-S', '-B', '-u', str(source / 'RUN_ROLE.py'),
            '--mode', mode, '--out', str(out), '--request', str(request_path),
            '--request-sha', pin(request_raw)['sha256']]
    streams = {s: {'path': str(writer.root / ('logs/' + mode + '.' + s)),
                   'seen': 0, 'stored': 0, 'eof': False} for s in ('stdout', 'stderr')}
    for s in streams:
        writer.append('logs/' + mode + '.' + s, b'', file_cap=META)
    life = {'schema': 'ng.child-lifecycle.v1', 'task': TASK, 'mode': mode, 'argv': argv,
            'cwd': str(writer.root.parent), 'started_ns': time.monotonic_ns(),
            'owner_pid': os.getpid(), 'pid': None, 'returncode': None, 'streams': streams,
            'complete': False, 'kill_sent': False, 'error': None}
    sel, proc = selectors.DefaultSelector(), None
    try:
        old = signal.pthread_sigmask(signal.SIG_BLOCK, clock.signals)
        try:
            proc = subprocess.Popen(argv, cwd=writer.root.parent, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
            OWNED = proc
            life['pid'] = proc.pid
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)
        for s, stream in (('stdout', proc.stdout), ('stderr', proc.stderr)):
            os.set_blocking(stream.fileno(), False)
            sel.register(stream, selectors.EVENT_READ, s)
        while sel.get_map():
            if time.monotonic_ns() - life['started_ns'] > 215 * 10**9:
                life['kill_sent'] = True
                kill_owned()
                raise TimeoutError('CHILD_ABSOLUTE_WALL')
            for key, _ in sel.select(0.2):
                block = os.read(key.fileobj.fileno(), 65536)
                s = key.data
                if not block:
                    streams[s]['eof'] = True
                    sel.unregister(key.fileobj)
                    continue
                streams[s]['seen'] += len(block)
                writer.append('logs/' + mode + '.' + s, block, file_cap=META)
                streams[s]['stored'] += len(block)
        life['returncode'] = proc.wait(timeout=1)
        life['complete'] = all(s['eof'] and s['seen'] == s['stored'] for s in streams.values())
    except BaseException as exc:
        clock.close()
        life['kill_sent'] = proc is not None
        life['error'] = {'type': type(exc).__name__, 'message': str(exc)[:4096]}
        kill_owned()
        if proc is not None:
            try:
                life['returncode'] = proc.wait(timeout=1)
            except Exception:
                pass
        raise
    finally:
        sel.close()
        if proc is not None:
            for stream in (proc.stdout, proc.stderr):
                if stream is not None:
                    stream.close()
            if proc.poll() is not None:
                OWNED = None
        life['ended_ns'] = time.monotonic_ns()
        for s in streams:
            writer.close_file('logs/' + mode + '.' + s)
            body, t = read(Path(streams[s]['path']), META)
            streams[s]['pin'], streams[s]['token'] = pin(body), t
        writer.json('meta/' + mode + '.LIFECYCLE.json', life, closing=True)
    return life


def role_gate(root, source, mode, life, manifest_sha):
    need(type(life) is dict and set(life) == {'schema', 'task', 'mode', 'argv', 'cwd', 'started_ns',
         'owner_pid', 'pid', 'returncode', 'streams', 'complete', 'kill_sent', 'error', 'ended_ns'}
         and life['schema'] == 'ng.child-lifecycle.v1' and life['task'] == TASK and life['mode'] == mode
         and life['complete'] is True and life['kill_sent'] is False and life['error'] is None
         and type(life['returncode']) is int and life['returncode'] == 0
         and type(life['pid']) is int and life['pid'] > 0
         and type(life['owner_pid']) is int and life['owner_pid'] > 0
         and type(life['started_ns']) is int and type(life['ended_ns']) is int
         and 0 <= life['started_ns'] <= life['ended_ns']
         and type(life['streams']) is dict and set(life['streams']) == {'stdout', 'stderr'}, 'FULL_CHILD_SUCCESS')
    rows = inventory(root)
    need(len(rows) <= 64 and sum(r['pin']['bytes'] for r in rows.values()) <= ((32 if mode == 'producer' else 4) << 20),
         'ROLE_TOTAL_CAP')
    common = {'REQUEST.original.json', 'ROOT_REVIEW.original.json', 'SOURCE_BEFORE.json', 'SOURCE_AFTER.json',
              'RESULT.json', 'PROCESS.json', 'FILE_INDEX.json', 'RECEIPT.json'}
    expected = set(common)
    if mode == 'producer':
        expected |= {'FIXED_INPUTS.original.json', 'DOMAIN_NEGATIVES.json', 'DIAGNOSTICS_INDEX.json'}
        expected |= {'diagnostic/d%02d.json' % i for i in range(6)}
        for i in range(4):
            prefix = 'case%02d' % i
            expected |= {prefix + '/CLOCK.json', prefix + '/TRACE.json'}
            trace = parse(read(root / prefix / 'TRACE.json', META)[0])
            need(type(trace['parts']) is list and 1 <= len(trace['parts']) <= 10, 'PART_COUNT')
            expected |= {prefix + '/part%02d' % j for j in range(len(trace['parts']))}
    else:
        expected |= {'PRODUCER_ALL_FILES.json', 'CAP_ZERO_CONTROL.json', 'DIAGNOSTICS.VERIFIED.json'}
        expected |= {'case%02d.VERIFIED.json' % i for i in range(4)}
        expected |= {'negative/N%02d.json' % i for i in range(1, 21)}
    need(set(rows) == expected, 'EXACT_ROLE_NAMESPACE')
    index_raw, _ = read(root / 'FILE_INDEX.json', META)
    index = parse(index_raw)
    need(type(index) is dict and set(index) == {'schema', 'files', 'scope'}
         and index['schema'] == 'ng.role-index.v1'
         and index['scope'] == 'all original files except this index and its receipt'
         and type(index['files']) is dict
         and set(index['files']) == set(rows) - {'FILE_INDEX.json', 'RECEIPT.json'}, 'ROLE_INDEX')
    need(all(same(row, rows[name]) for name, row in index['files'].items()), 'ALL_ROLE_PINS_TOKENS')
    receipt_raw, _ = read(root / 'RECEIPT.json', META)
    result_raw, _ = read(root / 'RESULT.json', META)
    process_raw, _ = read(root / 'PROCESS.json', META)
    receipt, result, process = parse(receipt_raw), parse(result_raw), parse(process_raw)
    need(same(receipt, {'schema': 'ng.role-receipt.v1', 'task': TASK, 'mode': mode, 'passed': True,
         'source_manifest_sha256': manifest_sha, 'index': pin(index_raw), 'process': pin(process_raw),
         'result': pin(result_raw), 'root_actual_admission': None}), 'RECEIPT_ALL_JOINS')
    need(process['passed'] is True and process['mode'] == mode and process['task'] == TASK
         and type(process['pid']) is int and process['pid'] == life['pid']
         and type(process['ppid']) is int and process['ppid'] == life['owner_pid']
         and process['source_manifest_sha256'] == manifest_sha and process['errors'] == []
         and process['alarm'] is None and process['root_actual_admission'] is None, 'ACTUAL_ROLE_PROCESS')
    need(same(process['actual_limits'], {'CPU': [180, 195], 'AS': [1 << 30, 1 << 30],
         'FSIZE': [4 << 20, 4 << 20], 'NOFILE': [64, 64], 'CORE': [0, 0]})
         and type(process['affinity']) is list and len(process['affinity']) == 1
         and type(process['affinity'][0]) is int and type(process['nice']) is int and process['nice'] >= 15,
         'ACTUAL_ROLE_RESOURCE_LIMITS')
    need(all(type(process[k]) is int and process[k] >= 0 for k in
             ('started_ns', 'ended_ns', 'elapsed_ns', 'work_end_ns', 'absolute_end_ns', 'close_deadline_ns'))
         and process['elapsed_ns'] == process['ended_ns'] - process['started_ns']
         and process['work_end_ns'] == process['started_ns'] + 180 * 10**9
         and process['absolute_end_ns'] == process['started_ns'] + 210 * 10**9
         and life['started_ns'] <= process['started_ns'] <= process['ended_ns'] <= life['ended_ns']
         and process['ended_ns'] <= process['close_deadline_ns'] <= process['absolute_end_ns'], 'ABSOLUTE_ROLE_CLOCK')
    current = source_snapshot(source, manifest_sha)
    need(same(parse(read(root / 'SOURCE_BEFORE.json', META)[0]), current)
         and same(parse(read(root / 'SOURCE_AFTER.json', META)[0]), current), 'ROLE_SOURCE_BEFORE_AFTER')
    request = parse(read(root / 'REQUEST.original.json', META)[0])
    request_path = Path(life['argv'][-3]) if type(life['argv']) is list and len(life['argv']) == 15 else None
    need(request_path is not None, 'EXACT_ROLE_ARGV_LENGTH')
    actual_req, _ = read(request_path, META)
    need(actual_req == read(root / 'REQUEST.original.json', META)[0], 'ORIGINAL_REQUEST_BYTES')
    expected_argv = [sys.executable, '-E', '-s', '-S', '-B', '-u', str(source / 'RUN_ROLE.py'),
                     '--mode', mode, '--out', str(root), '--request', str(request_path),
                     '--request-sha', pin(actual_req)['sha256']]
    need(same(life['argv'], expected_argv) and life['cwd'] == str(root.parent.parent) and request['mode'] == mode
         and request['source_manifest_sha256'] == manifest_sha, 'ACTUAL_ARGV_BINDING')
    review_raw, _ = read(Path(request['root_review']['path']), META)
    need(same(pin(review_raw), request['root_review']['pin'])
         and review_raw == read(root / 'ROOT_REVIEW.original.json', META)[0], 'ROOT_REVIEW_BYTES')
    review_check(review_raw, source, manifest_sha)
    for name, row in life['streams'].items():
        need(type(row) is dict and set(row) == {'path', 'seen', 'stored', 'eof', 'pin', 'token'}
             and row['eof'] is True and all(type(row[k]) is int and 0 <= row[k] <= META for k in ('seen', 'stored')),
             'EXACT_STREAM_COUNTS')
        body, t = read(Path(row['path']), META)
        need(same(row['pin'], pin(body)) and same(row['token'], t)
             and row['seen'] == row['stored'] == len(body), 'WHOLE_STREAM')
        need(body == (receipt_raw if name == 'stdout' else b''), 'FULL_STDOUT_RECEIPT_EMPTY_STDERR')
    need(result['passed'] is True and type(result['registered_cases']) is int and result['registered_cases'] == 4
         and type(result['registered_diagnostics']) is int and result['registered_diagnostics'] == 6
         and type(result['cases']) is list and len(result['cases']) == 4
         and type(result['physical_model_calls']) is int and result['physical_model_calls'] == 0
         and result['root_actual_admission'] is None, 'COMPLETE_REGISTERED_RESULT')
    fixed = parse(read(source / 'core/FIXED_INPUTS.json', META)[0])
    diagnostic_ids = [s['id'] for s in fixed['diagnostics']]
    if mode == 'producer':
        need(type(result['producer_domain_negative_calls']) is int
             and result['producer_domain_negative_calls'] == 8
             and type(result['root_constructions']) is int and 3 <= result['root_constructions'] <= 5655
             and type(result['training_updates']) is int and result['training_updates'] == 0
             and same(result['diagnostics'], {'ids': diagnostic_ids, 'records': 6,
                 'root_constructions': 3, 'actual_scope': 'finite exact algebra'}), 'PRODUCER_REGISTERED_COUNTS')
    else:
        diag, mutations = result['diagnostics'], result['mutations']
        need(type(result['new_square_roots']) is int and result['new_square_roots'] == 0
             and type(result['producer_imports']) is int and result['producer_imports'] == 0
             and diag['passed'] is True and same(diag['ids'], diagnostic_ids)
             and all(type(diag[k]) is int and diag[k] == v for k, v in
                 [('checked_records', 6), ('checked_saved_roots', 3), ('new_square_roots', 0),
                  ('producer_imports', 0), ('physical_model_calls', 0)])
             and all(type(mutations[k]) is int and mutations[k] == v for k, v in
                 [('complete_negative_fixtures', 20), ('case_negative_verify_calls', 18),
                  ('diagnostic_negative_verify_calls', 2), ('case_positive_verify_calls', 5),
                  ('diagnostic_positive_verify_calls', 1), ('new_square_roots', 0), ('producer_imports', 0)])
             and mutations['cap_zero_positive_control']['passed'] is True
             and mutations['cap_zero_positive_control']['status'] == 'HOLD_SPLIT_CAP', 'READER_REGISTERED_COUNTS')
        negatives = mutations['negative_results']
        need(type(negatives) is list and len(negatives) == 20
             and all(type(row) is dict and set(row) == {'id', 'expected_code', 'actual_code'}
                     and row['id'] == 'N%02d' % i and type(row['expected_code']) is str
                     and row['actual_code'] == row['expected_code']
                     for i, row in enumerate(negatives, 1)), 'COMPLETE_NEGATIVE_REJECTIONS')
    return {'path': str(root), 'files': rows, 'index': pin(index_raw), 'receipt': pin(receipt_raw),
            'process': pin(process_raw), 'result': pin(result_raw), 'lifecycle': pin(encode(life))}
