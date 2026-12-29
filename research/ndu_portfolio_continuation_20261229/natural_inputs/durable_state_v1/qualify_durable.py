"""Crash and concurrency qualification of opaque state persistence, without Torch."""
import argparse
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

from .budget_types import digest_json
from .durable_owner import DurableOwner, MAX_BLOB
from .qualification_helpers import (ACTIONS, EMISSION, LIMIT, STATE0, STATE1, STEP,
    binding, child, denied, fixture, race, run_child, sha, write)
from .shared_budget import BudgetOwner


def execute(output, source_freeze, expected_freeze):
    began = time.perf_counter()
    freeze_raw = source_freeze.read_bytes()
    if sha(freeze_raw) != expected_freeze:
        raise ValueError('immutable source freeze identity')
    freeze = json.loads(freeze_raw)
    root = Path(__file__).parent
    source_before = {name: sha((root/name).read_bytes()) for name in freeze['files']}
    if source_before != {name: record['sha256'] for name, record in freeze['files'].items()}:
        raise ValueError('frozen source bytes changed')
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    private = output/'private_state_fixtures'
    private.mkdir(mode=0o700)
    rows = []

    def record(name, **details):
        if time.perf_counter()-began > 50:
            raise TimeoutError('qualification science deadline')
        row = dict(name=name, passed=True, **details)
        rows.append(row)
        with (output/'CASES.partial.jsonl').open('a') as handle:
            handle.write(json.dumps(row, sort_keys=True, allow_nan=False)+'\n')

    owner, frontier = fixture(private/'normal')
    ticket = owner.admit(frontier, 'one', 'advance', STEP)
    committed = owner.complete_state(ticket, sha(STATE1), STATE1, EMISSION)
    before_restore = owner.inspect('run')
    restored = owner.restore_state('run', 'process', binding())
    assert restored['payload'] == STATE1 and restored['frontier'].epoch == 1
    assert restored['frontier'].revision == committed.revision
    assert owner.read_committed('run', 'one', binding())['emission'] == EMISSION
    assert owner.inspect('run')['run'] == before_restore['run']
    assert owner.inspect('run')['run']['remaining'] == asdict(LIMIT.subtract(STEP))
    record('atomic_state_and_outbox_restore', storage=owner.storage_receipt('run'),
           frontier=asdict(restored['frontier']), used_operations=1)

    plain_folder = private/'legacy_plain'
    plain_folder.mkdir(mode=0o700)
    plain_owner = BudgetOwner.create(plain_folder/'owner.sqlite')
    negative = dict(
        old_owner=denied(lambda: BudgetOwner(owner.path)),
        old_database=denied(lambda: DurableOwner(plain_owner.path)),
        old_register=denied(lambda: owner.register('run','other',binding(),sha(STATE0),ACTIONS)),
        old_complete=denied(lambda: owner.complete(ticket,sha(STATE1))),
        old_restore=denied(lambda: owner.restore(committed,binding())),
        stale_epoch=denied(lambda: owner.admit(committed,'two','advance',STEP)),
        repeated_ticket=denied(lambda: owner.complete_state(ticket,sha(STATE1),STATE1,EMISSION)),
        wrong_binding=denied(lambda: owner.restore_state('run','process',
            replace(binding(),model_generation=digest_json('different-model')))))
    assert owner.inspect('run')['run'] == before_restore['run']
    record('legacy_and_stale_paths_rejected', rejections=negative)

    cached = owner.read_committed('run', 'one', binding())
    bad_ack = denied(lambda: owner.acknowledge('run','one',binding(),sha(b'wrong')))
    assert owner.acknowledge('run','one',binding(),cached['emission_digest']) is True
    assert owner.acknowledge('run','one',binding(),cached['emission_digest']) is False
    assert owner.read_committed('run','one',binding())['emission'] is None
    assert owner.inspect('run')['run'] == before_restore['run']
    assert owner.storage_receipt('run')['retained_bytes'] == len(STATE1)
    record('idempotent_local_ack_without_refund', rejected_wrong_digest=bad_ack,
           physical_external_delivery_verified=False, storage=owner.storage_receipt('run'))

    owner, frontier = fixture(private/'terminal')
    ticket = owner.admit(frontier,'one','advance',STEP)
    owner.complete_state(ticket,sha(STATE1),STATE1,EMISSION,'stopped')
    assert owner.read_committed('run','one',binding())['emission'] == EMISSION
    reason = denied(lambda: owner.restore_state('run','process',binding()))
    record('terminal_output_remains_readable_without_restart', rejection=reason)

    owner, frontier = fixture(private/'storage_limit', maximum_bytes=len(STATE0)+2)
    ticket = owner.admit(frontier,'one','advance',STEP)
    reason = denied(lambda: owner.complete_state(ticket,sha(STATE1),STATE1,EMISSION))
    snapshot = owner.inspect('run')
    assert snapshot['processes'][0]['status'] == 'pending'
    assert snapshot['processes'][0]['state_digest'] == sha(STATE0)
    assert owner.storage_receipt('run')['retained_bytes'] == len(STATE0)
    denied(lambda: owner.read_committed('run','one',binding()))
    owner.fail_pending(ticket)
    denied(lambda: owner.restore_state('run','process',binding()))
    assert owner.inspect('run')['run']['remaining'] == asdict(LIMIT.subtract(STEP))
    record('storage_failure_rolls_back_completion_but_keeps_reservation', rejection=reason,
           status=owner.inspect('run')['processes'][0]['status'])

    owner, frontier = fixture(private/'operation_limit',maximum_operations=1)
    ticket = owner.admit(frontier,'one','advance',STEP)
    completed = owner.complete_state(ticket,sha(STATE1),STATE1,EMISSION)
    reason = denied(lambda: owner.admit(completed,'two','advance',STEP))
    assert owner.inspect('run')['run']['used_operations'] == 1
    record('shared_operation_limit_preserved', rejection=reason)

    owner, frontier = fixture(private/'invalid_blobs')
    before = owner.inspect('run')
    invalid = [denied(lambda value=value: owner.register_state('run','new',binding(),sha(STATE0),value,ACTIONS))
               for value in (b'', bytearray(STATE0), None, b'x'*(MAX_BLOB+1))]
    assert owner.inspect('run') == before
    record('invalid_or_oversized_blob_precedes_mutation', rejections=invalid)

    owner, frontier = fixture(private/'corrupt_state')
    with owner._transaction() as db:
        db.execute('UPDATE snapshots SET payload=? WHERE run_id=? AND process_id=?',
                   (b'changed', 'run', 'process'))
    reason = denied(lambda: owner.restore_state('run','process',binding()))
    assert owner.inspect('run')['processes'][0]['epoch'] == 0
    record('changed_state_bytes_rejected_before_epoch_update', rejection=reason)

    owner, frontier = fixture(private/'corrupt_outbox')
    ticket = owner.admit(frontier,'one','advance',STEP)
    owner.complete_state(ticket,sha(STATE1),STATE1,EMISSION)
    with owner._transaction() as db:
        db.execute('UPDATE outbox SET emission=? WHERE run_id=? AND operation_id=?',
                   (b'bad', 'run', 'one'))
    reasons = [denied(lambda: owner.read_committed('run','one',binding())),
               denied(lambda: owner.acknowledge('run','one',binding(),sha(EMISSION)))]
    assert owner.inspect('run')['run']['remaining'] == asdict(LIMIT.subtract(STEP))
    record('changed_outbox_bytes_rejected', rejections=reasons)

    owner, frontier = fixture(private/'multiple_committed_steps')
    first = owner.admit(frontier,'one','advance',STEP)
    owner.complete_state(first,sha(STATE1),STATE1,EMISSION)
    second_frontier = owner.restore_state('run','process',binding())['frontier']
    second = owner.admit(second_frontier,'two','advance',STEP)
    state2, emission2 = b'{"phase":2,"counter":2,"rng_word":41}', b'two'
    completed2 = owner.complete_state(second,sha(state2),state2,emission2)
    assert completed2.epoch == 1 and completed2.revision == 2
    assert owner.read_committed('run','one',binding())['emission'] == EMISSION
    assert owner.read_committed('run','two',binding())['emission'] == emission2
    assert owner.storage_receipt('run')['retained_bytes'] == len(state2)+len(EMISSION)+len(emission2)
    owner.acknowledge('run','one',binding(),sha(EMISSION))
    assert owner.read_committed('run','two',binding())['emission'] == emission2
    assert owner.storage_receipt('run')['retained_bytes'] == len(state2)+len(emission2)
    latest = owner.restore_state('run','process',binding())
    assert latest['payload'] == state2 and latest['frontier'].epoch == 2 and latest['frontier'].revision == 2
    assert owner.inspect('run')['run']['remaining'] == asdict(LIMIT.subtract(STEP).subtract(STEP))
    assert owner.inspect('run')['run']['used_operations'] == 2
    record('multiple_revisions_retain_independent_unacknowledged_outputs',
           frontier=asdict(latest['frontier']),storage=owner.storage_receipt('run'),used_operations=2)

    for mode, expected_exit in (('after_admit',43),('before_commit',41),('after_commit',42)):
        folder = private/mode
        owner, frontier = fixture(folder)
        ticket = owner.admit(frontier,'one','advance',STEP)
        write(folder/'ticket.json',asdict(ticket))
        run, receipt = run_child(mode,folder,folder/'ticket.json')
        assert run.returncode == expected_exit and not run.stderr
        reopened = DurableOwner(owner.path)
        snapshot = reopened.inspect('run')
        assert snapshot['run']['remaining'] == asdict(LIMIT.subtract(STEP))
        assert snapshot['run']['used_operations'] == 1
        extra = {}
        if mode == 'after_commit':
            assert snapshot['processes'][0]['status'] == 'active'
            assert snapshot['processes'][0]['state_digest'] == sha(STATE1)
            recovery, recovery_receipt = run_child('recover',folder)
            assert recovery.returncode == 0 and not recovery.stderr
            recovered = json.loads(recovery.stdout)
            assert recovered['payload_digest'] == sha(STATE1)
            assert recovered['emission_digest'] == sha(EMISSION)
            assert recovered['frontier']['epoch'] == 1 and recovered['manual_snapshot_files_read'] == 0
            extra = dict(recovery=recovered,recovery_process=recovery_receipt)
        else:
            assert snapshot['processes'][0]['status'] == 'pending'
            assert snapshot['processes'][0]['state_digest'] == sha(STATE0)
            denied(lambda: reopened.restore_state('run','process',binding()))
            denied(lambda: reopened.read_committed('run','one',binding()))
            assert reopened.storage_receipt('run')['retained_bytes'] == len(STATE0)
        record(mode+'_actual_child_exit', process=receipt, owner=snapshot,
               storage=reopened.storage_receipt('run'), **extra)

    for index in range(4):
        folder = private/f'race_{index}'
        owner, frontier = fixture(folder)
        result = race(folder,owner,frontier)
        snapshot = owner.inspect('run')
        assert snapshot['run']['remaining'] == asdict(LIMIT.subtract(STEP))
        assert snapshot['run']['used_operations'] == 1 and len(snapshot['operations']) == 1
        assert snapshot['operations'][0]['outcome'] == 'succeeded'
        record('concurrent_admission_'+str(index), **result, storage=owner.storage_receipt('run'))

    unchanged = source_before == {name:sha((root/name).read_bytes()) for name in freeze['files']}
    assert unchanged and sha(source_freeze.read_bytes()) == expected_freeze and len(rows) == 17
    result = dict(schema='hepta.durable-state-qualification.v1',passed=True,cases=rows,case_count=len(rows),
        source_freeze_sha256=expected_freeze,source_bytes_unchanged=unchanged,
        crash_children=3,fresh_recovery_children=1,concurrent_children=8,concurrent_rounds=4,
        actual_neural_model_calls=0,training_steps=0,opaque_state_fixture_only=True,
        actual_power_failure_tested=False,external_delivery_acknowledgement_tested=False,
        private_sqlite_and_state_files_excluded_from_publication=True,
        elapsed_seconds=time.perf_counter()-began,
        environment=dict(python=sys.version,affinity=sorted(os.sched_getaffinity(0)),
            rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
            max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
    write(output/'QUALIFICATION.json',result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--source-freeze',type=Path)
    parser.add_argument('--freeze-sha256')
    parser.add_argument('--child',choices=('after_admit','before_commit','after_commit','recover'))
    parser.add_argument('--database')
    parser.add_argument('--ticket')
    args = parser.parse_args()
    if args.child:
        return child(args.child,args.database,args.ticket)
    if args.output is None or args.source_freeze is None or args.freeze_sha256 is None:
        parser.error('output and source-freeze identities required')
    os.umask(0o077)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    try:
        result = execute(args.output,args.source_freeze,args.freeze_sha256)
    except BaseException as error:
        result = dict(passed=False,error=repr(error),traceback=traceback.format_exc())
        if args.output.is_dir():
            write(args.output/'FAILED.json',result)
    print(json.dumps({key:value for key,value in result.items() if key!='cases'}),flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
