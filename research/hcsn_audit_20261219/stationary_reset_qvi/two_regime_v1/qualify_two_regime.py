"""Frozen four-point two-regime qualification; no execution before release."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import re
import sys
import time
import traceback

import mpmath
from mpmath import mp
import numpy as np

ROOT=Path(__file__).resolve().parent
SMOOTH_J={"value":"value_parameter_jacobian","surplus":"surplus_parameter_jacobian",
          "smooth_risk":"risk_parameter_jacobian"}
EVENT_J={"discounted_first_event":"first_event_parameter_jacobian",
         "discounted_count":"count_parameter_jacobian"}

def identity(path):
    data=path.read_bytes()
    return {"file":path.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

class Records:
    def __init__(self,output):
        self.output=output;self.checks=[];self.files=[];self.core=None;self.reference=None
        self.seconds={key:0. for key in ("artifact_io","boundary","evaluate","event_forward",
            "event_jacobian","diagnostics","mp_reference","legacy_comparison")}
        self.counts={key:0 for key in ("boundary","evaluate","event_forward","event_jacobian",
            "diagnostics","mp_reference","successful_mp_lambert_calls","fd_parameter_pairs",
            "main_cases_completed","seam_neighbors_completed","legacy_points")}

    def check(self,name,passed,**details):
        self.checks.append({"check":name,"passed":bool(passed),**details})

    def close(self,name,actual,expected,atol,rtol=0.):
        a=np.asarray(actual,dtype=float);e=np.asarray(expected,dtype=float)
        valid=a.shape==e.shape and np.isfinite(a).all() and np.isfinite(e).all()
        error=np.abs(a-e) if valid else np.empty(0);limit=atol+rtol*np.abs(e)
        self.check(name,valid and np.all(error<=limit),
            max_absolute_error=float(np.max(error)) if valid and error.size else None,
            max_error_fraction=float(np.max(error/limit)) if valid and error.size else None)

    def path(self,name,suffix):
        if not all(re.fullmatch("[a-z0-9_]+",s) for s in name.split("/")):
            raise ValueError("Artifact names must be lowercase identifiers")
        p=self.output/(name+suffix);p.parent.mkdir(parents=True,exist_ok=True);return p

    def json(self,name,value):
        started=time.perf_counter();p=self.path(name,".json")
        with p.open("x",encoding="utf-8") as h:
            json.dump(value,h,indent=2,ensure_ascii=False,allow_nan=False);h.write("\n")
        self.files.append({**identity(p),"file":str(p.relative_to(self.output))})
        self.seconds["artifact_io"]+=time.perf_counter()-started

    def save(self,name,value):
        arrays={}
        def split(item,prefix):
            if isinstance(item,np.ndarray):
                if item.dtype.kind=="O": raise ValueError("Object arrays are forbidden")
                arrays[prefix]=item;return {"npz_key":prefix,"shape":list(item.shape),"dtype":item.dtype.str}
            if isinstance(item,dict): return {key:split(v,prefix+"__"+key if prefix else key) for key,v in item.items()}
            if isinstance(item,(tuple,list)): return [split(v,prefix+"_"+str(i)) for i,v in enumerate(item)]
            if isinstance(item,np.generic): return item.item()
            return item
        metadata=split(value,"")
        if arrays:
            started=time.perf_counter();p=self.path(name,".npz")
            with p.open("xb") as h: np.savez_compressed(h,**arrays)
            self.files.append({**identity(p),"file":str(p.relative_to(self.output)),"array_keys":sorted(arrays)})
            self.seconds["artifact_io"]+=time.perf_counter()-started
        self.json(name,metadata)

    def call(self,name,kind,*args,rejection=None):
        inputs={"parameters":args[0]} if kind=="boundary" else {"state":np.asarray(args[0]),"boundary_state":args[1]}
        self.save(name+"_input",inputs);self.counts[kind]+=1
        started=time.perf_counter();result=None;failure=None
        try: result=getattr(self.core,kind)(*args)
        except Exception as error:
            failure={"exception_type":type(error).__name__,"reason":str(error),"traceback":traceback.format_exc()}
            accepted_rejection=(rejection is not None and isinstance(error,self.core.DerivativeUnavailable)
                                and str(error)==rejection)
        self.seconds[kind]+=time.perf_counter()-started
        if failure is not None:
            self.json(name+"_failure",failure)
            self.check(name+"_outcome",accepted_rejection,expected_rejection=rejection,**failure)
            return None
        self.save(name+"_output",result)
        self.check(name+"_outcome",rejection is None,expected_rejection=rejection)
        return result

    def oracle(self,name,parameters,state,cfg):
        self.save(name+"_mp_input",{"parameters":parameters,"state":np.asarray(state)})
        self.counts["mp_reference"]+=1;started=time.perf_counter()
        failure=None
        try:
            with mp.workdps(cfg["reference"]["decimal_precision"]):
                result=self.reference.evaluate(parameters,state)
                serialized=self.reference.strings(result,cfg["reference"]["serialized_digits"])
        except Exception as error:
            failure={"exception_type":type(error).__name__,"reason":str(error),"traceback":traceback.format_exc()}
        finally:
            self.seconds["mp_reference"]+=time.perf_counter()-started
        if failure is not None:
            self.json(name+"_mp_failure",failure);self.check(name+"_mp_completed",False,**failure)
            return None
        self.counts["successful_mp_lambert_calls"]+=result["successful_lambert_calls"]
        self.json(name+"_mp_reference",{"working_decimal_precision":cfg["reference"]["decimal_precision"],
            "serialized_digits":cfg["reference"]["serialized_digits"],"reference":serialized})
        return result

def point_checks(rec,name,p,x,b,smooth,event,diagnostics,oracle,cfg,event_jac=None,event_indices=None):
    t=cfg["tolerances"];va,vr=t["mp_value_atol"],t["mp_value_rtol"]
    ja,jr=t["mp_jacobian_atol"],t["mp_jacobian_rtol"]
    for key in ("lambda","q","epsilon","delta","y","boundary","renewal_denominator","value_at_boundary"):
        rec.close(name+"_mp_"+key,b[key],float(oracle[key]),va,vr)
    rec.close(name+"_mp_boundary_jacobian",b["boundary_jacobian"],oracle["boundary_jacobian"],ja,jr)
    rec.close(name+"_mp_base_value_jacobian",b["value_at_boundary_jacobian"],oracle["value_at_boundary_jacobian"],ja,jr)
    rec.check(name+"_root_scaled_residual",b["scaled_root_residual"]<=b["root_tolerance"],
              scaled_residual=b["scaled_root_residual"],tolerance=b["root_tolerance"])
    rec.check(name+"_root_final_width",float(np.ptp(b["bracket_final"]))<=b["root_tolerance"])
    rec.check(name+"_denominator_jacobian_availability",
              (b["denominator_jacobian"] is None)==b["regime_uncertain"])
    if not b["regime_uncertain"]:
        rec.check(name+"_resolved_branch_matches_mp",b["branch"]==oracle["branch"])
    rec.json(name+"_regime_facts",{"native_delta":b["delta"],"native_branch":b["branch"],
        "native_regime_uncertain":b["regime_uncertain"],"mp_delta_sign":oracle["delta_sign"],
        "mp_branch":oracle["branch"],"branch_equality_required":not b["regime_uncertain"],
        "q_epsilon_note":"Native exp/expm1 values and their rounded sum are recorded separately; a rounded zero sum residual is not exact operand complementarity."})
    for key,jkey in SMOOTH_J.items():
        rec.close(name+"_mp_"+key,smooth[key],oracle["values"][key],va,vr)
        rec.close(name+"_mp_j_"+key,smooth[jkey],oracle["jacobians"][key],ja,jr)
    state_keys={"value":"value_state_derivative","surplus":"surplus_state_derivative","smooth_risk":"risk_state_derivative"}
    for key,native in state_keys.items():
        rec.close(name+"_mp_state_j_"+key,smooth[native],oracle["state_derivatives"][key],ja,jr)
    for key in EVENT_J:
        rec.close(name+"_mp_"+key,event[key],oracle["values"][key],va,vr)
    if event_jac is not None:
        for key,jkey in EVENT_J.items():
            expected=[oracle["jacobians"][key][i] for i in event_indices]
            rec.close(name+"_mp_event_j_"+key,event_jac[jkey],expected,ja,jr)
        for key,native in (("discounted_first_event","first_event_state_derivative"),
                           ("discounted_count","count_state_derivative")):
            rec.close(name+"_mp_event_state_j_"+key,event_jac[native],
                      [oracle["state_derivatives"][key][i] for i in event_indices],ja,jr)
    D=b["renewal_denominator"];R=event["discounted_first_event"];N=event["discounted_count"]
    ca,cr=t["cost_identity_atol"],t["cost_identity_rtol"]
    rec.close(name+"_cost_boundary",b["boundary_jacobian"][7],-p["discount"]/(p["reward_slope"]*D),ca,cr)
    rec.close(name+"_cost_base_value",b["value_at_boundary_jacobian"][7],-1/D,ca,cr)
    rec.close(name+"_cost_value",smooth["value_parameter_jacobian"][:,7],-N,ca,cr)
    rec.close(name+"_cost_call",smooth["surplus_parameter_jacobian"][:,7],(1-R)/D,ca,cr)
    scale=max(1.,float(np.max(np.abs(smooth["value"]))),float(np.max(np.abs(p["reward_slope"]*(x-p["reward_center"])))))
    qtol=t["qvi_atol"]+t["qvi_rtol"]*scale
    rec.close(name+"_qvi",diagnostics["qvi_residual"],np.zeros_like(x),qtol)
    rec.close(name+"_value_matching",diagnostics["value_matching_residual"],0.,qtol)
    rec.check(name+"_generator_inequality",np.all(diagnostics["generator_residual"]<=qtol))
    rec.check(name+"_obstacle_inequality",np.all(diagnostics["obstacle_residual"]<=qtol))

def finite_differences(rec,cfg,name,p,x,b,smooth,event_jac):
    settings=cfg["finite_differences"];threshold=cfg["state_rule"]["threshold_index"]
    c1=np.zeros(x.size,dtype=bool);c1[threshold]=True
    if b["regime_uncertain"]: c1[:]=True
    event_indices=np.asarray(cfg["state_rule"]["event_interior_indices"],dtype=int)
    for step_index,base_step in enumerate(settings["base_steps"]):
        for parameter_index,parameter in enumerate(cfg["parameter_order"]):
            prefix=name+f"/fd_{step_index}_{parameter_index}"
            h=base_step*max(1.,abs(p[parameter]));pair={};changed={}
            for side,sign in (("minus",-1),("plus",1)):
                perturbed=dict(p);perturbed[parameter]=p[parameter]+sign*h
                changed[side]=perturbed[parameter]
                pb=rec.call(prefix+"_"+side+"_boundary","boundary",perturbed)
                if pb is None: raise ValueError("Missing perturbed boundary; no retry")
                ps=rec.call(prefix+"_"+side+"_smooth","evaluate",x,pb)
                pe=rec.call(prefix+"_"+side+"_event","event_forward",x,pb)
                if ps is None or pe is None: raise ValueError("Missing fixed-state perturbation output")
                pair[side]=(pb,ps,pe)
            denominator=changed["plus"]-changed["minus"]
            rec.counts["fd_parameter_pairs"]+=1
            estimate_b=(pair["plus"][0]["boundary"]-pair["minus"][0]["boundary"])/denominator
            gate="c1_seam" if b["regime_uncertain"] else "interior"
            rec.close(prefix+"_boundary",estimate_b,b["boundary_jacobian"][parameter_index],
                settings[gate+"_atol"],settings[gate+"_rtol"])
            saved={"parameter":parameter,"requested_step":h,"actual_parameter_minus":changed["minus"],
                   "actual_parameter_plus":changed["plus"],"actual_denominator":denominator,
                   "fixed_state":x,"c1_state_mask":c1,"boundary_fd":estimate_b,
                   "boundary_jacobian_reference":b["boundary_jacobian"][parameter_index]}
            for output,jkey in SMOOTH_J.items():
                estimate=(pair["plus"][1][output]-pair["minus"][1][output])/denominator
                target=smooth[jkey][:,parameter_index]
                saved[output+"_fd"]=estimate;saved[output+"_jacobian_reference"]=target
                for is_c1,mask in ((True,c1),(False,~c1)):
                    if np.any(mask):
                        gate="c1_seam" if is_c1 else "interior"
                        rec.close(prefix+"_"+output+"_"+gate,estimate[mask],target[mask],
                                  settings[gate+"_atol"],settings[gate+"_rtol"])
            if event_jac is not None:
                for output,jkey in EVENT_J.items():
                    estimate=(pair["plus"][2][output]-pair["minus"][2][output])/denominator
                    target=event_jac[jkey][:,parameter_index]
                    rec.close(prefix+"_event_"+output,estimate[event_indices],target,
                              settings["interior_atol"],settings["interior_rtol"])
                    saved[output+"_fd_all_states"]=estimate
                    saved[output+"_interior_jacobian_reference"]=target
            rec.save(prefix+"_comparison",saved)

def legacy_comparison(rec,cfg,name,p,x,b,smooth):
    rec.save(name+"_legacy_input",{"parameters":p,"fixed_state":x})
    started=time.perf_counter();rec.counts["legacy_points"]+=1
    try:
        old_boundary=rec.core.positive_reference.boundary(p)
    finally:
        rec.seconds["legacy_comparison"]+=time.perf_counter()-started
    rec.save(name+"_legacy_boundary",old_boundary)
    rec.save(name+"_legacy_smooth_input",{"fixed_state":x,"boundary_state":old_boundary})
    started=time.perf_counter()
    try:
        old_smooth=rec.core.positive_reference.evaluate(x,old_boundary)
    finally:
        rec.seconds["legacy_comparison"]+=time.perf_counter()-started
    rec.save(name+"_legacy_smooth",old_smooth)
    t=cfg["tolerances"];a,r=t["legacy_atol"],t["legacy_rtol"]
    for key in ("lambda","q","y","boundary","renewal_denominator","boundary_jacobian"):
        rec.close(name+"_legacy_"+key,b[key],old_boundary[key],a,r)
    for key,jkey in SMOOTH_J.items():
        rec.close(name+"_legacy_"+key,smooth[key],old_smooth[key],a,r)
        rec.close(name+"_legacy_j_"+key,smooth[jkey],old_smooth[jkey],a,r)

def main_case(rec,cfg,specification):
    start=time.perf_counter();first_check=len(rec.checks);counts_before=dict(rec.counts)
    name=specification["id"]
    p={key:float(value) for key,value in zip(cfg["parameter_order"],specification["parameters"])}
    rec.json(name+"/declared_case",specification)
    b=rec.call(name+"/boundary","boundary",p)
    if b is None: raise ValueError("Main boundary unavailable")
    x=np.asarray(cfg["state_rule"]["boundary_offsets"],dtype=float)+b["boundary"]
    x=np.append(x,p["reset_level"]);saved_state_bytes=x.tobytes()
    rec.save(name+"/fixed_states",{"state":x,"binary64_hex":[float(v).hex() for v in x]})
    rec.check(name+"_declared_branch",b["branch"]==specification["expected_branch"])
    rec.check(name+"_declared_regime_band",b["regime_uncertain"]==specification["regime_uncertain"])
    if "expected_native_delta" in specification:
        rec.check(name+"_computed_seam_delta",b["delta"]==specification["expected_native_delta"],observed=b["delta"])
    smooth=rec.call(name+"/smooth","evaluate",x,b)
    event=rec.call(name+"/event","event_forward",x,b)
    diagnostics=rec.call(name+"/diagnostics","diagnostics",x,b)
    if any(v is None for v in (smooth,event,diagnostics)): raise ValueError("Missing main output")
    indices=np.asarray(cfg["state_rule"]["event_interior_indices"],dtype=int)
    event_jac=None
    if b["regime_uncertain"]:
        rec.call(name+"/reject_regime_active","event_jacobian",[b["boundary"]+.5],b,
                 rejection="regime_seam_uncertainty")
        rec.call(name+"/reject_regime_state_intersection","event_jacobian",[p["reset_level"]],b,
                 rejection="regime_seam_uncertainty")
    else:
        event_jac=rec.call(name+"/event_jacobian","event_jacobian",x[indices],b)
        if event_jac is None: raise ValueError("Interior event Jacobian unavailable")
        rec.check(name+"_event_active_and_inactive_covered",np.any(event_jac["active"]) and np.any(~event_jac["active"]))
        if b["branch"]=="immediate_cycle":
            reset_position=list(indices).index(x.size-1)
            rec.close(name+"_cyclic_reset_count_cost_derivative",event_jac["count_parameter_jacobian"][reset_position,7],0.,cfg["tolerances"]["cost_identity_atol"])
        rec.call(name+"/reject_state_exact","event_jacobian",[b["boundary"]],b,
                 rejection="state_threshold_uncertainty")
        state_band=event["state_uncertainty_band"][cfg["state_rule"]["threshold_index"]]
        near_state=np.asarray([b["boundary"]+state_band/2])
        rec.call(name+"/near_state_values","event_forward",near_state,b)
        rec.call(name+"/reject_state_band","event_jacobian",near_state,b,
                 rejection="state_threshold_uncertainty")
    oracle=rec.oracle(name,p,x,cfg)
    if oracle is None: raise ValueError("Main MP reference unavailable")
    point_checks(rec,name,p,x,b,smooth,event,diagnostics,oracle,cfg,event_jac,indices)
    if specification.get("compare_frozen_positive"):
        legacy_comparison(rec,cfg,name,p,x,b,smooth)
    finite_differences(rec,cfg,name,p,x,b,smooth,event_jac)
    rec.check(name+"_saved_states_not_mutated",saved_state_bytes==x.tobytes())
    rec.counts["main_cases_completed"]+=1
    checks=rec.checks[first_check:];failed=[check for check in checks if not check["passed"]]
    rec.json(name+"/summary",{"case_id":name,"passed":not failed,"checks_total":len(checks),
        "checks_failed":len(failed),"failed_checks":failed,"checks":checks,
        "native_delta":b["delta"],"native_branch":b["branch"],"native_regime_uncertain":b["regime_uncertain"],
        "mp_delta_sign":oracle["delta_sign"],"mp_branch":oracle["branch"],
        "boundary":b["boundary"],"y":b["y"],"renewal_denominator":b["renewal_denominator"],
        "root_iterations":b["iterations"],"scaled_root_residual":b["scaled_root_residual"],
        "maximum_qvi_residual":float(np.max(np.abs(diagnostics["qvi_residual"]))),
        "value_matching_residual":float(diagnostics["value_matching_residual"]),
        "counts":{key:rec.counts[key]-counts_before[key] for key in rec.counts},
        "wall_before_case_summary_seconds":time.perf_counter()-start})
    return {"parameters":p,"state":x,"boundary":b,"smooth":smooth,"event":event,
            "mp_delta_sign":oracle["delta_sign"],"mp_branch":oracle["branch"]}

def seam_panel(rec,cfg,base):
    settings=cfg["seam_neighbors"];x=base["state"];bp=base["parameters"];b0=base["boundary"]
    for index,addition in enumerate(settings["additions"]):
        name=f"seam_neighbor_{index}";p=dict(bp);p[settings["parameter"]]+=addition
        try:
            b=rec.call(name+"/boundary","boundary",p)
            if b is None: raise ValueError("Neighbor boundary unavailable")
            smooth=rec.call(name+"/smooth","evaluate",x,b)
            event=rec.call(name+"/event","event_forward",x,b)
            diagnostics=rec.call(name+"/diagnostics","diagnostics",x,b)
            event_jac=rec.call(name+"/event_jacobian","event_jacobian",x,b)
            if any(v is None for v in (smooth,event,diagnostics,event_jac)):
                raise ValueError("Missing fixed-state seam-neighbor output")
            oracle=rec.oracle(name,p,x,cfg)
            if oracle is None: raise ValueError("Missing neighbor MP reference")
            rec.check(name+"_regime_resolved",not b["regime_uncertain"])
            point_checks(rec,name,p,x,b,smooth,event,diagnostics,oracle,cfg,event_jac,list(range(x.size)))
            delta_span=b["delta"]-b0["delta"]
            slope=(event["discounted_count"]-base["event"]["discounted_count"])/delta_span
            eps=b0["epsilon"];q=b0["q"];R=base["event"]["discounted_first_event"];H=bp["reset_level"]
            if delta_span>0:
                limit=np.where(x>H,-R/eps**3,np.where(x==H,-1/eps**3,-q/eps**3))
            else:
                limit=np.where(x>H,-R/eps**2,0.)
            rec.save(name+"/computed_coordinate_one_sided_count",{
                "fixed_state":x,"delta_span":delta_span,"finite_one_sided_slope":slope,
                "analytic_delta_zero_limit":limit,"base_physical_mp_delta_sign":base["mp_delta_sign"],
                "interpretation":"Limits at delta=0 with lambda,q,H fixed; not a unique event Jacobian at the binary64 base physical tuple."})
            rec.close(name+"_one_sided_count_limit",slope,limit,
                      settings["count_slope_atol"],settings["count_slope_rtol"])
            rec.counts["seam_neighbors_completed"]+=1
        except Exception as error:
            details={"exception_type":type(error).__name__,"reason":str(error),"traceback":traceback.format_exc()}
            rec.json(name+"/failure",details);rec.check(name+"_completed",False,**details)
    p=dict(bp);p["reward_center"]=float(np.nextafter(p["reward_center"],np.inf))
    b=rec.call("near_regime_control/boundary","boundary",p)
    if b is None: raise ValueError("Near-regime control boundary unavailable")
    rec.check("near_regime_control_nonzero_delta",b["delta"]!=0.,observed=b["delta"])
    rec.check("near_regime_control_inside_declared_band",b["regime_uncertain"])
    state=np.asarray([bp["reset_level"]+.5])
    rec.call("near_regime_control/values","event_forward",state,b)
    rec.call("near_regime_control/reject_jacobian","event_jacobian",state,b,
             rejection="regime_seam_uncertainty")

def verify_sources(expected_manifest):
    path=ROOT/"SOURCE_FREEZE.json"
    if identity(path)["sha256"]!=expected_manifest: raise ValueError("Manifest SHA256 differs")
    manifest=json.loads(path.read_text());actual=[]
    for row in manifest["files"]:
        if Path(row["file"]).name!=row["file"]: raise ValueError("Frozen source must be a local basename")
        found=identity(ROOT/row["file"])
        if found!=row: raise ValueError("Frozen file differs: "+row["file"])
        actual.append(found)
    required={"stationary_reset_qvi.py","two_regime.py","mp_reference.py","qualify_two_regime.py","protocol.json"}
    if not required.issubset({row["file"] for row in actual}): raise ValueError("Manifest omits required source")
    return actual

def load_source(name,filename):
    spec=importlib.util.spec_from_file_location(name,ROOT/filename)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
    return module

def run(output,manifest_sha256,source_commit):
    output=output.resolve();output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter();rec=Records(output);source_before=None;source_after=None;failures=[]
    rec.json("started",{"source_commit":source_commit,"manifest_sha256":manifest_sha256,
        "python":platform.python_version(),"numpy":np.__version__,"mpmath":mpmath.__version__,
        "training_runs":0,"historical_positive_panel_replays":0})
    try:
        source_before=verify_sources(manifest_sha256);rec.json("source_identity_before",source_before)
        cfg=json.loads((ROOT/"protocol.json").read_text());rec.json("protocol_used",cfg)
        if mpmath.__version__!=cfg["reference"]["mpmath_version"]: raise ValueError("MP version differs")
        if identity(ROOT/"stationary_reset_qvi.py")["sha256"]!=cfg["reference_source"]["sha256"]:
            raise ValueError("Frozen old positive source differs")
        old=load_source("stationary_reset_qvi","stationary_reset_qvi.py")
        rec.json("loaded_runtime",{"scipy":sys.modules["scipy"].__version__,
            "numpy":old.np.__version__,"mpmath":mpmath.__version__,
            "legacy_lambertw_module":old.lambertw.__module__})
        rec.core=load_source("hcsn_two_regime","two_regime.py")
        rec.reference=load_source("hcsn_two_regime_mp","mp_reference.py")
        if rec.core.positive_reference is not old: raise ValueError("Wrong old helper module")
        if tuple(cfg["parameter_order"])!=rec.core.PARAMETERS or rec.reference.PARAMETERS!=rec.core.PARAMETERS:
            raise ValueError("Eight-parameter order differs")
        for key,value in cfg["core_constants"].items():
            if getattr(rec.core,key)!=value: raise ValueError("Frozen core constant differs: "+key)
        names=[case["id"] for case in cfg["cases"]]
        if len(names)!=4 or len(set(names))!=4: raise ValueError("Exactly four unique main cases required")
        completed={}
        for specification in cfg["cases"]:
            try: completed[specification["id"]]=main_case(rec,cfg,specification)
            except Exception as error:
                details={"exception_type":type(error).__name__,"reason":str(error),"traceback":traceback.format_exc()}
                failures.append({"case":specification["id"],**details})
                rec.json(specification["id"]+"/case_failure",details)
                rec.check(specification["id"]+"_completed_without_exception",False,**details)
        if cfg["seam_neighbors"]["base_case"] not in completed:
            raise ValueError("Computed seam base is unavailable; no substitute or retry")
        seam_panel(rec,cfg,completed[cfg["seam_neighbors"]["base_case"]])
    except Exception as error:
        details={"exception_type":type(error).__name__,"reason":str(error),"traceback":traceback.format_exc()}
        failures.append(details);rec.json("run_failure",details);rec.check("run_completed_without_exception",False,**details)
    try:
        source_after=verify_sources(manifest_sha256);rec.json("source_identity_after",source_after)
        rec.check("frozen_sources_unchanged",source_before==source_after)
    except Exception as error:
        rec.check("source_recheck_completed",False,exception_type=type(error).__name__,reason=str(error))
    expected={"boundary":135,"evaluate":134,"event_forward":138,"event_jacobian":14,
              "diagnostics":6,"mp_reference":6,"fd_parameter_pairs":64,
              "main_cases_completed":4,"seam_neighbors_completed":2,"legacy_points":1}
    for key,value in expected.items():
        rec.check("expected_count_"+key,rec.counts[key]==value,observed=rec.counts[key],expected=value)
    failed=[check for check in rec.checks if not check["passed"]]
    rec.json("artifact_manifest",{"files":list(rec.files),"scope":"All immutable artifacts before this manifest; final summary identifies it."})
    manifest_identity=rec.files[-1];elapsed=time.perf_counter()-started
    report={"schema":"hcsn.stationary-qvi-two-regime.results.v1","passed":not failed and not failures,
        "source_commit":source_commit,"manifest_sha256":manifest_sha256,
        "source_identity_before":source_before,"source_identity_after":source_after,
        "checks_total":len(rec.checks),"checks_failed":len(failed),"failed_checks":failed,"checks":rec.checks,
        "exceptions":failures,"counts":dict(rec.counts),"artifact_manifest":manifest_identity,
        "phase_seconds_before_summary":dict(rec.seconds),"wall_before_summary_seconds":elapsed,
        "unclassified_before_summary_seconds":elapsed-sum(rec.seconds.values()),
        "cost_scope":"Nonoverlapping phases; native calls include their nested helpers. Counts are explicit API calls: diagnostics additionally invokes evaluate twice, event_jacobian invokes event_forward once, and legacy_points covers one old boundary/evaluate pair. MP Lambert count is successful references only. Snapshots precede final summary I/O; stdout includes it. Process startup is outside this in-process wall.",
        "scope":"Four fixed main points, two fixed seam neighbors and declared rejection controls. Raw smooth C1, full-state event values and away-seam event J only; no long-run rate or action-state log/inverse API.",
        "training_runs":0,"historical_positive_panel_replays":0,"per_point_retries":0}
    rec.json("summary",report)
    print(json.dumps({"passed":report["passed"],"checks_total":len(rec.checks),"checks_failed":len(failed),
        "counts":dict(rec.counts),"phase_seconds_after_summary":dict(rec.seconds),
        "wall_after_summary_seconds":time.perf_counter()-started},allow_nan=False))
    return 0 if report["passed"] else 1

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--manifest-sha256",required=True)
    parser.add_argument("--source-commit",required=True)
    args=parser.parse_args()
    if not re.fullmatch("[0-9a-f]{64}",args.manifest_sha256): parser.error("Full manifest SHA256 required")
    if not re.fullmatch("[0-9a-f]{40}",args.source_commit): parser.error("Full published source commit required")
    raise SystemExit(run(args.output,args.manifest_sha256,args.source_commit))
