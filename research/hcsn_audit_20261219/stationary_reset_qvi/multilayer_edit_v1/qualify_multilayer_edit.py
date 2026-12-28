"""Four frozen finite-edit cases; execute only after source publication."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import sys
import time
import traceback

import numpy as np

ROOT=Path(__file__).resolve().parent

def identity(path):
    data=path.read_bytes()
    return {"file":path.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def maxabs(value):
    a=np.asarray(value)
    return float(np.max(np.abs(a))) if a.size else 0.

def parameter_arrays(layers,head):
    result={f"layer_{j}_{key}":np.asarray(value).copy()
            for j,layer in enumerate(layers) for key,value in layer.items()}
    result.update({"head_"+key:np.asarray(value).copy() for key,value in head.items()})
    return result

def array_identities(arrays):
    return {name:{"shape":list(value.shape),"dtype":value.dtype.str,
                  "sha256":hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()}
            for name,value in sorted(arrays.items())}

def state_arrays(state):
    result={f"layer_{j}_{key}":np.asarray(value)
            for j,layer in enumerate(state["layers"])
            for key,value in layer.items() if key!="layer"}
    result["terminal_channels"]=state["terminal_channels"]
    result["old_head_logits"]=state["old_head_logits"]
    return result

class Records:
    def __init__(self,output):
        self.output=output;self.checks=[];self.files=[];self.core=None
        self.seconds={"artifact_io":0.,"guard_construction":0.,"ridge_solve":0.,
                      "network_forward":0.,"prediction_compute":0.,"algebra_checks":0.}
        self.counts={"guard_constructions":0,"ridge_solves":0,
                     "baseline_forward_calls":0,"path_forward_calls":0,
                     "prediction_calls":0,"completed_cases":0}

    def check(self,name,passed,**details):
        self.checks.append({"check":name,"passed":bool(passed),**details})

    def close(self,name,actual,expected,atol,rtol=0.):
        actual=np.asarray(actual);expected=np.asarray(expected)
        valid=(actual.shape==expected.shape and np.isfinite(actual).all()
               and np.isfinite(expected).all())
        error=np.abs(actual-expected) if valid else np.empty(0)
        limit=atol+rtol*np.abs(expected)
        self.check(name,valid and np.all(error<=limit),
            maximum_absolute_error=maxabs(error) if valid else None,
            maximum_error_fraction=maxabs(error/limit) if valid and error.size else None)

    def nonzero(self,name,value,minimum):
        a=np.asarray(value);observed=maxabs(a)
        self.check(name,np.isfinite(a).all() and observed>minimum,
                   maximum_absolute_value=observed,strict_lower_bound=minimum)

    def _path(self,name,suffix):
        if not all(re.fullmatch("[a-z0-9_]+",part) for part in name.split("/")):
            raise ValueError("Artifact paths require lowercase identifiers")
        path=self.output/(name+suffix);path.parent.mkdir(parents=True,exist_ok=True)
        return path

    def json(self,name,value):
        started=time.perf_counter();path=self._path(name,".json")
        with path.open("x",encoding="utf-8") as handle:
            json.dump(value,handle,indent=2,ensure_ascii=False,allow_nan=False);handle.write("\n")
        self.files.append({**identity(path),"file":str(path.relative_to(self.output))})
        self.seconds["artifact_io"]+=time.perf_counter()-started

    def npz(self,name,**values):
        started=time.perf_counter();path=self._path(name,".npz")
        arrays={key:np.asarray(value) for key,value in values.items()}
        if any(value.dtype.kind=="O" for value in arrays.values()):
            raise ValueError("Object arrays are forbidden")
        with path.open("xb") as handle: np.savez_compressed(handle,**arrays)
        self.files.append({**identity(path),"file":str(path.relative_to(self.output)),
                           "array_keys":sorted(arrays)})
        self.seconds["artifact_io"]+=time.perf_counter()-started

    def timed(self,phase,function,*args,**kwargs):
        started=time.perf_counter()
        try: return function(*args,**kwargs)
        finally: self.seconds[phase]+=time.perf_counter()-started

    def forward(self,name,layers,X,head,baseline):
        counter="baseline_forward_calls" if baseline else "path_forward_calls"
        self.counts[counter]+=1
        try:
            state=self.timed("network_forward",self.core.forward,layers,X,head)
        except Exception as error:
            details={"exception_type":type(error).__name__,"reason":str(error),
                     "traceback":traceback.format_exc()}
            self.json(name+"_failure",details);self.check(name+"_completed",False,**details)
            return None
        self.npz(name,**state_arrays(state))
        self.check(name+"_completed",True)
        return state

def verify_sources(manifest_sha256):
    manifest_path=ROOT/"SOURCE_FREEZE.json"
    if identity(manifest_path)["sha256"]!=manifest_sha256:
        raise ValueError("Source manifest identity differs")
    manifest=json.loads(manifest_path.read_text())
    found=[]
    for expected in manifest["files"]:
        name=expected["file"]
        if Path(name).name!=name: raise ValueError("Source filenames must be local basenames")
        actual=identity(ROOT/name)
        if actual!=expected: raise ValueError("Frozen source identity differs: "+name)
        found.append(actual)
    required={"log_chart.py","multilayer_edit.py","qualify_multilayer_edit.py","protocol.json"}
    if not required.issubset({item["file"] for item in found}):
        raise ValueError("Source manifest omits an executable source or protocol")
    return found

def load_core():
    chart_spec=importlib.util.spec_from_file_location("log_chart",ROOT/"log_chart.py")
    chart=importlib.util.module_from_spec(chart_spec);chart_spec.loader.exec_module(chart)
    sys.modules["log_chart"]=chart
    spec=importlib.util.spec_from_file_location("hcsn_frozen_multilayer",ROOT/"multilayer_edit.py")
    core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core)
    if core.log_chart is not chart: raise ValueError("Core imported a different log-chart module")
    return core

def check_fit(rec,cfg,case,guard,fit,X,T,M,Q,R,Rref):
    prefix=case["id"]+"/fit_";tol=cfg["tolerances"]
    aa=tol["algebra_atol"];ar=tol["algebra_rtol"];nz=tol["nontrivial_change_minimum"]
    PL=np.diag(case["expected_left_mask"]);PR=np.diag(cfg["expected_right_mask"])
    expected_G=[np.asarray(value,dtype=float) for value in cfg["expected_propagation"]]
    layers=cfg["network_layers"];head=cfg["heads"][case["head"]]
    Hc=np.asarray(head["H_call"],dtype=float);head_guard=Hc@expected_G[-1]
    expected_blocks=[np.asarray(layers[j]["B"],dtype=float)[:,:4]@expected_G[j-1]
                     for j in (1,2)]
    if case["protect_old_head"]: expected_blocks.append(head_guard)
    expected_guard=np.vstack(expected_blocks)
    rec.close(prefix+"guard",guard["guard"],expected_guard,aa,ar)
    for j,(actual,expected) in enumerate(zip(guard["propagation"],expected_G)):
        rec.close(prefix+f"propagation_{j}",actual,expected,aa,ar)
    rec.check(prefix+"guard_rank",fit["guard_retained_rank"]==case["expected_guard_rank"],
              observed=int(fit["guard_retained_rank"]),expected=case["expected_guard_rank"])
    rec.check(prefix+"left_nullity",fit["left_nullity"]==4-case["expected_guard_rank"])
    rec.close(prefix+"left_projector",fit["left_projector"],PL,aa,ar)
    rec.close(prefix+"right_projector",fit["right_projector"],PR,aa,ar)
    rec.close(prefix+"left_symmetry",fit["left_projector"],fit["left_projector"].T,aa,ar)
    rec.close(prefix+"left_idempotence",fit["left_projector"]@fit["left_projector"],PL,aa,ar)
    rec.close(prefix+"Q_orthonormality",Q.T@Q,np.eye(Q.shape[1]),aa,ar)
    rec.close(prefix+"analytic_ridge_reference",fit["R"],Rref,aa,ar)
    rec.close(prefix+"input_gram",(PR@X)@(PR@X).T,2*PR,aa,ar)
    rec.close(prefix+"input_singular_values",fit["input_singular_values"],
              np.asarray([np.sqrt(2.),np.sqrt(2.),np.sqrt(2.),0.]),aa,ar)
    rec.check(prefix+"positive_ridge_uses_full_input",fit["input_truncation_used"] is False)
    rec.check(prefix+"full_rank_means_forced_zero",
              fit["retained_guard_forces_zero"]==(case["expected_guard_rank"]==4))
    rec.close(prefix+"fitted_guard_residual",guard["guard"]@fit["R"],np.zeros_like(fit["guard_residual"]),aa)
    rec.close(prefix+"fitted_Q_protection",fit["R"]@Q,np.zeros_like(fit["R"]@Q),aa)
    rec.close(prefix+"two_sided_feasibility",fit["R"],PL@fit["R"]@PR,aa,ar)
    normal=PL@((fit["R"]@X-T)@X.T+cfg["ridge"]*fit["R"])@PR
    rec.close(prefix+"projected_normal_equation",normal,np.zeros_like(normal),tol["normal_atol"])
    rec.close(prefix+"saved_normal_equation",fit["projected_normal_residual"],normal,aa,ar)
    rec.close(prefix+"original_target_residual",fit["target_residual"],fit["R"]@X-T,aa,ar)
    original_objective=float(np.sum((fit["R"]@X-T)**2)+cfg["ridge"]*np.sum(fit["R"]**2))
    left_constant=float(np.sum((T-PL@T)**2))
    rec.close(prefix+"original_objective",fit["objective"],original_objective,aa,ar)
    rec.close(prefix+"left_constant_retained",fit["objective_with_left_constant"],original_objective,aa,ar)
    rec.close(prefix+"left_target_component",fit["left_unreachable_target"],T-PL@T,aa,ar)
    if case["expected_left_unreachable_nonzero"]:
        rec.nonzero(prefix+"left_incompatible_target_is_retained",fit["left_unreachable_target"],nz)
    else:
        rec.close(prefix+"no_left_incompatible_target",fit["left_unreachable_target"],np.zeros_like(T),aa)
    rec.nonzero(prefix+"target_is_not_exactly_realized",fit["target_residual"],nz)
    projected_target_on_Q=PL@M@Q
    if case["expected_guard_rank"]<4:
        rec.nonzero(prefix+"target_conflicts_with_Q",projected_target_on_Q,nz)
    else:
        rec.close(prefix+"left_projection_annuls_all_target",PL@T,np.zeros_like(T),aa)
    active_head=head_guard@np.diag([0.,0.,1.,1.])
    rec.nonzero(prefix+"old_head_guard_is_nonzero",head_guard,nz)
    rec.nonzero(prefix+"old_head_guard_is_not_redundant_with_risk",active_head,nz)
    applied_guard=guard["guard"]@R;applied_Q=R@Q
    rec.close(prefix+"applied_Q_protection",applied_Q,np.zeros_like(applied_Q),aa)
    if case["expected_risk_invariant"]:
        rec.close(prefix+"applied_guard_feasible",applied_guard,np.zeros_like(applied_guard),aa)
    else:
        rec.nonzero(prefix+"deliberate_guard_violation",applied_guard,nz)
    if case["expected_nonzero_edit"]:
        rec.nonzero(prefix+"applied_edit_nonzero",R,nz)
    else:
        rec.close(prefix+"only_zero_edit",R,np.zeros_like(R),tol["zero_edit_atol"])
    return {"expected_guard":expected_guard,"expected_left_projector":PL,
            "expected_right_projector":PR,"analytic_R_reference":Rref,
            "applied_R":R,"applied_guard_residual":applied_guard,"applied_Q_residual":applied_Q,
            "old_head_guard":head_guard,"old_head_on_risk_nullspace":active_head,
            "projected_target_on_Q":projected_target_on_Q,"original_objective":original_objective,
            "left_target_constant":left_constant,"recomputed_projected_normal_residual":normal}

def check_path(rec,cfg,case,name,X,baseline,state,R,scale,predictions):
    tol=cfg["tolerances"];na=tol["network_atol"];nr=tol["network_rtol"]
    nz=tol["nontrivial_change_minimum"];prefix=name+"_"
    expected_G=[np.asarray(value,dtype=float) for value in cfg["expected_propagation"]]
    expected=[scale*(G@R@X) for G in expected_G]
    arrays={"scale":scale,"input":X}
    protected=name.endswith("/protected")
    for j in range(3):
        before=baseline["layers"][j];after=state["layers"][j]
        delta={key:after[key]-before[key] for key in
               ("log_z","log_decay","log_call","risk_logit","channels")}
        arrays.update({f"delta_layer_{j}_{key}":value for key,value in delta.items()})
        arrays[f"predicted_call_layer_{j}"]=expected[j]
        arrays[f"helper_predicted_call_layer_{j}"]=predictions[j]
        arrays[f"call_prediction_error_layer_{j}"]=delta["log_call"]-expected[j]
        rec.close(prefix+f"helper_prediction_{j}",predictions[j],expected[j],na,nr)
        if j==0 or case["expected_risk_invariant"]:
            rec.close(prefix+f"risk_preservation_{j}",after["risk_logit"],before["risk_logit"],na,nr)
            rec.close(prefix+f"q_preservation_{j}",after["log_z"],before["log_z"],na,nr)
            rec.close(prefix+f"finite_call_propagation_{j}",delta["log_call"],expected[j],na,nr)
        if protected or scale==0 or not case["expected_nonzero_edit"]:
            for key in ("log_z","log_decay","channels"):
                rec.close(prefix+f"unchanged_{j}_{key}",after[key],before[key],na,nr)
        if (case["expected_risk_invariant"] and case["expected_nonzero_edit"]
            and not protected and scale>0):
            rec.nonzero(prefix+f"actual_call_signal_reaches_layer_{j}",delta["log_call"],nz)
            rec.nonzero(prefix+f"predicted_call_signal_reaches_layer_{j}",expected[j],nz)
        if not case["expected_risk_invariant"] and not protected and scale>0 and j==1:
            rec.nonzero(prefix+"deliberate_downstream_q_drift",delta["log_z"],nz)
            rec.nonzero(prefix+"deliberate_downstream_risk_drift",delta["risk_logit"],nz)
            rec.nonzero(prefix+"guarded_call_formula_no_longer_applies",
                        delta["log_call"]-expected[j],nz)
    head=np.asarray(cfg["heads"][case["head"]]["H_call"],dtype=float)
    head_change=state["old_head_logits"]-baseline["old_head_logits"]
    predicted_head=head@expected[-1]
    arrays.update({"old_head_change":head_change,"predicted_old_head_change":predicted_head,
                   "old_head_prediction_error":head_change-predicted_head})
    if case["expected_risk_invariant"]:
        rec.close(prefix+"finite_old_head_formula",head_change,predicted_head,na,nr)
    if case["old_head_mode"]=="preserve" or protected or scale==0:
        rec.close(prefix+"old_head_preserved",state["old_head_logits"],baseline["old_head_logits"],na,nr)
    elif case["old_head_mode"]=="must_change":
        rec.nonzero(prefix+"omitting_head_guard_changes_old_logits",head_change,nz)
    return arrays

def run_case(rec,cfg,case):
    case_started=time.perf_counter();check_start=len(rec.checks);counts_before=dict(rec.counts)
    cid=case["id"];layers=[{k:np.asarray(v,dtype=float) for k,v in layer.items()}
                          for layer in cfg["network_layers"]]
    head={k:np.asarray(v,dtype=float) for k,v in cfg["heads"][case["head"]].items()}
    initial_parameters=parameter_arrays(layers,head);before_identity=array_identities(initial_parameters)
    Q=np.asarray(cfg["protection_basis"],dtype=float)
    X=np.asarray(cfg["train_inputs"],dtype=float);M=np.asarray(cfg["target_generator"],dtype=float)
    T=M@X;probe=np.asarray(cfg["probe_inputs"],dtype=float)
    coefficients=np.asarray(cfg["protection_coefficients"],dtype=float)
    inputs={"train":X,"probe":probe,"protected":Q@coefficients}
    rec.json(cid+"/declared_case",case)
    rec.json(cid+"/parameter_identity_before",before_identity)
    rec.npz(cid+"/inputs_and_parameters",**initial_parameters,train_inputs=X,probe_inputs=probe,
        protected_inputs=inputs["protected"],protection_basis=Q,protection_coefficients=coefficients,
        target=T,target_generator=M,path_scales=cfg["path_scales"],
        expected_left_mask=case["expected_left_mask"],expected_right_mask=cfg["expected_right_mask"],
        expected_propagation=cfg["expected_propagation"],guard_violation=cfg["guard_violation"])
    rec.counts["guard_constructions"]+=1
    guard=rec.timed("guard_construction",rec.core.guard_and_propagation,
                    layers,head,case["protect_old_head"])
    guard_arrays={"guard":guard["guard"],"guard_labels":guard["guard_labels"],
                  "protect_old_head":guard["protect_old_head"]}
    guard_arrays.update({f"block_{j}":value for j,value in enumerate(guard["guard_blocks"])})
    guard_arrays.update({f"G_{j}":value for j,value in enumerate(guard["propagation"])})
    rec.npz(cid+"/guard",**guard_arrays)
    rec.counts["ridge_solves"]+=1
    fit=rec.timed("ridge_solve",rec.core.solve_two_sided_ridge,X,T,guard["guard"],Q,
                  cfg["ridge"],cfg["pinv_rcond"])
    rec.npz(cid+"/solve",**fit)
    R=fit["R"].copy()
    if case["applied_edit"]=="ridge_plus_fixed_guard_violation":
        R+=np.asarray(cfg["guard_violation"],dtype=float)
    elif case["applied_edit"]!="ridge_solution":
        raise ValueError("Unknown frozen edit mode")
    factor=cfg["ridge_reference_factor"]["numerator"]/cfg["ridge_reference_factor"]["denominator"]
    Rref=factor*np.diag(case["expected_left_mask"])@M@np.diag(cfg["expected_right_mask"])
    diagnosis=rec.timed("algebra_checks",check_fit,rec,cfg,case,guard,fit,X,T,M,Q,R,Rref)
    rec.npz(cid+"/applied_edit_and_fit_checks",fitted_R=fit["R"],
            fixed_violation=np.asarray(cfg["guard_violation"]),**diagnosis)
    baselines={name:rec.forward(cid+"/baseline/"+name,layers,value,head,True)
               for name,value in inputs.items()}
    path_metrics=[]
    for path_index,scale in enumerate(cfg["path_scales"]):
        path_prefix=cid+f"/path_{path_index:02d}"
        edited=rec.core.apply_first_layer_edit(layers,R,scale)
        edited_arrays=parameter_arrays(edited,head)
        rec.npz(path_prefix+"/parameters",scale=scale,**edited_arrays)
        for key,value in initial_parameters.items():
            expected=value-scale*R if key=="layer_0_D" else value
            rec.close(path_prefix+"/parameter_"+key,edited_arrays[key],expected,
                       cfg["tolerances"]["algebra_atol"],cfg["tolerances"]["algebra_rtol"])
        edited_identity_before=array_identities(edited_arrays)
        for name,value in inputs.items():
            path_name=path_prefix+"/"+name
            state=rec.forward(path_name,edited,value,head,False)
            rec.counts["prediction_calls"]+=1
            predictions=rec.timed("prediction_compute",rec.core.predicted_call_changes,
                                  guard["propagation"],R,value,scale)
            rec.npz(path_name+"_predictions",**{f"layer_{j}":p for j,p in enumerate(predictions)})
            if state is None or baselines[name] is None:
                rec.check(path_name+"_has_baseline_and_path",False)
                continue
            delta=rec.timed("algebra_checks",check_path,rec,cfg,case,path_name,value,
                            baselines[name],state,R,scale,predictions)
            rec.npz(path_name+"_deltas",**delta)
            path_metrics.append({"input_set":name,"path_scale":scale,
                "max_call_change_by_layer":[maxabs(delta[f"delta_layer_{j}_log_call"]) for j in range(3)],
                "max_risk_change_by_layer":[maxabs(delta[f"delta_layer_{j}_risk_logit"]) for j in range(3)],
                "max_q_change_by_layer":[maxabs(delta[f"delta_layer_{j}_log_z"]) for j in range(3)],
                "max_call_prediction_error_by_layer":[maxabs(delta[f"call_prediction_error_layer_{j}"]) for j in range(3)],
                "max_old_head_change":maxabs(delta["old_head_change"])})
        edited_identity_after=array_identities(parameter_arrays(edited,head))
        rec.json(path_prefix+"/parameter_identity",{"before":edited_identity_before,"after":edited_identity_after})
        rec.check(path_prefix+"/forward_did_not_mutate_parameters",edited_identity_before==edited_identity_after)
    after_identity=array_identities(parameter_arrays(layers,head))
    rec.json(cid+"/parameter_identity_after",after_identity)
    rec.check(cid+"/original_network_and_head_unchanged",before_identity==after_identity)
    rec.counts["completed_cases"]+=1
    checks=rec.checks[check_start:];failed=[item for item in checks if not item["passed"]]
    summary={"case":case,"passed":not failed,"checks_total":len(checks),"checks_failed":len(failed),
        "failed_checks":failed,"checks":checks,"path_metrics":path_metrics,
        "guard_rank":int(fit["guard_retained_rank"]),"left_nullity":int(fit["left_nullity"]),
        "fitted_R_norm_fro":float(np.linalg.norm(fit["R"])),"applied_R_norm_fro":float(np.linalg.norm(R)),
        "fitted_target_objective":fit["objective"],"left_target_constant":float(diagnosis["left_target_constant"]),
        "applied_guard_residual_max":maxabs(diagnosis["applied_guard_residual"]),
        "applied_Q_residual_max":maxabs(diagnosis["applied_Q_residual"]),
        "counts":{key:rec.counts[key]-counts_before[key] for key in rec.counts},
        "wall_before_case_summary_seconds":time.perf_counter()-case_started,
        "interpretation":case.get("interpretation","Finite matrix-edit qualification only.")}
    rec.json(cid+"/summary",summary)
    return {key:summary[key] for key in ("case","passed","checks_total","checks_failed",
             "guard_rank","left_nullity","fitted_R_norm_fro","applied_R_norm_fro",
             "applied_guard_residual_max","applied_Q_residual_max","interpretation")}

def run(output,manifest_sha256,source_commit):
    output=output.resolve();output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter();rec=Records(output)
    source_before=None;source_after=None;cfg=None;failures=[];case_summaries=[]
    rec.json("started",{"schema":"hcsn.multilayer-finite-edit.execution.v1",
        "source_commit":source_commit,"manifest_sha256":manifest_sha256,
        "python":platform.python_version(),"numpy":np.__version__,
        "thread_environment":{name:os.environ.get(name) for name in
            ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")},
        "training_runs":0,"heldout_loaded":False,"previous_qualification_replay":False})
    try:
        source_before=verify_sources(manifest_sha256)
        rec.json("source_identity_before",source_before)
        cfg=json.loads((ROOT/"protocol.json").read_text())
        if identity(ROOT/"log_chart.py")["sha256"]!=cfg["library_sha256"]:
            raise ValueError("Protocol library hash differs")
        names=[item["id"] for item in cfg["cases"]]
        if (len(names)!=4 or len(set(names))!=4
            or not all(re.fullmatch("[a-z0-9_]+",name) for name in names)):
            raise ValueError("Exactly four distinct lowercase case identifiers are required")
        if len(cfg["network_layers"])!=3 or cfg["path_scales"]!=[0,.25,.5,.75,1]:
            raise ValueError("Fixed layer/path panel differs")
        if cfg["ridge"]!=.25 or cfg["ridge_reference_factor"]!={"numerator":8,"denominator":9}:
            raise ValueError("This qualification covers only the fixed positive primal ridge panel")
        rec.core=load_core()
        if rec.core.PINV_RCOND!=cfg["pinv_rcond"]:
            raise ValueError("Declared SVD cutoff differs")
        for case in cfg["cases"]:
            try:
                case_summaries.append(run_case(rec,cfg,case))
            except Exception as error:
                failure={"case_id":case["id"],"exception_type":type(error).__name__,
                         "reason":str(error),"traceback":traceback.format_exc()}
                failures.append(failure);rec.json(case["id"]+"/run_failure",failure)
                rec.check(case["id"]+"/completed_without_exception",False,**failure)
                case_summaries.append({"case":case,"passed":False,"incomplete":True,"failure":failure})
    except Exception as error:
        failure={"exception_type":type(error).__name__,"reason":str(error),"traceback":traceback.format_exc()}
        failures.append(failure);rec.json("run_failure",failure)
        rec.check("preflight_and_panel_completed_without_exception",False,**failure)
    try:
        source_after=verify_sources(manifest_sha256)
        rec.json("source_identity_after",source_after)
        rec.check("all_frozen_sources_unchanged",source_before==source_after)
    except Exception as error:
        rec.check("source_recheck_completed",False,exception_type=type(error).__name__,reason=str(error))
    expected_counts={"guard_constructions":4,"ridge_solves":4,"baseline_forward_calls":12,
                     "path_forward_calls":60,"prediction_calls":60,"completed_cases":4}
    for name,expected in expected_counts.items():
        rec.check("expected_count_"+name,rec.counts[name]==expected,
                  observed=rec.counts[name],expected=expected)
    failed=[item for item in rec.checks if not item["passed"]]
    rec.json("artifact_manifest",{"schema":"hcsn.multilayer-finite-edit.artifacts.v1",
        "files":list(rec.files),"scope":"All immutable artifacts written before this manifest; the final summary identifies this manifest."})
    artifact_manifest=rec.files[-1]
    elapsed=time.perf_counter()-started
    report={"schema":"hcsn.multilayer-finite-edit.results.v1","passed":not failed and not failures,
        "source_commit":source_commit,"manifest_sha256":manifest_sha256,
        "source_identity_before":source_before,"source_identity_after":source_after,
        "checks_total":len(rec.checks),"checks_failed":len(failed),"failed_checks":failed,
        "checks":rec.checks,"case_summaries":case_summaries,"exceptions":failures,
        "counts":dict(rec.counts),"artifact_manifest":artifact_manifest,
        "phase_seconds_before_summary":dict(rec.seconds),"wall_before_summary_seconds":elapsed,
        "unclassified_before_summary_seconds":elapsed-sum(rec.seconds.values()),
        "cost_accounting":"Phase accumulators do not overlap. Guard/SVD/ridge, actual network forwards, predictions, checks and immutable artifact I/O are counted. Snapshots precede summary persistence; stdout includes it. Process import/startup is outside this in-process wall clock.",
        "scope":"Fixed three-layer finite edits of D0 only. This panel checks positive primal ridge at gamma=0.25, well-separated guard ranks, preset inputs and t in {0,.25,.5,.75,1}.",
        "not_qualified":["ridge=0 input TSVD","dual ridge branch","near-cutoff guard geometry",
            "training or generalization","relative speed","all spike/renewal statistics",
            "raw nonlinear head protection","simultaneous edits of several layers"],
        "training_runs":0,"heldout_loaded":False,"previous_qualification_replays":0}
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
    if not re.fullmatch("[0-9a-f]{64}",args.manifest_sha256): parser.error("Expected full manifest SHA256")
    if not re.fullmatch("[0-9a-f]{40}",args.source_commit): parser.error("Expected published source commit")
    raise SystemExit(run(args.output,args.manifest_sha256,args.source_commit))
