"""Authenticate closed original outboxes without reopening a closed owner frontier."""
import os
import time
import torch
from durable_state_v1.budget_types import Binding
from durable_real_forward_v1.durable_bridge import decode
from joint_state_v1.joint_owner import JointOwner
from state_codec import tree_digest
from shared_future_portfolio_v1.future_catalog import AXES, all_plans
from shared_future_portfolio_v1.future_json import strict_json
from shared_capture_conditional_selector_v1.return_contract import canonical, digest
from future_run_common import identity, read, require


def authenticate_one(directory, expected_result_pin, source_generation):
    began = time.perf_counter()
    raw_report = read(directory/'CAPTURE_RESULT.json', expected_result_pin)
    report = strict_json(raw_report.decode())
    require(report['schema'] == 'hepta.future-collection-capture.v1' and report['passed'] is True
        and report['complete'] is True and report['collector_source_generation'] == source_generation
        and report['native_calls'] == 0 and report['training_updates'] == 0 and
        report['future_target_values_read'] is False and report['optimality_claim'] is False,
        'one complete real fixed future trajectory')
    plan = next((p for p in all_plans() if p['key'] == report['fixed_plan']['key']), None)
    require(plan is not None and canonical(plan) == canonical(report['fixed_plan']) and
        plan['key'] in ('learned_learned_video4', 'persistence_persistence_video4'),
        'two complete declared training modes only')
    request, bindings = report['request'], report['execution_bindings']
    require(digest(bindings) == report['execution_bindings_sha256'] and
        request['split'] == 'train' and request['window_start'] == 0 and
        report['value']['selected_plan'] == plan and
        report['value']['selection_method'] == 'precommitted_training_collection',
        'unchanged actual request and paid fixed plan')
    trace_pin = {k:report['trace'][k] for k in ('bytes', 'sha256')}
    output_pin = {k:report['output'][k] for k in ('bytes', 'sha256')}
    raw_trace = read(directory/'TRACE.jsonl', trace_pin)
    raw_output = read(directory/'EMISSIONS.f32', output_pin)
    trace = [strict_json(row.decode()) for row in raw_trace.splitlines()]
    require(len(trace) == report['trace']['rows'] == 12 and
        [r['index'] for r in trace] == list(range(12)) and
        [r['phase'] for r in trace] == ['registered', 'setup_committed', 'plan_committed']+
            ['slot_committed']*8+['closed'], 'complete ordered actual trace')
    require(trace[0]['payload']['bindings'] == bindings and
        trace[2]['payload']['value'] == report['value'] and
        trace[-1]['payload']['observation'] == report['final'], 'plan, binding and closure trace association')
    db_path = directory/'owner.sqlite3'
    for suffix in ('-wal', '-journal'):
        require(not (directory/('owner.sqlite3'+suffix)).exists(), 'quiescent original database')
    db_pin = identity(read(db_path))
    owner = JointOwner(db_path)
    observed = owner.inspect('future-collection')
    require(observed == report['final']['owner'], 'actual original owner equals sealed terminal record')
    processes = {r['process_id']:r for r in observed['processes']}
    require(set(processes) == {'controller', 'decision', 'image', 'video'} and
        all(r['status'] == 'stopped' and r['pending_operation'] is None for r in processes.values()),
        'complete terminal owner with no pending or failed process')
    for kind, row in processes.items():
        binding = bindings['controller'] if kind == 'controller' else bindings['members'][kind]
        require(row['binding'] == binding, 'all current owner bindings')
        frontier = report['final']['frontiers'][kind]
        require((row['epoch'], row['revision'], row['state_digest']) ==
            (frontier['epoch'], frontier['revision'], frontier['state_digest']), 'final frontier identity')
    expected_batches = [('future.setup', [('controller', 'setup')]),
        ('future.plan', [('controller', 'dispatch'), ('decision', 'plan')])]
    for slot, step in enumerate(plan['steps']):
        expected_batches.append(('future.slot.'+str(slot),
            [('controller', 'dispatch' if step['actions'] else 'wait')]+
            [tuple(a) for a in step['actions']]))
    expected_batches.extend([('future.cleanup', [('controller', 'cleanup'), ('decision', 'stop')]),
                             ('future.close', [('controller', 'close')])])
    for batch_id, actions in expected_batches:
        batch = owner.inspect_batch('future-collection', batch_id)
        require(batch['outcome'] == 'committed' and
            [(t['frontier']['process_id'], t['action']) for t in batch['tickets']] == actions and
            [t['operation_id'] for t in batch['tickets']] == [batch_id+':'+kind for kind, _ in actions],
            'all original committed plan tickets')
    total_operations = sum(len(actions) for _, actions in expected_batches)
    require(observed['run']['used_operations'] == report['owner_operations'] == total_operations and
        tuple(observed['run']['initial'][a]-observed['run']['remaining'][a] for a in AXES) ==
        tuple(plan['physical_cost']) and report['final']['controller']['phase'] == 'TERMINAL',
        'exact closed owner budget and all charged operations')
    saved = []
    for slot, row in enumerate(trace[3:11]):
        payload = row['payload']
        require(payload['slot'] == slot and payload['batch_id'] == 'future.slot.'+str(slot),
                'original slot trace association')
        for item in payload['committed_outputs']:
            entry = item['entry']
            kind = entry['kind']
            require(item['operation_id'] == 'future.slot.'+str(slot)+':'+kind and
                [kind, 'readout' if plan[kind+'_mode'] == 'learned' or kind == 'video' else 'initialize']
                in plan['steps'][slot]['actions'], 'output emitted by the correct declared member action')
            value = owner.read_committed('future-collection', item['operation_id'],
                                         Binding(**bindings['members'][kind]))
            require(value['process_id'] == kind and not value['acknowledged'] and value['emission'],
                    'actual unacknowledged original committed emission')
            tensor = decode(value['emission'])
            expected_shape = (1, 28, 28) if kind == 'image' else (1, 3, 32, 32)
            require(isinstance(tensor, torch.Tensor) and tensor.dtype == torch.float32 and
                tensor.device.type == 'cpu' and tuple(tensor.shape) == expected_shape and
                entry['shape'] == list(expected_shape) and bool(torch.isfinite(tensor).all()) and
                not bool((tensor < 0).any()) and not bool((tensor > 1).any()) and
                tree_digest(tensor) == item['outbox_tensor_digest'], 'original typed bounded emission')
            raw = tensor.detach().contiguous().numpy().astype('<f4', copy=False).tobytes()
            offset = sum(r['entry']['bytes'] for r in saved)
            require(entry['offset'] == offset and entry['encoding'] == 'float32-little-endian-C' and
                identity(raw) == {k:entry[k] for k in ('bytes', 'sha256')} and
                raw == raw_output[offset:offset+len(raw)], 'actual outbox equals exact serialized output bytes')
            saved.append(dict(entry=entry, operation_id=item['operation_id'],
                typed_tensor_sha256=tree_digest(tensor), outbox_emission_digest=value['emission_digest'],
                emission_equals_output_bytes=True, process_id=value['process_id'],
                outbox_acknowledged=value['acknowledged']))
    require([r['entry'] for r in saved] == report['output']['entries'] and
        [(r['entry']['kind'], r['entry']['frame']) for r in saved] ==
        [('image', 4)]+[('video', k) for k in range(4, 8)] and
        sum(r['entry']['bytes'] for r in saved) == len(raw_output) == 52288,
        'exact five committed future-targeted outputs with no hidden tail')
    require(identity(read(db_path)) == db_pin and owner.inspect('future-collection') == observed and
        read(directory/'CAPTURE_RESULT.json', expected_result_pin) == raw_report and
        read(directory/'TRACE.jsonl', trace_pin) == raw_trace and
        read(directory/'EMISSIONS.f32', output_pin) == raw_output,
        'readback leaves every original evidence file and owner unchanged')
    return dict(schema='hepta.future-owner-outbox-readback.v1', passed=True, complete=True,
        collector_source_generation=source_generation, readback_source_generation=source_generation,
        capture_result_identity=expected_result_pin, request_id=request['request_id'],
        capture_id=request['capture_id'], split=request['split'], window_start=request['window_start'],
        past_rgb_sha256=request['past_sha256'], model_family_generation=report['model_family_generation'],
        selected_plan_digest=digest(plan), execution_bindings_sha256=digest(bindings),
        owner_database_before=db_pin, owner_database_after=db_pin, owner_state_sha256=digest(observed),
        owner_bindings_sha256=digest({kind:row['binding'] for kind,row in processes.items()}),
        committed_batch_count=12, all_batch_tickets_match_plan=True,
        trace_identity=trace_pin, output_identity=output_pin, entries=saved,
        owner_operations=total_operations, controller_terminal=True, all_members_stopped=True,
        neural_calls=0, raw_inputs_read=0, future_values_read=False,
        process_id=os.getpid(), readback_seconds=time.perf_counter()-began)
