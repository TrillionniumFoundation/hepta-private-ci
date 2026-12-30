"""Two independent desktop process roles. This file is never a cloud attestation."""
import os
import signal
import time

STARTED = time.monotonic()


def emergency_exit(*_):
    os._exit(124)


signal.signal(signal.SIGALRM, emergency_exit)
signal.setitimer(signal.ITIMER_REAL, 180.0)

import hashlib
import json
from pathlib import Path
import stat
import sys

FIXED_SOURCE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-joint-gradient-validation-29c21622-v1/source_package')


def bootstrap():
    if (len(sys.argv) != 5 or sys.argv[1] != '--role' or sys.argv[2] not in ('producer', 'saved')
            or sys.argv[3] != '--source-manifest' or len(sys.argv[4]) != 64
            or any(x not in '0123456789abcdef' for x in sys.argv[4])):
        raise ValueError('Only the fixed role and exact source SHA are accepted')
    if Path(__file__).absolute() != FIXED_SOURCE / 'HOST_RUN.py':
        raise ValueError('Only the task-owned fixed desktop source directory')
    for p in (FIXED_SOURCE / 'controls', FIXED_SOURCE) + tuple(FIXED_SOURCE.parents):
        if not stat.S_ISDIR(os.lstat(p).st_mode):
            raise ValueError('Real source parent directories required')

    def small(path, cap):
        before = os.lstat(path)
        token = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
                           s.st_mtime_ns, s.st_ctime_ns)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 <= before.st_size <= cap:
            raise ValueError('Bounded regular bootstrap original')
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            if token(os.fstat(fd)) != token(before):
                raise ValueError('Bootstrap file descriptor identity')
            pieces, size = [], 0
            while True:
                part = os.read(fd, min(65536, cap - size + 1))
                if not part:
                    break
                size += len(part)
                if size > cap:
                    raise ValueError('Bootstrap byte cap')
                pieces.append(part)
            if size != before.st_size or token(os.fstat(fd)) != token(before):
                raise ValueError('Bootstrap complete bytes and stable file')
            if token(os.lstat(path)) != token(before):
                raise ValueError('Bootstrap path identity unchanged')
            return b''.join(pieces)
        finally:
            os.close(fd)

    manifest = small(FIXED_SOURCE / 'SOURCE_MANIFEST.json', 32 << 10)
    if hashlib.sha256(manifest).hexdigest() != sys.argv[4]:
        raise ValueError('Actual manifest differs from the formal normal')
    mf = json.loads(manifest)
    for n in ('HOST_RUN.py', 'controls/desktop_contract.py', 'controls/desktop_budget.py',
              'controls/desktop_saved.py', 'controls/iv_io.py'):
        b = small(FIXED_SOURCE / n, 128 << 10)
        if {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()} != mf['files'][n]:
            raise ValueError('Control module bytes differ from exact source manifest')
    if not sys.flags.isolated or not sys.flags.no_site or not sys.flags.dont_write_bytecode:
        raise ValueError('Required -I -S -B isolated no-site no-bytecode process')
    sys.path.insert(0, str(FIXED_SOURCE / 'controls'))
    return sys.argv[2], sys.argv[4]


ROLE, SOURCE_MANIFEST = bootstrap()

import contextlib
import importlib
import traceback
import desktop_contract as C
import desktop_budget as B
import desktop_saved as S
import iv_io as I


def main():
    budget = B.Budget(STARTED)
    resources = B.lower_limits()
    budget.check()
    before, source_originals = S.source_snapshot(SOURCE_MANIFEST, budget.check)
    raw_input = sys.stdin.buffer.read(C.INPUT_CAP + 1)
    I.need(0 < len(raw_input) <= C.INPUT_CAP, 'Whole bounded stdin including EOF')
    value = I.parse(raw_input)
    S.check_input(value, ROLE, SOURCE_MANIFEST)
    I.need(Path.cwd() == C.ROOT and FIXED_SOURCE == C.SOURCE, 'Formal fixed cwd and source root')
    output = C.OUTPUTS[ROLE]
    I.mkdir(output, budget.check)
    store = I.Store(output, budget.check)
    streams = {}
    primary, preservation = None, []
    returned = False
    function_invocations = 0
    after_ok = False
    imported = []
    other_imported = []
    archive_pin = report_pin = process_pin = state_pin = None
    before_pins = {n: I.pin(b) for n, b in source_originals.items()}

    def error(e):
        text = str(e)
        return {'type': type(e).__name__, 'message': text[:4096],
                'message_truncated': len(text) > 4096}

    def preserve_error(stage, e):
        preservation.append({'stage': stage, 'error': error(e)})

    def keep(name, obj, cap=64 << 10):
        return store.keep(name, I.encoded(obj), cap)

    def make_stream(name, cap):
        stream = store.stream(name, cap)
        I.sync(output)
        return stream

    def import_checked(name):
        I.need(name not in sys.modules, 'Fresh validation module in this process: ' + name)
        folder = 'math_source' if ROLE == 'producer' else 'saved'
        module = importlib.import_module(name)
        I.need(Path(module.__file__).absolute() == C.SOURCE / folder / (name + '.py'),
               'Only the verified role-specific source module')
        return module

    def producer():
        nonlocal function_invocations, returned
        module = import_checked('jv_producer')
        I.need(not any(n in sys.modules for n in C.SAVED_IMPORTS), 'Producer never imports whole saved reader')
        order = ('REFERENCE_RESULT.json', 'CALL_OBSERVER.json', 'JVP_00.json', 'JVP_01.json',
                 'JVP_02.json', 'JVP_03.json', 'LOCAL_INTERFACES.json', 'NEGATIVE_MUTATIONS.json')
        stage, count = 0, 0
        streams['JVP_ROOT_WITNESSES.jsonl'] = make_stream('JVP_ROOT_WITNESSES.jsonl', C.MATH_CAPS['JVP_ROOT_WITNESSES.jsonl'])

        def emit(name, obj):
            nonlocal stage, count
            budget.check(); raw = I.encoded(obj)
            if name == 'JVP_ROOT_WITNESSES.jsonl':
                I.need(2 <= stage <= 5 and count < 40 and len(raw) <= 32768 and type(obj) is dict
                       and type(obj.get('index')) is int and obj['index'] == count
                       and type(obj.get('jvp_index')) is int and obj['jvp_index'] == stage - 2
                       and type(obj.get('local_index')) is int and obj['local_index'] == count % 10,
                       'Original JVP root witness order and complete line')
                streams[name].bytes(raw); streams[name].flush(); count += 1
                return
            I.need(stage < len(order) and name == order[stage], 'Exact nonreplayed mathematical output order')
            if 2 <= stage <= 5:
                I.need(count == (stage - 1) * 10, 'All ten original root witnesses before each JVP return')
            if stage >= 6:
                I.need(count == 40, 'All four original JVP passes before local auxiliary relations')
            store.keep(name, raw, C.MATH_CAPS[name]); stage += 1

        budget.begin_function(); function_invocations += 1
        result = module.run(I.parse(source_originals['data/REFERENCE_INPUT.json']),
                            I.parse(source_originals['data/LOCAL_INTERFACE_SPEC.json']), emit, budget.check)
        budget.end_function()
        expected = {'forward': 17, 'reverse': 1, 'sqrt_intervals': 255, 'jvp': 4, 'jvp_scalar_roots': 40,
                    'law16': 2, 'law_vjp': 1, 'exposure_vjp': 1, 'softmax_seed': 2}
        I.need(stage == 8 and count == 40 and result.get('passed') is True
               and S.same(result.get('call_counts'), expected) and result.get('negative_mutations') == 8
               and result.get('actual_model_gradient_qualified') is False,
               'Fixed original graph and declared small auxiliary interfaces complete')
        streams['JVP_ROOT_WITNESSES.jsonl'].finish()
        store.keep('RESULT.json', I.encoded(result), C.MATH_CAPS['RESULT.json'])
        I.need(set(C.MATH_NAMES).issubset(store.files)
               and sum(store.files[n]['bytes'] for n in C.MATH_NAMES) <= C.MATH_TOTAL_CAP,
               'Every complete mathematical artifact within explicit new byte budget')
        returned = True

    def saved():
        nonlocal function_invocations, returned
        original_names = {'archive': 'PRODUCER_ORIGINALS.zip', 'normal': 'PRODUCER_NORMAL.original.json',
            'start': 'PRODUCER_START.original.json', 'status': 'PRODUCER_STATUS.original.json',
            'logs': 'PRODUCER_LOGS.original.json', 'report': 'PRODUCER_REPORT.original.json',
            'receipt': 'PRODUCER_RECEIPT.original.json', 'root_admission': 'PRODUCER_ROOT_ADMISSION.original.json'}

        def preserve(role, raw):
            cap = C.ARCHIVE_CAPS['producer'] if role == 'archive' else C.ACTUAL_CAPS[role]
            store.keep(original_names[role], raw, cap)

        _, math_files, joined = S.admit_producer(value['producer_actual'], SOURCE_MANIFEST,
                                               before, source_originals, budget.check, preserve)
        keep('PRODUCER_JOIN.json', joined, 16 << 10)
        I.need(not any(n in sys.modules for n in C.PRODUCER_IMPORTS),
               'Separate saved process imports no original mathematical producer or JVP')
        module = import_checked('jvr_main')
        streams['SAVED_CHECKS.jsonl'] = make_stream('SAVED_CHECKS.jsonl', C.CHECKS_CAP)
        checks = 0

        def emit_check(row):
            nonlocal checks
            budget.check(); raw = I.encoded(row)
            I.need(type(row) is dict and type(row.get('index')) is int and row['index'] == checks
                   and checks < 12000 and len(raw) <= 512, 'Complete ordered whole-reader relation log')
            streams['SAVED_CHECKS.jsonl'].bytes(raw); checks += 1
            if checks % 128 == 0:
                streams['SAVED_CHECKS.jsonl'].flush()

        budget.begin_function(); function_invocations += 1
        report, negative = module.inspect(math_files,
            I.parse(source_originals['data/REFERENCE_INPUT.json']),
            I.parse(source_originals['data/LOCAL_INTERFACE_SPEC.json']), emit_check, budget.check)
        budget.end_function()
        I.need(report.get('passed') is True and negative.get('passed') is True
               and report.get('positive_relations') == checks and report.get('root_square_witnesses') == 295
               and report.get('negative_cases') == 8 and report.get('all_negative_cases_rejected') is True
               and report.get('independent_reader_root_searches') == 0
               and report.get('actual_model_gradient_qualified') is False
               and not any(n in sys.modules for n in C.PRODUCER_IMPORTS),
               'Whole-result independent reader completed with all eight saved corruptions rejected')
        streams['SAVED_CHECKS.jsonl'].finish()
        store.keep('RESULT.json', I.encoded(report), 64 << 10)
        store.keep('NEGATIVE_CHECKS.json', I.encoded(negative), 2 << 20)
        role_map = {n: {'container': 'producer_archive', 'member': 'run/' + n, 'pin': I.pin(math_files[n])}
                    for n in C.MATH_NAMES}
        for name, pin in (('REFERENCE_INPUT.json', C.SPEC_PIN), ('LOCAL_INTERFACE_SPEC.json', C.LOCAL_PIN)):
            role_map[name] = {'container': 'producer_archive', 'member': 'source/data/' + name, 'pin': pin}
        keep('WHOLE_RESULT_ROLE_MAP.json', {
            'schema': 'ndu.joint-validation.desktop.role-map.v1', 'profile': C.PROFILE,
            'mathematical_source_manifest': C.PARENT_MF, 'desktop_source_manifest': SOURCE_MANIFEST,
            'producer_archive': joined['producer_archive'], 'producer_roles': role_map,
            'saved_roles': {n: {'member': 'run/' + n, 'pin': store.files[n]}
                            for n in ('SAVED_CHECKS.jsonl', 'RESULT.json', 'NEGATIVE_CHECKS.json')},
            'original_four_math_module_bytes_preserved': True,
            'real_model_or_training_admission': None, 'root_saved_actual_admission': None}, 16 << 10)
        returned = True

    try:
        store.keep('INPUT.original.json', raw_input, C.INPUT_CAP)
        keep('REQUEST.json', C.normal(ROLE, SOURCE_MANIFEST, raw_input.decode('utf-8')), 64 << 10)
        keep('RESOURCES.json', resources, 4 << 10)
        keep('SOURCE_BEFORE.json', before, 64 << 10)
        review_path = C.INPUTS / ('ROOT_PRODUCER_REVIEW.json' if ROLE == 'producer' else 'ROOT_SAVED_REVIEW.json')
        review = S.selected_file(value['root_review'], review_path, C.REVIEW_CAP, budget.check)
        store.keep('ROOT_REVIEW.original.json', review, C.REVIEW_CAP)
        S.check_review(review, ROLE, SOURCE_MANIFEST, value)
        streams['STDOUT.txt'] = make_stream('STDOUT.txt', C.LOG_CAP)
        streams['STDERR.txt'] = make_stream('STDERR.txt', C.LOG_CAP)
        sys.path.insert(0, str(C.SOURCE / ('math_source' if ROLE == 'producer' else 'saved')))
        with contextlib.redirect_stdout(streams['STDOUT.txt']), contextlib.redirect_stderr(streams['STDERR.txt']):
            if ROLE == 'producer':
                producer()
            else:
                saved()
    except BaseException as exc:
        primary = error(exc)
        try:
            trace = traceback.format_exc()
            if 'STDERR.txt' not in streams:
                streams['STDERR.txt'] = make_stream('STDERR.txt', C.LOG_CAP)
            streams['STDERR.txt'].write(trace)
        except BaseException as failure:
            preserve_error('error_trace', failure)
    finally:
        budget.close()
        for name, stream in streams.items():
            try:
                stream.finish()
            except BaseException as exc:
                preserve_error('finish:' + name, exc)
        try:
            after, after_raw = S.source_snapshot(SOURCE_MANIFEST, budget.check)
            I.need(S.same(after, before) and after_raw == source_originals, 'Entire source unchanged after phase')
            expected_names = C.PRODUCER_IMPORTS if ROLE == 'producer' else C.SAVED_IMPORTS
            imported = sorted(n for n in expected_names if n in sys.modules)
            forbidden = C.SAVED_IMPORTS if ROLE == 'producer' else C.PRODUCER_IMPORTS
            other_imported = sorted(n for n in forbidden if n in sys.modules)
            for n in imported:
                I.need(Path(sys.modules[n].__file__).absolute() == C.SOURCE / ('math_source' if ROLE == 'producer' else 'saved') / (n + '.py'),
                       'Mathematical import path remains exact')
            for n in ('desktop_contract', 'desktop_budget', 'desktop_saved', 'iv_io'):
                I.need(Path(sys.modules[n].__file__).absolute() == C.SOURCE / 'controls' / (n + '.py'),
                       'Control import path remains exact')
            I.need(not other_imported and (not returned or imported == sorted(expected_names)),
                   'Complete successful role imports without other mathematical path')
            keep('SOURCE_AFTER.json', after, 64 << 10); after_ok = True
        except BaseException as exc:
            preserve_error('source_after', exc)
        try:
            process = {'schema': 'ndu.joint-validation.desktop.process.v1', 'profile': C.PROFILE,
                'role': ROLE, 'pid': os.getpid(), 'host_kind': 'desktop',
                'elapsed_wall_seconds': time.monotonic() - STARTED,
                'function_invocations': function_invocations, 'function_returned': returned,
                'primary_error': primary, 'preservation_errors': list(preservation),
                'source_after_verified': after_ok, 'math_imports': imported,
                'other_phase_math_imports': other_imported, 'source_manifest': SOURCE_MANIFEST,
                'math_parent_manifest': C.PARENT_MF, 'own_process_only': True,
                'new_runtime_allocation_or_cloud_release': False}
            process_pin = keep('PROCESS.json', process, 8 << 10)
        except BaseException as exc:
            preserve_error('process', exc)
        try:
            candidate = returned and function_invocations == 1 and primary is None and after_ok and not preservation
            state = {'schema': 'ndu.joint-validation.desktop.state.v1', 'profile': C.PROFILE,
                'role': ROLE, 'source_manifest': SOURCE_MANIFEST, 'math_parent_manifest': C.PARENT_MF,
                'phase_work_complete': candidate, 'source_after_verified': after_ok,
                'primary_error': primary, 'preservation_errors': list(preservation),
                'passed': None, 'root_admission': None,
                'archive_not_yet_written': True, 'final_status_requires_receipt_and_H_exit': True}
            state_pin = keep('STATE.json', state, 8 << 10)
        except BaseException as exc:
            preserve_error('state', exc)
        try:
            members = {'source/' + n: b for n, b in source_originals.items()} if ROLE == 'producer' else {}
            observed_names = set()
            with os.scandir(output) as scan:
                for entry in scan:
                    budget.check()
                    I.need(entry.name in store.names and entry.name not in ('ORIGINALS.zip', 'ARCHIVE_REPORT.json', 'RECEIPT.json'),
                           'Only this phase owns its pre-archive output namespace')
                    observed_names.add(entry.name)
            for name in sorted(observed_names):
                raw = I.read(output / name, 64 << 20, budget.check)
                members['run/' + name] = raw
                if name not in store.files or not S.same(store.files[name], I.pin(raw)):
                    preserve_error('incomplete_prefix:' + name, ValueError('Preserved bytes are not a complete declared artifact'))
            I.need(observed_names == store.names, 'All reservations have an observed original file')
            packed, inventory = S.archive_bytes(members, ROLE, SOURCE_MANIFEST, budget.check)
            archive_pin = store.keep('ORIGINALS.zip', packed, C.ARCHIVE_CAPS[ROLE])
            candidate = returned and function_invocations == 1 and primary is None and after_ok and not preservation
            report = {'schema': 'ndu.joint-validation.desktop.archive-report.v1', 'profile': C.PROFILE,
                'role': ROLE, 'source_manifest': SOURCE_MANIFEST, 'math_parent_manifest': C.PARENT_MF,
                'archive': archive_pin, 'members': inventory,
                'complete_success_candidate': candidate, 'preservation_errors': list(preservation), 'root_admission': None}
            report_pin = keep('ARCHIVE_REPORT.json', report, 64 << 10)
        except BaseException as exc:
            preserve_error('archive', exc)
        passed = bool(returned and function_invocations == 1 and primary is None and after_ok
                      and not preservation and archive_pin and report_pin and process_pin and state_pin)
        receipt = {'schema': 'ndu.joint-validation.desktop.receipt.v1', 'profile': C.PROFILE,
            'role': ROLE, 'host_kind': 'desktop', 'source_manifest': SOURCE_MANIFEST,
            'math_parent_manifest': C.PARENT_MF, 'passed': passed,
            'primary_error': primary, 'preservation_errors': list(preservation),
            'archive': archive_pin, 'report': report_pin, 'process': process_pin, 'state': state_pin,
            'function_invocations': function_invocations, 'function_returned': returned,
            'actual_job': None, 'root_admission': None, 'cloud_runtime_identity': None}
        try:
            raw_receipt = I.encoded(receipt)
            store.keep('RECEIPT.json', raw_receipt, 16 << 10)
            budget.check()
            view = memoryview(raw_receipt)
            while view:
                budget.check(); count = os.write(1, view)
                I.need(count > 0, 'Final H stdout write progress'); view = view[count:]
            # Closing alarm remains armed through the final actual process exit.
            os._exit(0 if passed else 1)
        except BaseException as exc:
            try:
                os.write(2, I.encoded({'schema': 'ndu.joint-validation.desktop.final-preservation-failure.v1',
                                     'passed': False, 'error': error(exc)}))
            finally:
                os._exit(1)


if __name__ == '__main__':
    main()
