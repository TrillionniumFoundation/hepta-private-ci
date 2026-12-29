"""Root-only one normal child, full failure prefix and two streamed archives.

No model/native function is imported by this supervisor. It consumes actual
published source and authorization, runs one fixed child and never retries.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import resource
import selectors
import signal
import subprocess
import sys
import time
import traceback
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixed_io import (identity, mkdir_new, read_exact, stream_identity, write_new,
                      write_json, directory_sync, archive)
from fixed_admission import load_manifest, environment, publication
from runtime_contract import (PROFILE, SOURCE_ROOT, OUTPUT_ROOT, LIMITS,
                              EXPECTED_PHASE_CALLS, SUCCESS_NAMED_CALLS, SUCCESS_LOGICAL_CAPTURES)


def failure(error):
    return {'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()}


def child_limits():
    resource.setrlimit(resource.RLIMIT_AS, (LIMITS['address_space_bytes_each_process'],) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, tuple(LIMITS['child_CPU_soft_hard_seconds']))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS['archive_bytes'],) * 2)


def capture_once(argv, control, job):
    """Full bounded streams; a truncated or incomplete stream cannot pass."""
    started = time.monotonic()
    child = None
    sel = selectors.DefaultSelector()
    outputs = {}
    states = {k: {'seen_bytes': 0, 'stored_bytes': 0, 'complete': False,
                  'sha256_seen': hashlib.sha256(), 'overflow': False}
              for k in ('stdout', 'stderr')}
    error = None
    killed = False
    timed_out = False
    env = dict(os.environ)
    env.update({k: '1' for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS',
                                'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS')})
    env['RUNTIME_PARENT_JOB_ID'] = job
    try:
        for name in states:
            outputs[name] = (control / ('child_' + name + '.original')).open('xb')
        # The child inherits hard250, then reduces itself to200/220. The
        # supervisor reduces only its own hard limit after Popen returns.
        try:
            child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, cwd=SOURCE_ROOT, env=env, start_new_session=True,
                preexec_fn=child_limits)
        finally:
            resource.setrlimit(resource.RLIMIT_CPU, tuple(LIMITS['outer_CPU_soft_hard_seconds']))
        for name, stream in (('stdout', child.stdout), ('stderr', child.stderr)):
            os.set_blocking(stream.fileno(), False)
            sel.register(stream, selectors.EVENT_READ, name)
        while sel.get_map():
            elapsed = time.monotonic() - started
            if elapsed > LIMITS['child_wait_seconds'] and child.poll() is None:
                timed_out = True
                os.killpg(child.pid, signal.SIGKILL)
                killed = True
            if elapsed > LIMITS['child_wait_seconds'] + 5:
                raise TimeoutError('Bounded remaining stream collection after child termination')
            for key, _ in sel.select(0.25):
                block = os.read(key.fileobj.fileno(), 65536)
                if not block:
                    states[key.data]['complete'] = True
                    sel.unregister(key.fileobj)
                    key.fileobj.close()
                    continue
                row = states[key.data]
                row['seen_bytes'] += len(block)
                row['sha256_seen'].update(block)
                remaining = LIMITS['output_log_bytes_each'] - row['stored_bytes']
                kept = block[:max(0, remaining)]
                outputs[key.data].write(kept)
                row['stored_bytes'] += len(kept)
                if len(kept) != len(block):
                    row['overflow'] = True
                    if child.poll() is None and not killed:
                        os.killpg(child.pid, signal.SIGKILL)
                        killed = True
        child.wait(timeout=5)
    except BaseException as exc:
        error = failure(exc)
        if child is not None and child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGKILL)
                killed = True
                child.wait(timeout=5)
            except BaseException as stop_error:
                error['stop_error'] = failure(stop_error)
    finally:
        sel.close()
        for stream in outputs.values():
            try:
                stream.flush()
                os.fsync(stream.fileno())
            finally:
                stream.close()
        directory_sync(control)
    reports = {}
    for name, row in states.items():
        seen_sha = row['sha256_seen'].hexdigest()
        row = {k: v for k, v in row.items() if k != 'sha256_seen'}
        row['seen_sha256'] = seen_sha
        path = control / ('child_' + name + '.original')
        row['original'] = stream_identity(path, LIMITS['output_log_bytes_each']) if path.exists() else None
        row['full_bytes_verified'] = bool(row['original'] == {'bytes': row['seen_bytes'], 'sha256': seen_sha}
                                         and row['complete'] and not row['overflow'])
        reports[name] = row
    return {'argv': argv, 'PID': child.pid if child else None,
            'exit_code': child.returncode if child else None,
            'wall_seconds': time.monotonic() - started, 'timed_out': timed_out,
            'killed': killed, 'error': error, 'streams': reports,
            'Popen_requests': 1, 'Popen_handle_returned': child is not None,
            'science_entry_must_be_read_from_actual_child_prefix': True, 'automatic_retry': False,
            'parent_hard_before_Popen': 250, 'child_CPU_soft_hard': [200, 220],
            'parent_CPU_soft_hard_after_Popen': [30, 35]}


def admit_child(science, normal, source_sha, job):
    """Metadata-only join, independent of any mathematical return assertion."""
    originals = {}
    names = ('PROCESS.json', 'RESULT.json', 'SOURCE_BEFORE.json', 'SOURCE_AFTER.json',
             'ENVIRONMENT_BEFORE.json', 'ENVIRONMENT_AFTER.json', 'FINAL_CALLS.json',
             'evidence/CLOSE.json', 'evidence/INDEX.json', 'evidence/FULL_TYPED_READBACK.json')
    values = {}
    for name in names:
        raw = read_exact(science / name, 16 << 20)
        originals[name] = identity(raw)
        values[name] = json.loads(raw)
    p, r = values['PROCESS.json'], values['RESULT.json']
    close, index, readback = (values['evidence/' + n] for n in ('CLOSE.json', 'INDEX.json', 'FULL_TYPED_READBACK.json'))
    if (normal['exit_code'] != 0 or normal['timed_out'] or normal['killed'] or normal['error'] is not None
            or not all(s['full_bytes_verified'] for s in normal['streams'].values())
            or normal['streams']['stderr']['seen_bytes'] != 0
            or p.get('passed') is not True or p.get('body_completed') is not True
            or p.get('error') is not None or p.get('finalization_errors') != []
            or p.get('retention_closed') is not True
            or p.get('actual_named_calls') != SUCCESS_NAMED_CALLS
            or p['actual_normal_identity_environment'].get('HEPTA_RUNTIME_JOB_ID') != job
            or p['actual_normal_identity_environment'].get('RUNTIME_PARENT_JOB_ID') != job
            or r.get('execution_passed') is not True or r.get('source_manifest_sha256') != source_sha
            or r.get('actual_named_calls') != SUCCESS_NAMED_CALLS
            or r.get('actual_logical_captures') != SUCCESS_LOGICAL_CAPTURES
            or r.get('phase_counts') != EXPECTED_PHASE_CALLS
            or r.get('bundles') != 2 or r.get('hard_payloads') != 8
            or r.get('text_logits_compared_by_raw_F64_words') != 752
            or close.get('passed') is not True or readback.get('passed') is not True
            or index.get('pending_unacknowledged') is not None
            or close['index'] != originals['evidence/INDEX.json']
            or close['readback'] != originals['evidence/FULL_TYPED_READBACK.json']
            or index['full_typed_readback'] != originals['evidence/FULL_TYPED_READBACK.json']
            or r['complete_retention_close']['close_pin'] != originals['evidence/CLOSE.json']
            or close['durable_frontier'] != len(index['entries'])
            or len(index['entries']) != SUCCESS_LOGICAL_CAPTURES
            or readback['graphs'] != len(index['entries'])
            or p['actual_ACKed_captures'] != len(index['entries'])
            or values['SOURCE_BEFORE.json'] != values['SOURCE_AFTER.json']
            or values['ENVIRONMENT_BEFORE.json'] != values['ENVIRONMENT_AFTER.json']):
        raise ValueError('Complete child/process/full streams/source/close/index/readback join')
    actual_calls = 0
    for name, expected in EXPECTED_PHASE_CALLS.items():
        ledger = values['FINAL_CALLS.json'][name]
        if (ledger['failed'] or len(ledger['rows']) != expected
                or ledger['reserved'] != ledger['limits'] or ledger['returned_work'] != ledger['limits']):
            raise ValueError('Exact final per-phase retained call ledger')
        for ordinal, row in enumerate(ledger['rows'], 1):
            if row['id'] != ordinal or not all(row[k] is True for k in
                    ('reservation_accepted', 'request_retained', 'operator_entered', 'returned', 'return_retained')):
                raise ValueError('Requested/entered/returned/ACK are distinct required fields')
            for role in ('request_receipt', 'return_receipt'):
                receipt = row[role]
                sequence = receipt['sequence']
                if (type(sequence) is not int or not 1 <= sequence <= len(index['entries'])
                        or receipt['durable'] is not True
                        or receipt['sha256'] != index['entries'][sequence - 1]['sha256']):
                    raise ValueError('Actual ledger ACK must address an immutable saved entry')
            actual_calls += 1
    if actual_calls != SUCCESS_NAMED_CALLS:
        raise ValueError('Exactly201 actual calls')
    return {'passed': True, 'originals': originals, 'calls': actual_calls,
            'capture_count': len(index['entries']), 'all_normal_controls_still_require_external_originals': True,
            'no_model_or_codec_replay_in_outer': True}


def main(args):
    started = time.monotonic()
    source = Path(__file__).resolve().parent
    if str(source) != SOURCE_ROOT:
        raise ValueError('Exact new owned source root')
    job = os.environ.get('HEPTA_RUNTIME_JOB_ID')
    if type(job) is not str or re.fullmatch(r'[0-9a-f]+-[0-9a-f]+-[0-9a-f]+', job) is None:
        raise ValueError('Actual normal job identity, never a substituted caller token')
    output = mkdir_new(OUTPUT_ROOT)
    control = mkdir_new(output / 'controls')
    resource.setrlimit(resource.RLIMIT_AS, (LIMITS['address_space_bytes_each_process'],) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, tuple(LIMITS['outer_bootstrap_CPU_soft_hard_seconds']))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS['archive_bytes'],) * 2)
    errors = []
    child = admission = science_archive = outer_archive = None
    source_before = None
    try:
        source_before = load_manifest(source, args.source_sha256)
        environment(source)
        controls = publication(source, args.source_sha256, args.publication,
            args.publication_sha256, args.authorization, args.authorization_sha256)
        write_json(control / 'SOURCE_BEFORE.json', source_before)
        write_new(control / 'PUBLICATION.original.json', controls['publication_raw'], 1 << 20)
        write_new(control / 'AUTHORIZATION.original.json', controls['authorization_raw'], 1 << 20)
        argv = [sys.executable, '-I', '-B', '-u', str(source / 'run_fixed.py'),
                '--output', str(output / 'science'), '--source-sha256', args.source_sha256,
                '--publication', args.publication, '--publication-sha256', args.publication_sha256,
                '--authorization', args.authorization, '--authorization-sha256', args.authorization_sha256]
        write_json(control / 'CHILD_REQUEST.json', {'normal_job': job, 'profile': PROFILE,
            'argv': argv, 'limits': LIMITS, 'source_manifest_sha256': args.source_sha256,
            'new_scientific_invocations_authorized': 1, 'automatic_retry': False,
            'preexec_CPU_parent_child_hard_compatible': True})
        child = capture_once(argv, control, job)
        write_json(control / 'CHILD_PROCESS.original.json', child)
        admission = admit_child(output / 'science', child, args.source_sha256, job)
        write_json(control / 'CHILD_ADMISSION.json', admission)
    except BaseException as exc:
        errors.append({'stage': 'once_child_or_admission', **failure(exc)})
    finally:
        try:
            resource.setrlimit(resource.RLIMIT_CPU, tuple(LIMITS['outer_CPU_soft_hard_seconds']))
        except BaseException as exc:
            errors.append({'stage': 'parent_final_CPU', **failure(exc)})
        if source_before is not None:
            try:
                after = load_manifest(source, args.source_sha256)
                write_json(control / 'SOURCE_AFTER.json', after)
                if after != source_before:
                    raise ValueError('Source bytes changed')
            except BaseException as exc:
                errors.append({'stage': 'source_after', **failure(exc)})
        if (output / 'science').is_dir():
            try:
                science_archive = archive(output / 'science', output / 'science.original.zip')
                write_json(control / 'SCIENCE_ARCHIVE_RECEIPT.json', science_archive)
            except BaseException as exc:
                errors.append({'stage': 'science_archive_SHA_CRC_EOF', **failure(exc)})
        # Preserve failure status before the controls archive, including partial
        # scientific trees. Never relabel a complete prefix as science success.
        usage = resource.getrusage(resource.RUSAGE_SELF)
        outer = {'schema': 'ndu.direct-text.fixed-static15.outer-process.v1',
            'normal_job': job, 'passed_before_controls_archive': bool(admission and not errors and science_archive),
            'error_records': errors, 'child': child, 'child_admission': admission,
            'science_archive': None if science_archive is None else science_archive['archive'],
            'wall_seconds': time.monotonic() - started,
            'supervisor_CPU_user_seconds': usage.ru_utime, 'supervisor_CPU_system_seconds': usage.ru_stime,
            'supervisor_RSS_KiB': usage.ru_maxrss, 'limits': LIMITS, 'automatic_retry': False,
            'archives_do_not_duplicate_scientific_tree': True}
        try:
            write_json(control / 'OUTER_PROCESS.json', outer)
        except BaseException as exc:
            errors.append({'stage': 'outer_process_save', **failure(exc)})
        try:
            outer_archive = archive(control, output / 'outer.original.zip', max_bytes=64 << 20)
        except BaseException as exc:
            errors.append({'stage': 'controls_archive_SHA_CRC_EOF', **failure(exc)})
        passed = bool(admission and science_archive and outer_archive and not errors)
        final = {'schema': 'ndu.direct-text.fixed-static15.outer-receipt.v1', 'normal_job': job,
            'passed': passed, 'source_manifest_sha256': args.source_sha256,
            'science_archive': science_archive['archive'] if science_archive else None,
            'science_archive_members': science_archive['members'] if science_archive else None,
            'controls_archive': outer_archive['archive'] if outer_archive else None,
            'controls_archive_members': outer_archive['members'] if outer_archive else None,
            'errors': errors, 'wall_seconds': time.monotonic() - started, 'automatic_retry': False,
            'external_normal_status_and_complete_streams_required': True}
        try:
            write_json(output / 'OUTER_RECEIPT.json', final)
        except BaseException as exc:
            final['passed'] = False
            final['receipt_failure'] = failure(exc)
            passed = False
        print(json.dumps(final, sort_keys=True), flush=True)
        return 0 if passed else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-sha256', required=True)
    parser.add_argument('--publication', required=True)
    parser.add_argument('--publication-sha256', required=True)
    parser.add_argument('--authorization', required=True)
    parser.add_argument('--authorization-sha256', required=True)
    raise SystemExit(main(parser.parse_args()))
