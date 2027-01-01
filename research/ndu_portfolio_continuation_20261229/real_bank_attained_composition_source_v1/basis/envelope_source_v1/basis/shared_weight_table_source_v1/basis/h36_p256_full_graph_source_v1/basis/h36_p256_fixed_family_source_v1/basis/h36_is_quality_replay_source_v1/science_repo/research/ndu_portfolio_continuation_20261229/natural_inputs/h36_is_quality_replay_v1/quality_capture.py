"""Read two real historical owner outputs; no dispatch, restore, ack, or model call."""
from dataclasses import asdict
import sys

from .quality_basis import source_generation, verify_basis
from .quality_contract import (COUNTS, KINDS, MAX_RECORD_BYTES, PURPOSE, SCHEMA,
    QualityEvidence, _TOKEN, begin, canonical, check_row, check_scope, digest,
    failed, identifier, integer, need, score_pair, take)


def tensor_bytes(value, kind):
    import torch
    shape = (1, 28, 28) if kind == "image" else (1, 4096)
    need(sys.byteorder == "little" and type(value) is torch.Tensor
         and value.device.type == "cpu" and value.dtype == torch.float32
         and tuple(value.shape) == shape and bool(torch.isfinite(value).all()),
         "ORIGINAL_CPU_F32_SHAPE")
    raw = value.detach().contiguous().numpy().tobytes(order="C")
    need(len(raw) == 4*COUNTS[kind], "TENSOR_BYTE_COUNT")
    return raw


def _readout_ticket(batch, run_id, batch_id, kind):
    from four_modal_joint_v1 import four_contract as old
    need(type(batch) is dict and set(batch) == {"run_id", "batch_id", "outcome", "tickets"}
         and batch["run_id"] == run_id and batch["batch_id"] == batch_id
         and batch["outcome"] == "committed", "COMMITTED_SOURCE_BATCH")
    tickets = batch["tickets"]
    need(type(tickets) is list and len(tickets) == 2, "ORIGINAL_TWO_TICKETS")
    control, member = tickets
    for ticket, process, action in ((control, "controller", "dispatch"), (member, kind, "readout")):
        need(type(ticket) is dict and set(ticket) == {"frontier", "operation_id", "action", "cost"},
             "ACTUAL_TICKET")
        frontier = ticket["frontier"]
        need(type(frontier) is dict and frontier.get("run_id") == run_id
             and frontier.get("process_id") == process
             and ticket["operation_id"] == batch_id+":"+process
             and ticket["action"] == action, "SOURCE_BATCH_ACTION")
        expected = (0, 0, 0, 0) if process == "controller" else old.NEXT_COST[kind+".readout"]
        need(type(ticket["cost"]) is dict and set(ticket["cost"]) == set(old.AXES)
             and all(type(v) is int for v in ticket["cost"].values())
             and ticket["cost"] == dict(zip(old.AXES, expected)), "ORIGINAL_TICKET_COST")
    return member


def capture_historical_quality(owner, run_id, slots, registry, native_identity, *, work, trace):
    """An offline observation. Old paid work is not credited to any new run."""
    begin(work, trace, (owner, run_id, slots, registry, native_identity))
    try:
        from four_modal_joint_v1.four_registry import FourRegistry
        from four_modal_ndu_joint_v1.native import NativeIdentity
        from four_modal_ndu_joint_v1 import portfolio as old_portfolio
        from four_modal_joint_v1 import four_contract as old
        from joint_state_v1.joint_owner import JointOwner
        from durable_real_forward_v1.durable_bridge import decode
        from state_codec import tree_digest
        need(type(owner) is JointOwner and type(registry) is FourRegistry
             and type(native_identity) is NativeIdentity, "ORIGINAL_NOMINAL_TYPES")
        identifier(run_id)
        trace["source_owner_reads"] = dict(batch=0, committed_output=0)
        trace["raw_target_reads"] = dict(image=0, speech=0, text=0, video=0)
        trace["new_model_calls"], trace["native_calls"] = 0, 0
        trace["online_prepaid_admission_supported"] = False
        need(type(slots) is tuple and len(slots) == 2, "TWO_SOURCE_SLOTS")
        for slot in slots:
            integer(slot, 0, 35, "SOURCE_SLOT")
        need(slots[0] != slots[1], "DISTINCT_SOURCE_SLOTS")
        generation = source_generation(work, trace)
        basis = verify_basis(work, trace)
        take(work, trace, "original_objective")
        source_objective = old.digest(old_portfolio.objective(registry, native_identity))
        adapters = registry.adapters(source_objective)
        take(work, trace, "parameters_before")
        parameters = registry.parameter_digests()
        records, losses, observations = {}, [], []
        trace["observations"], trace["scores"] = observations, {}
        for kind, slot in zip(KINDS, slots):
            adapter, binding = adapters[kind]
            batch_id = "four-ndu-slot-"+str(slot).zfill(2)
            operation_id = batch_id+":"+kind
            take(work, trace, "source_batch")
            trace["source_owner_reads"]["batch"] += 1
            batch = owner.inspect_batch(run_id, batch_id)
            ticket = _readout_ticket(batch, run_id, batch_id, kind)
            take(work, trace, "source_output")
            trace["source_owner_reads"]["committed_output"] += 1
            committed = owner.read_committed(run_id, operation_id, binding)
            observations.append(dict(kind=kind, batch=batch, committed=committed))
            need(committed["process_id"] == kind and committed["operation_id"] == operation_id
                 and committed["outcome"] == "stopped" and committed["acknowledged"] is False
                 and type(committed["emission"]) is bytes
                 and 0 < len(committed["emission"]) <= 4194304, "RETAINED_REAL_READOUT")
            need(digest(committed["emission"]) == committed["emission_digest"], "OUTBOX_BYTES")
            take(work, trace, "decode_original_output")
            output = decode(committed["emission"])
            output_raw = tensor_bytes(output, kind)
            take(work, trace, "original_target_read")
            trace["raw_target_reads"][kind] += 1
            source = registry.raw_input(kind)
            adapter.validate_raw_input(source)
            target = source if kind == "image" else source["waveforms"]
            valid = 784 if kind == "image" else int(source["lengths"].item())
            target_raw = tensor_bytes(target, kind)
            row_trace = {}; trace["scores"][kind] = row_trace
            loss = score_pair(kind, target_raw, output_raw, valid, work=work, trace=row_trace)
            losses.append(loss)
            records[kind] = dict(operation_id=operation_id, batch_id=batch_id,
                source_binding=asdict(binding), ticket=ticket, state_digest=committed["state_digest"],
                encoded_emission_digest=committed["emission_digest"],
                emission_tree_digest=tree_digest(output), target_tree_digest=tree_digest(source),
                target_f32_le=target_raw.hex(), output_f32_le=output_raw.hex(), valid_count=valid,
                loss=dict(numerator=loss.numerator, denominator=loss.denominator))
            take(work, trace, "source_batch_after")
            trace["source_owner_reads"]["batch"] += 1
            need(owner.inspect_batch(run_id, batch_id) == batch, "SOURCE_BATCH_CHANGED")
            take(work, trace, "source_output_after")
            trace["source_owner_reads"]["committed_output"] += 1
            need(owner.read_committed(run_id, operation_id, binding) == committed,
                 "SOURCE_OUTPUT_CHANGED")
        take(work, trace, "parameters_after")
        need(registry.parameter_digests() == parameters, "SOURCE_PARAMETERS_CHANGED")
        need(source_generation(work, trace) == generation
             and verify_basis(work, trace) == basis, "SOURCE_FILES_CHANGED")
        scope = dict(purpose=PURPOSE, source_run_id=run_id,
            registry_generation=registry.generation, source_objective=source_objective,
            resource_digest=registry.resource_digest, request_support_digest=old.digest(registry.support()),
            parameter_digests=parameters, native_identity=asdict(native_identity),
            source_generation=generation, basis_generation=basis,
            target_visibility="ORIGINAL_OBSERVED_RECONSTRUCTION_INPUTS",
            historical_not_live_snapshot=True, upstream_cost_rebased=False)
        check_scope(scope)
        for kind in KINDS:
            check_row(kind, records[kind], scope)
        raw = canonical(dict(schema=SCHEMA, scope=scope, records=records))
        need(len(raw) <= MAX_RECORD_BYTES, "PRIVATE_QUALITY_RECORD_CAP")
        result = QualityEvidence(raw, tuple(losses), token=_TOKEN)
        trace["provisional"] = result
        take(work, trace, "capture_return")
        trace["returned"] = True
        return result
    except BaseException as error:
        failed(trace, error)
        raise
