"""Real post-commit exit and restoration in an independent operating-system process."""
from dataclasses import replace
import json
import os
from pathlib import Path

import torch

from durable_state_v1.budget_types import BudgetError, Cost
from joint_state_v1.joint_owner import JointOwner
from joint_real_forward_v1.ndu_controller import NDUController
from joint_real_forward_v1.qualification_common import (
    CRASH_CODE, FINAL_PROGRESS, MAC_BUDGET, MODEL_KINDS, NATIVE_SHA256, RAW_BY_KIND,
    AdmissionMeter, SelectiveRaw, inspect_snapshots, meter_totals, remaining_input_kinds, request_check,
    semantic_control, write_json, write_payloads)
from native_runner import NativeRunner
from state_codec import tree_digest


class ExitAfterJointCommit(JointOwner):
    def complete_batch(self, batch_id, completions):
        completions = tuple(completions)
        result = super().complete_batch(batch_id, completions)
        lost = [item.ticket for item in completions if item.ticket.frontier.process_id == 'text'
                and item.ticket.action == 'readout' and item.ticket.frontier.revision == 10]
        if lost:
            run_id = lost[0].frontier.run_id
            snapshots = inspect_snapshots(self, run_id)
            control, text = snapshots['controller'], snapshots['text']
            if control['progress'][0] != 10 or len(text['history']) != 5:
                raise ValueError('frozen fifth-byte crash point mismatch')
            receipt = dict(schema='hepta.joint-real-committed-exit.v1', pid=os.getpid(),
                exit_code=CRASH_CODE, batch_id=batch_id, lost_operation=lost[0].operation_id,
                complete_transaction_returned=True, bridge_returned_to_caller=False,
                post_commit_audit_reads_database_snapshots=True, manual_tensor_snapshot_written=False,
                owner=self.inspect(run_id), control=control,
                model_states={k: tree_digest(snapshots[k]) for k in MODEL_KINDS},
                measured_model_forwards=self.meter.rows, measured_totals=meter_totals(self.meter.rows),
                admission_observations=self.meter.admission_observations,
                native_calls=self.native.calls, raw_input_calls=self.raw.calls,
                global_rng_unchanged=torch.equal(self.rng_before, torch.get_rng_state()),
                parameters_unchanged=self.parameters_before == self.store.parameter_digests(),
                storage=self.storage_receipt(run_id))
            write_json(self.output/'COMMITTED_EXIT.json', receipt)
            os._exit(CRASH_CODE)
        return result


def crash(args, store, output):
    evidence = args.failure_context
    request = request_check(args, store)
    owner = ExitAfterJointCommit(request['owner_path'])
    evidence.owner, evidence.run_ids = owner, [request['run_id']]
    owner.output, owner.store, owner.rng_before = output, store, args.rng_before
    owner.parameters_before = store.parameter_digests()
    owner.meter = AdmissionMeter(store.models, owner, request['run_id'])
    evidence.meter = owner.meter
    owner.raw = SelectiveRaw(store, MODEL_KINDS, request['input_digests'])
    evidence.raw_counter = lambda: owner.raw.calls
    owner.native = NativeRunner(args.native, NATIVE_SHA256)
    evidence.native = owner.native
    controller = NDUController.create(owner, request['run_id'], store, request['input_digests'],
                                      MAC_BUDGET, args.core_sha256, NATIVE_SHA256)
    evidence.controller = controller
    controller.setup(owner.native, output)
    if any(meter_totals(owner.meter.rows).values()):
        raise ValueError('setup unexpectedly ran a neural model')
    for _ in range(36):
        controller.dispatch(owner.raw)
    raise RuntimeError('fixed actual fifth-byte exit was not reached')


class ForbiddenNative:
    expected = NATIVE_SHA256
    calls = 0

    def solve(self, *args):
        self.calls += 1
        raise ValueError('recovery must never re-solve the committed plan')


def resume(args, store, output):
    evidence = args.failure_context
    request = request_check(args, store)
    owner = JointOwner(request['owner_path'])
    evidence.owner, evidence.run_ids = owner, [request['run_id']]
    before = owner.inspect(request['run_id'])
    meter = AdmissionMeter(store.models, owner, request['run_id'])
    evidence.meter = meter
    raw_all_calls = [0]
    def forbidden_all_raw():
        raw_all_calls[0] += 1
        evidence.whole_raw_calls += 1
        raise ValueError('whole-input reload is forbidden on resume')
    store.raw_inputs = forbidden_all_raw
    controller = NDUController.restore(owner, request['run_id'], store, request['input_digests'],
                                       MAC_BUDGET, args.core_sha256, NATIVE_SHA256)
    evidence.controller = controller
    joint = controller.joint
    initial_control_digest = joint.frontier.state_digest
    after = controller.observe()
    if before['run'] != after['run'] or any(row['epoch'] != 1 for row in after['processes']):
        raise ValueError('joint recovery changed budget or did not fence every member')
    allowed = remaining_input_kinds(joint.control)
    if 'text' in allowed or (Path(args.private_inputs)/'text.tokens.u8').exists():
        raise ValueError('original text input must not be available after fifth byte')
    raw_files = {name for names in RAW_BY_KIND.values() for name in names}
    actual = {name for name in raw_files if (Path(args.private_inputs)/name).exists()}
    expected = {name for kind in allowed for name in RAW_BY_KIND[kind]}
    if actual != expected:
        raise ValueError('fresh process has unexpected raw inputs')
    raw = SelectiveRaw(store, allowed, request['input_digests'])
    evidence.raw_counter = lambda: raw.calls
    last = json.loads(joint.control['slot_records'][-1])
    if last['action'] != 'text.readout' or joint.control['progress'][0] != 10:
        raise ValueError('controller did not restore the committed fifth byte')
    lost_operation = last['physical_records'][0]['operation_id']
    lost_batch = 'slot:'+str(last['slot']).zfill(2)
    first = joint.committed_emission('text', lost_operation)
    repeated = joint.committed_emission('text', lost_operation)
    text = joint.members['text']
    if not torch.equal(first, repeated) or int(first.item()) != text.payload['history'][-1]:
        raise ValueError('lost output did not replay from the durable outbox')
    stored = owner.read_committed(request['run_id'], lost_operation, text.binding)
    ack = owner.acknowledge(request['run_id'], lost_operation, text.binding, stored['emission_digest'])
    ack_again = owner.acknowledge(request['run_id'], lost_operation, text.binding, stored['emission_digest'])
    if ack is not True or ack_again is not False or owner.inspect(request['run_id'])['run'] != before['run']:
        raise ValueError('outbox acknowledgment refunded or changed budget')
    negative = {}
    quote = Cost(**text.adapter.quote('advance', text.payload))
    for label, batch, frontier, operation in (
        ('stale_epoch', 'probe-stale', replace(joint.frontier, epoch=0), 'probe-stale:controller'),
        ('duplicate_batch', lost_batch, joint.frontier, 'probe-batch:controller'),
        ('duplicate_operation', 'probe-operation', joint.frontier, lost_batch+':controller')):
        view = owner.inspect(request['run_id'])
        try:
            owner.admit_batch(batch, ((frontier, operation, 'dispatch', Cost()),
                (text.frontier, batch+':new-text', 'advance', quote)))
        except BudgetError:
            negative[label] = owner.inspect(request['run_id']) == view
        else:
            raise ValueError('joint owner accepted a stale or duplicate admission')
    native = ForbiddenNative()
    evidence.native = native
    try:
        controller.setup(native, output)
    except ValueError:
        negative['setup_rejected_after_restore'] = native.calls == 0
    else:
        raise ValueError('controller repeated its committed setup')
    zero_before_suffix = meter_totals(meter.rows) == dict(dense_macs=0, neural_calls=0, events=0)
    while joint.control['slot'] < 36:
        controller.dispatch(raw)
    final = controller.finish()
    meter.close()
    payloads = {kind: member.payload for kind, member in joint.members.items()}
    saved = write_payloads(output/'FINAL_PAYLOADS.pt', payloads)
    checks = dict(all_members_fenced=True, restored_without_replanning=native.calls == 0,
        original_text_input_absent=True, initialized_text_never_reencoded=raw.calls['text'] == 0,
        full_raw_loader_unused=raw_all_calls[0] == 0, all_negatives_rejected=all(negative.values()),
        replay_and_restore_no_model_calls=zero_before_suffix,
        complete_progress=joint.control['progress'] == FINAL_PROGRESS,
        all_members_stopped=all(row['status'] == 'stopped' for row in final['processes']))
    return dict(schema='hepta.joint-real-fresh-resume.v1', passed=all(checks.values()), checks=checks,
        pid=os.getpid(), source_freeze_sha256=args.freeze_sha256, native_calls=native.calls,
        initial_control_digest=initial_control_digest, recovered_operation=lost_operation,
        replay_digest=tree_digest(first), replay_bytes=first.numel()*first.element_size(),
        allowed_raw_kinds=allowed, raw_input_calls=raw.calls, full_raw_loader_calls=raw_all_calls[0],
        restored_model_payloads_via_owner=True, manual_tensor_snapshot_restore_reads=0,
        measured_model_forwards=meter.rows, measured_totals=meter_totals(meter.rows),
        admission_observations=meter.admission_observations,
        final_payloads=saved, final_state_digests={k: tree_digest(v) for k, v in payloads.items()},
        control=joint.control, semantic_control=semantic_control(joint.control),
        owner=final, storage=owner.storage_receipt(request['run_id']), negative_cases=negative,
        parameter_digests=store.parameter_digests(), external_delivery_acknowledged=False)
