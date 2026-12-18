"""Compare both new native symbols with full byte answers from retained Rust."""
import argparse
from collections import Counter
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import subprocess
import signal
import time
import sys
import traceback

from native_archive_admission import admit as admit_archive
from native_producer_admission import admit as admit_source_producer, native_mode

sys.dont_write_bytecode = True


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def sha(data):
    return hashlib.sha256(data).hexdigest()


def answers(data, cases):
    offset = 0
    result = []
    for case in cases:
        if len(data) - offset < 16:
            raise ValueError('missing original Rust answer header')
        returned, count = struct.unpack_from('<QQ', data, offset)
        start = offset
        offset += 16
        if count != case.capacity or count > len(data) - offset:
            raise ValueError('original Rust answer extent differs')
        output = data[offset:offset + count]
        offset += count
        result.append(dict(returned=returned, output=output, offset=start, end=offset))
    if offset != len(data):
        raise ValueError('unexpected original Rust trailing bytes')
    return result


def native_call(function, case):
    guard = 64
    source = (ctypes.c_ubyte * (len(case.source) + 2 * guard))(*([0x93] * (len(case.source) + 2 * guard)))
    output = (ctypes.c_ubyte * (case.capacity + 2 * guard))(*([0xa5] * (case.capacity + 2 * guard)))
    workspace = (ctypes.c_ubyte * (len(case.control) + 2 * guard))(*([0xcd] * (len(case.control) + 2 * guard)))
    source[guard:guard + len(case.source)] = case.source
    workspace[guard:guard + len(case.control)] = case.control
    before_source = bytes(source)
    before_workspace = bytes(workspace)
    returned = int(function(ctypes.byref(source, guard), len(case.source),
                            ctypes.byref(output, guard), case.capacity,
                            ctypes.byref(workspace, guard), len(case.control)))
    after = bytes(output)
    return dict(returned=returned, output_hex=after[guard:guard + case.capacity].hex(),
        full_output_hex=after.hex(), source_unchanged=bytes(source) == before_source,
        workspace_unchanged=bytes(workspace) == before_workspace,
        output_guards_unchanged=(after[:guard] == bytes([0xa5]) * guard and
                                after[guard + case.capacity:] == bytes([0xa5]) * guard),
        source_guard_bytes=guard, output_guard_bytes=guard, workspace_guard_bytes=guard)


def execute_original(support, label, command, output, report, env, *, stdin, timeout):
    """Keep the real CLI in the worker group so the outer deadline owns every child."""
    support.require(label == 'original-batch' and timeout == 60
                    and command[1:] == ['--batch'] and os.getpgrp() == os.getpid()
                    and os.getsid(0) == os.getpid(), 'fixed original CLI/private worker group')
    row = dict(label=label, command=list(command), cwd=str(output), timeout_seconds=timeout,
               started_utc=support.now(), pid=None, returncode=None, timed_out=False,
               inherited_worker_pgid=os.getpgrp(), process_signals=[], cleanup_errors=[],
               stream_errors=[], passed=False)
    report['commands'].append(row)
    stdout, stderr = output / (label + '.stdout'), output / (label + '.stderr')
    process, failure = None, None
    started = time.monotonic()
    try:
        with Path(stdin).open('rb') as inp, stdout.open('xb') as out, stderr.open('xb') as err:
            try:
                process = subprocess.Popen(command, cwd=output, env=env, stdin=inp,
                                           stdout=out, stderr=err)
                row['pid'] = process.pid
                row['returncode'] = process.wait(timeout=timeout)
            except BaseException as error:
                failure = error
                row['timed_out'] = isinstance(error, subprocess.TimeoutExpired)
            finally:
                if process is not None and process.poll() is None:
                    if failure is None:
                        failure = RuntimeError('original CLI remains live after wait')
                    for number in (signal.SIGTERM, signal.SIGKILL):
                        try:
                            process.send_signal(number)
                            row['process_signals'].append(int(number))
                            row['returncode'] = process.wait(timeout=3)
                            break
                        except subprocess.TimeoutExpired:
                            continue
                        except ProcessLookupError:
                            try:
                                row['returncode'] = process.wait(timeout=3)
                            except BaseException as error:
                                row['cleanup_errors'].append(repr(error))
                            break
                        except BaseException as error:
                            row['cleanup_errors'].append(repr(error))
                    if process.poll() is None:
                        row['cleanup_errors'].append('original CLI remains live')
                elif process is not None:
                    row['returncode'] = process.returncode
                for stream in (out, err):
                    try:
                        stream.flush()
                        os.fsync(stream.fileno())
                    except BaseException as error:
                        row['stream_errors'].append(repr(error))
    except BaseException as error:
        failure = error
    finally:
        row['finished_utc'] = support.now()
        row['elapsed_seconds'] = time.monotonic() - started
        for key, path in (('stdout', stdout), ('stderr', stderr)):
            try:
                row[key] = support.record(path)
            except BaseException as error:
                row['stream_errors'].append({key: repr(error)})
        if failure is not None:
            row['error'] = repr(failure)
        row['passed'] = (failure is None and row['returncode'] == 0 and not row['timed_out']
                         and not row['process_signals'] and not row['cleanup_errors']
                         and not row['stream_errors'] and row['stdout']['bytes'] <= 64 * 1024**2
                         and row['stderr']['bytes'] == 0)
        support.save(output / (label + '.command.json'), row)
    support.require(row['passed'], 'actual original CLI failed')
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--binding', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    raw = args.binding.read_bytes()
    if sha(raw) != args.sha256:
        raise ValueError('fixed differential input binding')
    binding = json.loads(raw)
    support = load('append_differential_support', Path(__file__).with_name('learning_ledger_support.py'))
    args.output.mkdir(parents=True, exist_ok=False)
    report = dict(schema='hepta.learning-ledger.append.original-differential.v1', passed=False,
        commands=[], failure=None, post_errors=[], original_processes_started=0,
        original_answers_completed=0, original_answers_count_complete=False,
        native_attempts=0, native_completed=0, native_count_complete=False,
        product_tests=0, whole_crate_qualified=False, source_or_registry_writes=0)
    before = []
    journal = None
    try:
        support.require(binding['schema'] == 'hepta.learning-ledger.append.current-differential-input.v1',
                        'differential binding schema')
        for entry in binding['inputs']:
            current = support.record(entry['path'], entry['sha256'])
            support.require(current['bytes'] == entry['bytes'] and current['mode'] == entry['mode'],
                            'fixed differential input bytes/mode')
            before.append(current)
        before.extend([support.record(args.binding), support.record(__file__),
                       support.record(Path(__file__).with_name('learning_ledger_support.py'))])
        report['inputs_before'] = before
        corpus = load('append_actual_input_corpus', binding['cases'])
        cases = list(corpus.cases())
        manifest = json.loads(Path(binding['case_manifest']).read_bytes())
        support.require(len(cases) == len({case.label for case in cases}) == manifest['case_count'] == 3393,
                        'complete unique input corpus')
        categories = dict(Counter(case.category for case in cases))
        support.require(categories == manifest['categories'] ==
                        dict(original_decision=2475, capacity_refusal=64, abi_refusal=854),
                        'original versus wire-control cases are separate')
        payload = bytearray()
        for index, (case, entry) in enumerate(zip(cases, manifest['cases'], strict=True)):
            request = case.request()
            actual = dict(index=index, label=case.label, category=case.category, bytes=len(request),
                sha256=sha(request), git_blob=hashlib.sha1(b'blob ' + str(len(request)).encode() + b'\0' + request).hexdigest(),
                source_bytes=len(case.source), control_bytes=len(case.control), output_capacity=case.capacity)
            support.require(actual == entry, 'fixed input case identity: ' + case.label)
            payload.extend(request)
        support.require(len(payload) == manifest['total_request_bytes'] == 494669, 'full framed input bytes')
        input_path = args.output / 'original-batch.stdin'
        with input_path.open('xb') as stream:
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        report['original_input'] = support.record(input_path)
        built, build_identity = support.read_json(binding['native_build']['build']['path'],
                                                  binding['native_build']['build']['sha256'])
        for path in admit_archive(Path(binding['native_build']['build']['path']).parent, built):
            before.append(support.record(path))
        if native_mode(built):
            for path in admit_source_producer(Path(binding['native_build']['build']['path']).parent, built):
                before.append(support.record(path))
        support.require(build_identity == binding['native_build']['build']
                        and built['status'] == 'built'
                        and built['modules']['learning_ledger_append'] == binding['native_build']['module'],
                        'actual complete build and append module record')
        support.require(binding['original_compilation']['returncode'] == 0 and
                        binding['original_compilation']['pid'] is not None and
                        binding['original_compilation']['direct_rustc_Cargo_commands'] == 0 and
                        binding['original_compilation']['dependency_producer_Cargo_commands'] == 2 and
                        binding['native_build']['current_manifest_verified'] is True and
                        binding['native_build']['module']['core_sha256'] ==
                        'a43be85a6b75539743a015db7fec7a7cbf8d4835fba3182b18fc77d43219d316',
                        'actual original compilation and native production')
        command = execute_original(support, 'original-batch', [binding['oracle'], '--batch'], args.output,
            report, binding['environment'], stdin=input_path, timeout=60)
        report['original_processes_started'] = 1
        raw_answers = Path(command['stdout']['path']).read_bytes()
        original = answers(raw_answers, cases)
        report['original_answers_completed'] = len(original)
        report['original_answers_count_complete'] = True
        report['actual_original_decision_expressions'] = categories['original_decision']
        report['wire_admission_cases'] = categories['abi_refusal']
        report['output_capacity_cases'] = categories['capacity_refusal']
        report['original_output'] = support.record(command['stdout']['path'])
        libraries = binding['libraries']
        support.require(len(libraries) == 2 and {row['symbol'] for row in libraries} ==
                        {'f0', 'codex_hia_learning_ledger_append'}, 'both real symbols required')
        entries = []
        for row in libraries:
            library = ctypes.CDLL(row['path'])
            function = getattr(library, row['symbol'])
            function.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p,
                                 ctypes.c_uint64, ctypes.c_void_p, ctypes.c_uint64]
            function.restype = ctypes.c_uint64
            entries.append((row, library, function))
        journal_path = args.output / 'native-journal.jsonl'
        journal = journal_path.open('xb')
        request_offset = 0
        for index, (case, expected) in enumerate(zip(cases, original, strict=True)):
            request = case.request()
            expected_control = dict(original_decision=8, capacity_refusal=0xfffffffe, abi_refusal=0xffffffff)[case.category]
            support.require(expected['returned'] == expected_control, 'original category admission')
            for row, handle, function in entries:
                attempt = dict(kind='attempt', ordinal=report['native_attempts'], index=index,
                    label=case.label, category=case.category, symbol=row['symbol'], library_sha256=row['sha256'],
                    request_offset=request_offset, request_bytes=len(request), request_sha256=sha(request),
                    source_hex=case.source.hex(), control_hex=case.control.hex(), capacity=case.capacity,
                    original_offset=expected['offset'], original_end=expected['end'])
                report['native_attempts'] += 1
                journal.write((json.dumps(attempt, sort_keys=True) + '\n').encode())
                journal.flush()
                actual = native_call(function, case)
                report['native_completed'] += 1
                matched = (actual['returned'] == expected['returned'] and
                    bytes.fromhex(actual['output_hex']) == expected['output'] and
                    actual['source_unchanged'] and actual['workspace_unchanged'] and
                    actual['output_guards_unchanged'])
                result = dict(kind='result', ordinal=attempt['ordinal'], index=index, label=case.label,
                    symbol=row['symbol'], expected_returned=expected['returned'],
                    expected_output_hex=expected['output'].hex(), actual=actual, passed=matched)
                journal.write((json.dumps(result, sort_keys=True) + '\n').encode())
                journal.flush()
                support.require(matched, 'native differs from actual original Rust: ' + case.label)
            request_offset += len(request)
        support.require(request_offset == len(payload) and report['native_attempts'] ==
                        report['native_completed'] == 6786, 'complete two-symbol accounting')
        report['native_count_complete'] = True
        report['case_count'] = len(cases)
        report['passed'] = True
    except BaseException as error:
        report['failure'] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    finally:
        # Count started Rust processes from their actual command receipt even if execute raised.
        report['original_processes_started'] = sum(
            row.get('pid') is not None for row in report['commands'] if row['label'] == 'original-batch')
        if report['original_processes_started'] and not report['original_answers_count_complete']:
            report['actual_original_decision_expressions'] = None
            report['original_answer_count_status'] = 'incomplete'
        else:
            report['original_answer_count_status'] = 'complete' if report['original_answers_count_complete'] else 'not_started'
        if journal is not None:
            try:
                journal.flush(); os.fsync(journal.fileno()); journal.close()
                report['native_journal'] = support.record(args.output / 'native-journal.jsonl')
            except BaseException as error:
                report['post_errors'].append(dict(journal=repr(error)))
        report['inputs_after'] = []
        for expected in before:
            try:
                current = support.record(expected['path'])
                report['inputs_after'].append(current)
                support.require(current == expected, 'differential input changed')
            except BaseException as error:
                report['post_errors'].append(dict(path=expected['path'], error=repr(error)))
        report['passed'] = report['passed'] and not report['failure'] and not report['post_errors']
        support.save(args.output / 'report.json', report)
    print(json.dumps(dict(passed=report['passed'], original_answers=report['original_answers_completed'],
        native_completed=report['native_completed'], report=support.record(args.output / 'report.json'))), flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
