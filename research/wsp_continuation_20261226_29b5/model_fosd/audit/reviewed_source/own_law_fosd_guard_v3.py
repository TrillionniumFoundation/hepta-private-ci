"""Exact conditional FOSD early stopping under the pinned finite own-law kernel.

This module accepts no independent evaluation law, hidden labels or evaluation
law identifier. Past exact fees are a common payoff translation; the complete
original physical state (including its F64 charges) remains an Actor input.
"""
from collections import defaultdict
from fractions import Fraction as F
import math,struct,time
from domain import need,wire,pin,MAX_BITS

class LocalProofUnavailable(Exception):
    """A declared local certificate validation or representation limit."""

def proof_need(ok,reason):
    if not ok:raise LocalProofUnavailable(reason)

def bounded(value):
    need(type(value) is F,"INTERNAL_RATIONAL_TYPE")
    proof_need(max(abs(value.numerator).bit_length(),value.denominator.bit_length())<=MAX_BITS,"LOCAL_RATIONAL_CAPACITY")
    return value

TERMINAL=(0,4,5)
CONTINUATION=(1,2,3)

def downward_word(value):
    need(type(value) is F,"EXACT_BOUND_INPUT")
    rounded=float(value)
    need(math.isfinite(rounded),"FINITE_LOWER_BOUND")
    if F(rounded)>value:rounded=math.nextafter(rounded,-math.inf)
    need(math.isfinite(rounded) and F(rounded)<=value,"OUTWARD_LOWER_BOUND")
    return struct.unpack("<Q",struct.pack("<d",rounded))[0],rounded

def payoff(joint):
    result=defaultdict(F)
    for (reward,calls),mass in joint.items():result[reward]=bounded(result[reward]+mass)
    proof_need(sum(result.values(),F())==1,"UNIT_PAYOFF")
    return dict(result)

def dominance(parent,candidate):
    p,c=payoff(parent),payoff(candidate);cp=cc=F();rows=[]
    for x in sorted(set(p)|set(c)):
        cp=bounded(cp+p.get(x,F()));cc=bounded(cc+c.get(x,F()))
        rows.append((x,cp,cc,bounded(cp-cc)))
    proof_need(cp==cc==1,"COMPLETE_CDF_SUPPORT")
    margin=min(v[3] for v in rows)
    gain=bounded(sum((x*m for x,m in c.items()),F())-sum((x*m for x,m in p.items()),F()))
    return margin,gain,rows

def encode(joint):
    return [[str(x),n,str(m)] for (x,n),m in sorted(joint.items())]

class OwnLawBaseline:
    def __init__(self,public,interfaces,parent,child,legal,choose,check,contract,fenv,controls,counts,arm):
        self.public,self.public_key=public,wire(public)
        self.ctx,self.legal,self.choose,self.check,self.contract=interfaces.ctx,legal,choose,check,contract
        self.parent,self.child,self.fenv,self.controls=parent,child,fenv,controls
        self.counts,self.arm=counts,arm
        own=interfaces.planning["OwnTableLaw"](parent,interfaces.ctx)
        self.oracle=interfaces.ctx.Oracle(public,own,parent.artifact["confusion"])
        self.states,self.predictions,self.pmfs,self.posteriors={}, {}, {}, {}
        self.aux_rows=[]
    def count(self,name,value=1):self.counts[self.arm+"_"+name]+=value
    def register(self,state):
        key=wire(state)
        need(type(state) is dict and type(state.get("tick")) is int and 0<=state["tick"]<=6,"FINITE_ORIGINAL_STATE")
        if key not in self.states:
            need(len(self.states)<5461,"CONDITIONAL_BASELINE_STATE_CAP")
            self.states[key]=state;self.count("registered_states")
        return key
    def predict(self,role,state,purpose):
        key=self.register(state);cache_key=role,key
        need(role in ("parent","candidate"),"ISOLATED_FOSD_ROLE")
        if cache_key in self.predictions:
            self.count(role+"_prediction_cache_hits");return self.predictions[cache_key]
        self.count(role+"_prediction_cache_misses")
        actor=self.parent if role=="parent" else self.child
        mask=self.legal(self.public,state)
        need(type(mask) is list and len(mask)==6 and any(mask),"ORIGINAL_MASK")
        need(self.fenv.observe()["controls"]==self.controls,"GUARD_FP_BEFORE")
        self.count(role+"_Actor_attempts");self.count(purpose+"_Actor_attempts")
        cpu,wall=time.process_time_ns(),time.monotonic_ns()
        prediction=actor.predict(self.public,state)
        cpu_used,wall_used=time.process_time_ns()-cpu,time.monotonic_ns()-wall
        self.count(role+"_Actor_CPU_ns",cpu_used);self.count(role+"_Actor_wall_ns",wall_used)
        self.count(role+"_Actor_returns");self.count(purpose+"_Actor_returns")
        self.count(purpose+"_Actor_CPU_ns",cpu_used);self.count(purpose+"_Actor_wall_ns",wall_used)
        need(self.fenv.observe()["controls"]==self.controls,"GUARD_FP_AFTER")
        raw=self.check.prediction_bytes(prediction);action=self.choose(prediction,mask)
        exact=self.contract.exact_argmax(self.contract.words(raw["q6"],6),tuple(i for i,v in enumerate(mask) if v))
        need(action==exact and mask[action],"GUARD_ORIGINAL_ARGMAX")
        need(wire(state)==key and wire(self.public)==self.public_key,"GUARD_INPUTS_UNCHANGED")
        value=(prediction,raw,action);self.predictions[cache_key]=value
        self.aux_rows.append({"role":role,"purpose":purpose,"state":state,"state_identity":pin(key),
            "action":action,"legal":[i for i,v in enumerate(mask) if v],
            "prediction_f64le_hex":{k:v.hex() for k,v in raw.items()}})
        return value
    def posterior(self,state):
        key=self.register(state)
        if key not in self.posteriors:
            self.count("own_posterior_calls");value=float(self.oracle.posterior(state))
            proof_need(math.isfinite(value) and 0<=value<=1,"OWN_POSTERIOR")
            self.posteriors[key]=F(value)
        return self.posteriors[key]
    def terminal(self,state,action):
        need(action in TERMINAL,"TERMINAL_ACTION")
        if action==0:return {(F(),1):F(1)}
        p=self.posterior(state);correct=p if action==5 else 1-p
        return {k:v for k,v in { (F(1),1):correct,(F(-1),1):1-correct}.items() if v}
    def conditional(self,state,phase="online"):
        key=self.register(state)
        if key in self.pmfs:self.count(phase+"_PMF_cache_hits");return self.pmfs[key]
        self.count(phase+"_PMF_cache_misses");self.count("baseline_PMF_nodes")
        _,_,action=self.predict("parent",state,"conditional_baseline" if phase=="online" else "verification_baseline")
        if action in TERMINAL:result=self.terminal(state,action)
        else:
            need(state["tick"]<6,"FINITE_HORIZON")
            self.count("own_outcomes_calls");raw=self.ctx.outcomes(self.public,state,action,self.oracle)
            proof_need(0<len(raw)<=3,"OWN_OUTCOME_EXTENT")
            entries=[];total=F();float_total=0.
            for probability,completion in raw:
                v=float(probability);proof_need(math.isfinite(v) and v>=0,"OWN_EDGE_F64")
                entries.append((F(v),completion));total+=F(v);float_total+=probability
            proof_need(total>0 and abs(float_total-1)<2e-11,"SOURCE_F64_ROW_MASS")
            result=defaultdict(F);rowmass=F()
            for mass,completion in entries:
                if not mass:self.count("zero_edges_excluded");continue
                probability=bounded(mass/total);rowmass+=probability
                self.count("own_successor_calls");child=self.ctx.successor(self.public,state,action,completion)
                cost=float(child["charges"]-state["charges"])
                proof_need(child["tick"]==state["tick"]+1 and math.isfinite(cost) and cost>=0,"EXACT_SOURCE_CHARGE_DIFFERENCE")
                fee=F(cost)
                for (x,n),p in self.conditional(child,phase).items():
                    target=(bounded(x-fee),n+1);result[target]=bounded(result[target]+probability*p)
            proof_need(rowmass==1,"EXACT_NORMALIZED_OWN_ROW")
            result={k:p for k,p in result.items() if p}
        proof_need(0<len(result)<=32768 and sum(result.values(),F())==1,"COMPLETE_CONDITIONAL_BASELINE_PMF")
        proof_need(all(-3<=x<=1 and 1<=n<=7-state["tick"] and p>0 for (x,n),p in result.items()),"CONDITIONAL_SUPPORT_AND_REMAINING_CALLS")
        need(wire(state)==key and wire(self.public)==self.public_key,"OWN_SOURCE_INPUTS_UNCHANGED")
        self.pmfs[key]=result;return result

class NativeFosdGate:
    def __init__(self,item,counts):
        import ctypes,fcntl,os
        from pathlib import Path
        p=Path(item["path"])
        need(p.is_absolute() and p.is_file() and not p.is_symlink(),"REGULAR_NATIVE_INPUT")
        raw=p.read_bytes();need(pin(raw)==item["identity"],"FROZEN_FOSD_ELF")
        self.identity=pin(raw);self.counts=counts
        need(hasattr(os,"memfd_create") and ctypes.sizeof(ctypes.c_uint64)==8,"NATIVE_U64_ABI")
        self.fd=os.memfd_create("hepta-local-fosd",os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
        need(os.write(self.fd,raw)==len(raw),"FULL_FOSD_IMAGE")
        seals=fcntl.F_SEAL_SEAL|fcntl.F_SEAL_SHRINK|fcntl.F_SEAL_GROW|fcntl.F_SEAL_WRITE
        fcntl.fcntl(self.fd,fcntl.F_ADD_SEALS,seals)
        need(fcntl.fcntl(self.fd,fcntl.F_GET_SEALS)==seals,"IMMUTABLE_FOSD_IMAGE")
        self.library=ctypes.CDLL("/proc/self/fd/"+str(self.fd),mode=ctypes.RTLD_LOCAL)
        self.function=self.library.wsp_local_fosd_select
        self.function.argtypes=[ctypes.c_uint64]*5;self.function.restype=ctypes.c_uint64
        counts["native_fosd_kernel_loads"]+=1
    def select(self,label,parent,candidate,cdf,mean):
        need(label in ("fosd_direct","fosd_adam") and type(parent) is int and type(candidate) is int and 0<=parent<6 and 0<=candidate<6,"FOSD_NATIVE_INPUTS")
        cword,cf=downward_word(cdf);mword,mf=downward_word(mean)
        self.counts[label+"_native_FOSD_attempts"]+=1
        cpu,wall=time.process_time_ns(),time.monotonic_ns()
        selected=int(self.function(parent,candidate,cword,mword,1))
        self.counts[label+"_native_FOSD_CPU_ns"]+=time.process_time_ns()-cpu
        self.counts[label+"_native_FOSD_wall_ns"]+=time.monotonic_ns()-wall
        self.counts[label+"_native_FOSD_returns"]+=1
        expected=candidate if parent in CONTINUATION and candidate in TERMINAL and cf>=0 and mf>0 else parent
        need(selected==expected,"ACTUAL_NATIVE_FOSD_SEMANTICS")
        return selected,{"cdf_lower_word":str(cword),"mean_lower_word":str(mword),
            "cdf_lower_f64_hex":float(cf).hex(),"mean_lower_f64_hex":float(mf).hex(),
            "scope":1,"selected_action":selected,"native_kernel":self.identity}

class FosdPolicies:
    def __init__(self,interfaces,actors,legal,choose,check,contract,fenv,controls,counts,native):
        self.interfaces,self.actors,self.legal,self.choose=interfaces,actors,legal,choose
        self.check,self.contract,self.fenv,self.controls=check,contract,fenv,controls
        self.counts,self.native=counts,native;self.solvers={};self.rows=[];self.public_key=None
    def start_world(self,public):
        need(not self.rows and not self.solvers,"PREVIOUS_WORLD_EVIDENCE_DRAINED")
        cpu,wall=time.process_time_ns(),time.monotonic_ns()
        self.public_key=wire(public)
        for label in ("fosd_direct","fosd_adam"):
            child=label.removeprefix("fosd_")
            self.solvers[label]=OwnLawBaseline(public,self.interfaces,self.actors["e6"],self.actors[child],
                self.legal,self.choose,self.check,self.contract,self.fenv,self.controls,self.counts,label)
        self.counts["FOSD_world_constructor_CPU_ns"]+=time.process_time_ns()-cpu
        self.counts["FOSD_world_constructor_wall_ns"]+=time.monotonic_ns()-wall

    def decide(self,label,public,state,mask,state_key):
        need(label in self.solvers and wire(public)==self.public_key and wire(state)==state_key and self.legal(public,state)==mask,"OWN_LAW_GUARD_INPUT")
        cpu,wall=time.process_time_ns(),time.monotonic_ns()
        s=self.solvers[label];s.count("policy_decisions")
        parent=s.predict("parent",state,"online_parent");pa=parent[2];child=None
        if pa in CONTINUATION:
            child=s.predict("candidate",state,"online_candidate");ca=child[2]
        else:
            ca=pa;s.count("candidate_calls_avoided_parent_terminal")
        eligible=pa in CONTINUATION and ca in TERMINAL
        parent_pmf=candidate_pmf=cdf_rows=None;proof_complete=False;proof_failure=None
        if eligible:
            s.count("local_proof_attempts")
            try:
                pc,pw=time.process_time_ns(),time.monotonic_ns()
                try:parent_pmf=s.conditional(state);candidate_pmf=s.terminal(state,ca)
                finally:
                    s.count("local_PMF_CPU_ns",time.process_time_ns()-pc);s.count("local_PMF_wall_ns",time.monotonic_ns()-pw)
                cc,cw=time.process_time_ns(),time.monotonic_ns();s.count("CDF_checks")
                try:margin,gain,cdf_rows=dominance(parent_pmf,candidate_pmf)
                finally:
                    s.count("CDF_CPU_ns",time.process_time_ns()-cc);s.count("CDF_wall_ns",time.monotonic_ns()-cw)
                downward_word(margin);downward_word(gain)
                proof_complete=True;s.count("CDF_atoms",len(cdf_rows));s.count("local_proof_completions")
                s.count("exact_FOSD_and_strict_mean" if margin>=0 and gain>0 else "exact_dominance_rejections")
            except LocalProofUnavailable as exc:
                proof_failure=str(exc);margin,gain=F(-1),F(-4);parent_pmf=candidate_pmf=cdf_rows=None
                s.count("local_proof_unavailable_fallbacks")
        else:
            # Finite-contract bounds only; no conditional proof is asserted here.
            margin,gain=F(-1),F(-4);s.count("direction_or_proposal_rejections")
        selected,receipt=self.native.select(label,pa,ca,margin,gain)
        accepted=selected!=pa
        if accepted:
            need(eligible and proof_complete and margin>=0 and gain>0 and selected==ca and child is not None,"EXACT_CERTIFICATE_FOR_CHANGED_ACTION")
            chosen=child;role=label.removeprefix("fosd_");s.count("accepted_stops")
        else:
            need(selected==pa,"ORIGINAL_PARENT_FALLBACK")
            chosen=parent;role="e6";s.count("parent_fallbacks")
            if proof_complete and margin>=0 and gain>0:s.count("positive_gain_rounded_to_zero_rejections")
        prediction,raw,action=chosen
        need(action==selected and self.check.prediction_bytes(prediction)==raw and mask[action],"COMPLETE_SELECTED_PREDICTION_WORDS")
        need(wire(state)==state_key and wire(public)==self.public_key and self.fenv.observe()["controls"]==self.controls,"FOSD_GUARD_UNCHANGED_INPUTS")
        record={"label":label,"public":pin(self.public_key),"state":state,"state_identity":pin(state_key),
            "parent_action":pa,"candidate_action":ca if child is not None else None,"proposal_computed":child is not None,
            "eligible_direction":eligible,"accepted_stop":accepted,"selected_action":selected,
            "selected_actor_role":role,"exact_cdf_margin_lower":str(margin),"exact_mean_gain":str(gain),
            "local_proof_computed":proof_complete,"local_proof_unavailable_reason":proof_failure,"own_law_only":True,"evaluation_law_received":False,
            "common_past_exact_fee_canceled":True,"native":receipt,
            "parent_joint_relative_payoff_remaining_calls":encode(parent_pmf) if proof_complete else None,
            "candidate_joint_relative_payoff_remaining_calls":encode(candidate_pmf) if proof_complete else None,
            "cdf_union_support":[list(map(str,v)) for v in cdf_rows] if proof_complete else None}
        self.rows.append(record)
        s.count("total_guard_CPU_ns",time.process_time_ns()-cpu);s.count("total_guard_wall_ns",time.monotonic_ns()-wall)
        return prediction,raw,selected,role,receipt

    def verify_root(self,values):
        # Executed only after all policy decisions and complete PMFs for this world.
        records=[];root=self.interfaces.ctx.initial(self.solvers["fosd_direct"].public)
        parent=values["learned"]["e6"];base=parent["joint"]
        for label,s in self.solvers.items():
            cpu,wall=time.process_time_ns(),time.monotonic_ns()
            own=s.conditional(root,phase="verification")
            need(own==base,"INDEPENDENT_RECURSION_EQUALS_COMPLETE_LEARNED_E6_FLOW")
            candidate=values["learned"][label];margin,gain,rows=dominance(base,candidate["joint"])
            need(margin>=0 and gain>=0 and candidate["calls"]<=parent["calls"],"ROOT_MODEL_LAW_DOMINANCE_THEOREM")
            calls=[]
            for n in range(1,8):
                cp=sum((p for (x,k),p in base.items() if k<=n),F())
                cc=sum((p for (x,k),p in candidate["joint"].items() if k<=n),F())
                need(cc>=cp,"ROOT_TASK_CALL_STOCHASTIC_REDUCTION")
                calls.append([n,str(cp),str(cc),str(cc-cp)])
            records.append({"label":label,"own_baseline_recursion_equals_evaluation_E6":True,
                "root_cdf_margin_lower":str(margin),"root_mean_gain":str(gain),
                "root_call_reduction":str(parent["calls"]-candidate["calls"]),
                "root_cdf_union_support":[list(map(str,v)) for v in rows],"call_cdf":calls,
                "guarantee_scope":"pinned_normalized_finite_own_law","independent_law_guarantee":False,
                "extra_guard_compute_in_original_N":False})
            s.count("postevaluation_root_verification_CPU_ns",time.process_time_ns()-cpu)
            s.count("postevaluation_root_verification_wall_ns",time.monotonic_ns()-wall)
        return records
    def take(self):
        proof,self.rows=self.rows,[]
        aux=[{"arm":label,**row} for label,s in self.solvers.items() for row in s.aux_rows]
        cache={label:{"registered_states":len(s.states),"predictions":len(s.predictions),
            "parent_conditional_pmfs":len(s.pmfs),"own_posteriors":len(s.posteriors)}
            for label,s in self.solvers.items()}
        self.solvers={};self.public_key=None
        return proof,aux,cache
