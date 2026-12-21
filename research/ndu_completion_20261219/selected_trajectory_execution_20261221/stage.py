"""Own exactly one scientific process; do not import the scientific Python sources."""
import datetime
import json
import os
import sys
import time
import traceback
from io_common import (HERE, SCIENCE, WAITS, arguments, dump, identity, new_output,
                       options, require, seal, snapshot, verify_manifest)


def validate_inner(args, directory, before):
    result = json.loads((directory/'RESULT.json').read_bytes())
    expected = json.loads((SCIENCE/'SOURCE_FREEZE.json').read_bytes())
    require(result['schema'] == f'hepta.selected-trajectory-training.{args.mode}.v1'
            and result['passed'] is True and result['exit_code'] == 0 and result['plan'] == expected['plan']
            and result['identity_before'] == result['identity_after'] == before['science']
            and result['publication'] == args.publication
            and result['evaluation_inputs_read'] is False and result['evaluation_targets_read'] is False,
            'Incomplete scientific result')
    if args.mode == 'qualification':
        require(result['completed_seeds'] == [1103, 2207, 3301] and result['optimizer_updates'] == 0
            and result['forced_paths'] == 1920 and result['sampled_pi_paths'] == 12 and result['greedy_paths'] == 6
            and result['finite_difference_comparisons'] == 216, 'Incomplete qualification scope')
    else:
        sequence = [[seed, arm] for seed in (1103, 2207, 3301)
                    for arm in ('path_zero', 'path_loo', 'event_bound_loo')]
        require(result['completed'] == sequence and result['totals']['closed_updates'] == 5400
            and result['totals']['completed_pi_paths'] == 691200
            and result['totals']['backward_returned'] == result['totals']['optimizer_returned'] == 5400
            and result['returned_full_training_diagnostics'] == 12, 'Incomplete training scope')
    return verify_manifest(directory)


def main():
    args = options()
    new_output(args)
    started, failed, owner = time.monotonic(), False, None
    driver_name = 'qualify.py' if args.mode == 'qualification' else 'train.py'
    driver, inner = SCIENCE/driver_name, args.output/args.mode
    record = dict(schema='hepta.selected-trajectory-training.stage-outer.v1', mode=args.mode,
        scientific_publication=args.publication, execution_publication=args.execution_publication,
        wait_seconds=WAITS[args.mode], leader_reap_grace_seconds=5, adopted_wait_grace_seconds=5,
        all_timeout_descendants_termination_guaranteed=False, automatic_retry=False,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    journal = (args.output/'events.jsonl').open('x', encoding='utf-8')

    def emit(event):
        journal.write(json.dumps(dict(elapsed_seconds=time.monotonic()-started, **event), sort_keys=True)+'\n')
        journal.flush()
        os.fsync(journal.fileno())

    try:
        record['identity_before'] = snapshot(args)
        record['driver_identity'] = identity(driver)
        require(record['driver_identity'] == record['identity_before']['science']['sources'][driver_name],
                'Actual driver is not the frozen source')
        from ownership import Owner
        import ownership
        require(ownership.__file__ is not None and os.path.realpath(ownership.__file__) == str(HERE/'ownership.py'),
                'Owner module origin')
        owner = Owner(emit)
        owner.prepare()
        command = [sys.executable, '-B', str(driver), *arguments(args, inner, False)]
        record['command'] = command
        dump(args.output/'START.json', record)
        with (args.output/'stdout.log').open('xb') as stdout, (args.output/'stderr.log').open('xb') as stderr:
            owner.launch(command, stdout, stderr)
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
    # No subprocess or scientific import is permitted after the final ECHILD observation.
    try:
        record['identity_after'] = snapshot(args)
        require(record['identity_after'] == record['identity_before'], 'Dependency changed during owned execution')
        if not failed:
            record['scientific_manifest'] = validate_inner(args, inner, record['identity_before'])
    except BaseException:
        failed = True
        record['closure_failure'] = traceback.format_exc()
    record['streams'] = {name: identity(args.output/(name+'.log')) for name in ('stdout', 'stderr')
                         if (args.output/(name+'.log')).is_file()}
    record.update(passed=not failed, exit_code=int(failed), cleanup_incomplete=not record['output_complete'],
        elapsed_before_final_seal=time.monotonic()-started, ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        outer_os_exit_not_yet_observed=True)
    emit(dict(event='stage_final', passed=not failed, driver_exit_code=record.get('driver_exit_code'),
              output_complete=record['output_complete']))
    journal.close()
    dump(args.output/'RESULT.json', record)
    seal(args.output)
    print(json.dumps(dict(mode=args.mode, passed=not failed, exit_code=int(failed),
        driver_exit_code=record.get('driver_exit_code'), output_complete=record['output_complete'])), flush=True)
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
