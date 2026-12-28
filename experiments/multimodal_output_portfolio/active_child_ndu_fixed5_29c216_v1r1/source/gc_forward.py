"""Real sixteen-tick physical children followed by actual active raw-flow."""
import numpy as np
import qvi_batch as q
import natural400_adaptive_actor_core as core
import natural400_learned_composed as composed
import learned_mass_readout as readout
import modal_execution as execution
import modal_actuators as act
import visible_modal_critic as critic
import h2_raw
import gain_parent
import gain_contract
import am_contract
from natural400_kernel import FrozenInnovationKernel
from am_step import ActiveStep
from modal_recording import Recorder,cost
from natural400_common import owned,seal
import gc_contract as C
import gc_budget as budget

def _state_same(a,b,label):
    for k in C.STATE_NAMES:C.same(getattr(a,k),getattr(b,k),label+"."+k)

def root_parent(base,owner,packet,common,current):
    h2_raw.validate(current)
    if current["origin"]!=common["frame"].identity:
        raise ValueError("Current persistent raw originates in actual common four-block output")
    root=common["root"]
    p={"profile":gain_contract.PROFILE,"base_identity":base.identity,"packet_identity":packet.identity,
       "origin_owner_identity":owner.identity,"origin_node_identity":common["frame"].identity,
       "origin_path":(),"kind":"actual-N2-common-prefix-before-one-continuation",
       "state":root.composed_tape.readout_tape.state,"composed":root.composed_tape,
       "raws":current["raws"],"outputs":current["outputs"]}
    p["identity"]=gain_parent.identity(p)
    gain_parent.validate(base,packet,p)
    _state_same(root.state,p["state"],"Actual root/cache")
    return p

def _physics_id(p):
    sig=p["signal"]
    meta=(C.PROFILE,p["parent_identity"],p["mode"],p["sign"],p["cache"].identity,
          core.trace_id(p["trace"]),sig.owner.source_id,sig.action)
    aa=(("actor_features",p["actor"][0]),("event_raw",sig.raw),("event_p",sig.probability_plus))
    aa+=tuple(("drive_"+k,p["driven"][k]) for k in ("raw","offset","driven"))
    aa+=tuple((k,a) for k,a in zip(C.STATE_NAMES,p["state"].arrays()))
    return seal("actual-active-child-physics:"+repr(meta),aa)

def physical_child(base,owner,kernel,root,parent,mode,sign,recorder):
    f=parent["composed"].head_tape.features
    actor=recorder.call("gc.kernel_features",cost(actor=1),core.actor,base,
                       f[:,:8],f[:,8:],root.encoded,0,False)
    signal=recorder.call("gc.event_law",cost(kernel=1),kernel.evaluate,
                         actor[0],execution.LAW_TEMPLATE[mode])
    driven=recorder.call("gc.drive",cost(scalar_multiply=5,scalar_add=10,tanh=5),
                         execution._drive,root.encoded,owner.drive_raw,mode,sign)
    state=root.state.copy();steps=[]
    for tick in range(16):
        step=recorder.call("gc.q_step.%d"%tick,cost(q_step=1),q.step,
                           base.body,state,driven["driven"])
        steps.append(step);state=step.state;state.validate()
    trace=recorder.call("gc.full_rollout",cost(),q.Rollout,
                       owned(base.body),owned(np.broadcast_to(driven["driven"],(16,1,5))),
                       root.state.copy(),steps)
    cache=execution._compose_state(base,state,recorder)
    p={"parent_identity":parent["identity"],"mode":mode,"sign":sign,
       "actor":actor,"signal":signal,"driven":driven,"state":state,
       "trace":trace,"cache":cache}
    p["identity"]=_physics_id(p)
    receipt=recorder.snapshot("gc.complete_physics",p)
    validate_physics(base,owner,root,parent,p)
    return p,receipt

def validate_physics(base,owner,root,parent,p):
    mode,sign=p["mode"],p["sign"]
    if type(mode) is not int or mode not in range(4) or type(sign) is not int or sign not in (-1,1):
        raise ValueError("Actual mode/sign")
    if p["parent_identity"]!=parent["identity"] or p["identity"]!=_physics_id(p):
        raise ValueError("Physical child identity")
    if len(p["trace"].steps)!=16:raise ValueError("Exactly sixteen real state steps")
    core._same_words(p["trace"].parameters,base.body,"Frozen physical owner")
    core._same_state(p["trace"].initial,root.state,"THIS common parent400")
    core._same_state(p["trace"].state(16),p["state"],"THIS actual endpoint400")
    C.same(p["trace"].inputs,np.broadcast_to(p["driven"]["driven"],(16,1,5)),"Held drive")
    C.same(p["actor"][0][:,:8],parent["composed"].head_tape.features[:,:8],"Parent kernel state")
    C.same(p["actor"][0][:,8:13],root.encoded,"Same encoded input")
    C.same(p["actor"][0][:,13:],np.asarray([[0.,core.remaining(0)/core.CAP]],dtype="<f8"),
           "Original model reference clock, separate from actual path budget")
    if p["signal"].action!=execution.LAW_TEMPLATE[mode]:
        raise ValueError("Original declared law template")
    p["signal"].owner.check()
    composed.validate(base.head_owner,base.readout_weights,p["cache"])
    _state_same(p["state"],p["cache"].readout_tape.state,"Actual child cache")

def carried_parent(base,owner,packet,parent,physics):
    p={"profile":gain_contract.PROFILE,"base_identity":base.identity,"packet_identity":packet.identity,
       "origin_owner_identity":owner.identity,"origin_node_identity":physics["identity"],
       "origin_path":((physics["mode"],physics["sign"]),),
       "kind":"real16ticks-cache-with-previous-common-raw-and-output",
       "state":physics["cache"].readout_tape.state,"composed":physics["cache"],
       "raws":parent["raws"],"outputs":parent["outputs"]}
    p["identity"]=gain_parent.identity(p)
    gain_parent.validate(base,packet,p)
    return p

def _node(base,owner,packet,key,parent,cache,state,raws,outputs,physical,flow,view,event,time):
    n={"key":key,"base_identity":base.identity,"owner_identity":owner.identity,
       "packet_identity":packet.identity,"parent_identity":parent,
       "cache":cache,"state":state,"raws":raws,"outputs":outputs,
       "physical_identity":physical,"flow_identity":flow,"path_budget":view,
       "event_identity":event,"time":time}
    n["identity"]=C.node_identity(n)
    return n

def terminal_view(node):
    # No live primitive/native handle or unrelated whole graph enters the callback.
    return {k:node[k] for k in ("key","identity","base_identity","owner_identity","packet_identity",
        "parent_identity","physical_identity","flow_identity","state","raws","outputs",
        "path_budget","event_identity","time")}

def generate_row(base,owner,control,embedding,packet,kernel,price_policy,*,gains,retain,keep_live):
    if type(kernel) is not FrozenInnovationKernel or type(keep_live) is not bool:
        raise TypeError("Exact frozen event law and explicit lifetime")
    kernel.check()
    if (type(gains) is not tuple or len(gains)!=4 or
        any(type(g) is not float or not am_contract.GAIN_MIN<=g<=am_contract.GAIN_MAX for g in gains)):
        raise ValueError("Four fixed interior gain controls")
    if tuple(len(act.selected_positions(packet,m,0)) for m in range(4))!=am_contract.SELECTED_COUNTS:
        raise ValueError("Fixed original support widths")
    fees,fee_record=budget.fees(packet,price_policy)
    C.keep(retain,"gc.fixed_fee_contract",fee_record)
    rec=Recorder(budget.offline_forward(),
                 lambda envelope:retain(envelope["label"],envelope["value"]),max_calls=512)
    before=dict(rec.reserved)
    root=execution.prepare_root(base,owner,embedding,packet,recorder=rec)
    common=execution.common_static(base,owner,packet,root,recorder=rec)
    view=budget.actual_view(before,dict(rec.reserved))
    raw=rec.call("gc.actual_common_raw",cost(),h2_raw.root_from_actual,base,owner,packet,common)
    parent=rec.call("gc.actual_common_parent",cost(),root_parent,base,owner,packet,common,raw)
    C.keep(retain,"gc.actual_path_budget",view)
    ct=rec.call("gc.visible_critic",cost(critic=1,scalar_multiply=115,scalar_add=115,sigmoid=5),
                critic.forward,base,owner,control,packet,common["frame"],view)
    policy=rec.call("gc.visible_policy",cost(routing_policy=1),critic.soft_policy,ct,
                    (True,True,True,True,True),inverse_temperature=4.0)
    critic.validate_policy(policy,ct["identity"])
    time0={"physical_ticks":0,"physical_DT_word":float(q.DT).hex(),
        "kernel_reference_depth":0,"C0_reference_h":1.0,"flow_duration":0.0,
        "these_three_clocks_are_distinct":True}
    stop=_node(base,owner,packet,("stop",),None,parent["composed"],parent["state"],
               parent["raws"],parent["outputs"],root.identity,None,view,None,time0)
    stop_receipt=C.keep(retain,"gc.stop_current_output",terminal_view(stop))
    nodes={("stop",):stop};branches={};refs={("stop",):stop_receipt};pending=None
    try:
        for m in range(4):
            for sign in (-1,1):
                key=("paid",m,sign)
                physics,pr=physical_child(base,owner,kernel,root,parent,m,sign,rec)
                carrier=C.call(retain,"gc.carried_parent",carried_parent,base,owner,packet,parent,physics)
                local=ActiveStep(base,packet,retain=retain)
                pending=local
                sparse=tuple(gains[j] if j==m else None for j in range(4))
                # Real whole-block cash is reserved here and appears ONCE in terminal fee below C0.
                flow=local.forward(owner,carrier,1<<m,sparse,C.DURATION,
                    budget.local_active_work(m,keep_live),keep_live=keep_live,**budget.active_cash(fees,m))
                time={"physical_ticks":16,"physical_DT_word":float(q.DT).hex(),
                    "kernel_reference_depth":0,"C0_reference_h":1.0,"flow_duration":C.DURATION,
                    "these_three_clocks_are_distinct":True}
                event=seal("actual-law:"+repr((kernel.source_id,physics["signal"].action)),
                    (("features",physics["actor"][0]),("p",physics["signal"].probability_plus)))
                node=_node(base,owner,packet,key,parent["identity"],physics["cache"],
                    flow["output"]["state"],flow["output"]["raws"],flow["output"]["outputs"],
                    physics["identity"],flow["identity"],budget.path_after(view,m),event,time)
                nr=C.keep(retain,"gc.actual_child_output",terminal_view(node))
                branches[key]={"physics":physics,"physics_receipt":pr,"carrier":carrier,
                    "primitive":local,"flow":flow,"flow_receipt":local.last_forward_receipt,"node_receipt":nr}
                nodes[key]=node;refs[key]=nr
                pending=None
        record=rec.record()
        C.keep(retain,"gc.actual_physics_and_prefix_ledger",record)
        if rec.failed or rec.reserved!=rec.limits or rec.returned_work!=rec.limits:
            raise ValueError("Actual bounded original physics ledger did not close")
        index={"profile":C.PROFILE,"base_identity":base.identity,"owner_identity":owner.identity,
            "critic_identity":control.identity,"packet_identity":packet.identity,
            "kernel_source_id":kernel.source_id,"root_identity":root.identity,
            "parent_identity":parent["identity"],"fee_identity":fee_record["original"]["fee_identity"],
            "gains":gains,"duration":C.DURATION,"node_returns":tuple((k,nodes[k]["identity"],refs[k]) for k in C.KEYS),
            "policy_identity":policy["identity"],"path_budget":view,"keep_live":keep_live,
            "new_target_reads":0,"hard_codec_calls":0,"old_paid_overwrite_called":False}
        index["identity"]=seal("actual-active-N2-row:"+repr(index),())
        ir=C.keep(retain,"gc.complete_row_index",index)
        row={"identity":index["identity"],"index":index,"index_receipt":ir,"base":base,
            "owner":owner,"control":control,"packet":packet,"root":root,"common":common,
            "raw_root":raw,"parent":parent,"critic":ct,"policy":policy,"nodes":nodes,
            "branches":branches,"fees":fees,"record":record,"retained_live":keep_live}
        validate_row(row)
        return row
    except BaseException as exc:
        C.failure(retain,"gc.row_failure",exc,{"packet_identity":packet.identity,
            "completed_nodes":tuple((k,v["identity"]) for k,v in nodes.items()),"no_retry":True})
        for primitive in [x["primitive"] for x in branches.values()]+([] if pending is None else [pending]):
            try:primitive.release()
            except BaseException as secondary:exc.add_note("Release failed: "+repr(secondary))
        raise

def validate_row(row):
    b,o,p=row["base"],row["owner"],row["packet"]
    root,common,parent=row["root"],row["common"],row["parent"]
    execution.validate(b,o,p,root)
    root.input_tape.validate();root.initial_tape.validate()
    if (root.input_tape.owner.identity!=b.input_weights.identity
        or root.initial_tape.owner.identity!=b.initial_weights.identity):
        raise ValueError("Actual input and initial owners")
    C.same(root.input_tape.output,root.encoded,"Actual encoder-output fusion")
    for left,right,label in ((root.initial_tape.encoded,root.encoded,"initial encoded"),
         (root.initial_tape.embedding,root.input_tape.embedding,"initial direct embedding"),
         (root.initial_tape.missing,root.input_tape.missing,"initial missing"),
         (root.initial_tape.body,b.body,"initial body"),(root.initial_tape.adapter,b.adapter,"initial adapter")):
        C.same(left,right,label)
    core._same_state(root.initial_tape.state,root.state,"Actual root initialization")
    if common["root"] is not root or len(common["steps"])!=4 or common["frame"] is not common["steps"][-1]:
        raise ValueError("Actual four root actuators")
    previous=root.output
    for m,frame in enumerate(common["steps"]):
        execution.validate(b,o,p,frame)
        if (frame.action!=m+1 or frame.composed_tape is not root.composed_tape
            or frame.actuator_tape["previous"].identity!=previous.identity
            or frame.input_tape is not root.input_tape or frame.initial_tape is not root.initial_tape):
            raise ValueError("Actual common parameter/input/previous-output chain")
        core._same_state(frame.state,root.state,"Unchanged prefix physical state")
        previous=frame.output
    h2_raw.validate(row["raw_root"]);gain_parent.validate(b,p,parent)
    if row["raw_root"]["origin"]!=common["frame"].identity:
        raise ValueError("Current raw origin")
    for m in range(4):
        C.same(parent["raws"][m],row["raw_root"]["raws"][m],"Actual raw carry")
        C.same(parent["outputs"][m],common["frame"].output.rows[m],"Actual output carry")
    critic.validate_return(row["critic"]);critic.validate_policy(row["policy"],row["critic"]["identity"])
    if row["critic"]["owner"].identity!=row["control"].identity or row["critic"]["frame_identity"]!=common["frame"].identity:
        raise ValueError("Actual shared current critic")
    if row["critic"]["budget_before_critic"]!=row["index"]["path_budget"]:
        raise ValueError("Same actual pre-critic path budget")
    if tuple(row["nodes"])!=C.KEYS:raise ValueError("Complete root plus eight actual children")
    for key,node in row["nodes"].items():
        if node["key"]!=key or node["identity"]!=C.node_identity(node):
            raise ValueError("Exact child output identity")
        if key==("stop",):continue
        br=row["branches"][key];ph=br["physics"]
        validate_physics(b,o,root,parent,ph)
        if (node["physical_identity"]!=ph["identity"] or node["flow_identity"]!=br["flow"]["identity"]
            or node["parent_identity"]!=parent["identity"]):
            raise ValueError("Same physical THEN actual active child")
        br["primitive"].validate(br["flow"],o,br["carrier"])
        for m in range(4):
            if br["carrier"]["raws"][m] is not parent["raws"][m] or br["carrier"]["outputs"][m] is not parent["outputs"][m]:
                raise ValueError("No reset of current raw or output before active generation")
            if node["raws"][m] is not br["flow"]["output"]["raws"][m] or node["outputs"][m] is not br["flow"]["output"]["outputs"][m]:
                raise ValueError("Terminal must consume THIS actual active flow")
    index=row["index"];bare={k:v for k,v in index.items() if k!="identity"}
    if index["identity"]!=seal("actual-active-N2-row:"+repr(bare),()) or row["identity"]!=index["identity"]:
        raise ValueError("Complete row generation index")
    if tuple((k,row["nodes"][k]["identity"]) for k in C.KEYS)!=tuple((k,i) for k,i,_ in index["node_returns"]):
        raise ValueError("All actual node identities joined to retained index")
    return row

