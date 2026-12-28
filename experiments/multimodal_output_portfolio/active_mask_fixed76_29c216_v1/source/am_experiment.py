"""One fixed qualification matrix; never selects a new mask/direction from results."""
from pathlib import Path
import gc,json,math,hashlib
import numpy as np
import modal_actuators as act
import modal_proposals as proposals
import mm4_inputs,mm4_restore,saved_checkpoint,hl_contract,mm4_fees,h2_engine
from modal_recording import Recorder,cost
from natural400_common import owned
from h2_calls import call,keep
import gain_parent as parents
import gain_probe as probe
from gain_experiment import _warmup_work,_complete
import am_contract as C
import am_directions as D
from am_step import ActiveStep
import am_io as io

def words(a):
    return {"dtype":a.dtype.str,"shape":list(a.shape),"bytes":a.nbytes,
            "sha256":hashlib.sha256(a.tobytes(order="C")).hexdigest()}

def output_words(t):
    return {role:[words(a) for a in t["output"][role]] for role in ("raws","outputs")}

def run(root,source_sha,store):
    root=Path(root);joint=root/"dependencies/joint";paired=joint/"dependencies/paired"
    old=paired/"dependencies/base";store.set_phase("inputs")
    raw=io.read_file(paired/"metadata/PUBLIC_INPUT_BINDING.original.json",C.META_CAP)
    if io.sha(raw)!=hl_contract.PUBLIC_SOURCE:raise ValueError("Exact same two exposed rows")
    admitted=mm4_inputs.admit_public_binding(json.loads(raw),str(old))
    keep(store.snapshot,"active.public_admission",{"raw":raw,"admitted":admitted})
    ir=Recorder(cost(decode=8),store.retain,max_calls=128)
    public=mm4_inputs.load_public(admitted,ir);base,kernel=mm4_restore.load(admitted,recorder=ir)
    keep(store.snapshot,"active.inputs.ledger",_complete(ir,65))
    store.set_phase("checkpoint")
    metadata=io.read_json(paired/"metadata/JOINT_CHECKPOINT_METADATA.json",C.META_CAP)
    cr=Recorder(cost(),store.retain,max_calls=128)
    owner,control=saved_checkpoint.load(base,kernel,metadata,recorder=cr)
    keep(store.snapshot,"active.checkpoint.ledger",_complete(cr,61))
    frozen=saved_checkpoint.frozen_words(base,kernel)
    frozen_controls={n:proposals.arrays(owner,control)[n].tobytes() for n in proposals.NAMES[8:]}
    keep(store.snapshot,"active.fixed_original_words",{"base_kernel":frozen,"controls":frozen_controls,
      "owner":owner,"critic":control,"foundation_loaded":False})
    fee_source=io.sha(io.read_file(old/"bindings/ORIGINAL_T_FEE_CONTRACT.txt",C.META_CAP))
    price=call(store.snapshot,"active.original_price",mm4_fees.policy,fee_source)
    row_fees=[];parent_rows=[];warmup=[]
    for row in range(2):
        packet=public["packets"][row]
        if tuple(len(act.selected_positions(packet,m,0)) for m in range(4))!=C.SELECTED_COUNTS:
            raise ValueError("Fixed original selected widths")
        store.set_phase("warmup_row%d"%row,packet.identity)
        fee=call(store.snapshot,"active.row_fees",mm4_fees.per_row,packet,price)
        # Exact new profile accounting for the truly executed parent:
        # original dynamic root (includes four common candidates), original
        # decision, one refine, and the fifth candidate; no final emit yet.
        parent_cash=fee["dynamic_root"]+fee["critic"]+fee["current"][0]+C.PRICE
        fee_record={"row":row,"original_fees":fee,"price_policy":price,
          "already_paid_parent_cash":parent_cash,"warmup_candidate_blocks":5,
          "mask_increment_price":C.PRICE,"fixed_mask_decision_cash":C.PRICE*0,
          "emission_performed":False,"emission_cash":C.PRICE*0,
          "cash_timing":"parent prefix once at root; each new whole block postinverse once; no refund",
          "new_profile_not_claimed_equal_old_B2_objective":True,"hardware_calibration":False}
        fr=keep(store.snapshot,"active.paid_parent_fee",fee_record);row_fees.append((fee_record,fr))
        rec=Recorder(_warmup_work(),store.retain,max_calls=128)
        rr=h2_engine.prepare_root(base,owner,public["embeddings"][row],packet,recorder=rec)
        choice,dr=h2_engine.decision(base,owner,control,packet,kernel,rr["node"],4,recorder=rec)
        node,nr=h2_engine.child(base,owner,packet,rr["node"],choice,0,1,recorder=rec)
        parent=call(store.snapshot,"active.fixed_parent",parents.from_h2_node,base,packet,node)
        parent_rows.append(parent)
        lr=keep(store.snapshot,"active.warmup.ledger",_complete(rec,44))
        warmup.append({"row":row,"parent_identity":parent["identity"],"packet_identity":packet.identity,
          "node":nr,"decision":dr,"ledger":lr,"fee":fr,"candidates":5,"q_ticks":16,"compositions":2})
        del rr,node,choice,rec;gc.collect()
    store.set_phase("directions")
    definition=call(store.snapshot,"active.fixed_directions",D.build,owner,control,tuple(parent_rows),public["packets"])
    cases=[];centers={};analytics={};fd_inputs={};fd=[];invariants=[]
    counts={"forward":0,"reverse":0,"candidate":0,"candidate_pb":0,"readout_pb":0,"exp":0,"expm1":0}
    def one(case,row,mask,phase_owner,parent,gains,duration,reverse_required):
        packet=public["packets"][row]
        keep(store.snapshot,"active.case.inputs",{"case":case,"row":row,"mask":mask,"owner":phase_owner,
          "parent":parent,"gains":gains,"duration":duration,"reverse_required":reverse_required,
          "fixed_parent_fee_receipt":row_fees[row][1]})
        runner=ActiveStep(base,packet,retain=store.snapshot)
        budget=C.add(C.forward_work(mask),C.reverse_work(mask) if reverse_required else C.work())
        t=runner.forward(phase_owner,parent,mask,gains,duration,budget,
          remaining_cash=C.cash(mask),paid_prefix=row_fees[row][0]["already_paid_parent_cash"],keep_live=reverse_required)
        observed=call(store.snapshot,"active.probe",probe.evaluate,packet,t,seed=1.0 if reverse_required else None)
        reverse_receipt=None;directionals=None
        if reverse_required:
            rev=runner.vjp(t,observed["output_bar"],observed["raw_bar"],observed["state_bar"])
            reverse_receipt=runner.last_reverse_receipt
            directionals=call(store.snapshot,"active.directional",D.directional,rev,definition,row,mask)
            if any(rev["remaining_after"].values()):raise ValueError("Reverse closes whole local reservation")
        elif any(t["remaining_after"].values()):raise ValueError("Forward closes whole local reservation")
        row_result={"case":case,"row":row,"mask":mask,"owner_identity":phase_owner.identity,
          "parent_identity":parent["identity"],"forward_identity":t["identity"],
          "forward_receipt":runner.last_forward_receipt,"reverse_receipt":reverse_receipt,
          "probe_value":observed["value"],"output_words":output_words(t),
          "cash":{"prefix":str(row_fees[row][0]["already_paid_parent_cash"]),
                  "increment":str(C.cash(mask)),"paid_total":str(row_fees[row][0]["already_paid_parent_cash"]+C.cash(mask)),
                  "finish_performed":False},"budget":budget,"actual_returned":dict(runner.returned),
          "events":tuple(dict(x) for x in runner.events)}
        receipt=keep(store.snapshot,"active.case.return",row_result)
        if runner.attempted!=runner.returned or any(not e["validated"] for e in runner.events):
            raise ValueError("Every intended returned local call has its complete validated original")
        counts["forward"]+=runner.forwards;counts["reverse"]+=runner.reverses
        for k in ("candidate","candidate_pb","readout_pb","exp","expm1"):counts[k]+=runner.returned.get(k,0)
        cases.append(dict((k,v) for k,v in dict(row_result,case_receipt=receipt).items() if k not in ("events","budget")))
        runner.release();del runner,t,observed
        if reverse_required:del rev
        gc.collect()
        return row_result,directionals
    for mask in range(16):
        for row in range(2):
            store.set_phase("center_m%02d_r%d"%(mask,row),public["packets"][row].identity)
            g=tuple(float(C.GAIN_CENTER[m]) if m in C.active_modes(mask) else None for m in range(4))
            center,aa=one("center",row,mask,owner,parent_rows[row],g,1.0,True)
            centers[(mask,row)]=center;analytics[(mask,row)]=aa
    for mask in C.FD_MASKS:
        for row in range(2):
            for group in C.GROUPS:
                pair={}
                for sign in (-1,1):
                    phase="fd_m%02d_r%d_%s_%s"%(mask,row,group,"minus" if sign<0 else "plus")
                    store.set_phase(phase,public["packets"][row].identity)
                    p=parent_rows[row];po,pc=owner,control;duration=1.0
                    g=tuple(float(C.GAIN_CENTER[m]) if m in C.active_modes(mask) else None for m in range(4))
                    if group=="generator":
                        proposal=D.owner_endpoint(base,owner,control,definition,sign,source_sha,store.snapshot)
                        po,pc=proposal["actuator"],proposal["critic"]
                    elif group=="gain":
                        g=tuple(None if x is None else x+sign*C.STEP*float(definition["gain"][m]) for m,x in enumerate(g))
                    elif group=="duration":duration+=sign*C.STEP*definition["duration"]
                    elif group=="physical":
                        boundary=owned(p["state"].boundary+sign*C.STEP*definition["rows"][row]["physical"])
                        p=parents.with_boundary(base,public["packets"][row],p,boundary,
                            invoke=lambda label,fn,*a:call(store.snapshot,label,fn,*a))
                        keep(store.snapshot,"active.physical_endpoint",p)
                    elif group=="raw_output":
                        p=D.raw_output_endpoint(base,public["packets"][row],p,definition["rows"][row],sign,store.snapshot)
                    rr,_=one("fd_"+group+("_minus" if sign<0 else "_plus"),row,mask,po,p,g,duration,False)
                    pair[sign]=rr
                    for n in proposals.NAMES[8:]:
                        if proposals.arrays(po,pc)[n].tobytes()!=frozen_controls[n]:raise ValueError("Fixed controls")
                    if group=="generator":del proposal
                value=call(store.snapshot,"active.fd",D.compare,pair[1]["probe_value"],pair[-1]["probe_value"],analytics[(mask,row)][group])
                record={"mask":mask,"row":row,"group":group,"plus":pair[1]["forward_receipt"],
                  "minus":pair[-1]["forward_receipt"],"center":centers[(mask,row)]["reverse_receipt"],"returned":value}
                keep(store.snapshot,"active.fd.comparison",record);fd.append(record)
                # Preserve all fixed comparisons, including failures; no early
                # accepted-direction search and no replacement scientific calls.
    for mask in C.FD_MASKS:
        for row in range(2):
            store.set_phase("inactive_m%02d_r%d"%(mask,row),public["packets"][row].identity)
            q=D.owner_endpoint(base,owner,control,definition,1,source_sha,store.snapshot,inactive_mask=mask)
            g=tuple(float(C.GAIN_CENTER[m]) if m in C.active_modes(mask) else None for m in range(4))
            r,_=one("inactive_owner",row,mask,q["actuator"],parent_rows[row],g,1.0,False)
            check={"row":row,"mask":mask,"center_forward":centers[(mask,row)]["forward_receipt"],
              "endpoint_forward":r["forward_receipt"],"new_owner":r["owner_identity"],
              "old_owner":owner.identity,"all_raw_output_words_equal":r["output_words"]==centers[(mask,row)]["output_words"],
              "no_inactive_calls":r["actual_returned"].get("candidate")==len(C.active_modes(mask))}
            keep(store.snapshot,"active.inactive_owner.comparison",check);invariants.append(check);del q
    store.set_phase("conclusion")
    saved_checkpoint.require_frozen(base,kernel,frozen)
    for n in proposals.NAMES[8:]:
        if proposals.arrays(owner,control)[n].tobytes()!=frozen_controls[n]:raise ValueError("Original controls changed")
    expected={k:C.matrix()[k] for k in counts}
    complete={"schema":C.PROFILE,"source_manifest_sha256":source_sha,"matrix":C.matrix(),
      "cohort_identity":public["cohort_identity"],"episodes":["P18_08","P31_06"],
      "base_identity":base.identity,"kernel_identity":kernel.source_id,"owner_identity":owner.identity,
      "checkpoint_sha256":metadata["sha256"],"direction_identity":definition["identity"],
      "warmup":warmup,"cases":cases,"fd":fd,"inactive_owner":invariants,"actual_operator_counts":counts,
      "logical_capture_count":len(store.entries)+1,"successful_capture_bound":C.SUCCESS_CAPTURE_BOUND,
      "passed":counts==expected and len(cases)==76 and len(fd)==20 and len(invariants)==4
        and len(store.entries)+1<=C.SUCCESS_CAPTURE_BOUND
        and all(x["returned"]["passed"] for x in fd)
        and all(x["all_raw_output_words_equal"] and x["no_inactive_calls"] and x["new_owner"]!=x["old_owner"] for x in invariants),
      "new_target":0,"new_encoder":0,"native":0,"hard_emit_decode":0,
      "quality_performance_or_end_to_end_training_claim":False}
    keep(store.snapshot,"ACTIVE.COMPLETE_RESULT",complete)
    if not complete["passed"]:raise ValueError("Fixed qualification rejected; all completed original returns retained")
    return complete

