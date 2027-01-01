"""Actual exit after a committed output, followed by a new OS process."""
from dataclasses import asdict, replace
import os
from pathlib import Path

import torch

from durable_state_v1.budget_types import BudgetError, Cost
from durable_state_v1.durable_owner import DurableOwner
from durable_real_forward_v1.qualification_common import (CRASH_CODE, EXPECTED_PREFIX,
    EXPECTED_SUFFIX, KINDS, LOST_OPERATION, RAW_FILES, identity, meter_totals, owner_final,
    register, request_check, restore, write_json, write_payloads)
from qualification_helpers import GlobalMeter, prefix, suffix
from state_codec import tree_digest


class ExitAfterCommit(DurableOwner):
    def complete_state(self, ticket, state_digest, payload, emission=b'', outcome='succeeded'):
        result = super().complete_state(ticket, state_digest, payload, emission, outcome)
        if ticket.operation_id == LOST_OPERATION:
            view = self.inspect(ticket.frontier.run_id)
            record = dict(schema='hepta.durable-real-committed-exit.v1', pid=os.getpid(),
                operation_id=ticket.operation_id, exit_code=CRASH_CODE,
                complete_transaction_returned=True, bridge_returned_to_caller=False,
                no_manual_tensor_snapshot_written=True,
                committed_frontier=asdict(result), owner=view,
                measured_model_forwards=self.meter.rows,
                measured_totals=meter_totals(self.meter.rows),
                global_cpu_rng_unchanged=torch.equal(self.rng_before, torch.get_rng_state()),
                parameters_unchanged=self.store.parameter_digests() == self.parameters_before,
                storage=self.storage_receipt(ticket.frontier.run_id))
            write_json(self.output/'COMMITTED_EXIT.json', record)
            os._exit(CRASH_CODE)
        return result


def crash(args, store, output):
    request = request_check(args, store)
    owner = ExitAfterCommit(request['owner_path'])
    inputs = store.raw_inputs()
    if {k:tree_digest(v) for k,v in inputs.items()} != request['input_digests']:
        raise ValueError('crash worker input identity')
    owner.output = output
    owner.rng_before = args.rng_before
    owner.store = store
    owner.parameters_before = store.parameter_digests()
    owner.meter = GlobalMeter(store.models)
    processes = register(owner, request['run_id'], store, request['input_digests'])
    prefix(processes, inputs)
    raise RuntimeError('the frozen post-commit exit point was not reached')


def resume(args, store, output):
    request = request_check(args, store)
    absent = {name:not (Path(args.private_inputs)/name).exists() for name in RAW_FILES}
    if not all(absent.values()):
        raise ValueError('fresh resume input directory contains raw inputs')
    raw_calls = [0]
    def forbidden_raw_inputs():
        raw_calls[0] += 1
        raise ValueError('raw input access is forbidden in the resume path')
    store.raw_inputs = forbidden_raw_inputs
    owner = DurableOwner(request['owner_path'])
    before = owner.inspect(request['run_id'])
    if (before['run']['used_operations'] != 12 or len(before['operations']) != 12
            or any(p['epoch'] != 0 or p['status'] != 'active' for p in before['processes'])):
        raise ValueError('expected committed crash frontier')
    meter = GlobalMeter(store.models)
    processes = restore(owner, request['run_id'], store, request['input_digests'])
    after_restore = owner.inspect(request['run_id'])
    if (after_restore['run'] != before['run']
            or any(p.frontier.epoch != 1 for p in processes.values())):
        raise ValueError('restore changed budget or did not fence workers')
    text = processes['text']
    first = text.committed_emission(LOST_OPERATION)
    second = text.committed_emission(LOST_OPERATION)
    if (not torch.equal(first, second) or first.numel()*first.element_size() != 1
            or int(first.item()) != text.payload['history'][-1]
            or len(text.payload['history']) != 5 or text.frontier.revision != 10
            or text.payload['phase'] != 'ADVANCE_READY'):
        raise ValueError('committed output was not recovered from the outbox')
    stored = owner.read_committed(request['run_id'], LOST_OPERATION, text.binding)
    acknowledge = owner.acknowledge(request['run_id'], LOST_OPERATION, text.binding, stored['emission_digest'])
    repeated = owner.acknowledge(request['run_id'], LOST_OPERATION, text.binding, stored['emission_digest'])
    if not acknowledge or repeated or owner.inspect(request['run_id'])['run'] != before['run']:
        raise ValueError('local consumer acknowledgement changed budget')
    negatives = {}
    for name, frontier, operation in (
        ('stale_epoch', replace(text.frontier, epoch=0), 'stale-epoch-probe'),
        ('duplicate_operation', text.frontier, LOST_OPERATION)):
        view = owner.inspect(request['run_id'])
        try:
            owner.admit(frontier, operation, 'advance', Cost(**text.adapter.quote('advance', text.payload)))
        except BudgetError:
            negatives[name] = owner.inspect(request['run_id']) == view
        else:
            raise ValueError('owner accepted a stale or duplicate admission')
    zero_model_work = meter_totals(meter.rows) == dict(dense_macs=0, neural_calls=0, events=0)
    records = suffix(processes)
    meter.close()
    payloads = {kind:p.payload for kind,p in processes.items()}
    saved = write_payloads(output/'FINAL_PAYLOADS.pt', payloads)
    final = owner_final(owner, request['run_id'])
    checks = dict(replay_reads_did_not_call_model=zero_model_work,
        raw_input_loader_not_invoked=raw_calls[0] == 0, all_raw_files_absent=all(absent.values()),
        stale_and_duplicate_rejected_without_mutation=all(negatives.values()),
        resumed_actual_cost=meter_totals(meter.rows) == EXPECTED_SUFFIX,
        suffix_actions=len(records) == 24,
        all_final_epochs_one=all(p['epoch'] == 1 for p in final['processes']))
    return dict(schema='hepta.durable-real-fresh-resume.v1', passed=all(checks.values()),
        checks=checks, pid=os.getpid(), request_identity=identity(args.request),
        model_generation=store.generation, parameter_digests=store.parameter_digests(),
        source_freeze_sha256=args.freeze_sha256, raw_inputs_absent=absent,
        raw_input_loader_invocations=raw_calls[0], manual_snapshot_files_read=0,
        recovered_operation=LOST_OPERATION, recovered_tensor_digest=tree_digest(first),
        recovered_logical_bytes=first.numel()*first.element_size(),
        repeated_outbox_read_equal=True, local_acknowledgement=True,
        external_delivery_acknowledged=False, measured_model_forwards=meter.rows,
        measured_totals=meter_totals(meter.rows), physical_records=records,
        final_payloads=saved, final_state_digests={k:tree_digest(v) for k,v in payloads.items()},
        owner=final, storage=owner.storage_receipt(request['run_id']))
