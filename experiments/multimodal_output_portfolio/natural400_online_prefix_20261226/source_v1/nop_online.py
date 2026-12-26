"""Actual selected-prefix inference, no Tree argument or full-tree call."""
from dataclasses import dataclass
from fractions import Fraction
import numpy as np
import qvi_batch as q
import natural400_input as inputs
import natural400_readout as readout
import natural400_composed as composed
import natural400_core as core
import natural400_media as media
from natural400_common import checked,owned
from natural400_kernel import FrozenInnovationKernel
from nop_sampling import choose

PROFILE="hepta.natural400.actual-prefix.n1.cap52.v1"

@dataclass(frozen=True)
class Visit:
    depth:int
    history:tuple
    state:object
    state_identity:str
    actor_return:tuple
    actor_choice:object
    signal:object
    signal_choice:object
    driven:object
    trace:object

@dataclass(frozen=True)
class Inference:
    profile:str
    owner_identity:str
    kernel_identity:str
    packet_identity:str
    input_tape:object
    static:bool
    uniforms:tuple
    used_uniforms:int
    visits:tuple
    history:tuple
    terminal:object
    emitted:dict
    declared_cost:dict

def admit(owner,embedding,packet,kernel,uniforms,static):
    if type(owner) is not core.Owner or type(kernel) is not FrozenInnovationKernel:
        raise TypeError("Original exact owner and internal-innovation kernel")
    if type(static) is not bool or type(uniforms) is not tuple or len(uniforms)>4:
        raise TypeError("Fixed profile and at most four explicit draws")
    owner.validate();kernel.check();media.validate_packet(packet)
    checked(embedding,(1,4,768),"N=1 original encoded observation")
    import math
    if any(type(x) is not float or not math.isfinite(x) or not 0<=x<1 for x in uniforms):
        raise ValueError("All supplied F64 draws must be in [0,1)")
    if (static and uniforms) or (not static and not uniforms):
        raise ValueError("Static has no draws; dynamic needs an initial action draw")
    return {"profile":PROFILE,"owner":owner.identity,"kernel":kernel.source_id,
            "packet":packet.identity,"uniforms":uniforms,"static":static}

def boundary_features(state):
    if type(state) is not q.State: raise TypeError("Actual full400 carried state")
    state.validate()
    # Preserve the exact original readout operation order, without evaluating
    # the eight mass moments or any head at this decision point.
    result=owned(2*(state.boundary-readout.LOW)/readout.SPAN-1)
    checked(result,(1,8),"original actor boundary features")
    return result

def driven_input(owner,encoded,action,sign):
    offset=owned(core.OFFSET*np.tanh(owner.driver_raw[action-1]+sign*core.DELTA))
    return {"offset":offset,"driven":owned(encoded+offset),"action":action,"sign":sign}

def infer(owner,embedding,packet,kernel,uniforms,*,static,meter):
    meter.call("online_admit",admit,owner,embedding,packet,kernel,uniforms,static)
    missing=np.stack([media.missing_fraction(packet)])
    encoded,tape=inputs.forward(owner.input_weights,embedding,missing)
    state=q.initial_state(owner.body,encoded,owner.adapter)
    history=();visits=[];used=0
    def draw(label,weights):
        nonlocal used
        if used>=len(uniforms):
            raise ValueError("Explicit draw stream exhausted after retained paid prefix")
        value=meter.call(label,choose,weights,uniforms[used]);used+=1
        return value
    while True:
        depth=len(history)
        boundaries=meter.call("actor_boundary_features",boundary_features,state)
        actor=core.actor(owner,boundaries,encoded,depth,static)
        if static or depth==2:
            choice={"selected":0,"forced":True,"reason":"static" if static else "depth2"}
            meter.keep("forced_stop",choice)
        else:
            choice=draw("action_draw",tuple(float(x) for x in actor[3][0]))
        action=choice["selected"]
        if action==0:
            visit=Visit(depth,history,state,core.state_id(state),actor,choice,None,None,None,None)
            visits.append(visit);meter.keep("online_stop_state_and_policy",visit)
            # Exactly one full readout/head calculation per completed request.
            words=readout.state_words(*state.arrays())
            terminal=composed.forward(owner.head_owner,words)
            emitted=media.compose(packet,tuple(a[0] for a in terminal.head_tape.outputs))
            visible=sum(item.visible_count for item in packet.memories)
            tariff=core.work(depth,static)
            cost={"static":static,"depth":depth,"declared_path_units":tariff,
                "path_fee":Fraction(tariff,2000),"visible_sample_count":visible,
                "setup_fee":Fraction(1,1024),"visible_copy_fee":Fraction(visible,2**24),
                "total_fee":Fraction(tariff,2000)+Fraction(1,1024)+Fraction(visible,2**24),
                "actual_qvi_ticks":16*depth,"terminal_head_examples":4,
                "forced_actor_metadata_calls_are_counted_separately":True,
                "tariff_is_not_a_wall_time_or_instruction_count":True}
            return Inference(PROFILE,owner.identity,kernel.source_id,packet.identity,tape,static,
                uniforms,used,tuple(visits),history,terminal,emitted,cost)
        if action not in (1,2) or depth>=2 or core.remaining(depth)<core.REFINE_UNITS+core.EMIT_UNITS:
            raise ValueError("Actual selected action violates the output reserve")
        signal=kernel.evaluate(actor[0],action)
        p=float(signal.probability_plus[0])
        signal_choice=draw("innovation_draw",(1.-p,p))
        sign=(-1,1)[signal_choice["selected"]]
        drive=meter.call("selected_driver_input",driven_input,owner,encoded,action,sign)
        trace=q.rollout(owner.body,drive["driven"],16,state=state)
        visit=Visit(depth,history,state,core.state_id(state),actor,choice,signal,signal_choice,drive,trace)
        visits.append(visit);meter.keep("online_completed_segment",visit)
        state=trace.state(16);history=history+((action,sign),)
