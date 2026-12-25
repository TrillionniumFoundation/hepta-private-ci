"""Observe one fixed six-fit paired training; retain real wait and cleanup evidence."""
import datetime
import json
import os
from pathlib import Path
import time
import traceback
from contract import (HERE, SCIENCE, WAIT_SECONDS, bootstrap, command, identity,
                      new_output, options, require, snapshot)


def validate_inner(args, inner, before, modules):
    result = json.loads((inner/'RESULT.json').read_bytes())
    plan = modules['gate'].PLAN
    require(result['schema'] == 'hepta.factorized-paired-training.result.v1'
        and result['passed'] is True and result['exit_code'] == 0 and result['publication'] == args.publication
        and result['source_freeze_sha256'] == args.freeze_sha256 and result['plan'] == plan
        and result['identity_before'] == result['identity_after'] == before['science']
        and result['completed'] == result['attempted'] == plan['sequence'] and result['not_started'] == []
        and result['final_import_origins'] == result['import_origins'], 'Different or incomplete six-fit execution')
    totals = result['totals']
    require(result['completed_optimizer_updates'] == totals['completed_updates'] == totals['optimizer_calls_returned'] == 3600
        and totals['diagnostic_passes'] == 12 and totals['diagnostic_batches'] == 204
        and totals['training_forward_macs'] == 92167372800 and totals['diagnostic_forward_macs'] == 5174813952
        and result['backward_macs'] is None and result['categorical_draws'] == 0
        and result['no_validation_or_test_opened'] is True and result['automatic_retry'] is False,
        'Changed update, diagnostic, data or actual forward budget')
    require(set(result['runs']) == {str(s)+'_'+i for s, i in plan['sequence']}, 'Wrong six-fit inventory')
    for seed, implementation in plan['sequence']:
        key = str(seed)+'_'+implementation; entry = result['runs'][key]; folder = inner/key
        info = json.loads((folder/'RESULT.json').read_bytes())
        require(entry['info'] == info and entry['result'] == identity(folder/'RESULT.json')
            and entry['manifest'] == modules['io'].verify_manifest(folder)
            and info['passed'] is True and info['seed'] == seed and info['implementation'] == implementation
            and info['completed_updates'] == info['optimizer_calls_returned'] == 600
            and info['trajectory']['parameter_rows'] == 601 and info['trajectory']['gradient_rows'] == 600
            and info['buffers_unchanged'] is True and info['backward_macs'] is None, 'A fixed fit did not close')
    comparison = result['paired_comparison']
    require(comparison['tensor_parameter_rows'] == 32454 and comparison['tensor_gradient_rows'] == 32400
        and comparison['model_calls'] == 0 and comparison['significance_claimed'] is False
        and set(comparison['seeds']) == {'1103', '2207', '3301'}
        and comparison['result'] == identity(inner/'paired_comparison/RESULT.json'), 'Missing full saved trajectory comparison')
    saved = json.loads((inner/'paired_comparison/RESULT.json').read_bytes())
    require(saved['seeds'] == comparison['seeds'] and saved['pair_count'] == 3
        and saved['parameter_equivalence_tolerance'] is None and saved['significance_claimed'] is False,
        'Paired comparison scope changed')
    # Finite parameter drift and diagnostic-band exceedances are outcomes, not execution failures.
    return modules['io'].verify_manifest(inner)


def main():
    started = time.monotonic()
    args = options()
    modules, before = bootstrap(args)
    io = modules['io']
    dump, seal, sync_tree = io.dump, io.seal, io.sync_tree
    new_output(args)
    failed, owner = False, None
    inner, driver = args.output/'training', SCIENCE/'train.py'
    record = dict(schema='hepta.factorized-paired-training.execution.v1', mode='training',
        scientific_publication=args.publication, execution_publication=args.execution_publication,
        wait_seconds=WAIT_SECONDS, leader_reap_grace_seconds=5, adopted_wait_grace_seconds=5,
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
        record['identity_before'] = snapshot(args, modules)
        require(record['identity_before'] == before, 'Identity changed after bootstrap')
        require(Path(__file__).resolve() == HERE/'collect.py', 'Wrong actual collector entry')
        record['driver_identity'] = identity(driver)
        require(record['driver_identity'] == record['identity_before']['science']['sources']['train.py'],
                'Launched driver differs from the frozen source')
        Owner = modules['owner'].Owner
        owner = Owner(emit)
        owner.prepare()
        require(not journal_failures, 'Event journal failed before leader creation')
        record['command'] = command(args, inner)
        dump(args.output/'START.json', record)
        with (args.output/'stdout.log').open('xb') as stdout, (args.output/'stderr.log').open('xb') as stderr:
            owner.launch(record['command'], stdout, stderr)
            require(not journal_failures, 'Event journal failed after leader creation')
            record['timed_out'] = owner.wait_leader(WAIT_SECONDS)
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
        record['identity_after'] = snapshot(args, modules)
        require(record['identity_after'] == record['identity_before'], 'Sources or launch arguments changed')
        if not failed:
            record['scientific_manifest'] = validate_inner(args, inner, record['identity_before'], modules)
            require(sync_tree(inner) == record['scientific_manifest'], 'Scientific manifest changed during fsync')
            dump(args.output/'DRIVER_WAIT.json', dict(actual_exit_code=record['driver_exit_code'],
                source='ownership.Owner.reap_leader -> subprocess.Popen.wait return',
                pid_from_popen=owner.process.pid, command=record['command'], driver_identity=record['driver_identity'],
                observed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
            record['final_identity'] = snapshot(args, modules)
            require(record['final_identity'] == record['identity_before'], 'Final source identity changed')
            receipt = dict(schema='hepta.factorized-paired-training.exit.v1',
                actual_exit_code=record['driver_exit_code'], terminal_state='succeeded', timed_out=False,
                actual_exit_scope='owned scientific driver; collector Popen.wait',
                output_complete=True, output_durable=True, exit_confirmed=True,
                actual_wait=identity(args.output/'DRIVER_WAIT.json'),
                source_freeze_sha256=args.freeze_sha256, source_publication=args.publication,
                execution_freeze_sha256=args.execution_freeze_sha256,
                execution_publication=args.execution_publication,
                outer_actual_exit_requires_external_observation=True)
            receipt['training_manifest_sha256'] = record['scientific_manifest']['sha256']
            receipt['training_result_sha256'] = identity(inner/'RESULT.json')['sha256']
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
    print(json.dumps(dict(mode='training', passed=not failed, exit_code=int(failed),
        driver_exit_code=record.get('driver_exit_code'), output_complete=record['output_complete'])), flush=True)
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
