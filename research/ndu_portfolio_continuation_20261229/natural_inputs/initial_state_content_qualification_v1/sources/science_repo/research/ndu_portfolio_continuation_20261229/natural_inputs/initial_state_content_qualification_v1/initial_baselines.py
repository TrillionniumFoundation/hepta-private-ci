"""Old-model/legacy controls with fixed raw content changes and no updates."""
import torch
from initial_common import (equal_readout, forward_value, readout_copy, same_tensor)
from initial_gradients import norm_summary


def run_baselines(model, adapters, kind, source, target, lengths, evidence):
    record = dict(kind=kind,status="STARTED",local_backward_attempts=0,local_backward_completed=0)
    evidence.live[kind+".legacy"] = record
    old_u,old_out,old_y,old_i,_ = forward_value(
        model,kind,source,target,lengths,evidence,"original",original=True)
    old = readout_copy(old_u,old_out,old_y,old_i)
    u,out,y,local,_ = forward_value(adapters["legacy_stream"],kind,source,target,lengths,evidence,"legacy_stream")
    record["original_vs_legacy_stream_bitwise"] = equal_readout(readout_copy(u,out,y,local),old)
    record["legacy_stream_initial_half"] = bool((out["initial"]["flat_state"]==.5).all())
    u,out,y,local,_ = forward_value(adapters["legacy_only"],kind,source,target,lengths,evidence,"legacy_only_base")
    fixed = readout_copy(u,out,y,local)
    record["legacy_only_initial_half"] = bool((out["initial"]["flat_state"]==.5).all())
    evidence.emit(kind+".legacy_only_local_backward.enter")
    record["local_backward_attempts"] += 1
    derivative, = torch.autograd.grad(local,[source],allow_unused=True)
    record["local_backward_completed"] += 1
    evidence.save_tensors(kind+".legacy_only.INPUT_LOCAL_GRADIENT.pt",dict(input_gradient=derivative))
    record["zero_head_initial_input_derivative"] = norm_summary(derivative)
    record["zero_head_initial_input_derivative_exact_zero"] = (
        derivative is not None and bool(torch.isfinite(derivative).all()) and bool((derivative==0).all()))
    if kind=="image":
        changed = 1-source.detach()
    else:
        mask = torch.arange(4096)[None,:] < lengths[:,None]
        changed = torch.where(mask,-source.detach(),source.detach())
    record["conditioning_input_really_changed"] = not same_tensor(changed,source)
    with torch.no_grad():
        u,out,y,local,_ = forward_value(adapters["legacy_only"],kind,changed,target,lengths,evidence,"legacy_only_changed")
    record["zero_head_initial_only_content_independent"] = equal_readout(
        readout_copy(u,out,y,local),fixed,include_initial=True)
    record["target_held_fixed"] = True
    record["original_utility"] = float(old["utility"])
    record["legacy_only_utility"] = float(fixed["utility"])
    record["passed"] = all(record[key] for key in (
        "original_vs_legacy_stream_bitwise","legacy_stream_initial_half","legacy_only_initial_half",
        "zero_head_initial_input_derivative_exact_zero","conditioning_input_really_changed",
        "zero_head_initial_only_content_independent"))
    record["status"] = "COMPLETED"
    evidence.write_json(kind+".LEGACY_CONTROLS.json",record)
    evidence.emit(kind+".legacy_controls.complete",dict(passed=record["passed"]))
    return record
