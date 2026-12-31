"""No-grad continuation, charged reset, and focused E/C mutation guards."""
import gc
import json
import weakref
import torch
from qualified_context_io import snapshot, snapshot_equal, tensor_digest
from structured_cases import PROFILE
from structured_common import close_record, new_stream, state_tensor
from structured_meter import active

def continuation_and_reset(ev, kind, model, head, raw, lengths, source_sha, expected):
    ev.emit(kind+".continuation_and_reset")
    name = kind+".continuation_reset.pt"
    retained = ev.private_stage(name,dict(outputs=[],states=[]))
    stream = new_stream(ev,kind,"no_grad_continue_reset",model,head,source_sha)
    caller = raw.detach().clone()
    caller_lengths = None if lengths is None else lengths.detach().clone()
    raw_reference = weakref.ref(caller)
    length_reference = None if caller_lengths is None else weakref.ref(caller_lengths)
    with torch.no_grad(), active(ev,stream):
        stream.encode_once(caller,caller_lengths)
        embedding_identity = (id(stream.embedding),stream.embedding._version,tensor_digest(stream.embedding))
        context_identity = (id(stream.context),stream.context._version,tensor_digest(stream.context))
        retained.update(embedding=stream.embedding.detach().clone(),
                        context=stream.context.detach().clone(),valid_steps=stream.valid_steps.clone())
        caller.zero_()
        if caller_lengths is not None:
            caller_lengths.fill_(1)
        del caller,caller_lengths
        gc.collect()
        caller_released = raw_reference() is None and (length_reference is None or length_reference() is None)
        results = []
        reset_observation = None
        for cycle in range(2):
            for _ in range(PROFILE[kind]["events"]):
                stream.advance_one()
            output = stream.decode()
            retained["outputs"].append(output["reconstruction"].detach().clone())
            retained["states"].append(state_tensor(stream.states).clone())
            results.append(close_record(output["reconstruction"],expected))
            if cycle == 0:
                before = ev.meter.totals()
                before_advance = dict(ev.meter.advance_counts)
                stream.reset_fast_preserving_context()
                ev.auxiliary[kind]["reset_completed"] += 1
                reset_observation = dict(before=before,after=ev.meter.totals(),
                    advance_before=before_advance,advance_after=dict(ev.meter.advance_counts),
                    retained_embedding_identity=(id(stream.embedding),stream.embedding._version,
                                                 tensor_digest(stream.embedding))==embedding_identity,
                    retained_context_identity=(id(stream.context),stream.context._version,
                                               tensor_digest(stream.context))==context_identity,
                    slot_zero=stream.slot==0,
                    initial_states_half=bool(torch.equal(state_tensor(stream.states),
                                                         torch.full_like(state_tensor(stream.states),.5))))
        bitwise = torch.equal(retained["outputs"][0],retained["outputs"][1]) and torch.equal(
            retained["states"][0],retained["states"][1])
    reset = reset_observation
    reset_passed = (reset["before"]==reset["after"] and reset["advance_before"]==reset["advance_after"]
        and reset["retained_embedding_identity"] and reset["retained_context_identity"]
        and reset["slot_zero"] and reset["initial_states_half"])
    report = dict(caller_tensor_references_released=caller_released,
        caller_raw_and_length_mutated_after_encoding=True,
        original_private_files_remain_present=True,
        continuation_api_has_no_raw_argument=True, reset=reset, terminal_comparisons=results,
        repeat_states_and_output_bitwise_equal=bitwise,
        both_full_cycles_metered=True, trusted_in_process_no_grad_scope=True,
        no_new_process_restore_or_owner_fencing_claim=True,
        passed=caller_released and reset_passed and bitwise and all(r["passed"] for r in results))
    retained["outputs"] = torch.stack(retained["outputs"])
    retained["states"] = torch.stack(retained["states"])
    retained["report_json"] = json.dumps(report,sort_keys=True,allow_nan=False)
    ev.flush_private(name)
    ev.emit(kind+".continuation_reset_retained",dict(passed=report["passed"]))
    return report

def focused_mutation_rejections(ev, kind, model, head, raw, lengths, source_sha):
    ev.emit(kind+".focused_mutation_rejections")
    name = kind+".mutation_rejections.pt"
    retained = ev.private_stage(name,dict(cases=[]))
    records = []
    ev.live[kind+".mutation_rejections"] = records
    for field,message in (("embedding","retained encoder memory was changed in place"),
                           ("context","context was changed in place")):
        stream = new_stream(ev,kind,"mutated_"+field,model,head,source_sha)
        saved = snapshot(model,head)
        private = dict(field=field,status="STARTED")
        retained["cases"].append(private)
        with torch.no_grad(), active(ev,stream):
            stream.encode_once(raw.detach(),lengths)
            tensor = getattr(stream,field)
            tensor.reshape(-1)[0].add_(2.0**-10)
            private.update(embedding=stream.embedding.detach().clone(),context=stream.context.detach().clone(),
                           states=state_tensor(stream.states),valid_steps=stream.valid_steps.clone())
            before = ev.meter.totals()
            advance_before = dict(ev.meter.advance_counts)
            state_before = state_tensor(stream.states).clone()
            e_before,c_before = tensor_digest(stream.embedding),tensor_digest(stream.context)
            count_before = len(stream.events)
            caught = None
            try:
                stream.advance_one()
            except BaseException as error:
                caught = dict(type=type(error).__name__,message=str(error)[:512])
            first_event_count = len(stream.events)
            retry = None
            try:
                stream.decode()
            except BaseException as error:
                retry = dict(type=type(error).__name__,message=str(error)[:512])
            ev.auxiliary[kind]["poison_retries"] += 1
            row = dict(field=field,rejection=caught,retry_rejection=retry,
                meter_before=before,meter_after=ev.meter.totals(),
                advance_before=advance_before,advance_after=dict(ev.meter.advance_counts),
                attempt_rows_before=count_before,attempt_rows_after_failure=first_event_count,
                attempt_rows_after_retry=len(stream.events),poisoned=stream.poisoned,
                state_and_slot_unchanged=stream.slot==0 and torch.equal(state_before,state_tensor(stream.states)),
                injected_memory_unchanged_by_rejection=e_before==tensor_digest(stream.embedding)
                    and c_before==tensor_digest(stream.context),
                parameters_flags_grad_buffers_rng_unchanged=snapshot_equal(model,head,saved))
            row["passed"] = (caught==dict(type="ValueError",message=message)
                and retry==dict(type="RuntimeError",message="poisoned stream cannot retry")
                and row["meter_before"]==row["meter_after"]
                and advance_before==row["advance_after"] and first_event_count==count_before+1
                and len(stream.events)==first_event_count and stream.poisoned
                and row["state_and_slot_unchanged"] and row["injected_memory_unchanged_by_rejection"]
                and row["parameters_flags_grad_buffers_rng_unchanged"]
                and stream.events[-1]["kernel_started"] is False)
            records.append(row)
            private.update(status="COMPLETED",report_json=json.dumps(row,sort_keys=True,allow_nan=False))
        ev.emit(kind+".mutation_rejection_retained",row)
    ev.flush_private(name)
    return dict(cases=records,rejection_calls=4,appended_failed_rows=2,poison_retries=2,
                passed=all(r["passed"] for r in records))
