"""Run one fixed evaluation driver, observe its real exit, then publish a receipt."""
import datetime
import json
import os
import sys
import time
import traceback
from io_common import (HERE, SCIENCE, WAITS, business_arguments, command, dump, identity,
                       new_output, options, require, seal, snapshot, sync_tree, verify_manifest)


def validate_inner(args, inner, before):
    result = json.loads((inner/'RESULT.json').read_bytes())
    frozen = json.loads((SCIENCE/'SOURCE_FREEZE.json').read_bytes())
    expected = [str(seed)+'_'+policy for seed in frozen['plan']['seeds'] for policy in frozen['plan']['policies']]
    require(result['schema'] == 'hepta.selected-trajectory-evaluation.'+args.mode+'.v1'
            and result['passed'] is True and result['exit_code'] == 0
            and result['publication'] == args.publication and result['source_freeze_sha256'] == args.freeze_sha256
            and result['plan'] == frozen['plan'] and result['completed'] == expected
            and result['source_before'] == result['source_after']
            and all(result['source_before'][n] == v for n, v in before['science'].items()),
            'Scientific result identity or completeness failed')
    if args.mode == 'export':
        require(result['targets_opened'] is False and result['test_or_external_opened'] is False
                and result['training_artifacts_unchanged'] is True
                and len(result['policies']) == 9
                and sum(v['actual_paths'] for v in result['policies'].values()) == 3231
                and sum(len(v['law_batches']) for v in result['policies'].values()) == 54,
                'Incomplete target-blind output inventory')
    else:
        require(result['model_executed'] is False and result['training_performed'] is False
                and result['target_gate_preceded_by_complete_export'] is True
                and result['export_unchanged'] is True and result['retained_scores_unchanged'] is True
                and result['law_batches_scored'] == 54 and result['actual_paths_scored'] == 3231
                and result['per_input_groups'] == 27 and result['tables']['paired_rows'] == 216,
                'Incomplete fixed scoring inventory')
    return verify_manifest(inner)


def main():
    args = options()
    business = business_arguments(args)
    new_output(args, business)
    started, failed, owner = time.monotonic(), False, None
    inner, driver = args.output/args.mode, SCIENCE/(args.mode+'.py')
    record = dict(schema='hepta.selected-trajectory-evaluation.execution.v1', mode=args.mode,
        scientific_publication=args.publication, execution_publication=args.execution_publication,
        wait_seconds=WAITS[args.mode], leader_reap_grace_seconds=5, adopted_wait_grace_seconds=5,
        all_timeout_descendants_termination_guaranteed=False, automatic_retry=False,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    journal = (args.output/'events.jsonl').open('x', encoding='utf-8')

    journal_events, journal_failures = [], []

    def emit(event):
        # Logging I/O must never interrupt an already-owned child's cleanup.
        try:
            row = dict(elapsed_seconds=time.monotonic()-started, **event)
            journal_events.append(row)
            journal.write(json.dumps(row, sort_keys=True)+'\n')
            journal.flush()
            os.fsync(journal.fileno())
        except Exception:
            journal_failures.append(dict(event=event.get('event'), failure=traceback.format_exc()))

    try:
        record['identity_before'] = snapshot(args)
        require(identity(args.arguments) == record['identity_before']['arguments'], 'Arguments changed before launch')
        record['driver_identity'] = identity(driver)
        require(record['driver_identity'] == record['identity_before']['science'][args.mode+'.py'],
                'Launched driver differs from the frozen source')
        from ownership import Owner
        import ownership
        require(os.path.realpath(ownership.__file__) == str(HERE/'ownership.py'), 'Wrong Owner import')
        owner = Owner(emit)
        owner.prepare()
        require(not journal_failures, 'Event journal failed before leader creation')
        record['command'] = command(args, inner, business)
        dump(args.output/'START.json', record)
        with (args.output/'stdout.log').open('xb') as stdout, (args.output/'stderr.log').open('xb') as stderr:
            owner.launch(record['command'], stdout, stderr)
            require(not journal_failures, 'Event journal failed after leader creation')
            record['timed_out'] = owner.wait_leader(WAITS[args.mode])
    except BaseException:
        failed = True
        record['failure'] = traceback.format_exc()
        emit(dict(event='execution_failure', failure=record['failure']))
    if owner is not None and owner.process is not None:
        for name, action in (('group_termination', owner.terminate_group_once),
                             ('driver_exit_code', owner.reap_leader), ('descendant_cleanup', owner.drain_adopted)):
            try:
                record[name] = action()
            except BaseException:
                failed = True
                record[name+'_failure'] = traceback.format_exc()
                emit(dict(event=name+'_failure', failure=record[name+'_failure']))
        cleanup = record.get('descendant_cleanup', {})
        record['output_complete'] = owner.reaped and cleanup.get('complete') is True and cleanup.get('observed') == []
        failed |= record.get('driver_exit_code') != 0 or record.get('timed_out') is not False or not record['output_complete']
    else:
        failed, record['output_complete'] = True, False
        record['no_new_leader_created'] = True
    # No subprocess or scientific import occurs after the final ECHILD observation.
    failed |= bool(journal_failures)
    receipt = None
    try:
        record['identity_after'] = snapshot(args)
        require(record['identity_after'] == record['identity_before'], 'Sources or launch arguments changed')
        if not failed:
            record['scientific_manifest'] = validate_inner(args, inner, record['identity_before'])
            require(sync_tree(inner) == record['scientific_manifest'], 'Scientific manifest changed during fsync')
            dump(args.output/'DRIVER_WAIT.json', dict(actual_exit_code=record['driver_exit_code'],
                source='ownership.Owner.reap_leader -> subprocess.Popen.wait return',
                pid_from_popen=owner.process.pid, command=record['command'], driver_identity=record['driver_identity'],
                observed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
            record['final_identity'] = snapshot(args)
            require(record['final_identity'] == record['identity_before'], 'Final source identity changed')
            receipt = dict(schema='hepta.selected-trajectory-evaluation.'+args.mode+'-exit.v1',
                actual_exit_code=record['driver_exit_code'], terminal_state='succeeded', timed_out=False,
                actual_exit_scope='owned scientific driver; collector Popen.wait',
                output_complete=True, output_durable=True, exit_confirmed=True,
                actual_wait=identity(args.output/'DRIVER_WAIT.json'),
                source_freeze_sha256=args.freeze_sha256, source_publication=args.publication,
                execution_freeze_sha256=args.execution_freeze_sha256,
                execution_publication=args.execution_publication,
                outer_actual_exit_requires_external_observation=True)
            receipt[args.mode+'_manifest_sha256'] = record['scientific_manifest']['sha256']
            receipt[args.mode+'_result_sha256'] = identity(inner/'RESULT.json')['sha256']
    except BaseException:
        failed = True
        record['closure_failure'] = traceback.format_exc()
    record['streams'] = {name: identity(args.output/(name+'.log')) for name in ('stdout', 'stderr')
                         if (args.output/(name+'.log')).is_file()}
    emit(dict(event='execution_close_attempt', provisional_passed=not failed,
              driver_exit_code=record.get('driver_exit_code'), output_complete=record['output_complete'],
              finality_requires_result_and_actual_outer_exit=True))
    try:
        journal.close()
    except Exception:
        journal_failures.append(dict(event='journal_close', failure=traceback.format_exc()))
    failed |= bool(journal_failures)
    record.update(journal_complete=not journal_failures, journal_failures=journal_failures,
                  events_retained_in_memory=journal_events)
    if not failed:
        try:
            require(receipt is not None, 'Missing closed scientific-driver receipt')
            dump(args.output/'EXIT_RECEIPT.json', receipt)
            record['receipt_identity'] = identity(args.output/'EXIT_RECEIPT.json')
        except BaseException:
            failed = True
            record['receipt_failure'] = traceback.format_exc()
    record.update(passed=not failed, exit_code=int(failed), cleanup_incomplete=not record['output_complete'],
        elapsed_before_final_seal=time.monotonic()-started, ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        outer_os_exit_not_yet_observed=True)
    dump(args.output/'RESULT.json', record)
    seal(args.output)
    print(json.dumps(dict(mode=args.mode, passed=not failed, exit_code=int(failed),
        driver_exit_code=record.get('driver_exit_code'), output_complete=record['output_complete'])), flush=True)
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
