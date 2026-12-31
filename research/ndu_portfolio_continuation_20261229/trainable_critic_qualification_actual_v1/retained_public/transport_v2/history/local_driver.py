"""One directly supervised joint26 entry; preserve first failure and all originals."""
import json
from pathlib import Path
import signal
import sys
import time

import completion_supervisor as supervisor
from actions_io import Failure, inventory
from local_binding import (absolute, arguments, load_binding, resources,
                           source_snapshot, transport_snapshot)
from result_checks import control_put, retain_manifest, validate_success


def main(started):
    args = arguments()
    run, admission = load_binding(args)
    environment = resources(run)
    source_before = source_snapshot(run, parse=True)
    transport_before = transport_snapshot(run, parse=True)
    actual = absolute(run['actual_root'], exists=False)
    if time.monotonic() - started >= 5:
        raise TimeoutError('INSUFFICIENT_FRESH_LAUNCH_HEADROOM')
    if actual.parent != absolute(run['actual_parent']):
        raise ValueError('ACTUAL_PARENT')
    actual.mkdir(mode=0o700, exist_ok=False)
    failure = Failure()
    state = {'expired': False}
    subreaper = quiescent = launch_attempted = False
    created = False
    supervision = science_check = source_after = transport_after = None
    fallback_cleanup = None
    fallback_reaped = []
    receipt_pin = manifest_pin = None
    stage = 'prelaunch'

    def check_clock():
        if state['expired'] or time.monotonic() - started >= 82:
            state['expired'] = True
            raise TimeoutError('LOCAL_NORMAL_RETENTION_82_SECONDS')

    def alarm(signum, frame):
        state['expired'] = True
        raise TimeoutError('LOCAL_NORMAL_RETENTION_82_SECONDS')

    try:
        signal.signal(signal.SIGALRM, alarm)
        signal.setitimer(signal.ITIMER_REAL, max(0.000001, started + 82 - time.monotonic()))
        supervisor.become_subreaper()
        subreaper = True
        command = {'schema': 'hepta.completion-supervisor-command.v1',
                   'argv': [sys.executable, '-I', '-B', str(absolute(run['source_root']) / 'RUN_QUALIFICATION.py'),
                            '--source-root', run['source_root'],
                            '--source-freeze', str(absolute(run['source_root']) / 'SOURCE_FREEZE_V1.json'),
                            '--source-freeze-sha256', run['science_freeze']['sha256'],
                            '--output', str(actual / 'science')],
                   'stdout': str(actual / 'science.stdout.log'),
                   'stderr': str(actual / 'science.stderr.log'), 'deadline_seconds': 55}
        if command['argv'] != run['science_argv']:
            raise ValueError('EXACT_SCIENCE_ARGV')
        check_clock()
        stage = 'science_supervision'
        launch_attempted, created = True, None
        supervision = supervisor.supervise(command)
        if (type(supervision.get('scientific_leader_pid')) is int
                and supervision['scientific_leader_pid'] > 0):
            created = True
        quiescent = supervision.get('complete_tree_quiescent') is True
        if (supervision.get('passed') is not True or not quiescent
                or supervision.get('scientific_exit_code') != 0
                or supervision['scientific_seconds'] > 60):
            raise RuntimeError('UNIQUE_SCIENTIFIC_TREE_FAILED')
        check_clock()
    except BaseException as error:
        failure.remember(stage, error)
    finally:
        if subreaper and not quiescent:
            try:
                fallback_cleanup = supervisor.terminate_all(fallback_reaped,
                    seconds=max(0.001, min(3, started + 88 - time.monotonic())))
                quiescent = fallback_cleanup.get('complete') is True
            except BaseException as error:
                failure.remember('mandatory_owned_cleanup', error)

    if quiescent:
        try:
            source_after = source_snapshot(run)
            transport_after = transport_snapshot(run)
            load_binding(args)
            if source_before != source_after or transport_before != transport_after:
                raise ValueError('SOURCE_OR_TRANSPORT_CHANGED')
            if failure.primary is None:
                check_clock()
                science_check = validate_success(actual / 'science', run)
                check_clock()
        except BaseException as error:
            failure.remember('post_ECHILD_original_validation', error)
    else:
        try:
            raise RuntimeError('ECHILD_REQUIRED_NO_ARTIFACT_COLLECTION')
        except BaseException as error:
            failure.remember('retention_gate', error)

    if quiescent:
        try:
            rows, total = inventory(actual)
            if failure.primary is None:
                expected = {'science/' + name for name in run['normal_science_paths']}
                expected |= {'science.stdout.log', 'science.stderr.log'}
                if {r['path'] for r in rows} != expected or len(rows) != 112:
                    raise ValueError('EXACT_112_PRE_RECEIPT_FILES')
            record = {'schema': 'hepta.joint26.local-run-receipt.v1', 'request_id': run['request_id'],
                      'admission': admission, 'environment': environment,
                      'scientific_launch_attempted': launch_attempted,
                      'scientific_process_created': created,
                      'scientific_calls_known_only_from_original_qualification': True,
                      'supervision': supervision, 'complete_tree_quiescent': quiescent,
                      'fallback_cleanup': fallback_cleanup, 'fallback_reaped': fallback_reaped,
                      'source_before': source_before, 'source_after': source_after,
                      'transport_before': transport_before, 'transport_after': transport_after,
                      'science_checks': science_check, 'files_before_receipt': rows,
                      'bytes_before_receipt': total, 'elapsed_before_receipt': time.monotonic() - started,
                      'passed_before_final_exit': failure.primary is None and science_check is not None,
                      'final_zero_exit_and_manifest_readback_required': True,
                      'aggregate_cgroup_memory_verified': False, 'aggregate_cgroup_memory_bytes': None,
                      'actions_activated': False, 'old_unknown_requests_touched': False,
                      'automatic_retries': 0, **failure.record()}
            receipt_pin = control_put(actual, 'RUN_RECEIPT.json', record)
        except BaseException as error:
            failure.remember('run_receipt_retention', error)
        if failure.primary is not None:
            try:
                control_put(actual, 'OUTER_FAILURE.json', {'schema': 'hepta.joint26.local-failure.v1',
                    'complete_tree_quiescent': True, 'scientific_process_created': created,
                    'original_outputs_unchanged': True, 'automatic_retries': 0, **failure.record()})
            except BaseException as error:
                failure.remember('failure_retention', error)
        try:
            manifest_pin = retain_manifest(actual, failure, None if science_check is None else True,
                                          quiescent, started, time.monotonic() - started)
            if failure.primary is None:
                rows, _ = inventory(actual)
                if len(rows) != 114:
                    raise ValueError('EXACT_NORMAL_114_FILES')
                check_clock()
        except BaseException as error:
            failure.remember('inclusive_manifest_retention', error)
    try:
        message = {'request_id': run['request_id'], 'execution_route': 'local_executor',
                   'passed_before_final_exit': failure.primary is None,
                   'complete_tree_quiescent': quiescent, 'scientific_process_created': created,
                   'run_receipt': receipt_pin, 'artifact_manifest': manifest_pin,
                   'elapsed_seconds': time.monotonic() - started, **failure.record()}
        text = json.dumps(message, sort_keys=True, allow_nan=False)
        if len((text + '\n').encode()) > 65536:
            raise ValueError('HOST_STDOUT_RECORD_CAP')
        print(text, flush=True)
        check_clock()
    except BaseException as error:
        failure.remember('terminal_stdout_flush', error)
    finally:
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
            check_clock()
        except BaseException as error:
            failure.remember('terminal_clock_disarm', error)
    if failure.primary is not None and quiescent:
        try:
            if not (actual / 'OUTER_FAILURE.json').exists():
                control_put(actual, 'OUTER_FAILURE.json', {'schema': 'hepta.joint26.local-late-failure.v1',
                    'earlier_pass_or_manifest_does_not_override_nonzero_exit': True,
                    'complete_tree_quiescent': True, 'automatic_retries': 0, **failure.record()})
        except BaseException as error:
            failure.remember('late_failure_retention', error)
    failure.raise_first()
    return 0
