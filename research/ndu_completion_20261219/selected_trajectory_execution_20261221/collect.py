"""Record a real stage-wrapper Popen.wait, then issue the downstream exit receipt."""
import datetime
import errno
import json
import os
import subprocess
import sys
import time
import traceback
from io_common import (HERE, SCIENCE, arguments, dump, identity, new_output, options,
                       require, seal, snapshot, verify_manifest)


def main():
    args = options()
    new_output(args)
    started, process, code = time.monotonic(), None, 1
    record = dict(schema='hepta.selected-trajectory-training.collector.v1', mode=args.mode,
        scientific_publication=args.publication, execution_publication=args.execution_publication,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), automatic_retry=False,
        collector_tool_reply_is_external_and_not_fabricated_here=True)
    stage_root = args.output/'stage'
    try:
        record['identity_before'] = snapshot(args)
        from ownership import Owner, TERMINAL, WAIT, info_dict, namespace_identity
        record['owner_preparation_events'] = []
        preparer = Owner(record['owner_preparation_events'].append)
        preparer.prepare()  # Also proves this collector is the sole default-SIGCHLD waiter.
        command = [sys.executable, '-B', str(HERE/'stage.py'), *arguments(args, stage_root, True)]
        record['command'] = command
        record['launched_wrapper_identity'] = identity(HERE/'stage.py')
        dump(args.output/'START.json', record)
        with (args.output/'stdout.log').open('xb') as stdout, (args.output/'stderr.log').open('xb') as stderr:
            process = subprocess.Popen(command, stdout=stdout, stderr=stderr, start_new_session=True)
            record['pid_from_popen'] = process.pid
            require(namespace_identity() == preparer.namespace, 'Collector namespace changed')
            observed = os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOWAIT)
            require(observed is not None and observed.si_pid == process.pid and observed.si_code in TERMINAL,
                    'No authoritative terminal observation for the owned wrapper')
            record['unreaped_wrapper_terminal'] = info_dict(observed)
            record['actual_wrapper_exit_code'] = process.wait()
            expected_exit = observed.si_status if observed.si_code == os.CLD_EXITED else -observed.si_status
            require(record['actual_wrapper_exit_code'] == expected_exit, 'Popen.wait differs from unreaped terminal')
        try:
            left = os.waitid(os.P_ALL, 0, WAIT)
        except ChildProcessError as error:
            require(error.errno == errno.ECHILD, 'Unexpected collector child error')
            record['collector_final_waitid'] = 'ECHILD'
        else:
            record['collector_unclosed_child'] = info_dict(left)
            raise RuntimeError('Collector still has live or unreaped adopted children')
        dump(args.output/'WRAPPER_WAIT.json', dict(pid_from_popen=process.pid,
            actual_exit_code=record['actual_wrapper_exit_code'], source='subprocess.Popen.wait return',
            observed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            command=command, wrapper_identity=record['launched_wrapper_identity']))
        require(record['actual_wrapper_exit_code'] == 0, 'Owned wrapper did not actually exit zero')
        stage_manifest = verify_manifest(stage_root)
        stage = json.loads((stage_root/'RESULT.json').read_bytes())
        require(stage['schema'] == 'hepta.selected-trajectory-training.stage-outer.v1'
            and stage['mode'] == args.mode and stage['passed'] is True and stage['exit_code'] == 0
            and stage['driver_exit_code'] == 0 and stage['timed_out'] is False and stage['output_complete'] is True
            and stage['descendant_cleanup']['complete'] is True and stage['descendant_cleanup']['observed'] == []
            and stage['descendant_cleanup']['final_waitid'] == 'ECHILD'
            and stage['identity_before'] == stage['identity_after'] == record['identity_before'], 'Stage closure failed')
        inner_manifest = verify_manifest(stage_root/args.mode)
        require(inner_manifest == stage['scientific_manifest'], 'Different scientific output manifest')
        record['stage_manifest'], record['scientific_manifest'] = stage_manifest, inner_manifest
        record['identity_after'] = snapshot(args)
        require(record['identity_before'] == record['identity_after'], 'Dependencies changed before exit receipt')
        receipt = dict(schema=f'hepta.selected-trajectory-training.{args.mode}-exit.v1',
            actual_exit_code=record['actual_wrapper_exit_code'], actual_exit_scope='owned stage wrapper; collector Popen.wait',
            scientific_driver_exit_code=stage['driver_exit_code'], terminal_state='succeeded', timed_out=False,
            output_complete=True, output_durable=True, exit_confirmed=True,
            source_freeze_sha256=args.freeze_sha256, publication=args.publication,
            driver_identity=stage['driver_identity'], scientific_manifest_sha256=inner_manifest['sha256'],
            wrapper_manifest_sha256=stage_manifest['sha256'], execution_publication=args.execution_publication,
            execution_freeze_sha256=args.execution_freeze_sha256)
        receipt[args.mode+'_manifest_sha256'] = inner_manifest['sha256']
        dump(args.output/(args.mode.upper()+'_EXIT.json'), receipt)
        record['receipt_identity'] = identity(args.output/(args.mode.upper()+'_EXIT.json'))
        code = 0
    except BaseException:
        record['failure'] = traceback.format_exc()
        print(record['failure'], flush=True)
    # If a local recording/interruption failure occurred, wait on the same child.
    # Never launch a replacement or signal a PID inferred from procfs.
    if process is not None and process.returncode is None:
        try:
            record['failure_wait_return'] = process.wait()
        except BaseException:
            record['failure_wait_exception'] = traceback.format_exc()
    try:
        record['final_identity'] = snapshot(args)
        require(record['final_identity'] == record['identity_before'], 'Final dependency identity changed')
    except BaseException:
        code = 1
        record['final_identity_failure'] = traceback.format_exc()
    record['streams'] = {name: identity(args.output/(name+'.log')) for name in ('stdout', 'stderr')
                         if (args.output/(name+'.log')).is_file()}
    record.update(passed=code == 0, exit_code=code, elapsed_before_final_seal=time.monotonic()-started,
        ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        own_collector_exit_requires_external_tool_observation=True)
    dump(args.output/'RESULT.json', record)
    seal(args.output)
    print(json.dumps(dict(mode=args.mode, passed=code == 0, exit_code=code,
                         actual_wrapper_exit_code=record.get('actual_wrapper_exit_code'))), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
