"""Offline references and instrumentation for the fixed real-adapter qualification."""
import json
import os
from pathlib import Path

import torch
from torch import nn

from experiments.multimodal_output_portfolio.forward_process_interface_20261229.budget_types import Cost
from owner_bridge import OwnerProcess
from real_adapters import canonical_digest, cost
from state_codec import clone_tree

OBJECTIVE = dict(schema="hepta.real-forward-qualification-objective.v1",
    profile="three-trained-independent-request-forward-v1", required_modalities=["text","image","speech"],
    native_MP1_four_output_claim=False, same_context_four_modality_claim=False,
    objective="source-faithful finite execution and replay; no learned utility or quality comparison",
    root_ndu_calibration_or_global_optimality_claim=False)
OBJECTIVE_DIGEST = canonical_digest(OBJECTIVE)
MAIN_LIMITS = Cost(dense_macs=2532864,neural_calls=20,events=171,output_bytes=19536)


def write_json(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f:
        f.write(raw)
    return raw


def private_torch_save(path,value):
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f:
        torch.save(clone_tree(value),f)
    if Path(path).stat().st_size>4*1024*1024:
        raise ValueError("private qualification tensor artifact cap")


def max_difference(a,b):
    if isinstance(a,torch.Tensor) and isinstance(b,torch.Tensor):
        if a.shape!=b.shape or a.dtype!=b.dtype:
            raise ValueError("reference tensor shape or dtype mismatch")
        return float((a.double()-b.double()).abs().max()) if a.numel() else 0.
    if isinstance(a,(tuple,list)) and isinstance(b,(tuple,list)) and len(a)==len(b):
        return max((max_difference(x,y) for x,y in zip(a,b)),default=0.)
    if a==b:
        return 0.
    raise ValueError("reference object shape mismatch")


class GlobalMeter:
    """Includes offline references and deliberately failed calls, outside run budgets."""
    def __init__(self,models):
        self.rows={kind:{axis:0 for axis in ("dense_macs","neural_calls","events")} for kind in models}
        self.handles=[]
        for kind,model in models.items():
            def linear(module,args,output,kind=kind):
                self.rows[kind]["dense_macs"]+=output.numel()*module.in_features
            def root(module,args,kind=kind):
                self.rows[kind]["neural_calls"]+=1
            def events(module,args,kind=kind):
                self.rows[kind]["events"]+=int(args[0].shape[1])
            for module in model.modules():
                if isinstance(module,nn.Linear):
                    self.handles.append(module.register_forward_hook(linear))
            roots=(model,) if kind=="text" else (model.stem,model.decoder)
            for module in roots:
                self.handles.append(module.register_forward_pre_hook(root))
            sequence=model if kind=="text" else model.stem
            self.handles.append(sequence.register_forward_pre_hook(events))

    def close(self):
        for handle in self.handles:
            handle.remove()


@torch.no_grad()
def direct_reference(store,inputs):
    """Historical model forward paths, with no adapter or owner bridge."""
    result={}
    model=store.models["text"]
    output=model(inputs["text"])
    initial=clone_tree(output["state"])
    initial_logits=output["logits"][:,-1].clone()
    generator=torch.Generator(device="cpu").manual_seed(2991)
    history=[]
    after_five=None
    for index in range(16):
        token=torch.multinomial(torch.softmax(output["logits"][:,-1]/.8,dim=-1),1,generator=generator)
        history.append(int(token.item()))
        if index==4:
            after_five=dict(states=clone_tree(output["state"]),rng_state=generator.get_state().clone(),pending=token.clone())
        if index<15:
            output=model(token,state=output["state"])
    result["text"]=dict(initial_states=initial,initial_logits=initial_logits,after_five=after_five,
                        final_states=clone_tree(output["state"]),history=history,rng_state=generator.get_state().clone())
    for kind in ("image","speech"):
        model=store.models[kind]
        if kind=="image":
            output=model(inputs[kind],trace=True)
        else:
            output=model(inputs[kind]["waveforms"],inputs[kind]["lengths"],trace=True)
        states=[(output["states"][2*i],output["states"][2*i+1]) for i in range(2)]
        result[kind]=dict(initial_states=clone_tree(states),reconstruction=output["reconstruction"].clone())
    return result


def register_processes(owner,run_id,store,input_digests,limits=MAIN_LIMITS):
    owner.create_run(run_id,limits,OBJECTIVE_DIGEST)
    result={}
    for kind in ("text","image","speech"):
        adapter,binding=store.adapter(kind,input_digests[kind],OBJECTIVE_DIGEST)
        result[kind]=OwnerProcess.register(owner,run_id,kind,adapter,binding)
    return result


def step(process,action,raw_input=None):
    """Consume the actual committed emission; publish only its digest/byte count."""
    result=process.step(action,raw_input)
    if action=="readout":
        if not isinstance(result.emission,torch.Tensor):
            raise ValueError("committed readout did not return a real tensor")
        expected=process.payload["history"][-1]
        if process.adapter.kind=="text":
            equal=int(result.emission.item())==expected
        else:
            equal=torch.equal(result.emission,expected)
            if result.emission.untyped_storage().data_ptr()==expected.untyped_storage().data_ptr():
                raise ValueError("returned emission aliases the retained private history")
        if not equal or result.emission.numel()*result.emission.element_size()!=result.record["observed_cost"]["output_bytes"]:
            raise ValueError("committed emission differs from retained output or byte accounting")
    elif result.emission is not None:
        raise ValueError("non-readout action returned an undeclared emission")
    return result.record


def prefix(processes,inputs):
    records=[]
    initial={}
    for kind in ("image","speech","text"):
        records.append(step(processes[kind],"initialize",inputs[kind]))
        initial[kind]=clone_tree(processes[kind].payload)
    text=processes["text"]
    for index in range(5):
        records.append(step(text,"readout"))
        if index<4:
            records.append(step(text,"advance"))
    return records,initial


def suffix(processes):
    records=[]
    for kind in ("image","speech"):
        records.append(step(processes[kind],"readout"))
    text=processes["text"]
    while text.payload["phase"]!="TERMINAL":
        action="advance" if text.payload["phase"]=="ADVANCE_READY" else "readout"
        records.append(step(text,action))
    return records


def reference_comparison(reference,initial,processes,after_five):
    errors={}
    for kind in processes:
        errors[kind+"_initial_states"]=max_difference(reference[kind]["initial_states"],initial[kind]["states"])
    errors["text_initial_logits"]=max_difference(reference["text"]["initial_logits"],initial["text"]["logits"])
    errors["text_after_five_states"]=max_difference(reference["text"]["after_five"]["states"],after_five["states"])
    errors["text_final_states"]=max_difference(reference["text"]["final_states"],processes["text"].payload["states"])
    for kind in ("image","speech"):
        errors[kind+"_reconstruction"]=max_difference(reference[kind]["reconstruction"],processes[kind].payload["history"][0])
    exact=dict(text_bytes=reference["text"]["history"]==processes["text"].payload["history"],
        text_rng=torch.equal(reference["text"]["rng_state"],processes["text"].payload["rng_state"]),
        five_byte_pending=torch.equal(reference["text"]["after_five"]["pending"],after_five["pending"]),
        five_byte_rng=torch.equal(reference["text"]["after_five"]["rng_state"],after_five["rng_state"]))
    return dict(max_abs_errors=errors,exact_equalities=exact,tolerance=1e-6,
                passed=all(value<=1e-6 for value in errors.values()) and all(exact.values()))
