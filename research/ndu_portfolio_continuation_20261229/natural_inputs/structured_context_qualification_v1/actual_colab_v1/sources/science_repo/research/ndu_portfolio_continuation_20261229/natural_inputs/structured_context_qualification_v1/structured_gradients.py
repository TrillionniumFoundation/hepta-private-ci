"""Original theta identity, the zero-head analytic chain, and fixed head finite differences."""
import json
import math
import torch
from qualified_context_io import norm
from structured_cases import (DIRECTION_SEEDS, STEP_SIZES, FD_ATOL, FD_RTOL,
    FD_RELATIVE_MAX, HEAD_NORM_MIN, LOSS_DIFFERENCE_EPS_MULTIPLIER, PROFILE)
from structured_common import (active_named, close_record, group_comparison,
    loss_for, new_stream, state_tensor)
from structured_meter import active

def identity_gradients(ev, kind, model, head, old_input, new_input, target, lengths,
                       reference, stream, decoded):
    ev.emit(kind+".gradient_identity")
    names, parameters = zip(*active_named(model))
    old_loss = loss_for(kind,reference["result"]["reconstruction"],target,lengths)
    old = ev.backward_call(kind,"original_theta",old_loss,
                           [*parameters,old_input,reference["embedding"]])
    old_theta = dict(zip(names,old[:-2]))
    old_name = kind+".original_gradients.pt"
    ev.private_stage(old_name,dict(theta=old_theta,input=old[-2],embedding=old[-1]))
    ev.flush_private(old_name)
    new_loss = loss_for(kind,decoded["reconstruction"],target,lengths)
    new = ev.backward_call(kind,"structured_theta_and_head",new_loss,
        [*parameters,head.linear.weight,head.linear.bias,new_input,stream.context,stream.embedding])
    count = len(parameters)
    new_theta = dict(zip(names,new[:count]))
    weight,bias,input_gradient,context_gradient,embedding_gradient = new[count:]
    new_name = kind+".structured_gradients.pt"
    ev.private_stage(new_name,dict(theta=new_theta,weight=weight,bias=bias,input=input_gradient,
                                   context=context_gradient,embedding=embedding_gradient))
    ev.flush_private(new_name)
    with torch.no_grad():
        mask = torch.arange(PROFILE[kind]["events"])[None,:] < stream.valid_steps[:,None]
        z = (stream.embedding*mask[...,None]).reshape(1,-1)
        expected_weight = context_gradient.reshape(32,1)*z
        expected_bias = context_gradient.reshape(32)
        theta = group_comparison(new_theta,old_theta)
        weight_chain = close_record(weight,expected_weight)
        bias_chain = close_record(bias,expected_bias)
        head_norms = dict(weight=norm(weight),bias=norm(bias),context=norm(context_gradient))
        signal = all(v is not None and v > HEAD_NORM_MIN for v in head_norms.values())
        input_comparison = close_record(input_gradient,old[-2])
        embedding_comparison = close_record(embedding_gradient,old[-1])
        padded_zero = True
        if kind == "speech":
            padded_zero = bool(torch.count_nonzero(input_gradient[:,int(lengths[0]):])==0)
        report = dict(original_loss=float(old_loss.detach()), structured_loss=float(new_loss.detach()),
            theta=theta, input=input_comparison, embedding=embedding_comparison,
            head_weight_chain=weight_chain, head_bias_chain=bias_chain,
            head_gradient_l2=head_norms, head_signal_floor=HEAD_NORM_MIN,
            head_signal_resolved=signal, speech_invalid_sample_gradient_exact_zero=padded_zero,
            grad_buffers_remain_none=all(p.grad is None for p in [*parameters,*head.parameters()]))
        report["identity_passed"] = all((theta["passed"],weight_chain["passed"],bias_chain["passed"],
            input_comparison["passed"],embedding_comparison["passed"],padded_zero,
            report["grad_buffers_remain_none"]))
    ev.emit(kind+".gradient_identity_retained",dict(identity_passed=report["identity_passed"],
                                                    head_signal_resolved=signal))
    return report,dict(weight=weight.detach().clone(),bias=bias.detach().clone())

def fd_pair_record(ad, plus, minus, step):
    observed_difference = abs(plus-minus)
    value_scale = max(1.,abs(plus),abs(minus))
    difference_floor = LOSS_DIFFERENCE_EPS_MULTIPLIER*torch.finfo(torch.float64).eps*value_scale
    derivative = (plus-minus)/(2*step)
    absolute = abs(derivative-ad)
    scale = max(abs(derivative),abs(ad))
    relative = absolute/scale if scale else 0.
    finite = all(math.isfinite(v) for v in (ad,plus,minus,derivative,absolute,relative))
    resolved = finite and observed_difference > difference_floor
    numeric = finite and absolute <= FD_ATOL+FD_RTOL*scale and relative <= FD_RELATIVE_MAX
    return dict(step=step,analytic_directional_derivative=ad,plus_loss=plus,minus_loss=minus,
        finite_difference=derivative,absolute_error=absolute,relative_error=relative,
        raw_loss_difference=observed_difference,raw_difference_diagnostic_floor=difference_floor,
        derivative_diagnostic_floor=difference_floor/(2*step),signal_resolved=resolved,
        finite=finite,numeric_agreement=numeric,passed=resolved and numeric,
        difference_floor_is_not_a_proved_IEEE_error_enclosure=True)

def fixed_head_differences(ev, kind, model, head, raw, target, lengths, source_sha, gradients):
    ev.emit(kind+".head_finite_differences")
    private_name = kind+".finite_differences.pt"
    retained = ev.private_stage(private_name,dict(directions={},endpoints=[]))
    records = []
    ev.live[kind+".finite_difference_pairs"] = records
    generator = torch.Generator(device="cpu")
    generator.manual_seed(DIRECTION_SEEDS[kind])
    for group_name in ("weight","bias"):
        parameter = getattr(head.linear,group_name)
        baseline = parameter.detach().clone()
        direction = torch.randn(parameter.shape,generator=generator,dtype=torch.float64,device="cpu")
        magnitude = norm(direction)
        if magnitude is None or magnitude == 0:
            raise ArithmeticError("fixed direction has no finite norm")
        direction = direction/magnitude
        retained["directions"][group_name] = direction
        analytic = float((gradients[group_name]*direction).sum())
        for step in STEP_SIZES:
            values = {}
            for sign in (1,-1):
                label = "fd."+group_name+"."+step.hex()+"."+str(sign)
                point = dict(label=label,status="STARTED",changed_head_parameter=None)
                retained["endpoints"].append(point)
                ev.emit(kind+"."+label)
                try:
                    with torch.no_grad():
                        parameter.copy_(baseline+sign*step*direction)
                        point["changed_head_parameter"] = parameter.detach().clone()
                        stream = new_stream(ev,kind,label,model,head,source_sha)
                        with active(ev,stream):
                            stream.encode_once(raw.detach(),lengths)
                            for _ in range(PROFILE[kind]["events"]):
                                stream.advance_one()
                            result = stream.decode()
                        value = float(loss_for(kind,result["reconstruction"],target,lengths))
                        point.update(status="SUCCEEDED",output=result["reconstruction"].detach().clone(),
                            states=state_tensor(stream.states),context=stream.context.detach().clone(),
                            generation=stream.generation,
                            numerical_metadata_json=json.dumps(dict(loss=value,step=step,sign=sign),
                                                               sort_keys=True,allow_nan=False))
                        values[sign] = value
                        ev.auxiliary[kind]["fd_endpoints"] += 1
                except BaseException as error:
                    point.update(status="FAILED",error_type=type(error).__name__,error=str(error)[:512])
                    raise
                finally:
                    with torch.no_grad():
                        parameter.copy_(baseline)
            record = dict(parameter=group_name,**fd_pair_record(analytic,values[1],values[-1],step))
            records.append(record)
            ev.auxiliary[kind]["fd_pairs"] += 1
            ev.emit(kind+".fd_pair_retained",record)
    retained["public_pairs_json"] = json.dumps(records,sort_keys=True,allow_nan=False)
    ev.flush_private(private_name)
    return dict(pairs=records,weak_pairs=sum(not r["signal_resolved"] for r in records),
                passed=all(r["passed"] for r in records),fixed_directions_and_steps=True)
