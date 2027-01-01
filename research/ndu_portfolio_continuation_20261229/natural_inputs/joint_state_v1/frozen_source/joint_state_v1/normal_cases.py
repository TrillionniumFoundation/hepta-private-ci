"""Fixed coupling, rollback, storage, identity, and recovery boundaries."""
from dataclasses import asdict, replace

from durable_state_v1.budget_types import Cost
from durable_state_v1.durable_owner import DurableOwner
from .joint_owner import Completion
from .qualification_helpers import (
    FINAL, INITIAL, LIMITS, MODEL_ACTIONS, RESERVED, bindings, completions, create,
    fingerprint, receipt, rejected, requests, sha, snapshots)


def reject_unchanged(owner, action):
    before = fingerprint(owner)
    rejected(action)
    assert fingerprint(owner) == before


def joint_success(path):
    owner, frontiers = create(path/'owner.sqlite')
    tickets = owner.admit_batch('a', requests(frontiers))
    result = owner.complete_batch('a', completions(tickets))
    actual = snapshots(owner)
    assert tuple(actual[k]['payload'] for k in ('controller', 'model')) == FINAL
    assert all(f.revision == 1 for f in result)
    assert owner.inspect_batch('case', 'a')['outcome'] == 'committed'
    assert owner.inspect('case')['run']['remaining'] == asdict(LIMITS.subtract(RESERVED))
    return receipt(owner)


def second_member_budget(path):
    owner, f = create(path/'owner.sqlite', limits=Cost(6, 1, 3, 4))
    reject_unchanged(owner, lambda: owner.admit_batch('a', requests(f)))
    return receipt(owner)


def total_operation_limit(path):
    owner, f = create(path/'owner.sqlite', maximum_operations=1)
    reject_unchanged(owner, lambda: owner.admit_batch('a', requests(f)))
    return receipt(owner)


def unavailable_second_action(path):
    owner, f = create(path/'owner.sqlite')
    reject_unchanged(owner, lambda: owner.admit_batch('a', requests(f, action='unavailable')))
    return receipt(owner)


def complete_set_identity(path):
    owner, f = create(path/'owner.sqlite')
    t = owner.admit_batch('a', requests(f)); items = completions(t)
    bad_ticket = replace(t[1], operation_id='model:unrelated')
    attempts = (items[:1], items[::-1], (items[0], replace(items[1], ticket=bad_ticket)))
    for wrong in attempts:
        reject_unchanged(owner, lambda wrong=wrong: owner.complete_batch('a', wrong))
    owner.complete_batch('a', items)
    return receipt(owner)


def aggregate_storage_netting(path):
    owner, f = create(path/'owner.sqlite', maximum_retained_bytes=sum(map(len, INITIAL)))
    t = owner.admit_batch('a', requests(f))
    owner.complete_batch('a', completions(t, (b'C'*128, b'M'*16), b''))
    assert owner.storage_receipt('case')['retained_bytes'] == 144
    return receipt(owner)


def storage_rollback(path):
    owner, f = create(path/'owner.sqlite', maximum_retained_bytes=144)
    t = owner.admit_batch('a', requests(f))
    reject_unchanged(owner, lambda: owner.complete_batch('a', completions(t, emission=b'O'*200)))
    assert all(p['status'] == 'pending' for p in owner.inspect('case')['processes'])
    assert tuple(snapshots(owner)[k]['payload'] for k in ('controller', 'model')) == INITIAL
    assert owner.inspect('case')['run']['used_operations'] == 2
    return receipt(owner)


def stale_epoch(path):
    owner, f = create(path/'owner.sqlite')
    restored = owner.restore_portfolio('case', bindings())
    assert all(row['frontier'].epoch == 1 for row in restored)
    reject_unchanged(owner, lambda: owner.admit_batch('a', requests(f)))
    return receipt(owner)


def corrupt_later_member(path):
    owner, _ = create(path/'owner.sqlite')
    with owner._transaction() as db:
        db.execute('UPDATE snapshots SET payload=? WHERE process_id=?', (b'X'*128, 'model'))
    reject_unchanged(owner, lambda: owner.restore_portfolio('case', bindings()))
    assert all(p['epoch'] == 0 for p in owner.inspect('case')['processes'])
    return receipt(owner)


def frozen_membership(path):
    owner, f = create(path/'owner.sqlite'); owner.admit_batch('a', requests(f))
    reject_unchanged(owner, lambda: owner.register_state(
        'case', 'late-model', bindings()[1][1], sha(b'late'), b'late', MODEL_ACTIONS))
    assert len(owner.inspect('case')['processes']) == 2
    return receipt(owner)


def old_interfaces(path):
    owner, _ = create(path/'owner.sqlite')
    for method in (owner.admit, owner.complete_state, owner.fail_pending, owner.restore_state,
                   owner.complete, owner.restore):
        reject_unchanged(owner, lambda method=method: method())
    reject_unchanged(owner, lambda: DurableOwner(path/'owner.sqlite'))
    return receipt(owner)


def failed_batch_retains_charges(path):
    owner, f = create(path/'owner.sqlite'); t = owner.admit_batch('a', requests(f))
    before = owner.inspect('case')['run']; owner.fail_batch('a', t)
    assert owner.inspect('case')['run'] == before
    assert all(p['status'] == 'failed' for p in owner.inspect('case')['processes'])
    assert owner.inspect_batch('case', 'a')['outcome'] == 'failed'
    reject_unchanged(owner, lambda: owner.restore_portfolio('case', bindings()))
    return receipt(owner)


def close_requires_stopped(path):
    owner, f = create(path/'owner.sqlite')
    t = owner.admit_batch('close', ((f[0], 'control:close', 'close', Cost()),))
    item = Completion(t[0], sha(b'closed'), b'closed', outcome='stopped')
    reject_unchanged(owner, lambda: owner.complete_batch('close', (item,)))
    assert tuple(snapshots(owner)[k]['payload'] for k in ('controller', 'model')) == INITIAL
    return receipt(owner)


def stopped_restore_and_close(path):
    owner, f = create(path/'owner.sqlite')
    t = owner.admit_batch('a', requests(f, action='readout'))
    owner.complete_batch('a', completions(t, model_outcome='stopped'))
    restored = owner.restore_portfolio('case', bindings())
    assert restored[1]['status'] == 'stopped' and all(r['frontier'].epoch == 1 for r in restored)
    t = owner.admit_batch('close', ((restored[0]['frontier'], 'control:close', 'close', Cost()),))
    owner.complete_batch('close', (Completion(t[0], sha(b'closed'), b'closed', outcome='stopped'),))
    assert all(p['status'] == 'stopped' for p in owner.inspect('case')['processes'])
    reject_unchanged(owner, lambda: owner.restore_portfolio('case', bindings()))
    return receipt(owner)


def wrong_later_binding(path):
    owner, _ = create(path/'owner.sqlite'); bound = list(bindings())
    bound[1] = ('model', replace(bound[1][1], support_digest=sha(b'wrong')))
    reject_unchanged(owner, lambda: owner.restore_portfolio('case', bound))
    return receipt(owner)


def replay_and_acknowledge(path):
    owner, f = create(path/'owner.sqlite'); t = owner.admit_batch('a', requests(f))
    owner.complete_batch('a', completions(t)); before = owner.inspect('case')['run']
    first = owner.read_committed('case', 'model:a', bindings()[1][1])
    second = owner.read_committed('case', 'model:a', bindings()[1][1])
    assert first == second and first['emission'] == b'out!'
    assert owner.acknowledge('case', 'model:a', bindings()[1][1], first['emission_digest'])
    assert not owner.acknowledge('case', 'model:a', bindings()[1][1], first['emission_digest'])
    assert owner.inspect('case')['run'] == before
    assert owner.storage_receipt('case')['unacknowledged_emission_bytes'] == 0
    return receipt(owner)


NORMAL_CASES = (joint_success, second_member_budget, total_operation_limit,
    unavailable_second_action, complete_set_identity, aggregate_storage_netting,
    storage_rollback, stale_epoch, corrupt_later_member, frozen_membership, old_interfaces,
    failed_batch_retains_charges, close_requires_stopped, stopped_restore_and_close,
    wrong_later_binding, replay_and_acknowledge)
