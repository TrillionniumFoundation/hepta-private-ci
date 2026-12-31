"""Actual exit after video output two commits; fresh DB-only continuation."""
from dataclasses import asdict, replace
import os
from pathlib import Path
import torch
from durable_state_v1.budget_types import BudgetError, Cost
from durable_state_v1.durable_owner import DurableOwner
from forward_common import (CRASH_CODE, FULL_COST, KINDS, LOST_OPERATION, OLD_RAW,
    PREFIX_COST, SUFFIX_COST, bounded_partial_evidence, final_owner, identity, prefix, register, request_check,
    restore, save_private, suffix, totals, write_json)
from forward_meter import ForwardMeter
from state_codec import tree_digest


class ExitAfterCommit(DurableOwner):
    def complete_state(self, ticket, state_digest, payload, emission=b"", outcome="succeeded"):
        result = super().complete_state(ticket, state_digest, payload, emission, outcome)
        if ticket.operation_id == LOST_OPERATION:
            view = self.inspect(ticket.frontier.run_id)
            record = dict(schema="hepta.video-forward-committed-exit.v1", pid=os.getpid(),
                operation_id=ticket.operation_id, exit_code=CRASH_CODE,
                complete_transaction_returned=True, bridge_returned_to_caller=False,
                no_manual_tensor_snapshot_written=True, committed_frontier=asdict(result), owner=view,
                measured_model_forwards=self.meter.rows, measured_totals=totals(self.meter.rows),
                global_cpu_rng_unchanged=torch.equal(self.rng_before, torch.get_rng_state()),
                parameters_unchanged=self.stores.parameters() == self.parameters_before,
                storage=self.storage_receipt(ticket.frontier.run_id))
            write_json(self.output/"COMMITTED_EXIT.json", record)
            os._exit(CRASH_CODE)
        return result


def crash(args, stores, output):
    request = request_check(args, stores)
    owner = ExitAfterCommit(request["owner_path"])
    owner.meter = ForwardMeter(stores.models)
    processes, raw_counts = {}, dict(whole_loader_attempts=0)
    args.partial_evidence = lambda:bounded_partial_evidence("crash", owner, request["run_id"],
        owner.meter, processes, raw_counts)
    raw_counts["whole_loader_attempts"] += 1
    inputs = stores.raw_inputs()
    if {kind:tree_digest(value) for kind,value in inputs.items()} != request["input_digests"]:
        raise ValueError("crash worker four-request input identity")
    owner.output, owner.stores = output, stores
    owner.rng_before, owner.parameters_before = args.rng_before, stores.parameters()
    processes = register(owner, request["run_id"], stores, request["input_digests"])
    prefix(processes, inputs)
    raise RuntimeError("frozen video post-commit exit point was not reached")


def resume(args, stores, output):
    request = request_check(args, stores)
    absent = {name:not (Path(args.private_inputs)/name).exists() for name in OLD_RAW}
    absent["video.context.u8"] = not (Path(args.video_inputs)/"video.context.u8").exists()
    if not all(absent.values()):
        raise ValueError("fresh resume directory contains original media")
    raw_calls = [0]
    def forbidden_raw(*args, **kwargs):
        raw_calls[0] += 1
        raise ValueError("raw input access is forbidden during DB-only continuation")
    stores.raw_inputs = stores.old.raw_inputs = stores.video.raw_input = forbidden_raw
    owner = DurableOwner(request["owner_path"])
    before = owner.inspect(request["run_id"])
    expected_remaining = {axis:FULL_COST[axis]-PREFIX_COST[axis] for axis in FULL_COST}
    if (before["run"]["used_operations"] != 16 or len(before["operations"]) != 16
            or before["run"]["remaining"] != expected_remaining or len(before["processes"]) != 4
            or any(p["epoch"] != 0 or p["status"] != "active" for p in before["processes"])):
        raise ValueError("expected committed four-request crash frontier")
    meter = ForwardMeter(stores.models)
    processes = {}
    args.partial_evidence = lambda:bounded_partial_evidence("resume", owner, request["run_id"],
        meter, processes, dict(forbidden_raw_loader_attempts=raw_calls[0]))
    processes = restore(owner, request["run_id"], stores, request["input_digests"])
    after_restore = owner.inspect(request["run_id"])
    if after_restore["run"] != before["run"] or any(p.frontier.epoch != 1 for p in processes.values()):
        raise ValueError("restore changed shared budget or did not fence each old process")
    video = processes["video"]
    first, second = video.committed_emission(LOST_OPERATION), video.committed_emission(LOST_OPERATION)
    if (not torch.equal(first, second) or first.numel()*first.element_size() != 12288
            or not torch.equal(first, video.payload["history"][-1])
            or not torch.equal(first, video.payload["pending"])
            or not torch.equal(video.payload["state"]["last"], video.payload["history"][-2])
            or len(video.payload["history"]) != 2 or video.frontier.revision != 4
            or video.payload["phase"] != "ADVANCE_READY"):
        raise ValueError("committed video output/pending/last not recovered from the database")
    stored = owner.read_committed(request["run_id"], LOST_OPERATION, video.binding)
    acknowledge = owner.acknowledge(request["run_id"], LOST_OPERATION, video.binding, stored["emission_digest"])
    repeated = owner.acknowledge(request["run_id"], LOST_OPERATION, video.binding, stored["emission_digest"])
    if not acknowledge or repeated or owner.inspect(request["run_id"])["run"] != before["run"]:
        raise ValueError("local outbox acknowledgement changed shared budget")
    negatives = {}
    for name,frontier,operation in (("stale_video_epoch", replace(video.frontier, epoch=0), "stale-video-probe"),
                                   ("duplicate_video_output", video.frontier, LOST_OPERATION)):
        view = owner.inspect(request["run_id"])
        physical = {kind:dict(row) for kind,row in meter.rows.items()}
        try:
            owner.admit(frontier, operation, "advance", Cost(**video.adapter.quote("advance", video.payload)))
        except BudgetError:
            negatives[name] = owner.inspect(request["run_id"]) == view and meter.rows == physical
        else:
            raise ValueError("stale or duplicate video admission accepted")
    zero_model_work = totals(meter.rows) == dict(dense_macs=0, neural_calls=0, events=0)
    records = suffix(processes)
    meter.close()
    payloads = {kind:p.payload for kind,p in processes.items()}
    saved = save_private(output/"FINAL_PAYLOADS.pt", payloads)
    final = final_owner(owner, request["run_id"])
    checks = dict(recovery_and_outbox_reads_did_not_call_model=zero_model_work,
        raw_input_loader_not_invoked=raw_calls[0] == 0, all_raw_files_absent=all(absent.values()),
        stale_duplicate_rejected_without_mutation=all(negatives.values()),
        resumed_actual_cost=totals(meter.rows) == {a:SUFFIX_COST[a] for a in totals(meter.rows)},
        suffix_actions=len(records) == 28, all_final_epochs_one=all(p["epoch"] == 1 for p in final["processes"]))
    return dict(schema="hepta.video-forward-fresh-resume.v1", passed=all(checks.values()),
        checks=checks, pid=os.getpid(), request_identity=identity(args.request),
        model_generations=stores.generations, parameter_digests=stores.parameters(),
        source_freeze_sha256=args.freeze_sha256, raw_inputs_absent=absent,
        raw_input_loader_invocations=raw_calls[0], manual_snapshot_files_read=0,
        recovered_operation=LOST_OPERATION, recovered_tensor_digest=tree_digest(first),
        recovered_logical_bytes=12288, repeated_outbox_read_equal=True,
        local_acknowledgement=True, external_delivery_acknowledged=False,
        independent_member_epoch_restores=True, all_member_atomic_restore_claim=False,
        measured_model_forwards=meter.rows, measured_totals=totals(meter.rows),
        physical_records=records, final_payloads=saved,
        final_state_digests={kind:tree_digest(value) for kind,value in payloads.items()},
        negative_cases=negatives, owner=final, storage=owner.storage_receipt(request["run_id"]))
