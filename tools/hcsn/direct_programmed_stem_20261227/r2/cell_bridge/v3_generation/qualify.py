"""Execute actual canonical owner replacement, historical replay and cold handoff recovery."""

import argparse
import copy
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

from .lifecycle import LifecycleHost, protected_state, require, sha, unseal, write
from ... import provider as p

MODULE = 'tools.hcsn.direct_programmed_stem_20261227.r2.cell_bridge.v3_generation.qualify'
Q = 1 << 24


def scalar_step(prior, action, observation):
    decay = .5 + (.1, 1.)[action]
    predicted = .5/decay + (prior-.5/decay)*math.exp(-decay*(.4, .8)[action])
    left, right = ((.85, .2), (.15, .8))[observation]
    return predicted*right/((1-predicted)*left+predicted*right)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', type=Path, required=True)
    ap.add_argument('--executable', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--fault-handoff', choices=('publication', 'successor'))
    args = ap.parse_args()
    args.repo, args.executable, args.out = args.repo.resolve(), args.executable.resolve(), args.out.resolve()
    database = args.out / 'provider.sqlite'
    def host(name):
        return LifecycleHost(args.repo, args.executable, database, name, args.out / name)
    if args.fault_handoff:
        stage = args.fault_handoff
        config = unseal(args.out / ('fault-handoff-' + stage + '.json'))
        host('handoff-crash-' + stage).handoff('adopt', config['payload'], config['request_id'],
            fault_after_publish=stage == 'publication', fault_after_initialize=stage == 'successor')
        raise RuntimeError('fault did not exit')
    args.out.mkdir(parents=True, exist_ok=False)
    checks, rejections = [], []
    def reject(name, function, containing=None):
        try:
            function()
        except (ValueError, KeyError, OSError) as error:
            detail = str(error)
            require(containing is None or containing in detail, (name, detail))
            rejections.append(dict(name=name, error=detail))
        else:
            raise ValueError('unexpected acceptance: ' + name)
    event = [0, Q, round(.4*Q), 0, 0, 8*Q]
    h = host('lifecycle-main')
    initialized = h.initialize(8*Q)
    old_identity = initialized['active']['model_identity']
    first = h.dispatch('original-gen1', event, 1)
    reject('boolean-generation', lambda: h.dispatch('alias-generation', event, True), 'positive integer')
    before = h.snapshot()
    require(abs(before['state']['session']['posterior'][1]-scalar_step(.4, 0, 1)) < 2e-15, 'first scalar posterior')
    proposal = host('lifecycle-main').propose_cost([0., .2, .1, .4], 'proposal-gen2')
    pre_adopt = h.snapshot()
    require(protected_state(pre_adopt['state']) == protected_state(before['state']) and
            pre_adopt['state']['model_identity'] == old_identity, 'proposal changed live state before adoption')
    adoption = host('lifecycle-main').handoff('adopt', {'candidate_id': proposal['candidate_id']}, 'adopt-gen2')
    adopted = h.snapshot()
    require(adopted['generation'] == 2 and protected_state(adopted['state']) == protected_state(pre_adopt['state']),
            'adoption must preserve physical session and exact history cost')
    require(adoption['new_owner_initialization']['owner_revision'] == 0 and
            adoption['new_owner_initialization']['checkpoint_digest'] is None, 'new sparse owner must start empty')
    require(adoption['new_owner_initialization']['definition_digest'] != adoption['old_owner_view']['definition_digest'],
            'generation must change canonical definition')
    second_event = list(event)
    second_event[1] = 0
    second = host('lifecycle-main').dispatch('use-gen2', second_event, 2)
    used = h.snapshot()
    require(abs(used['state']['session']['posterior'][1]-scalar_step(adopted['state']['session']['posterior'][1], 0, 0)) < 2e-15,
            'new owner must use live posterior')
    old_spent = p.bp.exact(before['state']['spent_utility_exact'])
    edited_cost = float(.2 * (event[2]/Q))
    require(used['state']['last_cost'] == edited_cost and
            p.bp.exact(used['state']['spent_utility_exact']) == old_spent + Fraction.from_float(edited_cost),
            'edited cost must apply prospectively without repricing prior history')
    replay1 = host('lifecycle-main').replay('original-gen1')
    require(replay1['receipt'] == first['receipt'] and replay1['generation'] == 1 and replay1['physical_calls'] == 0,
            'retired owner replay must retain original generation and full receipt')
    reject('retired-generation-dispatch', lambda: h.dispatch('stale-gen1', event, 1), 'retired generation')
    old_cfg = adoption['old_configuration']
    old_files = h.owner_files(old_cfg)
    changed_generation = h.native(dict(old_cfg, generation=2, model_identity=adopted['state']['model_identity'], mode='inspect'),
                                  'old-owner-new-generation', expected=1)
    require('ContextMismatch' in changed_generation['error'], 'old witness must reject generation change')
    changed_encoder = h.native(dict(old_cfg, model_identity=adopted['state']['model_identity'], mode='inspect'),
                               'old-owner-new-encoder', expected=1)
    require('JournalCorrupt' in changed_encoder['error'], 'old journal must reject changed definition')
    changed_frontier = h.native(dict(old_cfg, source_frontier='34'*32, mode='inspect'), 'old-owner-new-frontier', expected=1)
    require('JournalCorrupt' in changed_frontier['error'], 'old journal must reject changed source frontier')
    require(h.owner_files(old_cfg) == old_files, 'rejection and readback must preserve retired owner bytes')
    rollback = host('lifecycle-main').handoff('rollback', {'target_revision': 0}, 'rollback-gen3')
    rolled = h.snapshot()
    require(rolled['generation'] == 3 and rolled['state']['model_identity'] == old_identity, 'rollback is new publication generation')
    require(protected_state(rolled['state']) == protected_state(used['state']), 'rollback must retain current history and cost')
    third = host('lifecycle-main').dispatch('use-gen3', event, 3)
    last = h.snapshot()
    restored_cost = float(.05 * (event[2]/Q))
    require(last['state']['last_cost'] == restored_cost and
            p.bp.exact(last['state']['spent_utility_exact']) ==
            p.bp.exact(used['state']['spent_utility_exact']) + Fraction.from_float(restored_cost), 'rollback cost accounting')
    require(abs(last['state']['session']['posterior'][1]-scalar_step(rolled['state']['session']['posterior'][1], 0, 1)) < 2e-15,
            'rollback owner must continue current physical posterior')
    for name, original, generation in [('original-gen1', first, 1), ('use-gen2', second, 2), ('use-gen3', third, 3)]:
        replay = host('lifecycle-main').replay(name)
        require(replay['receipt'] == original['receipt'] and replay['generation'] == generation, 'cross-generation replay')
        record = p.strict_json(Path(original['model_record']).read_bytes())
        require(original['receipt']['drive_q24'] == [4*record['bridge_response']['feature_vector_q24'][i]
                for i in (8, 3, 4)]+[0, 0], 'canonical heads must use the actual provider values')
    require(h.handoff('adopt', {'candidate_id': proposal['candidate_id']}, 'adopt-gen2') == adoption,
            'committed handoff retry must return the original generation transition')
    reject('changed-committed-handoff-request', lambda: h.handoff('adopt', {'candidate_id': '0'*64}, 'adopt-gen2'),
           'identity conflict')
    require(h.snapshot() == last, 'committed handoff replay changed provider state')
    checks.append(dict(name='actual_generations_1_2_3', generations=[1, 2, 3], sparse_checkpoint_transferred=False,
                       original_cost=restored_cost, edited_cost=edited_cost, provider_event_count=last['state']['session']['revision'],
                       past_cost_preserved=True, physical_state_preserved=True, historical_replay_exact=True,
                       old_definition_generation_source_rejected=True))
    reject('invalid-adoption-before-publication', lambda: h.handoff('adopt', {'candidate_id': '0'*64}, 'invalid-adopt'),
           'stale or mismatched proposal')
    require(h.snapshot() == last, 'rejected publication changed provider')
    cancelled = host('lifecycle-main').reconcile()
    require(cancelled == dict(found=False, executed=False, retained_handoff=False, active_generation=3),
            'unpublished synchronous local transaction was not safely cancelled')
    require(h.snapshot() == last and h.replay('use-gen3')['receipt'] == third['receipt'], 'cancellation changed accepted history')
    checks.append(dict(name='unpublished_rejection_reconciled', mutation_executed=False,
                       unchanged_provider_head=True, old_owner_preserved=True, active_generation=3))

    pending = host('pending-owner')
    pending.initialize(8*Q)
    failed = pending.dispatch('pending-old-gen1', event, 1, fault=True)
    m = pending.load()
    view = pending.native(dict(m['active'], mode='inspect'), 'pending-read-only')
    require(view['pending'] is not None and view['pending']['generation'] == 1, 'actual pending admission')
    pending_before = pending.snapshot()
    reject('pending-adoption', lambda: pending.handoff('adopt', {'candidate_id': '0'*64}, 'must-not-adopt'), 'pending admission')
    reject('pending-rollback', lambda: pending.handoff('rollback', {'target_revision': 0}, 'must-not-rollback'), 'pending admission')
    reset = pending.native(dict(m['active'], mode='reset-probe'), 'pending-reset', expected=1)
    require('InferencePending' in reset['error'], 'canonical reset must reject pending admission')
    reopen = pending.native(dict(m['active'], generation=2, mode='inspect'), 'pending-reopen-new-generation', expected=1)
    require('ContextMismatch' in reopen['error'] and pending.snapshot() == pending_before, 'pending bypass changed provider')
    require(not (pending.root/'owners/generation-2').exists(), 'pending handoff created a successor')
    checks.append(dict(name='pending_blocks_lifecycle', native_exit=73, no_new_owner=True,
                       original_generation=1, provider_unchanged=True, reset_rejected=True,
                       unresolved_original_operation_retained=True, model_record=failed['model_record']))

    for stage, code in [('publication', 74), ('successor', 75)]:
        crash = host('handoff-crash-' + stage)
        crash.initialize(8*Q)
        original = crash.dispatch('before-handoff-crash', event, 1)
        proposed = crash.propose_cost([0., .2, .1, .4], 'proposal-before-crash')
        write(args.out/('fault-handoff-' + stage + '.json'), dict(payload={'candidate_id': proposed['candidate_id']}, request_id='adopt-with-crash'))
        cmd = [sys.executable, '-m', MODULE, '--repo', str(args.repo), '--executable', str(args.executable),
               '--out', str(args.out), '--fault-handoff', stage]
        fault = subprocess.run(cmd, cwd=args.repo, text=True, capture_output=True, timeout=90)
        (args.out/('handoff-crash-' + stage + '.stdout')).write_text(fault.stdout)
        (args.out/('handoff-crash-' + stage + '.stderr')).write_text(fault.stderr)
        require(fault.returncode == code, ('expected actual crash exit', fault.returncode, fault.stderr))
        crash_before = crash.snapshot()
        require(crash_before['generation'] == 2, 'crash must occur after publication')
        reject('unfinished-handoff-dispatch-' + stage, lambda: crash.dispatch('must-not-dispatch', event, 1), 'handoff pending')
        replay_during = crash.replay('before-handoff-crash')
        require(replay_during['receipt'] == original['receipt'], 'old replay unavailable during interrupted handoff')
        successor = crash.root/'owners/generation-2'
        successor_files = {name: sha(successor/name) for name in ('owner.bin','witness.bin')} if successor.exists() else None
        require((successor_files is not None) == (stage == 'successor'), 'actual successor crash boundary')
        recovered = host('handoff-crash-' + stage).reconcile()
        if successor_files is not None:
            require({name: sha(successor/name) for name in successor_files} == successor_files, 'pristine successor changed during reopen')
        require(recovered['found'] and not recovered['executed'] and crash.snapshot() == crash_before,
                'handoff recovery must read original publication without another mutation')
        after_recovery = host('handoff-crash-' + stage).dispatch('after-handoff-recovery', second_event, 2)
        require(after_recovery['physical_calls'] == 1, 'successor dispatch missing')
        checks.append(dict(name=stage+'_crash_and_cold_reconcile', native_exit=code, reused_pristine_successor=successor_files is not None,
                           exact_original_publication_lookup=True, publication_reexecuted=False,
                           old_replay_during_handoff=True, successor_used=True))

    # Corrupt copies have internally consistent journal row hashes so the actual
    # provider's source/protected-state validation is the rejection boundary.
    for field in ('source', 'protected'):
        copy_path = args.out / ('corrupt-' + field + '.sqlite')
        with sqlite3.connect(database) as source, sqlite3.connect(copy_path) as destination:
            source.backup(destination)
        connection = sqlite3.connect(copy_path)
        key = p.journal.scope_key(h.scope)
        revision, state_json = connection.execute('SELECT revision,state_json FROM sessions WHERE scope=?', (key,)).fetchone()
        state = p.strict_json(state_json)
        if field == 'source':
            state['contract']['contract']['scope_authentication'] = True
        else:
            state['skill']['protected_digest'] = '12'*32
        record_json = connection.execute('SELECT record_json FROM events WHERE scope=? AND revision=?', (key, revision)).fetchone()[0]
        record = p.strict_json(record_json)
        record['state'] = state
        digest = p.journal.digest(record)
        connection.execute('UPDATE events SET record_json=?,record_digest=? WHERE scope=? AND revision=?',
                           (p.journal.canonical(record), digest, key, revision))
        connection.execute('UPDATE sessions SET state_json=?,head_digest=? WHERE scope=?',
                           (p.journal.canonical(state), digest, key))
        connection.commit()
        connection.close()
        provider = p.Provider(copy_path)
        try:
            reject('changed-' + field + '-state', lambda: provider.read(h.scope),
                   'source or typed contract changed' if field == 'source' else 'identity differs')
        finally:
            provider.close()
    checks.append(dict(name='source_and_protected_state_rejections', corrupted_copies=2,
                       original_provider_unchanged=h.snapshot() == last))
    with sqlite3.connect(database) as connection:
        events = [p.strict_json(row[0]) for row in connection.execute('SELECT record_json FROM events ORDER BY scope,revision')]
    counts = {}
    for record in events:
        op = record['request']['payload']['op']
        counts[op] = counts.get(op, 0)+1
    require(counts == dict(initialize=4, encode=8, propose_cost=3, adopt=3, rollback=1), ('unexpected event counts', counts))
    result = dict(schema='hcsn.canonical-cell-owner-lifecycle-qualification.v3', passed=True,
                  canonical_source_commit='a09f6a410113eea200c5d4651d1c61d8dc7e0fea', checks=checks,
                  rejections=rejections, provider_event_counts=counts, physical_provider_executions=8,
                  canonical_commits=7, actual_process_exits=[73, 74, 75], lifecycle_authentication=False,
                  product_registration=False, source_code_migration=False, all_crash_gaps_closed=False,
                  native_executable_sha256=sha(args.executable), host_source_sha256=sha(Path(__file__).with_name('lifecycle.py')))
    (args.out/'QUALIFICATION.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
