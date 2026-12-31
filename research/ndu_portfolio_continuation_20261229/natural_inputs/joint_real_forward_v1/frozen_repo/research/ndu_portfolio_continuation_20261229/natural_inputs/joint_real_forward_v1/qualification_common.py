"""Fixed identities and semantic projections for the joint real-model probe."""
import json
import os
from pathlib import Path
import struct

import torch

import contract as prior
from durable_real_forward_v1.qualification_common import (
    WEIGHT_FILES, identity, meter_totals, sha, write_json, write_payloads)
from joint_real_forward_v1.joint_bridge import resource_profile
from joint_real_forward_v1.ndu_contract import objective, state_key
from state_codec import tree_digest
from qualification_helpers import GlobalMeter


MAC_BUDGET = 1_610_000
NATIVE_SHA256 = 'ca7ae31b490aa7e9cde54610768b0a061e97208f978778df01f3949c871e5321'
CRASH_CODE = 71
MODEL_KINDS = prior.KINDS
FINAL_PROGRESS = [32, 2, 0]
EXPECTED_TOTALS = dict(dense_macs=1607168, neural_calls=18, events=107)
RAW_BY_KIND = dict(text=('text.tokens.u8',), image=('image.pixels.u8',),
                   speech=('speech.pcm.s16le', 'speech.valid.u32le'))

FAILURE_CONTEXT_LIMIT = 1_048_576


class FailureContext:
    """Exception evidence only; never retry work or serialize model Tensor data."""
    def __init__(self, mode):
        self.mode = mode
        self.owner = self.meter = self.native = self.controller = None
        self.raw_counter = None
        self.whole_raw_calls = 0
        self.run_ids = []

    def capture(self):
        record = dict(schema='hepta.joint-real-bounded-failure-context.v1', mode=self.mode,
            pid=os.getpid(), per_process_instrumentation=True,
            byte_limit=FAILURE_CONTEXT_LIMIT, size_encoding='compact JSON',
            physical_work_recovered_after_hard_kill=False,
            captured_fields={}, field_errors={}, omitted_fields={})
        remaining = FAILURE_CONTEXT_LIMIT-65536

        def field(name, read):
            nonlocal remaining
            try:
                value = read()
                raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
                if len(raw) > remaining:
                    record['omitted_fields'][name] = dict(bytes=len(raw), sha256=sha(raw),
                        reason='bounded evidence limit; original owner/log artifacts retained')
                    return
                record['captured_fields'][name] = json.loads(raw)
                remaining -= len(raw)
            except BaseException as error:
                record['field_errors'][name] = dict(error_type=type(error).__name__, error=str(error)[:512])

        field('measured_model_forwards', lambda: None if self.meter is None else self.meter.rows)
        field('admission_observations', lambda: None if self.meter is None else self.meter.admission_observations)
        field('whole_raw_loader_attempts', lambda: self.whole_raw_calls)
        field('selective_raw_loader_attempts', lambda: None if self.raw_counter is None else self.raw_counter())
        field('native_solver_attempts', lambda: None if self.native is None else self.native.calls)
        field('joint_history', lambda: None if self.controller is None else self.controller.joint.history)
        field('controller_status', lambda: None if self.controller is None else dict(
            phase=self.controller.joint.control.get('phase'), slot=self.controller.joint.control.get('slot'),
            progress=self.controller.joint.control.get('progress'), failed=self.controller.joint.failed,
            pending_present=self.controller.joint.pending is not None))
        if self.owner is not None:
            for run_id in self.run_ids[:2]:
                field('owner_'+run_id, lambda run_id=run_id: self.owner.inspect(run_id))
        raw = json.dumps(record, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
        if len(raw) > FAILURE_CONTEXT_LIMIT:
            raise ValueError('bounded failure evidence framing exceeded')
        return record


class AdmissionMeter(GlobalMeter):
    """Independently observe durable joint admission at every neural root entry."""
    def __init__(self, models, owner, run_id):
        super().__init__(models)
        self.admission_observations = []
        for kind, model in models.items():
            def check(module, args, kind=kind):
                view = owner.inspect(run_id)
                members = {row['process_id']: row for row in view['processes']}
                control, actual = members['controller'], members[kind]
                operation = actual['pending_operation']
                if (control['status'] != 'pending' or actual['status'] != 'pending'
                        or not operation or not operation.endswith(':'+kind)):
                    raise ValueError('actual neural root entered without joint admission')
                batch_id = operation.rsplit(':', 1)[0]
                batch = owner.inspect_batch(run_id, batch_id)
                if (control['pending_operation'] != batch_id+':controller'
                        or batch['outcome'] != 'pending'
                        or [t['frontier']['process_id'] for t in batch['tickets']] != ['controller', kind]):
                    raise ValueError('neural root is not owned by the pending coordinator batch')
                self.admission_observations.append(dict(kind=kind, batch_id=batch_id,
                    operation_id=operation, used_operations=view['run']['used_operations'],
                    remaining=view['run']['remaining'], epoch=actual['epoch'], revision=actual['revision']))
            roots = (model,) if kind == 'text' else (model.stem, model.decoder)
            for module in roots:
                self.handles.append(module.register_forward_pre_hook(check))


def request_check(args, store):
    raw = Path(args.request).read_bytes()
    if len(raw) > 65536 or sha(raw) != args.request_sha256:
        raise ValueError('frozen bounded process request required')
    request = json.loads(raw)
    keys = {'schema', 'owner_path', 'run_id', 'input_digests', 'model_generation',
            'objective_digest', 'resource_profile_digest', 'parent_pid', 'source_digest',
            'source_freeze_sha256', 'native_sha256', 'mac_budget'}
    if (set(request) != keys or request['schema'] != 'hepta.joint-real-resume-request.v1'
            or request['run_id'] != 'crash-resume' or request['parent_pid'] == os.getpid()
            or set(request['input_digests']) != set(MODEL_KINDS)
            or request['model_generation'] != store.generation
            or request['objective_digest'] != prior.digest(objective(MAC_BUDGET))
            or request['resource_profile_digest'] != prior.digest(resource_profile())
            or request['source_freeze_sha256'] != args.freeze_sha256
            or request['native_sha256'] != NATIVE_SHA256 or request['mac_budget'] != MAC_BUDGET
            or request['source_digest'] != args.core_sha256):
        raise ValueError('immutable joint resume request mismatch')
    return request


def remaining_input_kinds(control):
    """The declared successful policy path determines first-use input needs."""
    plan = json.loads(control['plan_json'])
    progress, result = tuple(control['progress']), set()
    for slot in range(control['slot'], prior.HORIZON):
        action = plan[state_key(slot, progress)]
        if action.endswith('.initialize'):
            result.add(action.split('.')[0])
        progress = dict(prior.legal_actions(slot, progress, MAC_BUDGET))[action]
    return sorted(result)


class SelectiveRaw:
    def __init__(self, store, allowed, expected_digests):
        self.store, self.allowed, self.expected = store, set(allowed), expected_digests
        self.calls = {kind: 0 for kind in MODEL_KINDS}

    def __call__(self, kind):
        if kind not in self.allowed or self.calls[kind]:
            raise ValueError('raw input unavailable or already initialized in this process')
        self.calls[kind] += 1
        if kind == 'text':
            value = torch.tensor([list(self.store.read('text.tokens.u8'))], dtype=torch.int64)
        elif kind == 'image':
            raw = self.store.read('image.pixels.u8')
            value = torch.frombuffer(bytearray(raw), dtype=torch.uint8).reshape(1, 28, 28).float().div(255)
        elif kind == 'speech':
            raw, lengths = self.store.read('speech.pcm.s16le'), self.store.read('speech.valid.u32le')
            value = dict(waveforms=torch.frombuffer(bytearray(raw), dtype=torch.int16).reshape(1, 4096).float().div(32768),
                         lengths=torch.tensor(struct.unpack('<I', lengths), dtype=torch.int64))
        else:
            raise ValueError('unknown raw input kind')
        if tree_digest(value) != self.expected[kind]:
            raise ValueError('selectively loaded input differs from frozen request')
        return value


def semantic_control(control):
    rows = [json.loads(raw) for raw in control['slot_records']]
    keys = ('process_id', 'operation_id', 'action', 'quoted_cost', 'observed_cost',
            'outcome', 'state_digest', 'emission_digest')
    slots = []
    for row in rows:
        slots.append({**{k: row[k] for k in ('slot', 'progress_before', 'action', 'progress_after', 'fee_ticks')},
                      'physical_records': [{k: p[k] for k in keys} for p in row['physical_records']]})
    cleanup = [{k: p[k] for k in keys} for p in map(json.loads, control['cleanup_records'])]
    native = json.loads(control['native_result_json'])
    return dict(phase=control['phase'], slot=control['slot'], progress=control['progress'],
        objective_digest=control['objective_digest'], model_state_digests=control['model_state_digests'],
        plan_digest=control['plan_digest'], graph_digest=control['graph_digest'],
        setup_work=control['setup_work'], setup_fee_ticks=control['setup_fee_ticks'],
        native={k: native[k] for k in ('input_sha256', 'output_sha256', 'optimal', 'policy',
                                     'gap_upper', 'completed_operations', 'numerical_gate_passed')},
        slots=slots, cleanup=cleanup)


def accounting_projection(view):
    """Management epochs, wall clocks and controller byte identities are distinct."""
    operations = []
    for row in view['operations']:
        ticket = row['ticket']
        operations.append(dict(operation_id=row['operation_id'], process_id=row['process_id'],
            action=ticket['action'], cost=ticket['cost'], outcome=row['outcome'],
            result_digest=None if row['process_id'] == 'controller' else row['result_digest']))
    return dict(initial=view['run']['initial'], remaining=view['run']['remaining'],
                used_operations=view['run']['used_operations'], operations=operations)


def inspect_snapshots(owner, run_id):
    """Audit-only read. Recovery code must use restore_portfolio instead."""
    from durable_real_forward_v1.durable_bridge import decode
    with owner._connect() as db:
        return {row['process_id']: decode(row['payload']) for row in
                db.execute('SELECT process_id,payload FROM snapshots WHERE run_id=?', (run_id,))}
