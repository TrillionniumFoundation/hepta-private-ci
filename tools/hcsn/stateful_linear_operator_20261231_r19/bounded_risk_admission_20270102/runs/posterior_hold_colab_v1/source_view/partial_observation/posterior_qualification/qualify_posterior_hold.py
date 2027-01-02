"""Independent frozen qualification of the shared-drift prepaid ledger.

No physical observations or owner execution. Floor and gradient intervals are
explicit frozen shared primitives. State, budget, KKT, float rounding and
stored-action observation checks are independent of the consumer internals.
"""
import argparse
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
PARENT=HERE.parent
UPSTREAM=PARENT.parent/"implementation"
FILTER_FREEZE=PARENT/"STATIC_DRIFT_SOURCE_FREEZE.json"
FILTER_FREEZE_SHA="6d768eb6559a035e61aaf26d227ebbcc479f8d86e65c9a51347d3b879b30acda"
CANDIDATE_SHA="640fef63614e1b4d1c954abed50964a68304516ff6f2ec8313ec42d612342d0e"


def q(value):return Fraction(value)


def numbers(value):
    if isinstance(value,dict):return {k:numbers(v) for k,v in value.items()}
    if isinstance(value,list):return [numbers(v) for v in value]
    if isinstance(value,str):
        try:return Fraction(value)
        except (ValueError,ZeroDivisionError):return value
    return value


def encoded(value):
    if isinstance(value,float) and not math.isfinite(value):return {"type":"float","nonfinite":repr(value)}
    if isinstance(value,Fraction):return str(value)
    if isinstance(value,dict):return {k:encoded(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [encoded(v) for v in value]
    return value


def dump(path,value):
    path.write_text(json.dumps(encoded(value),ensure_ascii=False,indent=2,allow_nan=False)+"\n")


def source_table():
    raw=FILTER_FREEZE.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=FILTER_FREEZE_SHA:
        raise ValueError("original observation freeze changed")
    original=json.loads(raw)["sha256"]
    if len(original)!=17:raise ValueError("original seventeen-source set changed")
    result={}
    for name,digest in original.items():
        actual=hashlib.sha256((PARENT/name).read_bytes()).hexdigest()
        if actual!=digest:raise ValueError("frozen observation dependency changed: "+name)
        result[str(Path("..")/name)]=actual
    result["../STATIC_DRIFT_SOURCE_FREEZE.json"]=FILTER_FREEZE_SHA
    for name in ("../posterior_hold_budget.py","qualify_posterior_hold.py",
                 "POSTERIOR_HOLD_PROTOCOL.json"):
        result[name]=hashlib.sha256((HERE/name).read_bytes()).hexdigest()
    if result["../posterior_hold_budget.py"]!=CANDIDATE_SHA:
        raise ValueError("reviewed combination candidate changed")
    return result


def observation_contract(model):
    out={k+"_exact":[str(q(v)) for v in model[k]]
         for k in ("diffusion","reset","refractory","caps")}
    states=[]
    for state in model["initial_states"]:
        active=state["phase"]=="active"
        states.append(dict(phase=state["phase"],
            distance_exact=str(q(state["distance"])) if active else "0",
            age_exact="0" if active else str(q(state["age"])),future_count=0))
    out.update(beta_by_environment_exact=[[str(q(v)) for v in row]
        for row in model["beta_by_environment"]],prior_one_exact=str(q(model["prior_one"])),
        absolute_start_exact=str(q(model["absolute_start"])),
        absolute_deadline_exact=str(q(model["absolute_deadline"])),initial_states=states)
    return out

class ExactMixedLedger:
    def __init__(self,audit,profile,max_segments,initial_snapshot,label):
        self.audit=audit
        self.profile=deepcopy(profile)
        self.model=numbers(profile["model"])
        self.n=len(self.model["diffusion"])
        self.caps=list(map(q,self.model["caps"]))
        self.weights=profile["weights"].copy()
        self.initial,self.budget=profile["initial"],profile["budget"]
        self.epsilon,self.delta=q(profile["epsilon"]),q(profile["delta"])
        self.start=q(self.model["absolute_start"])
        self.end=q(self.model["absolute_deadline"])
        self.now=self.start
        self.max_segments=max_segments
        self.states=deepcopy(observation_contract(profile["model"])["initial_states"])
        self.ss,self.aa=[Fraction(0)]*self.n,[Fraction(0)]*self.n
        self.tilt=[Fraction(0),Fraction(0)]
        self.windows=[]
        self.window_count=self.issued=self.closed=0
        self.pending=None
        self.latest_reference_values=[q(self.model["prior_one"])]*2
        self.latest_references=[]
        floors=[]
        for theta in (0,1):
            cells=[]
            for i,state in enumerate(self.model["initial_states"]):
                cells.append(dict(kind=state["phase"],
                    coordinate=state["distance"] if state["phase"]=="active" else state["age"],
                    beta=self.model["beta_by_environment"][theta][i],
                    diffusion=self.model["diffusion"][i],reset=self.model["reset"][i],
                    refractory=self.model["refractory"][i]))
            problem=dict(cells=cells,duration=self.end-self.start,
                resource_weights=self.weights.copy(),resource_initial=self.initial,
                resource_budget=self.budget)
            floors.append(audit.floor(problem,self.caps.copy(),precision=100))
            audit.counters["shared_floor_reference_calls"]+=1
        prior=q(self.model["prior_one"])
        exact_lo=(1-prior)*q(floors[0]["risk_minimum"][0])+prior*q(floors[1]["risk_minimum"][0])
        exact_hi=(1-prior)*q(floors[0]["risk_minimum"][1])+prior*q(floors[1]["risk_minimum"][1])
        reported=initial_snapshot["root_contract"]["minimum_risk_interval"]
        lo,hi=map(q,reported)
        audit.check(0<=lo<=exact_lo<=exact_hi<=hi<=self.epsilon<=1,
                    label+":root_env_joint_then_mixture")
        audit.check(hi-lo<=q(audit.protocol["root_mixture_interval_width"]),
                    label+":root_mixture_interval_width")
        self.contract=dict(resource_weights=self.weights.copy(),
            resource_initial=self.initial,resource_budget=self.budget,
            epsilon_exact=str(self.epsilon),root_delta_exact=str(self.delta),
            minimum_risk_interval=reported.copy(),
            environment_minimum_risk_intervals=[f["risk_minimum"].copy() for f in floors],
            absolute_start_exact=str(self.start),absolute_deadline_exact=str(self.end),
            max_segments=max_segments,precision=100,
            risk_semantics="original_root_mixture_probability",
            charge_semantics="conditional_expected_drift_prepayment")
        self.initial_balance=self.epsilon-hi
        self.balance=self.initial_balance
        self.root_reference=dict(conditional_floors=floors,
            exact_mixture_of_interval_endpoints=[str(exact_lo),str(exact_hi)])
        self.verify_snapshot(initial_snapshot,label+":initial")

    def verify_posterior(self,post,label):
        ck=self.audit.check
        ck(set(post)=={"log_likelihood_ratio_exact","prior_one_exact","posterior_one",
                       "numerical_status","precision"},label+":posterior_fields")
        ck(q(post["log_likelihood_ratio_exact"])==self.tilt[1]-self.tilt[0]
           and post["prior_one_exact"]==str(q(self.model["prior_one"]))
           and post["precision"]==100 and post["numerical_status"]=="enclosed",
           label+":exact_gaussian_tilt_and_prior")
        lo,hi=map(q,post["posterior_one"])
        ck(0<=lo<=hi<=1 and hi-lo<=q(self.audit.protocol["nominal_posterior_width"]),
           label+":posterior_interval")
        prior=q(self.model["prior_one"])
        exact_boundary=prior in (0,1) or self.tilt[1]==self.tilt[0]
        if exact_boundary:
            ck(lo<=prior<=hi,label+":exact_structural_reference")
            for p in self.latest_reference_values:
                ck(abs(p-prior)<=q(self.audit.protocol["reference_max_precision_difference"]),
                   label+":raw_reference_structural_roundoff")
        else:
            for j,p in enumerate(self.latest_reference_values):
                ck(lo<=p<=hi,label+":raw_density_reference_inside:"+str(j))
        return post

    def verify_observation_snapshot(self,observed,label):
        post=self.verify_posterior(observed["posterior"],label)
        expected=dict(model_contract=observation_contract(self.profile["model"]),
            observed_through_exact=str(self.now),windows=self.window_count,
            displacement_exact=[str(x) for x in self.ss],
            active_time_exact=[str(x) for x in self.aa],states=deepcopy(self.states),
            posterior=post,completed=self.now==self.end,
            physical_observations_proved=False,owner_executions=0)
        self.audit.check(observed==expected,label+":complete_observation_state")

    def verify_snapshot(self,snapshot,label):
        self.verify_observation_snapshot(snapshot["observation"],label+":observation")
        used=self.initial+sum(w*s["future_count"] for w,s in zip(self.weights,self.states))
        expected=dict(root_contract=deepcopy(self.contract),observation=snapshot["observation"],
            balance_exact=str(self.balance),initial_balance_exact=str(self.initial_balance),
            prepaid_spent_exact=str(self.initial_balance-self.balance),
            issued_segments=self.issued,closed_segments=self.closed,
            pending=deepcopy(self.pending),observed_resource=used,
            observed_resource_exceeds_budget=used>self.budget,
            completed=self.now==self.end and self.pending is None,
            physical_observations_proved=False,physical_execution_observed=False,owner_writes=0)
        self.audit.check(snapshot==expected,label+":complete_root_snapshot")
        self.audit.check(0<=self.balance<=self.initial_balance
            and self.closed<=self.issued<=self.max_segments
            and self.issued-self.closed==(self.pending is not None),
            label+":nonreplenishing_finite_pending_invariants")

    def accept_observation(self,end,actions,records,returned,evidence,label):
        ck=self.audit.check
        end=q(end);actions=list(map(q,actions))
        start=self.now
        ck(start<end<=self.end and len(records)==self.n,label+":complete_window_domain")
        normalized=[]
        for i,cell_records in enumerate(records):
            elapsed=Fraction(0)
            normalized_cell=[]
            for record in cell_records:
                dt=q(record["duration"]);kind=record["kind"]
                ck(dt>0,label+":positive_record_duration")
                elapsed+=dt
                state=self.states[i]
                part=dict(kind=kind,duration_exact=str(dt))
                if kind=="wait":
                    ck(state["phase"]=="refractory",label+":waiting_phase")
                    age=q(state["age_exact"])+dt
                    ck(age<=q(self.model["refractory"][i]),label+":waiting_release")
                    if age==q(self.model["refractory"][i]):
                        state.update(phase="active",distance_exact=str(q(self.model["reset"][i])),
                                     age_exact="0")
                    else:state["age_exact"]=str(age)
                else:
                    ck(state["phase"]=="active" and kind in ("hit","nohit"),
                       label+":active_phase")
                    old=q(state["distance_exact"])
                    new=Fraction(0) if kind=="hit" else q(record["end_distance"])
                    ck(kind=="hit" or new>0,label+":positive_survival_endpoint")
                    change=new-old
                    self.ss[i]+=change-actions[i]*dt
                    self.aa[i]+=dt
                    diffusion=q(self.model["diffusion"][i])
                    for theta in (0,1):
                        effective=q(self.model["beta_by_environment"][theta][i])-actions[i]
                        # Exact factor in the independent killed/hit kernel, not
                        # a call to candidate posterior or sufficient statistics.
                        self.tilt[theta]+=-effective*change/(2*diffusion)-effective**2*dt/(4*diffusion)
                    part.update(start_distance_exact=str(old),end_distance_exact=str(new))
                    if kind=="hit":
                        state.update(phase="refractory",distance_exact="0",age_exact="0")
                        state["future_count"]+=1
                    else:state["distance_exact"]=str(new)
                normalized_cell.append(part)
            ck(elapsed==end-start,label+":all_cells_cover_same_complete_window")
            normalized.append(normalized_cell)
        self.now=end
        index=self.window_count
        self.window_count+=1
        self.windows.append(dict(absolute_end=end,actions=actions,
                                 records_by_cell=deepcopy(records)))
        self.latest_references=[]
        evidence.update(window_index=index,actual_actions_exact=[str(a) for a in actions],
            exact_kernel_tilt_by_environment=[str(v) for v in self.tilt],
            displacement_exact=[str(v) for v in self.ss],
            active_time_exact=[str(v) for v in self.aa],references=self.latest_references)
        for dps in self.audit.protocol["reference_precisions"]:
            reference=self.audit.reference(self.model,self.windows,dps=dps)
            self.audit.counters["density_reference_calls"]+=1
            self.latest_references.append(reference)
        self.latest_reference_values=[q(r["posterior_one"]) for r in self.latest_references]
        difference=abs(self.latest_reference_values[1]-self.latest_reference_values[0])
        evidence["precision_difference_exact"]=str(difference)
        ck(difference<=q(self.audit.protocol["reference_max_precision_difference"]),
           label+":two_precision_density_reference")
        post=self.verify_posterior(returned["posterior"],label+":posterior")
        expected=dict(window=index,absolute_start_exact=str(start),absolute_end_exact=str(end),
            actions_exact=[str(a) for a in actions],records=normalized,
            displacement_exact=[str(v) for v in self.ss],
            active_time_exact=[str(v) for v in self.aa],posterior=post,
            physical_observations_proved=False,owner_executions=0)
        ck(returned==expected,label+":complete_stored_action_observation_record")
        lo,hi=map(q,post["posterior_one"])
        evidence["raw_reference_points_contained"]=[lo<=p<=hi for p in self.latest_reference_values]
        evidence["exact_equal_likelihood"]=self.tilt[0]==self.tilt[1]
        evidence["reference_interval_is_rigorous"]=False

    def accept_prepare(self,row,latest,nominal,allowance,label):
        ck=self.audit.check
        latest,allowance=q(latest),q(allowance)
        wanted=list(map(q,nominal))
        ck(self.pending is None and self.issued<self.max_segments
           and self.now<latest<=self.end and 0<=allowance<=self.balance,
           label+":admissible_prepaid_interval")
        ck(set(row)=={"segment","start_exact","latest_stop_exact","action","action_exact",
            "nominal_exact","allowance_exact","charge_exact","balance_before_exact",
            "balance_after_exact","planned_coefficients","projection","early_close_refund_exact",
            "execution_semantics","physical_execution_observed","owner_writes"},
            label+":prepare_fields")
        ck(type(row["segment"]) is int and row["segment"]==self.issued
           and row["start_exact"]==str(self.now) and row["latest_stop_exact"]==str(latest)
           and row["nominal_exact"]==[str(a) for a in wanted]
           and row["allowance_exact"]==str(allowance),label+":prepaid_request_identity")
        plan=row["planned_coefficients"]
        post=self.verify_posterior(plan["posterior"],label+":current_posterior")
        plo,phi=map(q,post["posterior_one"])
        expected_pairs=[];coefficients=[]
        for i in range(self.n):
            pair=[]
            for theta in (0,1):
                pair.append(self.audit.gradient(
                    self.model["beta_by_environment"][theta][i],self.model["diffusion"][i],
                    self.model["reset"][i],self.model["refractory"][i],self.caps[i],
                    self.end-self.start,self.end-self.now,self.end-latest,
                    resource_weight=self.weights[i],precision=100))
                self.audit.counters["shared_gradient_reference_calls"]+=1
            c0,c1=[q(v["interval"][1]) for v in pair]
            coefficients.append(max((1-p)*c0+p*c1 for p in (plo,phi)))
            expected_pairs.append(pair)
        expected_plan=dict(absolute_start_exact=str(self.now),absolute_end_exact=str(latest),
            absolute_deadline_exact=str(self.end),posterior=post,
            environment_coefficients=expected_pairs,resource_weights=self.weights.copy(),
            coefficient_upper_exact=[str(c) for c in coefficients],
            bound_semantics="conditional_expected_drift_prepayment",pathwise_drift_bound=False,
            debited=False,physical_observations_proved=False,owner_executions=0)
        ck(plan==expected_plan,label+":complete_conditional_plan")
        projection=row["projection"]
        ck(set(projection)=={"status","action","multiplier","risk_dot","bound",
                            "objective","minimum_dot","exact_kkt_verified"},
           label+":projection_fields")
        raw=list(map(q,projection["action"]))
        ck(len(raw)==self.n,label+":raw_action_shape")
        eta=q(projection["multiplier"])
        metric=[1/(2*q(d)) for d in self.model["diffusion"]]
        bound=allowance-sum((c*u for c,u in zip(coefficients,self.caps)),Fraction(0))
        dot=-sum((c*a for c,a in zip(coefficients,raw)),Fraction(0))
        minimum=-sum((c*u for c,u in zip(coefficients,self.caps)),Fraction(0))
        objective=sum((h*(a-m)**2/2 for h,a,m in zip(metric,raw,wanted)),Fraction(0))
        ck(projection["status"]=="optimal" and projection["exact_kkt_verified"] is True
           and eta>=0 and dot<=bound and eta*(dot-bound)==0,label+":exact_qp_duality")
        ck(raw==[min(u,max(-u,m+eta*c/h)) for u,m,c,h in
                 zip(self.caps,wanted,coefficients,metric)],label+":exact_qp_stationary_clip")
        ck(q(projection["risk_dot"])==dot and q(projection["bound"])==bound
           and q(projection["minimum_dot"])==minimum and q(projection["objective"])==objective,
           label+":exact_qp_return_arithmetic")
        ck(type(row["action"]) is list and len(row["action"])==self.n,
           label+":stored_action_shape")
        actual=[]
        for i,(cap,exact,value) in enumerate(zip(self.caps,raw,row["action"])):
            ck(type(value) is float and math.isfinite(value),label+":finite_float:"+str(i))
            stored=Fraction.from_float(value)
            previous=math.nextafter(value,-math.inf)
            ck(-cap<=exact<=stored<=cap
               and (not math.isfinite(previous) or Fraction.from_float(previous)<exact),
               label+":minimal_binary64_upper_rounding:"+str(i))
            if self.weights[i]==0:
                ck(coefficients[i]==0 and exact==min(cap,max(-cap,wanted[i])),
                   label+":zero_resource_coordinate:"+str(i))
            actual.append(stored)
        charge=sum((c*(u-a) for c,u,a in zip(coefficients,self.caps,actual)),Fraction(0))
        ck(row["action_exact"]==[str(a) for a in actual]
           and 0<=charge<=allowance<=self.balance
           and row["charge_exact"]==str(charge)
           and row["balance_before_exact"]==str(self.balance)
           and row["balance_after_exact"]==str(self.balance-charge),label+":actual_float_debit")
        ck(row["early_close_refund_exact"]=="0"
           and row["execution_semantics"]=="constant while active; refractory gated; +U in observed gaps"
           and row["physical_execution_observed"] is False and row["owner_writes"]==0,
           label+":external_execution_contract")
        self.audit.counters["prepares_where_actual_differs_from_nominal"]+=actual!=wanted
        self.balance-=charge;self.issued+=1
        self.pending=deepcopy(row)
        ck(q(self.contract["minimum_risk_interval"][1])+self.initial_balance-self.balance
           <=self.epsilon,label+":root_conditional_prepayment_premise")

    def accept_close(self,row,segment,stop,records,evidence,label):
        ck=self.audit.check
        stop=q(stop)
        ck(self.pending is not None and type(segment) is int
           and segment==self.pending["segment"],label+":current_pending_identity")
        saved=deepcopy(self.pending)
        start,latest=q(saved["start_exact"]),q(saved["latest_stop_exact"])
        ck(start==self.now and start<=stop<=latest,label+":prepaid_stop")
        if stop==start:
            ck(records==[[] for _ in range(self.n)] and row["observation"] is None,
               label+":zero_time_no_observation")
        else:
            self.accept_observation(stop,list(map(q,saved["action_exact"])),records,
                                    row["observation"],evidence,label+":stored_action")
            ck(row["posterior"]==row["observation"]["posterior"],label+":same_updated_posterior")
        post=self.verify_posterior(row["posterior"],label+":close_posterior")
        expected=dict(segment=segment,start_exact=str(start),stop_exact=str(stop),
            latest_stop_exact=str(latest),action_exact=saved["action_exact"].copy(),
            charge_exact=saved["charge_exact"],refund_exact="0",balance_exact=str(self.balance),
            early_stop=stop<latest,observation=row["observation"],posterior=post,
            physical_observations_proved=False,physical_execution_observed=False,owner_writes=0)
        ck(row==expected,label+":complete_close_without_refund")
        self.pending=None;self.closed+=1

    def accept_upper(self,row,end,records,evidence,label):
        self.audit.check(self.pending is None,label+":no_pending_gap")
        self.accept_observation(end,self.caps,records,row["observation"],evidence,label+":upper")
        expected=dict(action_exact=[str(u) for u in self.caps],observation=row["observation"],
            charge_exact="0",refund_exact="0",balance_exact=str(self.balance),
            physical_observations_proved=False,physical_execution_observed=False,owner_writes=0)
        self.audit.check(row==expected,label+":upper_gap_no_replenishment")


class Audit:
    def __init__(self,protocol):
        self.protocol=protocol
        self.checks=[];self.records=[];self.rejections=[];self.profiles=[]
        self.counters=dict(constructor_attempts=0,accepted_constructors=0,
            prepare_attempts=0,accepted_prepares=0,close_attempts=0,accepted_closes=0,
            upper_attempts=0,accepted_upper=0,density_reference_calls=0,
            shared_floor_reference_calls=0,shared_gradient_reference_calls=0,
            prepares_where_actual_differs_from_nominal=0)
        self.Candidate=self.floor=self.gradient=self.reference=None

    def check(self,condition,label):
        self.checks.append(dict(id=label,passed=bool(condition)))
        if not condition:raise AssertionError(label)

    def construct(self,profile,max_segments=8,precision=100):
        self.counters["constructor_attempts"]+=1
        value=self.Candidate(numbers(profile["model"]),profile["weights"].copy(),
            profile["initial"],profile["budget"],q(profile["epsilon"]),q(profile["delta"]),
            max_segments=max_segments,precision=precision)
        self.counters["accepted_constructors"]+=1
        return value

    def make(self,profile,max_segments=8,label="constructor"):
        controller=self.construct(profile,max_segments)
        model=ExactMixedLedger(self,profile,max_segments,controller.snapshot(),label)
        self.profiles.append(dict(id=label,source_profile=deepcopy(profile),
            root_reference=model.root_reference,initial=controller.snapshot()))
        return controller,model

    def prepare(self,controller,model,latest,nominal,allowance,label):
        before=controller.snapshot()
        model.verify_snapshot(before,label+":before")
        rec=dict(operation="prepare",id=label,before=before,
                 request=dict(latest=latest,nominal=deepcopy(nominal),allowance=allowance))
        self.records.append(rec)
        self.counters["prepare_attempts"]+=1
        row=controller.prepare(latest,nominal,allowance)
        self.counters["accepted_prepares"]+=1
        rec.update(returned=deepcopy(row),after=controller.snapshot())
        model.accept_prepare(row,latest,nominal,allowance,label)
        model.verify_snapshot(rec["after"],label+":after")
        return row

    def close(self,controller,model,segment,stop,records,label):
        before=controller.snapshot()
        model.verify_snapshot(before,label+":before")
        rec=dict(operation="close",id=label,before=before,
            request=dict(segment=segment,stop=stop,records=deepcopy(records)),
            independent_observation={})
        self.records.append(rec)
        self.counters["close_attempts"]+=1
        row=controller.close(segment,stop,records)
        self.counters["accepted_closes"]+=1
        rec.update(returned=deepcopy(row),after=controller.snapshot())
        model.accept_close(row,segment,stop,records,rec["independent_observation"],label)
        model.verify_snapshot(rec["after"],label+":after")
        return row

    def upper(self,controller,model,end,records,label):
        before=controller.snapshot()
        model.verify_snapshot(before,label+":before")
        rec=dict(operation="upper",id=label,before=before,
                 request=dict(end=end,records=deepcopy(records)),independent_observation={})
        self.records.append(rec)
        self.counters["upper_attempts"]+=1
        row=controller.observe_upper_window(end,records)
        self.counters["accepted_upper"]+=1
        rec.update(returned=deepcopy(row),after=controller.snapshot())
        model.accept_upper(row,end,records,rec["independent_observation"],label)
        model.verify_snapshot(rec["after"],label+":after")
        return row

    def reject(self,label,call,operation,controller=None,model=None,request=None):
        before=None if controller is None else controller.snapshot()
        if model is not None:model.verify_snapshot(before,label+":before")
        row=dict(id=label,before=before,operation=operation,request=deepcopy(request))
        self.rejections.append(row)
        if operation!="constructor":self.counters[operation+"_attempts"]+=1
        try:value=call()
        except (ValueError,ArithmeticError,TypeError) as exc:
            row.update(status="rejected",exception=type(exc).__name__,message=str(exc),
                       after=None if controller is None else controller.snapshot())
            self.check(True,label+":rejected")
            if controller is not None:
                self.check(row["after"]==before,label+":ordinary_rejection_atomic")
                if model is not None:model.verify_snapshot(row["after"],label+":after")
        else:
            row.update(status="unexpected_acceptance",returned_repr=repr(value))
            self.check(False,label+":must_reject")


def records_for(model,stop,pattern="survive_or_release"):
    duration=q(stop)-model.now
    if pattern=="empty_zero_time":
        if duration!=0:raise AssertionError("zero-time fixture mismatch")
        return [[] for _ in range(model.n)]
    if duration<=0:raise AssertionError("positive fixture interval required")
    result=[]
    for i,state in enumerate(model.states):
        if pattern=="first_cell_hit" and i==0:
            if state["phase"]!="active" or duration<=Fraction(1,20):
                raise AssertionError("first-hit fixture state mismatch")
            result.append([dict(kind="hit",duration=Fraction(1,20)),
                           dict(kind="wait",duration=duration-Fraction(1,20))])
        elif pattern=="others_hit" and i>0:
            if state["phase"]!="active" or duration<=Fraction(1,10):
                raise AssertionError("second-cell hit fixture state mismatch")
            result.append([dict(kind="hit",duration=Fraction(1,10)),
                           dict(kind="wait",duration=duration-Fraction(1,10))])
        else:
            rows=[]
            remaining=duration
            distance=q(state["distance_exact"])
            if state["phase"]=="refractory":
                until=q(model.model["refractory"][i])-q(state["age_exact"])
                waiting=min(until,remaining)
                rows.append(dict(kind="wait",duration=waiting))
                remaining-=waiting
                distance=q(model.model["reset"][i])
            if remaining:
                change=Fraction(1,10) if pattern=="others_hit" and i==0 else Fraction(1,20)
                rows.append(dict(kind="nohit",duration=remaining,end_distance=distance+change))
            result.append(rows)
    return result


def nominal_for(model,name):
    if name=="negative_caps":return [-u for u in model.caps]
    if name=="mixed_positive_first":return [Fraction(1,4)]+[Fraction(-1,2)]*(model.n-1)
    if name=="mixed_negative_first":return [Fraction(-1,4)]+[Fraction(1,4)]*(model.n-1)
    raise AssertionError("unknown frozen nominal")


def main_profiles(audit):
    completed={}
    before=audit.counters.copy()
    for profile in audit.protocol["profiles"]:
        name=profile["name"]
        controller,model=audit.make(profile,max_segments=8,label="profile:"+name)
        rows=[]
        if model.end>model.start:
            for j,spec in enumerate(audit.protocol["schedule"]):
                label="profile:"+name+":"+str(j)
                if spec["kind"]=="upper_gap":
                    end=model.start+q(spec["end_offset"])
                    audit.upper(controller,model,end,records_for(model,end,spec["records"]),label)
                else:
                    latest=model.start+q(spec["latest_offset"])
                    stop=model.start+q(spec["stop_offset"])
                    action=nominal_for(model,spec["nominal"])
                    paid=audit.prepare(controller,model,latest,action,
                                       model.balance/spec["allowance_divisor"],label+":prepare")
                    balance=model.balance
                    records=records_for(model,stop,spec["records"])
                    audit.close(controller,model,paid["segment"],stop,records,label+":close")
                    audit.check(model.balance==balance,label+":no_early_or_zero_refund")
                    rows.append(paid)
        audit.check(controller.snapshot()["completed"]
                    and model.pending is None and model.now==model.end,
                    name+":unchanged_deadline_complete")
        if name=="zero_horizon":
            audit.check(not rows and model.window_count==model.issued==model.closed==0,
                        name+":no_fabricated_observation")
        elif name=="zero_caps":
            audit.check(model.initial_balance>0 and model.balance==model.initial_balance
                        and all(r["action_exact"]==["0"]*model.n
                                and r["charge_exact"]=="0" for r in rows),
                        name+":positive_balance_zero_actuation_cost")
        elif name=="structural_zero_balance":
            audit.check(model.initial_balance==model.balance==0
                        and all(r["action_exact"]==[str(u) for u in model.caps]
                                and r["charge_exact"]=="0" for r in rows),
                        name+":zero_balance_keeps_upper_action")
        elif name in ("prior_zero","prior_one"):
            expected=Fraction(0 if name=="prior_zero" else 1)
            audit.check(all(q(x)==expected for x in
                            controller.snapshot()["observation"]["posterior"]["posterior_one"]),
                        name+":fixed_prior_support")
        if model.end>model.start:
            audit.check(model.window_count==5 and model.issued==model.closed==4,
                        name+":four_holds_five_observed_windows")
        completed[name]=(controller,model)
    delta={k:audit.counters[k]-before[k] for k in audit.counters}
    expected=audit.protocol["expected_main"]
    audit.check(delta["accepted_constructors"]==expected["profiles"]==9
                and delta["accepted_prepares"]==expected["prepares"]==32
                and delta["accepted_closes"]==expected["closes"]==32
                and delta["accepted_upper"]==16
                and delta["density_reference_calls"]==expected["density_reference_calls"]==80,
                "all_frozen_main_profile_calls")
    audit.check(delta["prepares_where_actual_differs_from_nominal"]>0,
                "stored_actions_actually_differ_from_nominal_in_panel")
    return completed


def constructor_guards(audit,base):
    for name in audit.protocol["constructor_rejections"]:
        p=deepcopy(base);segments=8;precision=100
        if name=="epsilon_negative":p["epsilon"]="-1"
        elif name=="epsilon_above_one":p["epsilon"]="2"
        elif name=="delta_negative":p["delta"]="-1"
        elif name=="weights_shape":p["weights"]=[]
        elif name=="negative_weight":p["weights"][0]=-1
        elif name=="boolean_weight":p["weights"][0]=True
        elif name=="initial_negative":p["initial"]=-1
        elif name=="budget_negative":p["budget"]=-1
        elif name=="initial_noninteger":p["initial"]=Fraction(1,2)
        elif name=="budget_bool":p["budget"]=True
        elif name=="unrepresentable_cap":p["model"]["caps"][0]="1/10"
        elif name=="negative_cap":p["model"]["caps"][0]="-1"
        elif name=="zero_diffusion":p["model"]["diffusion"][0]="0"
        elif name=="bad_prior":p["model"]["prior_one"]="2"
        elif name=="initial_phase_invalid":p["model"]["initial_states"][0]["phase"]="unknown"
        elif name=="max_segments_zero":segments=0
        elif name=="max_segments_bool":segments=True
        elif name=="precision_invalid":precision=79
        elif name=="prior_zero_unused_environment_domain":
            p["model"]["prior_one"]="0";p["model"]["beta_by_environment"][1][0]="1000";p["epsilon"]="1"
        elif name=="prior_one_unused_environment_domain":
            p["model"]["prior_one"]="1";p["model"]["beta_by_environment"][0][0]="1000";p["epsilon"]="1"
        elif name=="initial_overflow_below_one":
            p["initial"]=2;p["budget"]=1;p["epsilon"]="0"
        elif name=="initial_refractory_invalid":
            p["model"]["initial_states"][0]={"phase":"refractory","age":p["model"]["refractory"][0]}
        else:raise AssertionError("unknown constructor guard")
        audit.reject("constructor:"+name,lambda p=p,s=segments,r=precision:audit.construct(p,s,r),
                     "constructor",request=dict(profile=p,max_segments=segments,precision=precision))


def idle_guards(audit,controller,model):
    for name in audit.protocol["idle_prepare_rejections"]:
        latest=model.now+Fraction(1,5);nominal=[Fraction(0)]*model.n;allowance=Fraction(0)
        if name=="prepare_end_now":latest=model.now
        elif name=="prepare_end_after_deadline":latest=model.end+1
        elif name=="prepare_negative_allowance":allowance=Fraction(-1)
        elif name=="prepare_overspend":allowance=model.balance+1
        elif name=="prepare_nominal_shape":nominal=[]
        elif name=="prepare_nominal_nan":nominal[0]=float("nan")
        elif name=="prepare_allowance_bool":allowance=False
        elif name=="prepare_end_bool":latest=True
        else:raise AssertionError("unknown idle prepare guard")
        audit.reject("idle:"+name,lambda l=latest,n=nominal,a=allowance:controller.prepare(l,n,a),
            "prepare",controller,model,request=dict(latest=latest,nominal=nominal,allowance=allowance))
    for name in audit.protocol["idle_gap_rejections"]:
        end=model.now+Fraction(1,10)
        records=records_for(model,end)
        if name=="gap_stale_end":end=model.now
        elif name=="gap_past_deadline":end=model.end+1
        elif name=="gap_missing_cell":records=records[:-1]
        elif name=="gap_missing_tail":records[1][0]["duration"]/=2
        elif name=="gap_extra_action_field":records[0][0]["action"]=Fraction(0)
        elif name=="gap_phase_mismatch":
            records[0][0]={"kind":"wait","duration":Fraction(1,10)}
        else:raise AssertionError("unknown gap guard")
        audit.reject("gap:"+name,lambda e=end,r=records:controller.observe_upper_window(e,r),
            "upper",controller,model,request=dict(end=end,records=records))
    audit.reject("other:close_without_pending",
        lambda:controller.close(0,model.now,[[] for _ in range(model.n)]),
        "close",controller,model,request=dict(segment=0,stop=model.now,records=[[] for _ in range(model.n)]))


def pending_guards(audit,controller,model):
    row=audit.prepare(controller,model,model.now+Fraction(1,5),
                      [-u for u in model.caps],model.balance/4,"guards:prepare")
    saved=deepcopy(row)
    audit.reject("other:second_prepare_pending",
        lambda:controller.prepare(model.now+Fraction(1,10),[0]*model.n,0),
        "prepare",controller,model,
        request=dict(latest=model.now+Fraction(1,10),nominal=[0]*model.n,allowance=0))
    end=model.now+Fraction(1,10)
    records=records_for(model,end)
    audit.reject("other:upper_gap_with_pending",
        lambda:controller.observe_upper_window(end,records),"upper",controller,model,
        request=dict(end=end,records=records))
    for name in audit.protocol["pending_close_rejections"]:
        segment=saved["segment"];stop=model.now+Fraction(1,10)
        records=records_for(model,stop)
        if name=="close_wrong_id":segment+=1
        elif name=="close_boolean_id":segment=False
        elif name=="close_before_start":stop=model.now-1
        elif name=="close_after_latest":stop=q(saved["latest_stop_exact"])+1
        elif name=="close_missing_cell":records=records[:-1]
        elif name=="close_missing_tail_after_first_cell":records[1][0]["duration"]/=2
        elif name=="close_zero_nonempty":stop=model.now
        elif name=="close_unknown_action_field":records[0][0]["action"]=Fraction(0)
        elif name=="close_nohit_nonpositive":records[0][0]["end_distance"]=0
        elif name=="close_wait_while_active":
            records[0][0]={"kind":"wait","duration":Fraction(1,10)}
        elif name=="close_negative_duration":records[0][0]["duration"]=-1
        elif name=="close_bool_time":stop=True
        else:raise AssertionError("unknown pending close guard")
        audit.reject("close:"+name,lambda i=segment,t=stop,r=records:controller.close(i,t,r),
            "close",controller,model,request=dict(segment=segment,stop=stop,records=records))
    stop=model.now+Fraction(1,10)
    audit.close(controller,model,saved["segment"],stop,records_for(model,stop),"guards:valid_close")
    audit.reject("other:close_repeated",
        lambda:controller.close(saved["segment"],stop,[[] for _ in range(model.n)]),
        "close",controller,model,
        request=dict(segment=saved["segment"],stop=stop,records=[[] for _ in range(model.n)]))


def completion_guards(audit,completed):
    controller,model=completed["shared_pair"]
    audit.reject("other:prepare_after_complete",
        lambda:controller.prepare(model.end+1,[0]*model.n,0),"prepare",controller,model,
        request=dict(latest=model.end+1,nominal=[0]*model.n,allowance=0))
    audit.reject("other:gap_after_complete",
        lambda:controller.observe_upper_window(model.end+1,[[] for _ in range(model.n)]),
        "upper",controller,model,
        request=dict(end=model.end+1,records=[[] for _ in range(model.n)]))
    zero,zm=completed["zero_horizon"]
    audit.reject("other:zero_horizon_prepare",
        lambda:zero.prepare(zm.end+1,[0],0),"prepare",zero,zm,
        request=dict(latest=zm.end+1,nominal=[0],allowance=0))
    audit.reject("other:zero_horizon_close",
        lambda:zero.close(0,zm.end,[[]]),"close",zero,zm,
        request=dict(segment=0,stop=zm.end,records=[[]]))
    audit.reject("other:zero_horizon_gap",
        lambda:zero.observe_upper_window(zm.end+1,[[]]),"upper",zero,zm,
        request=dict(end=zm.end+1,records=[[]]))


def finite_zero_time_admissions(audit,base):
    controller,model=audit.make(base,max_segments=2,label="finite_zero_time")
    start=model.now
    for j in range(2):
        paid=audit.prepare(controller,model,model.end,[-u for u in model.caps],
                           model.balance/4,"finite:prepare:"+str(j))
        charge=q(paid["charge_exact"]);balance=model.balance
        audit.check(charge>0,"finite:positive_prepaid_charge:"+str(j))
        audit.close(controller,model,paid["segment"],start,[[] for _ in range(model.n)],
                    "finite:zero_close:"+str(j))
        audit.check(model.now==start and model.window_count==0 and model.balance==balance,
                    "finite:no_observation_or_refund:"+str(j))
    audit.check(model.issued==model.closed==2 and model.window_count==0,
                "finite:segments_and_observation_windows_are_distinct")
    audit.reject("other:max_segments_after_zero_closes",
        lambda:controller.prepare(model.end,[0]*model.n,0),"prepare",controller,model,
        request=dict(latest=model.end,nominal=[0]*model.n,allowance=0))
    end=start+Fraction(1,10)
    audit.upper(controller,model,end,records_for(model,end),"finite:upper_after_segment_limit")
    audit.check(model.window_count==1 and model.issued==model.closed==2,
                "finite:upper_observation_remains_available")


def alias_admissions(audit,base):
    physical=numbers(base["model"])
    weights=base["weights"].copy()
    audit.counters["constructor_attempts"]+=1
    controller=audit.Candidate(physical,weights,base["initial"],base["budget"],
        q(base["epsilon"]),q(base["delta"]),max_segments=3,precision=100)
    audit.counters["accepted_constructors"]+=1
    model=ExactMixedLedger(audit,base,3,controller.snapshot(),"alias")
    audit.profiles.append(dict(id="alias",source_profile=deepcopy(base),
        root_reference=model.root_reference,initial=controller.snapshot()))
    before=controller.snapshot()
    physical["beta_by_environment"][0][0]=999
    physical["diffusion"][1]=777
    physical["caps"][0]=0
    physical["initial_states"][0]["distance"]=555
    physical["absolute_deadline"]=0
    weights[0]=999
    exposed=controller.snapshot()
    exposed["root_contract"]["resource_weights"][0]=777
    exposed["root_contract"]["minimum_risk_interval"][1]="1"
    exposed["observation"]["model_contract"]["beta_by_environment_exact"][0][0]="999"
    exposed["observation"]["states"][0]["distance_exact"]="0"
    exposed["observation"]["posterior"]["posterior_one"][0]="1"
    exposed["balance_exact"]="0";exposed["pending"]={"injected":True}
    audit.check(controller.snapshot()==before,"alias:physical_inputs_and_snapshot_isolated")
    model.verify_snapshot(controller.snapshot(),"alias:after_external_input_mutation")
    nominal=[-u for u in model.caps]
    paid=audit.prepare(controller,model,model.now+Fraction(1,5),nominal,
                       model.balance/4,"alias:prepare")
    segment=paid["segment"]
    after_prepare=controller.snapshot()
    nominal[0]=999;nominal.append(777)
    paid["action"][0]=999.0
    paid["action_exact"][0]="999"
    paid["nominal_exact"][0]="999"
    paid["planned_coefficients"]["environment_coefficients"][0][0]["interval"][1]="999"
    paid["planned_coefficients"]["posterior"]["posterior_one"][0]="1"
    paid["planned_coefficients"]["resource_weights"][0]=999
    paid["projection"]["action"][0]="999"
    paid["balance_after_exact"]="999";paid["segment"]=999
    audit.check(controller.snapshot()==after_prepare,"alias:deep_prepare_return_isolated")
    stop=model.now+Fraction(1,10)
    closed=audit.close(controller,model,segment,stop,records_for(model,stop),"alias:close")
    after_close=controller.snapshot()
    closed["observation"]["records"][0][0]["end_distance_exact"]="999"
    closed["observation"]["active_time_exact"][0]="999"
    closed["posterior"]["posterior_one"][0]="1"
    closed["balance_exact"]="999"
    closed["action_exact"][0]="999"
    audit.check(controller.snapshot()==after_close,"alias:deep_close_return_isolated")
    end=model.now+Fraction(1,10)
    upper=audit.upper(controller,model,end,records_for(model,end),"alias:upper_gap")
    after_upper=controller.snapshot()
    upper["observation"]["displacement_exact"][0]="999"
    upper["observation"]["posterior"]["posterior_one"][1]="0"
    upper["action_exact"][0]="999";upper["balance_exact"]="999"
    audit.check(controller.snapshot()==after_upper,"alias:deep_upper_return_isolated")


def all_guards(audit,completed):
    base=next(p for p in audit.protocol["profiles"] if p["name"]=="shared_pair")
    constructor_guards(audit,base)
    controller,model=audit.make(base,max_segments=8,label="guards")
    idle_guards(audit,controller,model)
    pending_guards(audit,controller,model)
    completion_guards(audit,completed)
    finite_zero_time_admissions(audit,base)
    alias_admissions(audit,base)
    expected=set("constructor:"+x for x in audit.protocol["constructor_rejections"])
    expected.update("idle:"+x for x in audit.protocol["idle_prepare_rejections"])
    expected.update("gap:"+x for x in audit.protocol["idle_gap_rejections"])
    expected.update("close:"+x for x in audit.protocol["pending_close_rejections"])
    expected.update("other:"+x for x in audit.protocol["additional_rejections"])
    actual=[r["id"] for r in audit.rejections]
    audit.check(len(actual)==len(set(actual)) and set(actual)==expected and len(actual)==58,
                "all_frozen_fifty_eight_rejections_exactly_once")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--freeze",action="store_true")
    parser.add_argument("--output")
    args=parser.parse_args()
    if args.freeze:
        path=HERE/"POSTERIOR_HOLD_SOURCE_FREEZE.json"
        if path.exists():raise ValueError("refuse to overwrite an existing source freeze")
        table=source_table()
        dump(path,dict(schema="hcsn_posterior_hold_sources_v1",
            original_filter_freeze_sha256=FILTER_FREEZE_SHA,sha256=table,
            source_count=len(table),science_runs_before_freeze=0))
        print(json.dumps(dict(freeze=str(path),sources=len(table),science_calls=0)))
        return 0
    if not args.output:parser.error("--output is required for the unique frozen execution")
    out=Path(args.output)
    out.mkdir(parents=True,exist_ok=False)
    audit=Audit({})
    expected={};before={};after={};protocol={}
    failed=True;failure=None;science_entry=False;version=None
    started=time.monotonic();cpu=time.process_time()
    try:
        freeze=json.loads((HERE/"POSTERIOR_HOLD_SOURCE_FREEZE.json").read_text())
        expected=freeze["sha256"]
        before=source_table()
        audit.check(len(before)==21 and before==expected,"all_twenty_one_frozen_sources")
        dump(out/"SOURCE_BEFORE.json",before)
        protocol=json.loads((HERE/"POSTERIOR_HOLD_PROTOCOL.json").read_text())
        audit.protocol=protocol
        audit.check(protocol["source_anchor"]["filter_source_freeze_sha256"]==FILTER_FREEZE_SHA
                    and protocol["source_anchor"]["candidate_sha256"]==CANDIDATE_SHA,
                    "fixed_source_anchor")
        audit.check(protocol["precision"]==100 and protocol["reference_precisions"]==[200,240],
                    "fixed_candidate_reference_precision")
        sys.path.insert(0,str(UPSTREAM));sys.path.insert(0,str(PARENT))
        science_entry=True
        import mpmath
        from posterior_hold_budget import PosteriorHoldBudget
        from bounded_risk_floor import bounded_risk_floor
        from hold_budget import gradient_integral
        from static_drift_reference import record_likelihood_reference
        version=mpmath.__version__
        audit.check(version==protocol["dependencies"]["mpmath"],
                    "declared_independent_reference_version")
        audit.Candidate,audit.floor,audit.gradient,audit.reference=(
            PosteriorHoldBudget,bounded_risk_floor,gradient_integral,record_likelihood_reference)
        completed=main_profiles(audit)
        all_guards(audit,completed)
        planned=dict(constructor_attempts=34,accepted_constructors=12,
            prepare_attempts=48,accepted_prepares=36,close_attempts=51,accepted_closes=36,
            upper_attempts=27,accepted_upper=18,density_reference_calls=88,
            shared_floor_reference_calls=24,shared_gradient_reference_calls=136)
        audit.check(protocol["expected_total"]==dict(planned,rejection_cases=58,successful_operation_records=90),
                    "protocol_execution_budget_identity")
        actual={k:v for k,v in audit.counters.items()
                if k!="prepares_where_actual_differs_from_nominal"}
        audit.check(actual==planned,"exact_frozen_execution_counts")
        differing=sum(r["returned"]["action_exact"]!=r["returned"]["nominal_exact"]
                      for r in audit.records if r["operation"]=="prepare")
        audit.check(audit.counters["prepares_where_actual_differs_from_nominal"]==differing
                    and 1<=differing<=36,"actual_stored_nominal_difference_count")
        audit.check(len(audit.records)==90,"all_successful_operation_records")
        failed=False
    except Exception:
        failure=traceback.format_exc()
    finally:
        for name in expected:
            path=HERE/name
            after[name]=hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
        if expected and after!=expected:
            failed=True
            failure=(failure or "")+"\nFrozen source changed during execution."
        dump(out/"PROFILES.json",audit.profiles)
        dump(out/"OPERATIONS.json",audit.records)
        dump(out/"REJECTIONS.json",audit.rejections)
        dump(out/"CHECKS.json",audit.checks)
        dump(out/"SOURCE_AFTER.json",after)
        if failure:dump(out/"FAILURE.json",dict(traceback=failure,raw_failure_retained=True))
        summary=dict(status="failed" if failed else "qualified_finite_posterior_hold_panel",
            assertions=len(audit.checks),passed=sum(c["passed"] for c in audit.checks),
            counters=audit.counters,retained_profiles=len(audit.profiles),
            successful_operation_records=len(audit.records),rejection_records=len(audit.rejections),
            source_identity_unchanged=bool(expected) and after==expected,
            science_entry_attempted=science_entry,mpmath_version=version,
            elapsed_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu,
            python=platform.python_version(),physical_observations_proved=False,
            physical_execution_observed=False,owner_writes=0,simulated_paths=0,
            density_mass_rechecks=0,old_gradient_quadrature_rechecks=0,
            optimizer_calls=0,original_cost_improvement_claim=False,
            posterior_reference_is_rigorous_interval=False,
            qualification_scope=protocol.get("scope",{}))
        dump(out/"SUMMARY.json",summary)
        print(json.dumps(summary,ensure_ascii=False))
    return 1 if failed else 0


if __name__=="__main__":
    raise SystemExit(main())
