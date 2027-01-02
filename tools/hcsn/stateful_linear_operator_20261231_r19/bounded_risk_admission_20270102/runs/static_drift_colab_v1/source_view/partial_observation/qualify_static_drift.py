"""Frozen static-drift observation qualification; no physical execution.

Direct killed/hit density references are independent of the score. Existing
gradient integrals remain a stated shared, previously qualified primitive.
"""
import argparse
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
UPSTREAM=HERE.parent/"implementation"
BASELINE_FREEZE=UPSTREAM/"OPTIMIZER_SOURCE_FREEZE.json"
BASELINE_SHA="2e1f74a61c5ab62567aa4718475641b67516648a821b828ecd8b0660fb20fc39"
LOCAL_NAMES=["static_drift_filter.py","static_drift_reference.py",
             "qualify_static_drift.py","STATIC_DRIFT_PROTOCOL.json"]


def q(value):
    return Fraction(value)


def numbers(value):
    if isinstance(value,dict):return {k:numbers(v) for k,v in value.items()}
    if isinstance(value,list):return [numbers(v) for v in value]
    if isinstance(value,str):
        try:return Fraction(value)
        except (ValueError,ZeroDivisionError):return value
    return value


def dump(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n")


def source_table():
    raw=BASELINE_FREEZE.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=BASELINE_SHA:
        raise ValueError("original twelve-source freeze changed")
    original=json.loads(raw)["sha256"]
    if len(original)!=12:raise ValueError("original twelve-source set changed")
    result={}
    for name,digest in original.items():
        actual=hashlib.sha256((UPSTREAM/name).read_bytes()).hexdigest()
        if actual!=digest:raise ValueError("original source changed: "+name)
        result[str(Path("../implementation")/name)]=actual
    result["../implementation/OPTIMIZER_SOURCE_FREEZE.json"]=BASELINE_SHA
    for name in LOCAL_NAMES:
        result[name]=hashlib.sha256((HERE/name).read_bytes()).hexdigest()
    return result


def expected_contract(model):
    states=[]
    for row in model["initial_states"]:
        active=row["phase"]=="active"
        states.append(dict(phase=row["phase"],future_count=0,
            distance_exact=str(q(row["distance"])) if active else "0",
            age_exact="0" if active else str(q(row["age"]))))
    result={key+"_exact":[str(q(v)) for v in model[key]]
            for key in ("diffusion","reset","refractory","caps")}
    result.update(beta_by_environment_exact=[[str(q(v)) for v in row]
                  for row in model["beta_by_environment"]],
        prior_one_exact=str(q(model["prior_one"])),
        absolute_start_exact=str(q(model["absolute_start"])),
        absolute_deadline_exact=str(q(model["absolute_deadline"])),
        initial_states=states)
    return result

class Audit:
    def __init__(self):
        self.checks,self.guards,self.case_rows=[],[],[]
        self.counts=dict(constructor_attempts=0,successful_constructions=0,
            observation_attempts=0,accepted_windows=0,coefficient_attempts=0,
            accepted_coefficients=0,statistic_attempts=0,
            density_record_reference_calls=0,density_mass_reference_calls=0,
            shared_gradient_reference_calls=0)
        self.Candidate=self.posterior=self.reference=self.mass=self.gradient=None

    def check(self,ok,label):
        self.checks.append(dict(id=label,passed=bool(ok)))
        if not ok:raise AssertionError(label)

    def construct(self,model,precision=100):
        self.counts["constructor_attempts"]+=1
        value=self.Candidate(model,precision=precision)
        self.counts["successful_constructions"]+=1
        return value

    def observe(self,value,end,actions,records):
        self.counts["observation_attempts"]+=1
        result=value.observe_held_window(end,actions,records)
        self.counts["accepted_windows"]+=1
        return result

    def coefficients(self,value,end,weights):
        self.counts["coefficient_attempts"]+=1
        result=value.planned_coefficients(end,weights)
        self.counts["accepted_coefficients"]+=1
        return result

    def statistic(self,beta,diffusion,prior,ss,aa,precision=100):
        self.counts["statistic_attempts"]+=1
        return self.posterior(beta,diffusion,prior,ss,aa,precision=precision)

    def source_scope(self,row,label):
        self.check(row["physical_observations_proved"] is False
                   and row["owner_executions"]==0,label+":source_unproven")

    def reject(self,name,call,observed=None):
        before=None if observed is None else observed.snapshot()
        row=dict(id=name,before=before)
        self.guards.append(row)
        try:result=call()
        except (ValueError,ArithmeticError) as exc:
            row.update(status="rejected",exception=type(exc).__name__,message=str(exc))
            if observed is not None:
                row["after"]=observed.snapshot()
                self.check(row["after"]==before,name+":atomic_rejection")
            self.check(True,name+":rejected")
        else:
            row.update(status="unexpected_acceptance",returned_type=type(result).__name__,returned_repr=repr(result))
            self.check(False,name+":must_reject")


def coefficient_checks(audit,candidate,model,expected_p,label,*,both_weights=True):
    n=len(model["diffusion"])
    now=q(candidate.snapshot()["observed_through_exact"])
    end=q(model["absolute_deadline"])
    if now==end:
        audit.check(candidate.snapshot()["completed"] is True,label+":root_complete_no_new_hold")
        return []
    weights_list=[[1]*n]
    if both_weights:weights_list.append([0]+[1]*(n-1))
    result=[]
    for index,weights in enumerate(weights_list):
        before=candidate.snapshot()
        row=audit.coefficients(candidate,end,weights)
        tag=label+":coefficients:"+str(index)
        audit.source_scope(row,tag)
        audit.check(row["bound_semantics"]=="conditional_expected_drift_prepayment"
                    and row["pathwise_drift_bound"] is False and row["debited"] is False,
                    tag+":conditional_only")
        audit.check(candidate.snapshot()==before,tag+":read_only")
        audit.check(row["absolute_start_exact"]==str(now)
                    and row["absolute_end_exact"]==str(end)
                    and row["absolute_deadline_exact"]==str(end)
                    and row["resource_weights"]==weights,tag+":fixed_endpoint_identity")
        audit.check(row["posterior"]==before["posterior"],tag+":current_posterior_identity")
        plo,phi=map(q,row["posterior"]["posterior_one"])
        audit.check(0<=plo<=expected_p<=phi<=1,tag+":reference_posterior_inside")
        for i in range(n):
            exact_rows=[]
            for theta in (0,1):
                expected=audit.gradient(
                    q(model["beta_by_environment"][theta][i]),q(model["diffusion"][i]),
                    q(model["reset"][i]),q(model["refractory"][i]),q(model["caps"][i]),
                    end-q(model["absolute_start"]),end-now,0,
                    resource_weight=weights[i],precision=100)
                audit.counts["shared_gradient_reference_calls"]+=1
                exact_rows.append(expected)
            audit.check(row["environment_coefficients"][i]==exact_rows,
                        tag+":frozen_primitive_identity:"+str(i))
            c0,c1=[q(v["interval"][1]) for v in exact_rows]
            bound=max((1-p)*c0+p*c1 for p in (plo,phi))
            reported=q(row["coefficient_upper_exact"][i])
            audit.check(reported==bound and reported>=(1-expected_p)*c0+expected_p*c1,
                        tag+":exact_posterior_mixing:"+str(i))
            if weights[i]==0:
                audit.check(reported==c0==c1==0,tag+":structural_zero:"+str(i))
        result.append(row)
    return result

def run_cases(audit,protocol):
    for case in protocol["cases"]:
        name=case["name"]
        model=numbers(case["model"])
        candidate=audit.construct(model,protocol["candidate_precision"])
        initial=candidate.snapshot()
        row=dict(name=name,input_case=deepcopy(case),initial=initial,windows=[])
        audit.case_rows.append(row)
        audit.check(initial["model_contract"]==expected_contract(case["model"]),
                    name+":complete_original_model_identity")
        audit.source_scope(initial,name+":initial")
        row["root_coefficients"]=coefficient_checks(
            audit,candidate,case["model"],q(case["model"]["prior_one"]),name+":root")
        for j,window in enumerate(case["windows"]):
            tag=name+":window:"+str(j)
            before=candidate.snapshot()
            accepted=audit.observe(candidate,q(window["absolute_end"]),
                numbers(window["actions"]),numbers(window["records_by_cell"]))
            after=candidate.snapshot()
            frame=dict(index=j,before=before,accepted=accepted,after=after,references=[])
            row["windows"].append(frame)
            audit.source_scope(accepted,tag)
            audit.source_scope(after,tag+":after")
            audit.check(after["model_contract"]==initial["model_contract"],
                        tag+":unchanged_root_identity")
            audit.check(after["displacement_exact"]==[str(q(x)) for x in window["expected_S"]]
                        and after["active_time_exact"]==[str(q(x)) for x in window["expected_A"]],
                        tag+":independent_exact_statistics")
            audit.check([s["future_count"] for s in after["states"]]==window["expected_counts"]
                        and [s["phase"] for s in after["states"]]==window["expected_phases"]
                        and [s["distance_exact"] for s in after["states"]]
                          ==[str(q(x)) for x in window["expected_distances"]]
                        and [s["age_exact"] for s in after["states"]]
                          ==[str(q(x)) for x in window["expected_ages"]],
                        tag+":complete_phase_count_position_age")
            audit.check(after["observed_through_exact"]==str(q(window["absolute_end"]))
                        and after["windows"]==j+1
                        and accepted["actions_exact"]==[str(q(x)) for x in window["actions"]]
                        and accepted["absolute_start_exact"]==before["observed_through_exact"]
                        and accepted["absolute_end_exact"]==after["observed_through_exact"],
                        tag+":held_action_and_time_identity")
            post=after["posterior"]
            audit.check(post==accepted["posterior"] and post["numerical_status"]=="enclosed",
                        tag+":nominal_posterior_status")
            expected_ell=sum((-(q(b1)-q(b0))*q(s)/(2*q(d))
                -(q(b1)**2-q(b0)**2)*q(a)/(4*q(d))
                for b0,b1,d,s,a in zip(case["model"]["beta_by_environment"][0],
                    case["model"]["beta_by_environment"][1],case["model"]["diffusion"],
                    window["expected_S"],window["expected_A"])),Fraction(0))
            audit.check(q(post["log_likelihood_ratio_exact"])==expected_ell,
                        tag+":score_arithmetic_from_explicit_statistics")
            if expected_ell==0:
                audit.check("posterior_structural_reason" in case,
                            tag+":zero_score_has_declared_independent_reason")
            lo,hi=map(q,post["posterior_one"])
            audit.check(0<=lo<=hi<=1 and hi-lo<=q(protocol["maximum_nominal_posterior_interval_width"]),
                        tag+":narrow_outward_probability")
            for dps in protocol["reference_precisions"]:
                reference=audit.reference(model,numbers(case["windows"][:j+1]),dps=dps)
                audit.counts["density_record_reference_calls"]+=1
                frame["references"].append(reference)
                audit.check(reference["candidate_imports"]==reference["candidate_score_calls"]==0,
                            tag+":independent_density_route:"+str(dps))
                p=q(reference["posterior_one"])
                audit.check(lo<=p<=hi,tag+":reference_point_inside:"+str(dps))
            p0,p1=[q(x["posterior_one"]) for x in frame["references"]]
            difference=abs(p1-p0)
            frame["reference_precision_difference_exact"]=str(difference)
            frame["reference_points_contained"]=True
            frame["candidate_interval_width_exact"]=str(hi-lo)
            audit.check(difference<=q(protocol["reference_max_precision_difference"]),
                        tag+":reference_precision_difference")
            if "posterior_structural_exact" in case:
                pexact=q(case["posterior_structural_exact"])
                audit.check(lo==hi==p0==p1==pexact,tag+":exact_structural_posterior")
            frame["planned_coefficients"]=coefficient_checks(
                audit,candidate,case["model"],p1,tag)
        row["final"]=candidate.snapshot()
    by_name={c["name"]:c for c in audit.case_rows}
    for case in protocol["cases"]:
        if "complement_of" not in case:continue
        left=by_name[case["name"]]["windows"]
        right=by_name[case["complement_of"]]["windows"]
        for j,(a,b) in enumerate(zip(left,right)):
            pa=q(a["references"][-1]["posterior_one"])
            pb=q(b["references"][-1]["posterior_one"])
            audit.check(abs(pa+pb-1)<=q(protocol["reference_max_precision_difference"]),
                        case["name"]+":reference_label_complement:"+str(j))
            audit.check(q(a["after"]["posterior"]["log_likelihood_ratio_exact"])
                        ==-q(b["after"]["posterior"]["log_likelihood_ratio_exact"]),
                        case["name"]+":score_label_antisymmetry:"+str(j))

def run_guards(audit,protocol):
    base=numbers(protocol["cases"][0]["model"])
    constructor_names=protocol["guard_names"][:10]
    for name in constructor_names:
        model=deepcopy(base)
        precision=100
        if name=="bad_prior":model["prior_one"]=Fraction(2)
        elif name=="different_diffusion_environment_field":
            model["diffusion_by_environment"]=[model["diffusion"].copy()]*2
        elif name=="zero_diffusion":model["diffusion"][0]=0
        elif name=="negative_reset":model["reset"][0]=-1
        elif name=="zero_refractory":model["refractory"][0]=0
        elif name=="negative_cap":model["caps"][0]=-1
        elif name=="drift_shape_mismatch":model["beta_by_environment"][1]=[]
        elif name=="initial_active_zero_distance":model["initial_states"][0]["distance"]=0
        elif name=="initial_age_at_release":
            model["initial_states"][0]={"phase":"refractory","age":model["refractory"][0]}
        elif name=="precision_79":precision=79
        else:raise AssertionError("unknown constructor guard")
        audit.reject(name,lambda m=model,p=precision:audit.construct(m,p))
    candidate=audit.construct(base)
    waiting_model=deepcopy(base)
    waiting_model["initial_states"]=[{"phase":"refractory","age":Fraction(0)}]
    waiting=audit.construct(waiting_model)
    for name in protocol["guard_names"][10:29]:
        value=candidate
        end=Fraction(41,4)
        actions=[Fraction(1,4)]
        records=[[dict(kind="nohit",duration=Fraction(1,4),end_distance=Fraction(9,20))]]
        rec=records[0][0]
        if name=="stale_window_end":end=Fraction(10)
        elif name=="past_root_deadline":end=Fraction(11)
        elif name=="missing_cell":records=[]
        elif name=="incomplete_tail":rec["duration"]=Fraction(1,8)
        elif name=="overlong_tail":rec["duration"]=Fraction(1,2)
        elif name=="zero_record_duration":rec["duration"]=0
        elif name=="negative_record_duration":rec["duration"]=-1
        elif name=="nohit_zero_endpoint":rec["end_distance"]=0
        elif name=="nohit_negative_endpoint":rec["end_distance"]=-1
        elif name=="nohit_missing_endpoint":del rec["end_distance"]
        elif name=="nohit_extra_reset_jump":rec["reset_jump"]=Fraction(3,5)
        elif name=="hit_extra_endpoint":rec["kind"]="hit"
        elif name=="wait_during_active":
            rec["kind"]="wait";del rec["end_distance"]
        elif name=="active_before_release":value=waiting
        elif name=="wait_past_release":
            value=waiting;rec["kind"]="wait";del rec["end_distance"]
        elif name=="action_above_cap":actions=[Fraction(3,2)]
        elif name=="boolean_action":actions=[True]
        elif name=="unknown_observation_kind":rec["kind"]="survival_only"
        elif name=="unknown_record_field":rec["hidden_theta"]=1
        else:raise AssertionError("unknown observation guard")
        audit.reject(name,lambda v=value,e=end,a=actions,r=records:
                     audit.observe(v,e,a,r),value)
    for name in protocol["guard_names"][29:34]:
        end=Fraction(43,4)
        weights=[1]
        if name=="planned_stale_end":end=Fraction(10)
        elif name=="planned_past_deadline":end=Fraction(11)
        elif name=="negative_resource_weight":weights=[-1]
        elif name=="boolean_resource_weight":weights=[True]
        elif name=="wrong_resource_shape":weights=[]
        else:raise AssertionError("unknown coefficient guard")
        audit.reject(name,lambda e=end,w=weights:audit.coefficients(candidate,e,w),candidate)
    for name in protocol["guard_names"][34:]:
        ds=[Fraction(1,2)];ss=[Fraction(0)];aa=[Fraction(1)]
        if name=="negative_activity_stat":aa=[Fraction(-1)]
        elif name=="displacement_without_activity":ss=[Fraction(1)];aa=[Fraction(0)]
        elif name=="negative_statistic_diffusion":ds=[Fraction(-1)]
        else:raise AssertionError("unknown statistic guard")
        audit.reject(name,lambda d=ds,s=ss,a=aa:
                     audit.statistic([[Fraction(0)],[Fraction(1)]],d,Fraction(1,2),s,a))
    actual=[row["id"] for row in audit.guards]
    audit.check(len(actual)==len(set(actual)) and set(actual)==set(protocol["guard_names"]),
                "every_declared_guard_exactly_once")

def integrity_and_boundary_models(audit,protocol):
    original=protocol["cases"][5]
    model=numbers(original["model"])
    observed=audit.construct(model)
    before=observed.snapshot()
    model["beta_by_environment"][0][0]=999
    model["diffusion"][1]=777
    model["initial_states"][0]["distance"]=555
    model["absolute_deadline"]=0
    audit.check(observed.snapshot()==before,"alias:original_model_isolated")
    exposed=observed.snapshot()
    exposed["model_contract"]["beta_by_environment_exact"][0][0]="999"
    exposed["states"][0]["distance_exact"]="0"
    exposed["posterior"]["posterior_one"][0]="1"
    audit.check(observed.snapshot()==before,"alias:returned_snapshot_isolated")
    first=original["windows"][0]
    result=audit.observe(observed,q(first["absolute_end"]),numbers(first["actions"]),
                         numbers(first["records_by_cell"]))
    after=observed.snapshot()
    canonical=next(r for r in audit.case_rows if r["name"]==original["name"])["windows"][0]
    audit.check(after==canonical["after"],"alias:unchanged_model_after_valid_observation")
    result["posterior"]["posterior_one"][0]="1"
    result["records"][0][0]["duration_exact"]="0"
    result["displacement_exact"][0]="999"
    audit.check(observed.snapshot()==after,"alias:observation_return_isolated")
    p=q(canonical["references"][-1]["posterior_one"])
    coeff=coefficient_checks(audit,observed,original["model"],p,"alias",both_weights=False)[0]
    coeff["environment_coefficients"][0][0]["interval"][1]="999"
    coeff["posterior"]["posterior_one"][1]="0"
    coeff["resource_weights"][0]=999
    coeff["coefficient_upper_exact"][0]="0"
    audit.check(observed.snapshot()==after,"alias:coefficient_return_isolated")

    zero=numbers(protocol["cases"][0]["model"])
    zero["absolute_deadline"]=zero["absolute_start"]
    empty=audit.construct(zero)
    snapshot=empty.snapshot()
    audit.check(snapshot["completed"] and snapshot["windows"]==0
                and snapshot["displacement_exact"]==["0"]
                and snapshot["active_time_exact"]==["0"]
                and list(map(q,snapshot["posterior"]["posterior_one"]))==[Fraction(1,2)]*2,
                "boundary:zero_horizon_exact_prior")
    audit.source_scope(snapshot,"boundary:zero_horizon")
    caps=numbers(protocol["cases"][0]["model"])
    caps["caps"]=[Fraction(0)]
    frozen=audit.construct(caps)
    accepted=audit.observe(frozen,Fraction(41,4),[Fraction(0)],
        [[dict(kind="nohit",duration=Fraction(1,4),end_distance=Fraction(9,20))]])
    audit.check(accepted["actions_exact"]==["0"]
                and accepted["displacement_exact"]==["-3/20"]
                and accepted["active_time_exact"]==["1/4"],
                "boundary:zero_cap_known_zero_action")
    audit.source_scope(accepted,"boundary:zero_cap")
    return dict(alias_after=after,zero_horizon=snapshot,zero_cap=accepted)


def statistic_boundaries(audit,protocol):
    rows=[]
    audit.statistic_rows=rows
    for case in protocol["statistic_boundary_cases"]:
        row=audit.statistic(numbers(case["beta_by_environment"]),numbers(case["diffusion"]),
            q(case["prior_one"]),numbers(case["S"]),numbers(case["A"]),
            protocol["candidate_precision"])
        rows.append(dict(input=case,result=row))
        audit.check(row["numerical_status"]==case["expected_status"]
                    and list(map(q,row["posterior_one"]))==list(map(q,case["expected_interval"])),
                    case["name"]+":explicit_numeric_domain_result")
    return rows


def density_mass(audit,protocol):
    rows=[]
    audit.mass_rows=rows
    for case in protocol["density_mass_cases"]:
        row=dict(input=case,references=[])
        rows.append(row)
        for dps in protocol["reference_precisions"]:
            value=audit.mass(q(case["diffusion"]),q(case["drift"]),q(case["distance"]),
                             q(case["duration"]),dps=dps)
            audit.counts["density_mass_reference_calls"]+=1
            row["references"].append(value)
            audit.check(abs(q(value["mass_residual"]))<=q(protocol["reference_mass_residual_tolerance"]),
                        case["name"]+":independent_mass:"+str(dps))
            hit=q(value["hit_density"])
            relative=abs(q(value["flux_residual"]))/hit
            audit.check(hit>0 and relative<=q(protocol["reference_flux_relative_residual_tolerance"]),
                        case["name"]+":independent_flux:"+str(dps))
        first,last=row["references"]
        for key in ("survival_mass","hit_mass"):
            difference=abs(q(first[key])-q(last[key]))
            row[key+"_precision_difference_exact"]=str(difference)
            audit.check(difference<=q(protocol["reference_max_precision_difference"]),
                        case["name"]+":precision_difference:"+key)
    return rows


def correlation_algebra(audit,protocol):
    case=protocol["correlation_algebra"]
    p=q(case["prior_one"])
    pp=[[q(x) for x in row] for row in case["cell_hit_probabilities_by_environment"]]
    joint=(1-p)*pp[0][0]*pp[0][1]+p*pp[1][0]*pp[1][1]
    marginals=[(1-p)*pp[0][i]+p*pp[1][i] for i in (0,1)]
    product=marginals[0]*marginals[1]
    audit.check(joint==q(case["expected_joint_both"])
                and product==q(case["incorrect_product_of_marginals"])
                and joint!=product,"shared_environment:mixture_before_products")
    return dict(joint_exact=str(joint),incorrect_independent_product_exact=str(product),
                algebra_only=True,physical_simulations=0)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--freeze",action="store_true")
    parser.add_argument("--output")
    args=parser.parse_args()
    if args.freeze:
        destination=HERE/"STATIC_DRIFT_SOURCE_FREEZE.json"
        if destination.exists():raise ValueError("refuse to overwrite an existing source freeze")
        table=source_table()
        dump(destination,dict(schema="hcsn_static_drift_sources_v1",
             upstream_twelve_source_freeze_sha256=BASELINE_SHA,sha256=table,
             source_count=len(table),science_runs_before_freeze=0))
        print(json.dumps(dict(freeze=str(destination),sources=len(table),science_calls=0)))
        return 0
    if not args.output:parser.error("--output is required for the single frozen execution")
    out=Path(args.output)
    out.mkdir(parents=True,exist_ok=False)
    audit=Audit()
    audit.mass_rows=[];audit.statistic_rows=[]
    started=time.monotonic()
    cpu=time.process_time()
    protocol={};expected={};before={};after={}
    integrity={};correlation={}
    failed=True;failure=None;science_entry=False;version=None
    try:
        frozen=json.loads((HERE/"STATIC_DRIFT_SOURCE_FREEZE.json").read_text())
        expected=frozen["sha256"]
        before=source_table()
        audit.check(len(before)==17 and before==expected,"complete_seventeen_source_identity")
        dump(out/"SOURCE_BEFORE.json",before)
        protocol=json.loads((HERE/"STATIC_DRIFT_PROTOCOL.json").read_text())
        audit.check(protocol["source_anchor"]["old_twelve_source_freeze_sha256"]==BASELINE_SHA,
                    "fixed_original_twelve_source_anchor")
        audit.check(protocol["candidate_precision"]==100
                    and protocol["reference_precisions"]==[200,240],
                    "fixed_candidate_and_reference_precision")
        sys.path.insert(0,str(UPSTREAM))
        science_entry=True
        import mpmath
        from static_drift_filter import ObservedStaticDrift,posterior_from_statistics
        from static_drift_reference import record_likelihood_reference,density_mass_reference,REFERENCE_DOMAIN
        from hold_budget import gradient_integral
        version=mpmath.__version__
        audit.check(version==protocol["dependencies"]["mpmath"],"declared_reference_library_version")
        audit.check(REFERENCE_DOMAIN==protocol["reference_domain"],"frozen_positive_density_reference_domain")
        audit.Candidate,audit.posterior=ObservedStaticDrift,posterior_from_statistics
        audit.reference,audit.mass,audit.gradient=record_likelihood_reference,density_mass_reference,gradient_integral
        run_cases(audit,protocol)
        statistic_boundaries(audit,protocol)
        density_mass(audit,protocol)
        run_guards(audit,protocol)
        integrity=integrity_and_boundary_models(audit,protocol)
        correlation=correlation_algebra(audit,protocol)
        actual_windows=sum(len(case["windows"]) for case in audit.case_rows)
        audit.check(len(audit.case_rows)==12 and actual_windows==protocol["nominal_window_count"]==17,
                    "all_declared_nominal_records_retained")
        planned=dict(constructor_attempts=27,successful_constructions=17,
            observation_attempts=38,accepted_windows=19,coefficient_attempts=62,
            accepted_coefficients=57,statistic_attempts=6,
            density_record_reference_calls=34,density_mass_reference_calls=12,
            shared_gradient_reference_calls=156)
        audit.check(audit.counts==planned,"exact_finite_execution_counts")
        audit.check(len(audit.guards)==37,"all_thirty_seven_declared_guards")
        failed=False
    except Exception:
        failure=traceback.format_exc()
    finally:
        for name in expected:
            path=HERE/name
            after[name]=hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
        if expected and after!=expected:
            failed=True
            failure=(failure or "")+"\nSource identity changed during execution."
        for case in audit.case_rows:
            dump(out/("CASE_"+case["name"]+"_OBSERVATIONS.json"),case)
        dump(out/"DENSITY_MASS.json",audit.mass_rows)
        dump(out/"STATISTIC_BOUNDARIES.json",audit.statistic_rows)
        dump(out/"STATE_INTEGRITY.json",integrity)
        dump(out/"CORRELATION_ALGEBRA.json",correlation)
        dump(out/"GUARDS.json",audit.guards)
        dump(out/"CHECKS.json",audit.checks)
        dump(out/"SOURCE_AFTER.json",after)
        if failure:
            dump(out/"FAILURE.json",dict(traceback=failure,raw_failures_retained=True))
        summary=dict(status="failed" if failed else "qualified_finite_observation_panel",
            assertions=len(audit.checks),passed=sum(c["passed"] for c in audit.checks),
            counts=audit.counts,nominal_cases_retained=len(audit.case_rows),
            nominal_windows_retained=sum(len(c["windows"]) for c in audit.case_rows),
            expected_numeric_unresolved=sum(r["result"]["numerical_status"]=="numeric_domain_unresolved"
                                            for r in audit.statistic_rows),
            source_identity_unchanged=bool(expected) and after==expected,
            science_entry_attempted=science_entry,mpmath_version=version,
            elapsed_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu,
            python=platform.python_version(),owner_executions=0,
            physical_observations_proved=False,simulated_paths=0,
            complete_mixed_root_controller_tested=False,optimizer_calls=0,
            reference_rigorous_interval_claim=False,
            qualification_scope=protocol.get("scope",{}))
        dump(out/"SUMMARY.json",summary)
        print(json.dumps(summary,ensure_ascii=False))
    return 1 if failed else 0


if __name__=="__main__":
    raise SystemExit(main())
