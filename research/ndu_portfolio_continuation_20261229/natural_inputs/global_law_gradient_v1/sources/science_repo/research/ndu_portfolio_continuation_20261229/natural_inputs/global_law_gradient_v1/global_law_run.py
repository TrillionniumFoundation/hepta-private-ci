"""Two model passes over the same finite law; one global scalar cotangent."""
import gc
import io
import json
from pathlib import Path
import torch
from model_data import batch, group, GROUPS
from qualified_implicit_ndu import Profile
from finite_law_cotangents import build_cotangents, chunk_surrogate, verify_partition
from global_law_state import (ATOL,RTOL,canonical,exact_file,generation,load_oracle,
    numerical_pair,output_compare,output_snapshot,same_generation,
    tensor_bytes,tensor_identity)

PROFILE=Profile(1.,.02,.005,.1,4.,.02)
CHUNKS=((0,2),(2,4))


def content(model,kind,source,target,lengths):
    output=model(source,trace=True) if kind=="image" else model(source,lengths,trace=True)
    reconstruction=output["reconstruction"]
    if kind=="image":
        losses=(reconstruction-target).square().reshape(2,-1).mean(1)
        y=-.25-losses;low=-1.25
    else:
        mask=torch.arange(4096)[None,:]<lengths[:,None]
        losses=((reconstruction-target).square()*mask).sum(1)/lengths
        y=-.25-.5*losses;low=-2.25
    tensors=[reconstruction,output["latent"],output["encoded"],*output["states"],y]
    if (y.shape!=(2,) or any(t.dtype!=torch.float64 or t.device.type!="cpu"
            or not bool(torch.isfinite(t).all()) for t in tensors)
            or not bool(((y>=low)&(y<=-.25)).all())):
        raise ValueError("frozen two-atom original output contract")
    return output,y,losses


def data_unchanged(source,target,lengths,external):
    actual=dict(source=tensor_identity(source),target=tensor_identity(target),
                lengths=None if lengths is None else tensor_identity(lengths))
    if any(actual[k]!=external[k] for k in actual):
        raise ValueError("original normalized input/target/mask changed")


def rejection_checks(law,descriptors,evidence):
    y=law.continuation[:2].clone().requires_grad_(True)
    keys=law.keys[:2]
    def work_snapshot():
        return dict(model_meter=evidence.meter.totals(),
            scalar_trace=json.loads(canonical(evidence.trace.records)),
            model_backward_attempts=sum(row.get("model_backward_attempts",0)
                for row in evidence.live.values()),
            model_backward_completed=sum(row.get("model_backward_completed",0)
                for row in evidence.live.values()))
    original=work_snapshot();rows=[]
    def reject(name,call,mode=None):
        before=work_snapshot()
        try:
            if mode is None:call()
            else:
                with mode:call()
        except ValueError as error:
            row=dict(name=name,rejected=True,error=str(error))
        else:
            row=dict(name=name,rejected=False,error="unexpected acceptance")
        after=work_snapshot()
        row.update(observed_work_before=before,observed_work_after=after,
            observed_work_unchanged=canonical(before)==canonical(after))
        row["passed"]=row["rejected"] and row["observed_work_unchanged"]
        rows.append(row)
    normal=lambda:chunk_surrogate(law,0,y,keys=keys,generation=law.generation)
    reject("no_grad_rejects_surrogate",normal,torch.no_grad())
    reject("inference_mode_rejects_surrogate",normal,torch.inference_mode())
    wrong=("0" if law.generation[0]!="0" else "1")+law.generation[1:]
    reject("generation_mismatch",lambda:chunk_surrogate(law,0,y,keys=keys,generation=wrong))
    reject("atom_order_mismatch",lambda:chunk_surrogate(law,0,y,keys=tuple(reversed(keys)),generation=law.generation))
    reject("overlapping_partition",lambda:verify_partition(law,[descriptors[0],*descriptors]))
    reject("incomplete_partition",lambda:verify_partition(law,descriptors[:1]))
    final=work_snapshot()
    return dict(records=rows,passed=all(row["passed"] for row in rows),
        original_scalar_trace_unchanged=original["scalar_trace"]==final["scalar_trace"],
        original_model_meter_unchanged=original["model_meter"]==final["model_meter"],
        observed_work_before=original,observed_work_after=final)


def run_modality(model,kind,loaded,prior_dir,prior,evidence,metadata,freeze_sha):
    source,target,lengths=batch(kind,loaded)
    source=source.detach();target=target.detach()
    gen,contract,fence,external=generation(model,source,target,lengths,freeze_sha,
                                         prior["input_manifest_sha256"])
    active=sorted((name,p) for name,p in model.named_parameters() if p.requires_grad)
    if len(active)!=18 or any(p.grad is not None for p in model.parameters()):
        raise ValueError("original eighteen active tensors with empty grad buffers")
    oracle=load_oracle(prior_dir,kind)
    if set(oracle["AD_GRADIENTS"]["parameters"])!={name for name,p in active}:
        raise ValueError("original active gradient names")
    keys=tuple(kind+".batch_position."+str(i) for i in range(4))
    record=dict(kind=kind,passed=False,source_generation=gen,metadata=metadata,
        model_backward_attempts=0,model_backward_completed=0,
        first_pass=[],replay=[],optimizer_steps=0,old_oracle_tensor_loads=2,
        same_layout_replay_requires_bitwise=True,cross_layout_atol=ATOL,cross_layout_rtol=RTOL)
    evidence.live[kind]=record
    evidence.save_tensors(kind+".ORIGINAL_STATE.pt",dict(
        state=model.state_dict(),input=source,target=target,lengths=lengths,
        generation_json=canonical(external).decode()))
    values=[]
    for index,(start,stop) in enumerate(CHUNKS):
        same_generation(model,contract,fence);data_unchanged(source,target,lengths,external)
        evidence.emit(kind+".first."+str(index)+".enter")
        with torch.no_grad():
            x=source[start:stop].clone()
            lens=None if lengths is None else lengths[start:stop].clone()
            output,y,losses=content(model,kind,x,target[start:stop],lens)
            name=kind+".FIRST."+str(index)+".pt"
            artifact=evidence.save_tensors(name,dict(
                output=output_snapshot(output),continuation=y,losses=losses,input=x,lengths=lens))
            row=dict(start=start,stop=stop,artifact=artifact,
                output_vs_original=output_compare(output,oracle["base"]["output"],start,stop),
                continuation_vs_original=numerical_pair(y,oracle["base"]["continuation"][start:stop]))
            values.append(y.detach().clone());record["first_pass"].append(row)
        same_generation(model,contract,fence);data_unchanged(source,target,lengths,external)
        evidence.emit(kind+".first."+str(index)+".complete",row)
        del x,lens,output,y,losses
    first=torch.cat(values);del values
    evidence.emit(kind+".global_cotangent.enter")
    law=build_cotangents(first,torch.zeros(4,dtype=torch.float64),
        torch.tensor(0.,dtype=torch.float64),PROFILE,keys=keys,generation=gen,trace=evidence.trace)
    record["global_value"]=float(law.value)
    record["utility_vs_original"]=numerical_pair(law.value,
        torch.tensor(prior["utility"][kind],dtype=torch.float64))
    record["law_content_digest"]=law.content_digest
    evidence.save_tensors(kind+".LAW.pt",dict(
        continuation=law.continuation,logits=law.logits,rate=law.rate,
        value=law.value,weights=law.weights,keys=list(keys),generation=gen,
        content_digest=law.content_digest))
    evidence.emit(kind+".global_cotangent.complete",dict(value=float(law.value),digest=law.content_digest))
    total={name:torch.zeros_like(parameter,requires_grad=False) for name,parameter in active}
    input_gradients=[];descriptors=[]
    for index,(start,stop) in enumerate(CHUNKS):
        same_generation(model,contract,fence);data_unchanged(source,target,lengths,external)
        evidence.emit(kind+".replay."+str(index)+".enter")
        x=source[start:stop].clone().requires_grad_(True)
        lens=None if lengths is None else lengths[start:stop].clone()
        output,y,losses=content(model,kind,x,target[start:stop],lens)
        saved=evidence.private/(kind+".FIRST."+str(index)+".pt")
        pin=record["first_pass"][index]["artifact"]
        raw=exact_file(saved,(pin["bytes"],pin["sha256"]))
        first_saved=torch.load(io.BytesIO(raw),map_location="cpu",weights_only=True)
        replay=output_compare(output,first_saved["output"],exact=True)
        if (tensor_bytes(x)!=tensor_bytes(first_saved["input"])
                or (lens is None)!=(first_saved["lengths"] is None)
                or (lens is not None and tensor_bytes(lens)!=tensor_bytes(first_saved["lengths"]))):
            raise ValueError("same-layout actual replay input or mask differs")
        loss,descriptor=chunk_surrogate(law,start,y,keys=keys[start:stop],generation=gen)
        record["model_backward_attempts"]+=1
        gradients=torch.autograd.grad(loss,[p for name,p in active]+[x],allow_unused=True)
        record["model_backward_completed"]+=1
        parameters={name:value for (name,p),value in zip(active,gradients[:-1])}
        finite=all(value is not None and bool(torch.isfinite(value).all()) for value in gradients)
        artifact=evidence.save_tensors(kind+".REPLAY."+str(index)+".pt",dict(
            output=output_snapshot(output),continuation=y,losses=losses,input=x,lengths=lens,
            parameter_gradients=parameters,input_gradient=gradients[-1]))
        row=dict(start=start,stop=stop,artifact=artifact,output_replay=replay,
            all_gradients_present_finite=finite,coverage=descriptor,
            first_pass_tensor_loads=1)
        record["replay"].append(row);descriptors.append(descriptor)
        evidence.emit(kind+".replay."+str(index)+".gradient_retained",row)
        if not finite:raise AssertionError("missing or nonfinite actual chunk gradient")
        for name,value in parameters.items():total[name].add_(value.detach())
        input_gradients.append(gradients[-1].detach().clone())
        same_generation(model,contract,fence);data_unchanged(source,target,lengths,external)
        del x,lens,output,y,losses,loss,gradients,parameters,raw,first_saved
        gc.collect()
    record["partition"]=verify_partition(law,descriptors)
    comparisons={name:numerical_pair(total[name],oracle["AD_GRADIENTS"]["parameters"][name])
                 for name,p in active}
    input_gradient=torch.cat(input_gradients)
    record["input_gradient_vs_original"]=numerical_pair(input_gradient,oracle["AD_GRADIENTS"]["paths"]["input"])
    record["parameter_gradient_vs_original"]=comparisons
    record["all_parameter_gradients_agree"]=all(row["passed"] for row in comparisons.values())
    record["parameter_gradient_squared_l2"]={g:sum(float(total[n].square().sum())
        for n,p in active if group(n)==g) for g in GROUPS}
    record["original_grad_buffers_remain_empty"]=all(p.grad is None for p in model.parameters())
    record["actual_generation_unchanged"]=same_generation(model,contract,fence)
    data_unchanged(source,target,lengths,external)
    record["input_target_mask_unchanged"]=True
    if kind=="speech":
        mask=torch.arange(4096)[None,:]<lengths[:,None]
        record["padding_input_gradient_zero"]=bool((input_gradient[~mask]==0).all())
    if kind=="image":
        record["interface_rejections"]=rejection_checks(law,descriptors,evidence)
    evidence.save_tensors(kind+".ACCUMULATED.pt",dict(
        parameter_gradients=total,input_gradient=input_gradient))
    record["passed"]=(all(row["output_vs_original"]["passed"] and row["continuation_vs_original"]["passed"]
        for row in record["first_pass"]) and all(row["output_replay"]["passed"] for row in record["replay"])
        and record["utility_vs_original"]["passed"] and record["all_parameter_gradients_agree"]
        and record["input_gradient_vs_original"]["passed"] and record["partition"]["coverage_complete"]
        and record["model_backward_attempts"]==record["model_backward_completed"]==2
        and record["original_grad_buffers_remain_empty"] and record.get("padding_input_gradient_zero",True)
        and all(v>0 for v in record["parameter_gradient_squared_l2"].values())
        and (kind!="image" or (record["interface_rejections"]["passed"]
             and record["interface_rejections"]["original_scalar_trace_unchanged"])))
    evidence.completed.append(kind)
    evidence.emit(kind+".complete",dict(passed=record["passed"]))
    evidence.write_json(kind+".QUALIFICATION.json",record)
    return record
