"""Reference original cached prefixes and the E_t+C stream, with every decode metered."""
import json
import torch
from structured_cases import PROFILE
from structured_common import (close_record, flat_states, new_stream, state_tensor)
from structured_meter import active

def original_reference(ev, kind, model, value, lengths):
    ev.emit(kind+".original_reference")
    capture = {}
    def receive(module, args, output):
        if capture:
            raise AssertionError("one original stem invocation")
        capture["output"] = output
    handle = model.stem.register_forward_hook(receive)
    try:
        result = model(value,trace=True) if kind == "image" else model(value,lengths,trace=True)
    finally:
        handle.remove()
    stem = capture["output"]
    cache = stem["cache"]
    if set(cache["blocks"]) != {0,1}:
        raise ValueError("original canonical layer cache")
    embedding = cache["embedding"]
    steps, valid = PROFILE[kind]["events"], PROFILE[kind]["valid_events"]
    name = kind+".reference_prefixes.pt"
    retained = ev.private_stage(name,dict(outputs=[],states=[],embedding=embedding))
    records = []
    ev.live[kind+".reference_prefixes"] = records
    with torch.no_grad():
        for prefix in range(steps+1):
            ev.check()
            if prefix == 0:
                states = tuple((torch.full_like(embedding[:,0,:],.5),
                                torch.full_like(embedding[:,0,:],.5)) for _ in range(2))
            else:
                index = min(prefix,valid)-1
                states = tuple(tuple(cache["blocks"][layer][key][:,index,:]
                    for key in ("b","ready")) for layer in range(2))
            output = (model.decode(torch.cat(flat_states(states),dim=-1)) if prefix < valid
                      else result["reconstruction"])
            retained["outputs"].append(output.detach().clone())
            retained["states"].append(state_tensor(states).clone())
            records.append(dict(prefix=prefix, original_cache_event=min(prefix,valid),
                actual_decoder_called_for_prefix=prefix < valid,
                original_terminal_result_reused=prefix >= valid,
                finite=bool(torch.isfinite(output).all())))
    retained["outputs"] = torch.stack(retained["outputs"])
    retained["states"] = torch.stack(retained["states"])
    retained["metadata_json"] = json.dumps(records,sort_keys=True,allow_nan=False)
    ev.flush_private(name)
    ev.emit(kind+".original_prefixes_retained",dict(prefixes=len(records),
        additional_decoder_calls=valid, reused_terminal_entries=steps-valid+1))
    return dict(result=result, embedding=embedding, states=retained["states"],
                outputs=retained["outputs"], prefix_records=records)

def structured_prefixes(ev, kind, model, head, value, lengths, source_sha, reference):
    ev.emit(kind+".structured_prefixes")
    stream = new_stream(ev,kind,"zero_head_prefix_identity",model,head,source_sha)
    name = kind+".structured_prefixes.pt"
    retained = ev.private_stage(name,dict(outputs=[],states=[]))
    checks = []
    ev.live[kind+".structured_prefixes"] = checks
    with active(ev,stream):
        stream.encode_once(value,lengths)
        embedded = close_record(stream.embedding,reference["embedding"])
        zero_context = bool(torch.equal(stream.context,torch.zeros_like(stream.context)))
        zero_head = all(bool(torch.count_nonzero(p)==0) for p in head.parameters())
        ev.live[kind+".encoder_identity"] = dict(embedding=embedded,
            context_exact_zero=zero_context, head_exact_zero=zero_head)
        for prefix in range(PROFILE[kind]["events"]+1):
            if prefix:
                stream.advance_one()
            decoded = stream.decode()
            actual_state = state_tensor(stream.states)
            row = dict(prefix=prefix, valid_prefix=min(prefix,PROFILE[kind]["valid_events"]),
                states=close_record(actual_state,reference["states"][prefix]),
                output=close_record(decoded["reconstruction"],reference["outputs"][prefix]))
            row["passed"] = row["states"]["passed"] and row["output"]["passed"]
            checks.append(row)
            retained["outputs"].append(decoded["reconstruction"].detach().clone())
            retained["states"].append(actual_state.clone())
            ev.auxiliary[kind]["prefix_records"] += 1
    retained.update(outputs=torch.stack(retained["outputs"]),states=torch.stack(retained["states"]),
        embedding=stream.embedding,context=stream.context,valid_steps=stream.valid_steps,
        metadata_json=json.dumps(checks,sort_keys=True,allow_nan=False))
    ev.flush_private(name)
    report = dict(prefixes=checks, embedding=embedded, context_exact_zero=zero_context,
        head_exact_zero=zero_head, last_valid_events=PROFILE[kind]["valid_events"],
        passed=all(row["passed"] for row in checks) and embedded["passed"] and zero_context and zero_head)
    ev.emit(kind+".structured_prefixes_retained",dict(passed=report["passed"],prefixes=len(checks)))
    return stream,decoded,report
