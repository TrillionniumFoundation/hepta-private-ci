"""Actual discrete skip and smooth VJP on one fixed active set.
No inactive candidate, exponential, candidate PB, or hidden tanh carry.
"""
import math
from fractions import Fraction
import numpy as np
import modal_actuators as act
import h2_raw
import learned_mass_readout as readout
from natural400_common import checked, owned, seal, stable_tanh_derivative
from h2_calls import keep
import gain_parent as parents
import am_contract as C

def selected(packet, mode):
    positions=act.selected_positions(packet,mode,0)
    if len(positions)!=C.SELECTED_COUNTS[mode]:raise ValueError("Fixed original support")
    return tuple((j,k) for j in positions for k in range(33,127)) if mode==0 else positions

def identity(t):
    meta=(C.PROFILE,t["owner_identity"],t["base_identity"],t["parent_identity"],
      t["packet_identity"],t["cache_identity"],t["mask"],t["gains"],t["duration"],
      tuple((f["mode"],f["indices"],f["candidate_identity"],f["candidate_receipt"]["sequence"],
             f["candidate_receipt"]["sha256"],f["alpha"],f["decay"]) for f in t["flows"]))
    arrays=tuple(("raw%d"%m,x) for m,x in enumerate(t["output"]["raws"]))
    arrays+=tuple(("output%d"%m,x) for m,x in enumerate(t["output"]["outputs"]))
    arrays+=tuple(("%d_%s"%(f["mode"],k),f[k]) for f in t["flows"]
      for k in ("candidate_raw","parent_raw","delta","scaled","selected_raw","activated"))
    return seal("active-mask:"+repr(meta),arrays)

class ActiveStep:
    def __init__(self,base,packet,*,retain):
        self.base,self.packet,self.retain=base,packet,retain
        self.context=None;self.events=[];self.attempted={};self.returned={}
        self.forwards=self.reverses=0
        self.last_forward_receipt=self.last_reverse_receipt=None

    def invoke(self,label,category,mode,request,fn):
        q=keep(self.retain,label+".request",dict(request,call_category=category,mode=mode,
             local_ordinal=len(self.events)+1))
        row={"ordinal":len(self.events)+1,"label":label,"category":category,"mode":mode,
             "request":q,"dispatch_intent":True,"entered":False,"returned":None,"validated":False}
        self.events.append(row)
        # Intent and the full request are durable first; a process death in the
        # next instruction leaves entry UNKNOWN, never an invented zero attempt.
        row["entered"]=True
        self.attempted[category]=self.attempted.get(category,0)+1
        try:
            value=fn()
            r=keep(self.retain,label+".return",value)
            row["returned"]=r;self.returned[category]=self.returned.get(category,0)+1
            return value,r
        except BaseException as primary:
            row["exception"]={"type":type(primary).__name__,"message":str(primary)}
            try:keep(self.retain,label+".failure",dict(row))
            except BaseException as secondary:primary.add_note("Full failed call retention also failed: "+repr(secondary))
            raise

    def validate_call(self):
        self.events[-1]["validated"]=True

    def forward(self,owner,parent,mask,gains,duration,remaining,*,remaining_cash,paid_prefix,keep_live=False):
        if self.context is not None:raise ValueError("Previous actual context must be released")
        parents.validate(self.base,self.packet,parent);owner.validate()
        modes=C.active_modes(mask)
        if owner.base_identity!=self.base.identity:raise ValueError("Fixed complete base owner")
        if type(gains) is not tuple or len(gains)!=4:raise TypeError("Sparse gain tuple")
        if type(duration) is not float or not math.isfinite(duration) or not C.DURATION_MIN<=duration<=C.DURATION_MAX:
            raise ValueError("Fixed positive duration box")
        for m,g in enumerate(gains):
            if m in modes:
                if type(g) is not float or not math.isfinite(g) or not C.GAIN_MIN<=g<=C.GAIN_MAX:
                    raise ValueError("Active interior gain")
            elif g is not None:raise ValueError("Inactive gain is absent")
        charge=C.forward_work(mask);after=C.subtract(remaining,charge)
        if (type(remaining_cash) is not Fraction or type(paid_prefix) is not Fraction
            or paid_prefix<0 or remaining_cash<C.cash(mask)):
            raise ValueError("Exact whole-block cash budget before dispatch")
        cash_after=remaining_cash-C.cash(mask)
        if keep_live:C.subtract(after,C.reverse_work(mask))
        keep(self.retain,"active.forward.request",{"owner":owner,"parent":parent,"mask":mask,
          "gains":gains,"duration":duration,"before":remaining,"charge":charge,"after":after,
          "keep_live":keep_live,"cash_increment":C.cash(mask),"remaining_cash":remaining_cash,
          "cash_after":cash_after,"already_paid_prefix":paid_prefix})
        raws=list(parent["raws"]);outputs=list(parent["outputs"]);flows=[];refs=[];candidates={}
        started=len(self.events);flow_prefix=None
        try:
            for m in modes:
                def candidate():
                    return h2_raw.candidate(self.base,owner,self.packet,parent["composed"],m,
                      retain_partial=lambda x:keep(self.retain,"active.candidate.%d.partial"%m,x))
                candidate_value,r=self.invoke("active.candidate.%d"%m,"candidate",m,
                  {"owner":owner,"base_identity":self.base.identity,"packet_identity":self.packet.identity,
                   "cache":parent["composed"],"parent_identity":parent["identity"]},candidate)
                act.validate_return(self.base,self.packet,parent["composed"],candidate_value)
                self.validate_call();candidates[m]=candidate_value
                refs.append({"mode":m,"identity":candidate_value["identity"],"receipt":r})
                x=float(gains[m])*duration
                decay,er=self.invoke("active.exp.%d"%m,"exp",m,{"exponent":-x},
                    lambda:math.exp(-x))
                self.validate_call()
                negative_alpha,xr=self.invoke("active.expm1.%d"%m,"expm1",m,{"exponent":-x},
                    lambda:math.expm1(-x))
                self.validate_call();alpha=-negative_alpha
                indices=selected(self.packet,m)
                proposed=owned([candidate_value["text_tape"].text_output[j] for j in indices]) if m==0 else owned(candidate_value["new_raw"])
                previous=owned([parent["raws"][m][j] for j in indices])
                delta=np.zeros(len(indices),dtype="<f8");scaled=np.zeros_like(delta);new=np.zeros_like(delta)
                progress={"completed_coordinates":0,"coordinate":0,"assigned_operation":"none"}
                flow_prefix={"mode":m,"indices":indices,"candidate_raw":proposed,"parent_raw":previous,
                  "delta":delta,"scaled":scaled,"selected_raw":new,"progress":progress,
                  "unassigned_zero_tail_is_placeholder_not_computed":True}
                for k in range(len(indices)):
                    progress["coordinate"]=k;progress["assigned_operation"]="none"
                    delta[k]=float(proposed[k])-float(previous[k])
                    progress["assigned_operation"]="delta"
                    scaled[k]=alpha*float(delta[k]);progress["assigned_operation"]="scaled"
                    new[k]=float(previous[k])+float(scaled[k]);progress["assigned_operation"]="selected_raw"
                    progress["completed_coordinates"]=k+1
                activated=owned(new if m==0 else np.tanh(new))
                flow_prefix["activated_return"]=activated
                rr=np.array(parent["raws"][m],copy=True);oo=np.array(parent["outputs"][m],copy=True)
                for k,j in enumerate(indices):rr[j]=new[k];oo[j]=activated[k]
                raws[m],outputs[m]=owned(rr),owned(oo)
                f={"mode":m,"indices":indices,"candidate_identity":candidate_value["identity"],
                  "candidate_receipt":r,"exp_receipt":er,"expm1_receipt":xr,
                  "gain":gains[m],"duration":duration,"alpha":alpha,"decay":decay,
                  "candidate_raw":proposed,"parent_raw":previous,"delta":owned(delta),
                  "scaled":owned(scaled),"selected_raw":owned(new),"activated":activated}
                keep(self.retain,"active.flow.%d.return"%m,f);flows.append(f);flow_prefix=None
            t={"profile":C.PROFILE,"base_identity":self.base.identity,"owner_identity":owner.identity,
              "packet_identity":self.packet.identity,"parent_identity":parent["identity"],
              "cache_identity":parent["composed"].identity,"state_identity":parent["state"].identity,
              "mask":mask,"active_modes":modes,"gains":gains,"duration":duration,
              "parent_original":parent,
              "flows":tuple(flows),"candidate_returns":tuple(refs),
              "output":{"state":parent["state"],"raws":tuple(raws),"outputs":tuple(outputs)},
              "remaining_before":dict(remaining),"charge":charge,"remaining_after":after,
              "cash_increment":C.cash(mask),"cash_before":remaining_cash,"cash_after":cash_after,
              "already_paid_prefix":paid_prefix,"events":tuple(dict(x) for x in self.events[started:]),
              "alias_contract":{"inactive_arrays_are_parent_objects":True,"physical_state_is_parent_object":True},
              "inactive_candidate_calls":0,"hard_gradient":False,"foundation_gradient":False}
            t["identity"]=identity(t)
            self.last_forward_receipt=keep(self.retain,"active.forward.return",t)
            self.validate(t,owner,parent);self.forwards+=1
            if keep_live:self.context={"tape":t,"identity":t["identity"],"owner":owner,"parent":parent,
                "candidates":candidates,"remaining_after":tuple(after[k] for k in C.WORK_KEYS)}
            return t
        except BaseException as primary:
            if flow_prefix is not None:
                try:keep(self.retain,"active.flow.failed_prefix",dict(flow_prefix,
                    error={"type":type(primary).__name__,"message":str(primary)}))
                except BaseException as secondary:primary.add_note("Flow internal prefix preservation failed: "+repr(secondary))
            try:keep(self.retain,"active.forward.failure",{"mask":mask,"completed_modes":tuple(f["mode"] for f in flows),
              "events":tuple(dict(x) for x in self.events[started:]),"remaining_after_reservation":after,
              "started_modes":tuple(e["mode"] for e in self.events[started:] if e["category"]=="candidate"),
              "cash_reserved":C.cash(mask),
              "cash_dispatch_intent_prefix":C.PRICE*sum(e["category"]=="candidate" for e in self.events[started:]),
              "unstarted_reservation_not_reported_as_completed_spend":True,
              "no_refund":True,"error":{"type":type(primary).__name__,"message":str(primary)}})
            except BaseException as secondary:primary.add_note("Forward prefix preservation failed: "+repr(secondary))
            raise

    def validate(self,t,owner,parent):
        parents.validate(self.base,self.packet,parent)
        if (t["profile"]!=C.PROFILE or t["identity"]!=identity(t)
            or t["owner_identity"]!=owner.identity or t["parent_identity"]!=parent["identity"]
            or t["packet_identity"]!=self.packet.identity or t["cache_identity"]!=parent["composed"].identity
            or t["active_modes"]!=C.active_modes(t["mask"])
            or tuple(f["mode"] for f in t["flows"])!=t["active_modes"]
            or tuple(r["mode"] for r in t["candidate_returns"])!=t["active_modes"]
            or t["charge"]!=C.forward_work(t["mask"])
            or t["remaining_after"]!=C.subtract(t["remaining_before"],t["charge"])
            or t["cash_increment"]!=C.cash(t["mask"])
            or t["cash_after"]!=t["cash_before"]-t["cash_increment"] or t["cash_after"]<0
            or t["output"]["state"] is not parent["state"]):raise ValueError("Exact active forward/source/cash")
        for m,shape in enumerate(C.SHAPES):
            for role in ("raws","outputs"):checked(t["output"][role][m],shape,"complete retained "+role)
            if np.any(np.abs(t["output"]["raws"][m])>256) or (m and np.any(np.abs(t["output"]["outputs"][m])>1)):
                raise ValueError("Actual returned domain, not clipped")
            if m not in t["active_modes"]:
                for role in ("raws","outputs"):
                    if t["output"][role][m] is not parent[role][m]:raise ValueError("Exact inactive object alias")
                    parents.same(t["output"][role][m],parent[role][m],"Inactive complete word carry")
            else:
                indices=selected(self.packet,m);mask=np.zeros(shape,dtype=bool)
                f=t["flows"][t["active_modes"].index(m)]
                if type(f["indices"]) is not tuple or f["indices"]!=indices:
                    raise ValueError("Complete exact fixed selected support in the actual flow tape")
                item=t["candidate_returns"][t["active_modes"].index(m)]
                if f["candidate_identity"]!=item["identity"] or f["candidate_receipt"]!=item["receipt"]:
                    raise ValueError("Exact actual candidate receipt in the flow tape")
                for name in ("candidate_raw","parent_raw","delta","scaled","selected_raw","activated"):
                    checked(f[name],(C.WIDTHS[m],),"full selected flow "+name)
                for j in indices:mask[j]=True
                for role in ("raws","outputs"):
                    if t["output"][role][m][~mask].tobytes()!=parent[role][m][~mask].tobytes():
                        raise ValueError("Nonselected coordinate carry")
        parents.same(t["output"]["raws"][0],t["output"]["outputs"][0],"Text equality")
        return t

    def vjp(self,t,output_bar,raw_bar,state_bar):
        live=self.context
        if (live is None or live["tape"] is not t or live["identity"]!=t["identity"]
            or live["remaining_after"]!=tuple(t["remaining_after"][k] for k in C.WORK_KEYS)):
            raise ValueError("Only the exact issued fresh local tape and budget may reverse")
        owner,parent=live["owner"],live["parent"];self.validate(t,owner,parent)
        if type(output_bar) is not tuple or type(raw_bar) is not tuple or len(output_bar)!=4 or len(raw_bar)!=4:
            raise TypeError("Distinct complete raw/output seed tuples")
        if type(state_bar) is not dict or set(state_bar)!=set(C.STATE_NAMES):raise TypeError("Full physical seed")
        remaining=C.subtract(t["remaining_after"],C.reverse_work(t["mask"]))
        keep(self.retain,"active.reverse.request",{"forward_identity":t["identity"],"forward_receipt":self.last_forward_receipt,
          "output_bar":output_bar,"raw_bar":raw_bar,"state_bar":state_bar,
          "charge":C.reverse_work(t["mask"]),"remaining_after":remaining})
        try:
            for m,shape in enumerate(C.SHAPES):
                checked(output_bar[m],shape,"fresh output bar");checked(raw_bar[m],shape,"already raw bar")
            previous_raw=list(raw_bar);previous_output=list(output_bar)
            features=np.zeros((1,16),dtype="<f8");locals_=[]
            gain_bar=[None]*4;duration_terms=[];started=len(self.events)
            for f in t["flows"]:
                m=f["mode"];indices=f["indices"]
                pr=np.array(raw_bar[m],copy=True);po=np.array(output_bar[m],copy=True)
                cb=np.zeros(C.SHAPES[m],dtype="<f8");terms=[];lambdas=[]
                derivative=np.ones(len(indices),dtype="<f8") if m==0 else stable_tanh_derivative(f["selected_raw"])
                for k,j in enumerate(indices):
                    lam=float(raw_bar[m][j])+float(output_bar[m][j])*float(derivative[k])
                    lambdas.append(lam);cb[j]=f["alpha"]*lam;pr[j]=(1.0-f["alpha"])*lam;po[j]=0.
                    terms.append(lam*float(f["delta"][k]))
                d=math.fsum(terms);gain_bar[m]=t["duration"]*f["decay"]*d
                duration_terms.append(t["gains"][m]*f["decay"]*d)
                previous_raw[m],previous_output[m]=owned(pr),owned(po)
                keep(self.retain,"active.reverse.split.%d"%m,{"mode":m,"lambda":owned(lambdas),
                  "candidate_raw_bar":owned(cb),"parent_raw_bar":previous_raw[m],
                  "parent_output_bar":previous_output[m],"dot_terms":tuple(terms),"dot":d,
                  "gain_bar":gain_bar[m],"duration_term":duration_terms[-1]})
                def pb():
                    return h2_raw.candidate_raw_pullback(self.base,self.packet,parent["composed"],
                      live["candidates"][m],owned(cb),retain=self.retain)
                v,r=self.invoke("active.candidate_pb.%d"%m,"candidate_pb",m,
                  {"candidate_identity":live["candidates"][m]["identity"],"candidate_receipt":f["candidate_receipt"],
                   "raw_bar":owned(cb),"forward_identity":t["identity"]},pb)
                self.validate_call();locals_.append(v);features+=v["features"]
            rp=None
            if t["active_modes"]:
                rp,r=self.invoke("active.shared_readout_pb","readout_pb",None,
                  {"cache":parent["composed"].readout_tape,"feature_bar":owned(features),"forward_identity":t["identity"]},
                  lambda:readout.pullback(parent["composed"].readout_tape,owned(features)))
                self.validate_call()
            full_state={}
            for name,shape in zip(C.STATE_NAMES,C.STATE_SHAPES):
                checked(state_bar[name],shape,"physical seed")
                full_state[name]=owned(state_bar[name] if rp is None else state_bar[name]+rp["state"][name])
            pars={"text_weight":owned(sum((v["text_weight"] for v in locals_),np.zeros_like(owner.text_owner.weight))),
              "text_bias":owned(sum((v["text_bias"] for v in locals_),np.zeros_like(owner.text_owner.bias))),
              "numeric_weights":tuple(owned(sum((v["numeric_weights"][m] for v in locals_),np.zeros_like(owner.weights[m]))) for m in range(3)),
              "numeric_biases":tuple(owned(sum((v["numeric_biases"][m] for v in locals_),np.zeros_like(owner.biases[m]))) for m in range(3))}
            result={"profile":C.PROFILE,"mask":t["mask"],"forward_identity":t["identity"],
              "forward_receipt":self.last_forward_receipt,"parameters":pars,
              "parent_raw":tuple(previous_raw),"parent_output":tuple(previous_output),
              "parent_physical":full_state,"gain":tuple(gain_bar),"duration":math.fsum(duration_terms),
              "feature_bar":owned(features),"fixed_readout_parameter_diagnostic":None if rp is None else rp["weights"],
              "remaining_after":remaining,"events":tuple(dict(x) for x in self.events[started:]),
              "inactive_gain_derivative_exists":False,"inactive_carry_is_product_state":True,
              "shared_readout_pullbacks":int(bool(t["active_modes"])),"encoder_gradient":False,
              "scope":"fixed-mask real smooth product-state expression; empirical F64 FD only"}
            self.last_reverse_receipt=keep(self.retain,"active.reverse.return",result);self.reverses+=1
            return result
        except BaseException as primary:
            try:keep(self.retain,"active.reverse.failure",{"forward_identity":t["identity"],
                "events":tuple(dict(x) for x in self.events),"error":{"type":type(primary).__name__,"message":str(primary)}})
            except BaseException as secondary:primary.add_note("Reverse prefix preservation failed: "+repr(secondary))
            raise
        finally:self.context=None

    def release(self):
        if self.context is not None:
            keep(self.retain,"active.release",{"forward_identity":self.context["tape"]["identity"],"without_reverse":True})
            self.context=None

