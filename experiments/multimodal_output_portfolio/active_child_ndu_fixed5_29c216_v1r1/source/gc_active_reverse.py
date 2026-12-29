"""Consume each actual ActiveStep context once, for a fixed five-column VJP."""
import math
import numpy as np
import am_contract as A
from am_step import ActiveStep
import h2_raw
import learned_mass_readout as readout
from natural400_common import owned,stable_tanh_derivative
import gc_contract as C

def consume(step,tape,seeds,*,retain):
    if type(step) is not ActiveStep or type(seeds) is not tuple or len(seeds)!=5:
        raise ValueError("Exact active producer plus five ordered seeds")
    if tape.get("mask") not in (1,2,4,8) or len(tape.get("active_modes",()))!=1:
        raise ValueError("This C0 graph has exactly one actual active modality per event child")
    live=step.context
    if (live is None or live["tape"] is not tape or live["identity"]!=tape["identity"]
        or live["remaining_after"]!=tuple(tape["remaining_after"][k] for k in A.WORK_KEYS)):
        raise ValueError("One original, unconsumed active context")
    owner,parent=live["owner"],live["parent"]
    step.validate(tape,owner,parent)
    remaining=dict(tape["remaining_after"])
    expected=A.add(*(A.reverse_work(tape["mask"]) for _ in C.COLUMNS))
    if remaining!=expected:
        raise ValueError("Five reverses were reserved before the actual active forward")
    seeds=tuple(C.boundary(v) for v in seeds)
    step.context=None
    returned=[]
    try:
        C.keep(retain,"gc.active_batch.begin",{"forward_identity":tape["identity"],
            "forward_receipt":step.last_forward_receipt,"columns":C.COLUMNS,
            "original_context_transferred_once":True,"reserved_reverse_work":expected})
        for name,seed in zip(C.COLUMNS,seeds):
            remaining=A.subtract(remaining,A.reverse_work(tape["mask"]))
            label="gc.active_batch."+name
            C.keep(retain,label+".request",{"forward_identity":tape["identity"],
                "forward_receipt":step.last_forward_receipt,"seed":seed,"remaining":remaining})
            previous_raw=[np.array(x,copy=True) for x in seed["raw"]]
            previous_output=[np.array(x,copy=True) for x in seed["output"]]
            features=np.zeros((1,16),dtype="<f8");locals_=[]
            gains=[None]*4;duration=[]
            for flow in tape["flows"]:
                m=flow["mode"];cb=np.zeros(C.SHAPES[m],dtype="<f8")
                der=np.ones(len(flow["indices"]),dtype="<f8") if m==0 else stable_tanh_derivative(flow["selected_raw"])
                terms=[];lambdas=[]
                for k,j in enumerate(flow["indices"]):
                    lam=float(seed["raw"][m][j])+float(seed["output"][m][j])*float(der[k])
                    cb[j]=flow["alpha"]*lam
                    previous_raw[m][j]=(1.0-flow["alpha"])*lam;previous_output[m][j]=0.0
                    lambdas.append(lam);terms.append(lam*float(flow["delta"][k]))
                dot=math.fsum(terms)
                gains[m]=tape["duration"]*flow["decay"]*dot
                duration.append(tape["gains"][m]*flow["decay"]*dot)
                C.keep(retain,label+".split",{"mode":m,"lambda":owned(lambdas),
                    "candidate_raw_bar":owned(cb),"parent_raw":owned(previous_raw[m]),
                    "parent_output":owned(previous_output[m]),"gain_bar":gains[m],
                    "dot_terms":tuple(terms),"duration_term":duration[-1]})
                def original(b,p,c,t,s):
                    return h2_raw.candidate_raw_pullback(b,p,c,t,s,retain=retain)
                local=C.call(retain,label+".candidate_raw",original,
                    step.base,step.packet,parent["composed"],live["candidates"][m],owned(cb))
                features+=local["features"];locals_.append(local)
            rb=None
            if tape["active_modes"]:
                rb=C.call(retain,label+".once_child_readout",readout.pullback,
                          parent["composed"].readout_tape,owned(features))
            physical={k:owned(seed["state"][k]+(0.0 if rb is None else rb["state"][k])) for k in C.STATE_NAMES}
            if len(locals_)!=1:raise ValueError("One actual candidate pullback per child/column")
            local=locals_[0]
            parameters={"text_weight":owned(local["text_weight"]),"text_bias":owned(local["text_bias"]),
                "numeric_weights":tuple(owned(v) for v in local["numeric_weights"]),
                "numeric_biases":tuple(owned(v) for v in local["numeric_biases"])}
            value={"column":name,"forward_identity":tape["identity"],"parameters":parameters,
                "parent_raw":tuple(owned(x) for x in previous_raw),
                "parent_output":tuple(owned(x) for x in previous_output),
                "parent_physical":physical,"feature_bar":owned(features),
                "gain":tuple(gains),"duration":math.fsum(duration),
                "fixed_readout_diagnostic":None if rb is None else rb["weights"],
                "remaining_after":dict(remaining),"candidate_raw_calls":len(locals_),
                "readout_calls":int(rb is not None),"inactive_raw_and_output_are_separate_identity_paths":True}
            receipt=C.keep(retain,label+".return",value)
            returned.append({"value":value,"receipt":receipt})
        if any(remaining.values()):raise ValueError("Fixed five-column reservation did not close")
        C.keep(retain,"gc.active_batch.complete",{"forward_identity":tape["identity"],
            "returns":tuple((x["value"]["column"],x["receipt"]) for x in returned),
            "old_context_recreated":False})
        return tuple(returned)
    except BaseException as exc:
        C.failure(retain,"gc.active_batch.failure",exc,{"forward_identity":tape["identity"],
            "completed":tuple((x["value"]["column"],x["receipt"]) for x in returned),
            "original_context_permanently_consumed":True,"no_retry":True})
        raise

