"""Read-only independent review of completed public joint-controller evidence."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AXES = ('dense_macs', 'neural_calls', 'events', 'output_bytes')
KINDS = ('text', 'image', 'speech')
EXPECTED = dict(zip(AXES, (1607168, 18, 107, 3152)))
NATIVE_SHA = 'ca7ae31b490aa7e9cde54610768b0a061e97208f978778df01f3949c871e5321'
checks = Counter()


def require(family, condition, detail=''):
    checks[family] += 1
    if not condition:
        raise AssertionError(f'{family}: {detail}')


def load(name):
    return json.loads((ROOT/name).read_bytes())


def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def compact_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode()).hexdigest()


def sum_cost(rows):
    return {axis: sum(row[axis] for row in rows) for axis in AXES}


def model_projection(record):
    return {key: record[key] for key in ('process_id', 'operation_id', 'action',
        'quoted_cost', 'observed_cost', 'outcome', 'state_digest', 'emission_digest')}


def semantic(control):
    rows = [json.loads(raw) for raw in control['slot_records']]
    native = json.loads(control['native_result_json'])
    return dict(phase=control['phase'], slot=control['slot'], progress=control['progress'],
        objective_digest=control['objective_digest'], model_state_digests=control['model_state_digests'],
        plan_digest=control['plan_digest'], graph_digest=control['graph_digest'],
        setup_work=control['setup_work'], setup_fee_ticks=control['setup_fee_ticks'],
        native={k: native[k] for k in ('input_sha256', 'output_sha256', 'optimal', 'policy',
                                     'gap_upper', 'completed_operations', 'numerical_gate_passed')},
        slots=[{**{k: row[k] for k in ('slot', 'progress_before', 'action', 'progress_after', 'fee_ticks')},
                'physical_records': [model_projection(p) for p in row['physical_records']]} for row in rows],
        cleanup=[model_projection(json.loads(raw)) for raw in control['cleanup_records']])


def audit_owner(view, expected_epoch, observations, label):
    run, events = view['run'], view['events']
    operations = {r['operation_id']: r for r in view['operations']}
    require('owner.operation_unique', len(operations) == len(view['operations']), label)
    remaining, used = dict(run['initial']), 0
    current, pending, admitted, completed = {}, {}, {}, {}
    payload_sizes, emissions, batch_members, batch_states, batch_deltas = {}, {}, {}, {}, {}
    seen_batches, snapshots_at_admission, restores, acknowledgments = set(), {}, [], []
    previous_sequence = events[0]['sequence']-1
    for event in events:
        kind, item, pid = event['kind'], event['payload'], event['process_id']
        require('owner.causal_sequence', event['sequence'] == previous_sequence+1, label)
        require('owner.run_identity', event['run_id'] == run['run_id'], label)
        previous_sequence = event['sequence']
        if kind == 'create_joint_run':
            require('owner.initial', item['limits'] == remaining and used == 0, label)
        elif kind == 'register_state':
            require('owner.register_once', pid not in current and not seen_batches, label)
            current[pid], payload_sizes[pid] = item['frontier'], item['payload_bytes']
        elif kind == 'admit':
            ticket, op = item, item['operation_id']
            require('owner.admission_unique', op not in admitted and pid not in pending, op)
            old, new = current[pid], ticket['frontier']
            require('owner.frontier_increment', new == {**old, 'revision': old['revision']+1}, op)
            require('owner.ticket_record', operations[op]['ticket'] == ticket, op)
            for axis in AXES:
                cost = ticket['cost'][axis]
                require('owner.budget_nonnegative', type(cost) is int and 0 <= cost <= remaining[axis], op)
                remaining[axis] -= cost
            used += 1
            require('owner.quota', used <= run['maximum_operations'], op)
            admitted[op], pending[pid], current[pid] = ticket, op, new
        elif kind == 'admit_batch':
            batch, ids = item['batch_id'], item['operation_ids']
            members = [admitted[op]['frontier']['process_id'] for op in ids]
            require('owner.joint_admission', batch not in seen_batches and members[0] == 'controller'
                    and len(members) in (1, 2) and len(set(members)) == len(members), batch)
            require('owner.pending_members', all(pending[p] == op for p, op in zip(members, ids)), batch)
            seen_batches.add(batch)
            batch_members[batch], batch_states[batch], batch_deltas[batch] = ids, [], 0
            snapshots_at_admission[batch] = dict(used_operations=used, remaining=dict(remaining),
                                               frontiers={p: dict(current[p]) for p in members})
        elif kind == 'complete_state':
            op = item['operation_id']
            require('owner.complete_once', op not in completed and pending.get(pid) == op, op)
            batch = op.rsplit(':', 1)[0]
            require('owner.batch_exists', op in batch_members[batch], op)
            old, new = current[pid], item['frontier']
            require('owner.complete_frontier', all(new[k] == old[k] for k in ('run_id', 'process_id', 'epoch', 'revision')), op)
            require('owner.result_digest', operations[op]['result_digest'] == new['state_digest']
                    and operations[op]['outcome'] == item['outcome'], op)
            batch_deltas[batch] += item['payload_bytes']-payload_sizes[pid]+item['emission_bytes']
            payload_sizes[pid], emissions[op], current[pid] = item['payload_bytes'], item['emission_bytes'], new
            completed[op] = item
            del pending[pid]
            batch_states[batch].append(new)
        elif kind == 'complete_batch':
            batch = item['batch_id']
            require('owner.atomic_batch_records', item['frontiers'] == batch_states[batch]
                    and len(item['frontiers']) == len(batch_members[batch]), batch)
            require('owner.net_retained_delta', item['retained_delta'] == batch_deltas[batch], batch)
        elif kind == 'restore_portfolio':
            frontiers = {f['process_id']: f for f in item['frontiers']}
            require('owner.atomic_all_member_restore', set(frontiers) == set(current) and not pending, label)
            for member, old in current.items():
                require('owner.restore_only_epoch', frontiers[member] == {**old, 'epoch': old['epoch']+1}, member)
            current = frontiers
            restores.append(item)
        elif kind == 'acknowledge_local_consumer':
            op = item['operation_id']
            require('owner.ack_completed_emission', op in completed and emissions[op] > 0
                    and item['emission_digest'] == completed[op]['emission_digest'], op)
            emissions[op] = 0
            acknowledgments.append(item)
        else:
            raise AssertionError('unexpected owner event '+kind)
    require('owner.final_budget', remaining == run['remaining'], label)
    require('owner.final_operations', used == len(operations) == run['used_operations'] == 74, label)
    require('owner.all_completed', not pending and set(admitted) == set(completed) == set(operations), label)
    require('owner.batch_count', len(seen_batches) == 39, label)
    for process in view['processes']:
        require('owner.final_frontier', current[process['process_id']] == {k: process[k] for k in current[process['process_id']]}, label)
        require('owner.final_status', process['status'] == 'stopped' and process['pending_operation'] is None
                and process['epoch'] == expected_epoch, label)
    for observation in observations:
        snap = snapshots_at_admission[observation['batch_id']]
        frontier = snap['frontiers'][observation['kind']]
        require('neural.prepaid_observation', observation['remaining'] == snap['remaining']
                and observation['used_operations'] == snap['used_operations']
                and observation['epoch'] == frontier['epoch']
                and observation['revision'] == frontier['revision'], observation['operation_id'])
    return dict(events=len(events), operations=used, batches=len(seen_batches),
        spent={k: run['initial'][k]-remaining[k] for k in AXES},
        retained_bytes=sum(payload_sizes.values())+sum(emissions.values()),
        snapshot_bytes=sum(payload_sizes.values()), unacknowledged_emission_bytes=sum(emissions.values()),
        restore_count=len(restores), local_ack_count=len(acknowledgments),
        observations=len(observations), final_revisions={p['process_id']:p['revision'] for p in view['processes']})


def audit_control(control, objective, view, label):
    require('control.terminal', control['phase'] == 'TERMINAL' and control['slot'] == 36
            and control['progress'] == [32, 2, 0], label)
    require('control.objective_binding', control['objective_digest'] == compact_digest(objective), label)
    plan = json.loads(control['plan_json'])
    require('control.plan_binding', compact_digest(plan) == control['plan_digest'], label)
    progress = [0, 0, 0]
    physical, counts, outputs = [], Counter(), 0
    operations = {op['operation_id']:op for op in view['operations']}
    costs = objective['cost_schema']['action_costs']
    prices = objective['cost_schema']['resource_price_ticks']
    for slot, encoded in enumerate(control['slot_records']):
        row = json.loads(encoded)
        action = row['action']
        require('control.plan_deployment', row['slot'] == slot and row['progress_before'] == progress
                and action == plan[':'.join(map(str, [slot, *progress]))], label)
        cost = dict(zip(AXES, costs[action]))
        fee = 1000000+sum(cost[k]*price for k, price in zip(AXES, prices))
        require('control.fee_units', row['fee_ticks'] == fee, label)
        counts[action] += 1
        if action == 'wait':
            require('control.wait_no_model', row['physical_records'] == [], label)
        else:
            kind, step = action.split('.')
            k = KINDS.index(kind)
            p = progress[k]
            expected_step = 'initialize' if p == 0 else 'readout' if kind != 'text' or p % 2 else 'advance'
            require('control.legal_next_phase', step == expected_step and p < (32, 2, 2)[k], action)
            require('control.one_physical_step', len(row['physical_records']) == 1, action)
            record = row['physical_records'][0]
            op_id = f'slot:{slot:02}:{kind}'
            require('control.physical_accounting', record['process_id'] == kind and record['operation_id'] == op_id
                    and record['action'] == step and record['quoted_cost'] == record['observed_cost'] == cost
                    and operations[op_id]['ticket']['cost'] == cost, op_id)
            require('control.physical_result', operations[op_id]['result_digest'] == record['state_digest'], op_id)
            require('control.finite_timing', all(math.isfinite(record[k]) and record[k] >= 0
                    for k in ('numerical_kernel_seconds', 'serialization_seconds')), op_id)
            progress[k] += 1
            physical.append(record)
            outputs += cost['output_bytes']
        require('control.phase_transition', row['progress_after'] == progress, action)
    require('control.full_horizon', len(control['slot_records']) == 36 and progress == [32, 2, 0], label)
    require('control.cost_total', sum_cost([p['observed_cost'] for p in physical]) == EXPECTED, label)
    cleanup = list(map(json.loads, control['cleanup_records']))
    require('control.cleanup', len(cleanup) == 1 and cleanup[0]['process_id'] == 'speech'
            and cleanup[0]['action'] == 'stop' and not any(cleanup[0]['observed_cost'].values()), label)
    native = json.loads(control['native_result_json'])
    require('native.original_identity', control['native_binary_sha256'] == NATIVE_SHA
            == native['receipt']['executable_sha256'], label)
    require('native.charged_setup', control['setup_work'] == native['completed_operations'] == 5423950
            and control['setup_fee_ticks'] == 10000000+native['completed_operations'], label)
    require('native.no_execution_authority', native['authority'] == 'DENY_ALL'
            and not native['receipt']['execution_authority_from_native'], label)
    require('native.positive_gap_retained', 0 < native['gap_upper'] < 1e-12
            and native['optimal'][1] >= native['policy'][0], label)
    return dict(action_counts=dict(counts), physical_steps=len(physical), logical_new_output_bytes=outputs,
                setup_work=native['completed_operations'], setup_fee_ticks=control['setup_fee_ticks'],
                native_gap=native['gap_upper'], plan_entries=len(plan))


def run():
    q, receipt, artifacts = load('QUALIFICATION.json'), load('RUN_RECEIPT.json'), load('ARTIFACT_REVIEW.json')
    source, frozen, public = load('SOURCE_FREEZE_V2.json'), load('RUN_FREEZE_V2.json'), load('PUBLIC_FILES_READBACK.json')
    require('identity.qualification', identity(ROOT/'QUALIFICATION.json') == dict(bytes=1007359,
        sha256='3b696b95bc5b2234e441cc2f5d71075e48bd4614076f3829d8513af34d2d66a2'))
    require('identity.source_freeze', identity(ROOT/'SOURCE_FREEZE_V2.json') == {
        k:frozen['source_freeze'][k] for k in ('bytes','sha256')}
        and q['source_freeze_sha256'] == frozen['source_freeze']['sha256'])
    require('identity.core', q['core_sha256'] == source['core_manifest_sha256'] == frozen['core_manifest_sha256'])
    require('identity.source_counts', len(source['files']) == 37 and len(receipt['source_before']) == 41
            and len(public) == 69 and artifacts['source_count'] == 41)
    for path, value in source['files'].items():
        require('identity.scientific_file', value == receipt['source_before'][path] == public['sources/'+path], path)
    for path, value in receipt['source_before'].items():
        require('identity.packet_file', value == public['sources/'+path], path)
    require('identity.inputs', receipt['input_before'] == frozen['private_inputs'] and len(frozen['private_inputs']) == 11)
    for name, value in q['input_identities'].items():
        require('identity.old_input', value == frozen['private_inputs'][name]['identity'], name)
    for label, flags in [('full',q['checks']),('resume',q['resume']['checks']),('negative',q['resume']['negative_cases'])]:
        for key, value in flags.items():
            require('reported_gate.'+label, value is True, key)
    require('reported_gate.counts', len(q['checks']) == 29 and len(q['resume']['checks']) == 12
            and len(q['resume']['negative_cases']) == 4 and q['passed'] and q['resume']['passed'])
    normal = audit_owner(q['normal_owner'], 0, q['normal_admission_observations'], 'normal')
    resumed = audit_owner(q['resumed_owner'], 1,
        q['crash']['admission_observations']+q['resume']['admission_observations'], 'resumed')
    normal_control = audit_control(q['normal_control'], q['objective'], q['normal_owner'], 'normal')
    resumed_control = audit_control(q['resume']['control'], q['objective'], q['resumed_owner'], 'resumed')
    require('control.semantic_equal', semantic(q['normal_control']) == semantic(q['resume']['control'])
            == q['resume']['semantic_control'])
    require('control.persisted_plan', q['normal_control']['plan_json'] == q['crash']['control']['plan_json']
            == q['resume']['control']['plan_json'])
    require('control.prefix_preserved', q['crash']['control']['slot_records'] == q['resume']['control']['slot_records'][:12])
    require('control.native_saved_exact', q['crash']['control']['native_result_json'] == q['resume']['control']['native_result_json'])
    require('cost.equal_final_budget', normal['spent'] == resumed['spent'] == EXPECTED)
    for axis in AXES[:3]:
        a = sum(v[axis] for v in q['measured_uninterrupted_model_forwards'].values())
        b = q['crash']['measured_totals'][axis]+q['resume']['measured_totals'][axis]
        require('cost.two_complete_forwards', a == b == EXPECTED[axis]
                and q['measured_complete_model_forwards'][axis] == a+b, axis)
    for role in ['crash','resume']:
        for axis in AXES[:3]:
            require('cost.child_meter_sum', sum(v[axis] for v in q[role]['measured_model_forwards'].values())
                    == q[role]['measured_totals'][axis], role+axis)
        require('cost.child_root_observations', len(q[role]['admission_observations'])
                == q[role]['measured_totals']['neural_calls'], role)
    require('cost.normal_root_observations', len(q['normal_admission_observations']) == EXPECTED['neural_calls'])
    require('cost.storage_restored', all(resumed[k] == q['resume']['storage'][k]
            for k in ('retained_bytes','snapshot_bytes','unacknowledged_emission_bytes')))
    require('cost.storage_not_logical_output', resumed['unacknowledged_emission_bytes'] != EXPECTED['output_bytes'])
    require('cost.single_local_ack', normal['restore_count'] == normal['local_ack_count'] == 0
            and resumed['restore_count'] == resumed['local_ack_count'] == 1)
    crash_rows = {p['process_id']:p for p in q['crash']['owner']['processes']}
    require('recovery.committed_crash_point', q['crash']['exit_code'] == q['crash_process']['exit_code'] == 71
            and q['crash']['complete_transaction_returned'] and not q['crash']['bridge_returned_to_caller']
            and q['crash']['control']['progress'] == [10,0,0] and q['crash']['control']['slot'] == 12
            and crash_rows['text']['revision'] == 10 and crash_rows['controller']['revision'] == 13)
    require('recovery.restored_digest', q['resume']['initial_control_digest'] == crash_rows['controller']['state_digest'])
    require('recovery.byte_replay', q['resume']['replay_bytes'] == 1
            and q['resume']['recovered_operation'] == q['crash']['lost_operation'] == 'slot:11:text'
            and q['resume']['replay_digest'] == json.loads(q['crash']['control']['slot_records'][-1])['physical_records'][0]['emission_digest'])
    request = load('OWNER_REQUEST.json')
    pids = [request['parent_pid'],q['crash_process']['pid'],q['resume_process']['pid']]
    require('recovery.fresh_pid', len(set(pids)) == 3 and pids[1] == q['crash']['pid']
            and pids[2] == q['resume']['pid'] and q['resume_process']['exit_code'] == 0)
    require('recovery.no_text_reload', q['resume']['allowed_raw_kinds'] == ['image']
            and q['resume']['raw_input_calls'] == dict(text=0,image=1,speech=0)
            and q['resume']['full_raw_loader_calls'] == q['resume']['manual_tensor_snapshot_restore_reads'] == 0
            and 'text.tokens.u8' not in q['fresh_input_whitelist'])
    require('recovery.no_manual_snapshot', not q['manual_snapshot_used_for_recovery']
            and not q['crash']['manual_tensor_snapshot_written'] and q['resume']['restored_model_payloads_via_owner'])
    for kind in KINDS:
        require('recovery.final_model_digest', q['actual_tensor_state_equal'][kind] is True
            and q['normal_control']['model_state_digests'][kind] == q['resume']['final_state_digests'][kind]
            == q['resume']['control']['model_state_digests'][kind])
    require('native.call_count', q['native_invocations'] == 2 and q['crash']['native_calls'] == 1
            and q['resume']['native_calls'] == 0)
    for name, control in [('NORMAL_NATIVE_RECEIPT.json',q['normal_control']),
                          ('CRASH_NATIVE_RECEIPT.json',q['crash']['control'])]:
        n = load(name)
        require('native.original_receipt', n == json.loads(control['native_result_json'])['receipt'])
        require('native.bounded_execution', n['returncode'] == 0 and not n['external_timeout']
                and n['completed_operations'] == 5423950 and n['external_deadline_seconds'] == 45
                and n['stdout_bytes'] == 586531 and n['stdin_bytes'] == 180957)
    for kind in ['input.tsv','stdout.tsv','stderr.log']:
        require('native.exact_normal_crash_bytes', public['results/uninterrupted/native_plan/'+kind]
                == public['results/private_state_fixtures/crash_child/native_plan/'+kind], kind)
    require('transport.source_input_unchanged', receipt['sources_unchanged'] and receipt['inputs_unchanged'])
    require('transport.once_success', receipt['scientific_launch_count'] == 1
            and receipt['scientific_exit_code'] == 0 and not receipt['scientific_timeout']
            and receipt['launch_error'] is None and receipt['qualification_read_error'] is None)
    supervisor = load('SUPERVISOR_RECEIPT.json')
    require('transport.supervision_exact', supervisor == receipt['supervision'])
    require('transport.tree_quiescent', supervisor['complete_tree_quiescent']
            and supervisor['cleanup']['complete'] and supervisor['subreaper_readback']
            and not supervisor['leader_left_descendants'] and receipt['process_tree_quiescent_before_artifact_io'])
    tree = load('TREE_MEMORY_GATE.json')
    require('transport.actual_tree_cgroup', tree == receipt['whole_tree_memory_enforcement']
            and tree['memory_max_bytes'] == 2147483648 and tree['driver_present_in_cgroup']
            and tree['cpu_max'] == '200000 100000'
            and '1a2c2b46766-49c7-18270' in tree['membership'])
    require('transport.cpu_and_as', receipt['affinity'] == q['environment']['cpu_affinity'] == [0,1]
            and receipt['inherited_per_process_rlimit_as'] == q['environment']['per_process_rlimit_as']
            == [2147483648,2147483648] and q['environment']['threads'] == 2
            and q['environment']['interop_threads'] == 1)
    require('transport.deadline_scopes', q['environment']['wall_seconds'] < 180
            and receipt['scientific_seconds'] < receipt['scientific_deadline_seconds'] == 240)
    status = load('H_AUTHORITATIVE_STATUS_READBACK.json')
    require('transport.authoritative_terminal', status['job_id'] == '1a2c2b46766-49c7-18270'
            and status['state'] == 'succeeded' and status['exit_code'] == 0
            and status['output_complete'] and status['output_durable'] and not status['timed_out'])
    route = load('ROUTING_COMPATIBILITY_V2.json')
    require('transport.route_scope', not route['admission_rejection_claimed']
            and not route['installed_colab_profile_compatible'] and not route['provider_limits_modified']
            and route['requested']['native_file_bytes'] == 23645016
            and route['route'] == 'authorized isolated ROG cgroup')
    readback = load('ARCHIVE_INPUT_READBACK_V1.json')
    require('archive.independent_public_map', readback['public_members'] == public and readback['passed'])
    require('archive.scope', not readback['private_archives_extracted']
            and readback['model_calls'] == readback['native_calls'] == readback['science_executions'] == 0)
    for name, archive in readback['archives'].items():
        require('archive.identity_crc', all(archive[k] == artifacts['archives'][name][k]
                for k in ('bytes','sha256','visibility')) and archive['crc_passed'], name)
    for name, item in readback['private_inputs'].items():
        require('archive.original_and_staged_input', item['exact'] and item['identity']
                == frozen['private_inputs'][name]['identity'], name)
    require('archive.fresh_whitelist', readback['fresh_file_names'] == sorted(q['fresh_input_whitelist'])
            and readback['crash_manual_pt_absent'] and readback['embedded_crash_and_resume_exact'])
    require('claims.limited', q['training_updates'] == receipt['training_updates'] == 0
            and not q['global_training_or_semantic_quality_claim'] and not q['external_delivery_acknowledged']
            and not q['objective']['same_context_multimodal'] and q['objective']['allow_incomplete'])
    report = dict(schema='hepta.independent-joint-real-actual-review.v1', passed=True,
        audit_kind='read-only original public evidence and byte/CRC readback; no project imports or science reruns',
        checks=sum(checks.values()), check_families=dict(checks),
        qualification=identity(ROOT/'QUALIFICATION.json'), source_freeze=identity(ROOT/'SOURCE_FREEZE_V2.json'),
        run_freeze=identity(ROOT/'RUN_FREEZE_V2.json'), run_receipt=identity(ROOT/'RUN_RECEIPT.json'),
        authoritative_job='1a2c2b46766-49c7-18270', normal_owner=normal, resumed_owner=resumed,
        normal_control=normal_control, resumed_control=resumed_control,
        crash=dict(pid=pids[1], exit_code=71, slot=12, progress=[10,0,0], model_work=q['crash']['measured_totals']),
        resume=dict(pid=pids[2], native_calls=0, raw_input_calls=q['resume']['raw_input_calls'],
                    model_work=q['resume']['measured_totals'], negative_cases=q['resume']['negative_cases']),
        aggregate_model_work=q['measured_complete_model_forwards'], native_calls=2,
        scientific_seconds=receipt['scientific_seconds'], actual_cgroup=tree,
        tensor_evidence_scope='Original frozen qualifier compared actual decoded private payloads and DB states; this audit independently cross-checks published digests, semantic projections, costs, and artifact bytes without deserializing private tensors.',
        boundaries=['Three independent historical requests, not one shared semantic context.',
            'The selected service completes text and image; speech is deliberately stopped uninitialized.',
            'Singleton deterministic transitions do not demonstrate nonzero conditional risk.',
            'Model and controller semantic state agree; native wall time metadata may change controller byte digests.',
            'Local output replay and local acknowledgment do not prove external exactly-once delivery.',
            'The tested crash follows a completed transaction; pending uncertain physical execution is not freely retried.',
            'Process death is tested, not host power failure or distributed storage.',
            'No model training, quality reevaluation, or new global-optimality claim.'],
        independent_model_calls=0, independent_native_calls=0,
        auditor=identity(Path(__file__)))
    target = ROOT/'INDEPENDENT_REVIEW_V1.json'
    raw = (json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with target.open('xb') as handle:
        handle.write(raw)
    print(json.dumps(dict(path=str(target), **identity(target), checks=sum(checks.values())),sort_keys=True))


if __name__ == '__main__':
    run()
