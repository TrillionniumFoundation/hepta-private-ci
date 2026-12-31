"""One supervised frozen qualification; only inspect originals after ECHILD."""
import json
from pathlib import Path
import signal
import sys
import time

import completion_supervisor as supervisor
from actions_io import Failure, inventory
from archive_io import retain_archives
from transport_binding import (CAPS, REQUEST, absolute, arguments, load_binding,
                               resources, source_snapshot, transport_snapshot)
from result_checks import control_put, retain_manifest, validate_completed


def main():
    args = arguments()
    started = int(args.outer_start_ns) / 1_000_000_000
    root = Path(__file__).resolve(strict=True).parent.parent
    actual = root / 'actual'
    if actual.exists() or actual.is_symlink():
        raise FileExistsError('NO_RETRY_EXISTING_ACTUAL')
    actual.mkdir(mode=0o700, exist_ok=False)
    failure = Failure()
    state = {'expired': False}
    run = admission = environment = None
    before = after = transport_before = transport_after = None
    supervision = science_check = manifest_pin = delivery_pin = receipt_pin = None
    scientific_passed = None
    subreaper = quiescent = attempted = False
    created = False
    cleanup, reaped = None, []
    stage = 'preflight'

    def clock():
        elapsed = time.monotonic() - started
        if state['expired'] or elapsed < 0 or elapsed >= CAPS['driver_seconds']:
            state['expired'] = True
            raise TimeoutError('TOTAL_DRIVER_285_SECONDS')

    def alarm(signum, frame):
        state['expired'] = True
        raise TimeoutError('TOTAL_DRIVER_285_SECONDS')

    try:
        clock()
        signal.signal(signal.SIGALRM, alarm)
        signal.setitimer(signal.ITIMER_REAL, started + CAPS['driver_seconds'] - time.monotonic())
        supervisor.become_subreaper()
        subreaper = True
        run, bound_root, admission = load_binding(args)
        if bound_root != root:
            raise ValueError('BOUND_ROOT_CHANGED')
        environment = resources(run)
        before = source_snapshot(root, run, parse=True)
        transport_before = transport_snapshot(root, run, parse=True)
        if time.monotonic() - started >= 15:
            raise TimeoutError('PRELAUNCH_FIFTEEN_SECOND_HEADROOM')
        command = {'schema': 'hepta.completion-supervisor-command.v1',
                   'argv': [run['python_binary']['path'], '-B', '-I',
                            str(root / 'transport' / 'science_child.py'),
                            '--run', str(root / 'RUN_FREEZE_V1.json'),
                            '--run-sha256', args.run_sha256,
                            '--outer-start-ns', args.outer_start_ns],
                   'stdout': str(actual / 'science.stdout.log'),
                   'stderr': str(actual / 'science.stderr.log'),
                   'deadline_seconds': CAPS['supervisor_deadline_seconds']}
        clock()
        stage = 'unique_scientific_tree'
        attempted, created = True, None
        supervision = supervisor.supervise(command)
        if type(supervision.get('scientific_leader_pid')) is int and supervision['scientific_leader_pid'] > 0:
            created = True
        quiescent = supervision.get('complete_tree_quiescent') is True
        code = supervision.get('scientific_exit_code')
        if (not quiescent or type(code) is not int or code != 0
                or supervision.get('scientific_timeout') is not False
                or supervision.get('leader_left_descendants') is not False
                or supervision.get('adopted_descendants') != []
                or supervision.get('error') is not None
                or supervision.get('passed') is not True
                or supervision['scientific_seconds'] > CAPS['tree_seconds']):
            raise RuntimeError('UNIQUE_SCIENTIFIC_TREE_FAILED')
        clock()
    except BaseException as error:
        failure.remember(stage, error)
    finally:
        if subreaper and not quiescent:
            try:
                cleanup = supervisor.terminate_all(reaped,
                    seconds=max(0.001, min(5, started + 295 - time.monotonic())))
                quiescent = cleanup.get('complete') is True
            except BaseException as error:
                failure.remember('mandatory_owned_cleanup', error)

    if quiescent:
        try:
            if before is not None:
                after = source_snapshot(root, run)
                transport_after = transport_snapshot(root, run)
                load_binding(args)
                if before != after or transport_before != transport_after:
                    raise ValueError('SOURCE_OR_TRANSPORT_CHANGED')
            if failure.primary is None:
                clock()
                science_check = validate_completed(actual / 'science', run,
                    supervision['scientific_exit_code'], supervision['scientific_leader_pid'])
                scientific_passed = science_check['scientific_passed']
                clock()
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
                expected |= {'science.stdout.log', 'science.stderr.log', 'CHILD_GATE.json'}
                if {row['path'] for row in rows} != expected or len(rows) != 156:
                    raise ValueError('EXACT_156_PRE_RECEIPT_FILES')
            record = {'schema': 'hepta.f64-residual32.run-receipt.v1', 'request_id': REQUEST,
                      'execution_route': 'hepta_rog_bounded', 'admission': admission,
                      'environment': environment, 'scientific_launch_attempted': attempted,
                      'scientific_process_created': created,
                      'scientific_calls_known_only_from_original_qualification': True,
                      'supervision': supervision, 'complete_tree_quiescent': quiescent,
                      'fallback_cleanup': cleanup, 'fallback_reaped': reaped,
                      'source_before': before, 'source_after': after,
                      'transport_before': transport_before, 'transport_after': transport_after,
                      'science_checks': science_check, 'files_before_receipt': rows,
                      'bytes_before_receipt': total, 'elapsed_before_receipt': time.monotonic() - started,
                      'retention_validation_completed': failure.primary is None and science_check is not None,
                      'scientific_passed': scientific_passed,
                      'passed_before_final_exit': failure.primary is None and scientific_passed is True,
                      'final_zero_exit_and_full_artifact_readback_required': True,
                      'aggregate_cgroup_memory_verified': False, 'aggregate_cgroup_memory_bytes': None,
                      'automatic_retries': 0, 'old_unknown_requests_touched': False,
                      'logical_work_is_not_host_or_physical_cost': True, **failure.record()}
            receipt_pin = control_put(actual, 'RUN_RECEIPT.json', record)
        except BaseException as error:
            failure.remember('run_receipt_retention', error)
        if failure.primary is not None:
            try:
                control_put(actual, 'OUTER_FAILURE.json', {
                    'schema': 'hepta.f64-residual32.outer-failure.v1', 'passed': False,
                    'complete_tree_quiescent': True, 'scientific_process_created': created,
                    'original_outputs_unchanged': True, 'automatic_retries': 0, **failure.record()})
            except BaseException as error:
                failure.remember('failure_retention', error)
        try:
            manifest_pin = retain_manifest(actual, failure, scientific_passed,
                                          quiescent, started, time.monotonic() - started)
            if failure.primary is None:
                rows, _ = inventory(actual)
                if len(rows) != 158:
                    raise ValueError('EXACT_NORMAL_158_ACTUAL_FILES')
                clock()
        except BaseException as error:
            failure.remember('inclusive_manifest_retention', error)
        try:
            delivery_pin = retain_archives(root, root.parent, failure,
                scientific_passed, quiescent, started, time.monotonic() - started)
            if failure.primary is None:
                clock()
        except BaseException as error:
            failure.remember('complete_original_archive_retention', error)
    try:
        message = {'schema': 'hepta.f64-residual32.transport-stdout.v1', 'request_id': REQUEST,
                   'passed_before_final_exit': failure.primary is None and scientific_passed is True,
                   'scientific_passed': scientific_passed,
                   'complete_tree_quiescent': quiescent, 'scientific_process_created': created,
                   'run_receipt': receipt_pin, 'artifact_manifest': manifest_pin,
                   'delivery': delivery_pin, 'elapsed_seconds': time.monotonic() - started,
                   'final_authoritative_exit_required': True, **failure.record()}
        text = json.dumps(message, sort_keys=True, allow_nan=False)
        if len((text + '\n').encode()) > 65536:
            raise ValueError('HOST_STDOUT_RECORD_CAP')
        print(text, flush=True)
        clock()
    except BaseException as error:
        failure.remember('terminal_stdout_flush', error)
    finally:
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
            clock()
        except BaseException as error:
            failure.remember('terminal_clock_disarm', error)
    # No post-archive result is fabricated. A late error is retained in platform
    # stderr and the nonzero exit overrides all earlier provisional pass records.
    failure.raise_first()
    return 0 if scientific_passed is True else 2
