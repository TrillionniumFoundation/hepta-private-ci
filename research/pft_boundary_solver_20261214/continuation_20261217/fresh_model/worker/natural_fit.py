"""Training and calibration only. This entry never loads a final-test split."""
import json
import pathlib
import time
import traceback
import numpy as np
from natural_protocol import PROFILE,PROTOCOL_GIT_BLOB,RHOS,BETAS,SEED
from natural_runtime import (sha,array_sha,create_json,save_npz,verify_sources,input_manifest,
 load_split,set_threads,load_model,Observer,ParentIdentity,readout,logsumexp,measures,common_parser)
from natural_objectives import statistics,system,direct,pcg,ridge_value_gradient,CrossEntropy

def acquire_training(observer,split,classes):
    labels=split["labels"]
    chunks={key:[] for key in ("hidden","class_logits","rest_logsumexp","maximum_logits","own_logits","parent_nll")}
    gradient=None
    for start,h,z32 in observer.batches(split["contexts"],"training_adaptation"):
        z=z32.astype(np.float64)
        y=labels[start:start+len(h)]
        columns=np.searchsorted(classes,y)
        lse=logsumexp(z)
        complement=np.ones(z.shape[1],dtype=bool); complement[classes]=False
        if not complement.any():
            raise ValueError("empty non-writable vocabulary complement")
        target=z[:,classes]
        probabilities=np.exp(target-lse[:,None])
        probabilities[np.arange(len(h)),columns]-=1
        contribution=h.astype(np.float64).T@probabilities/len(labels)
        gradient=contribution if gradient is None else gradient+contribution
        values={"hidden":h,"class_logits":target,"rest_logsumexp":logsumexp(z[:,complement]),
          "maximum_logits":z.max(axis=1),"own_logits":z[np.arange(len(h)),y],
          "parent_nll":lse-z[np.arange(len(h)),y]}
        for key,value in values.items():
            chunks[key].append(value)
    result={key:np.concatenate(value) for key,value in chunks.items()}
    result["parent_gradient"]=gradient
    return result

def diagnostics(stats,ce,delta,rho,beta):
    jd,gd,regularizer=ridge_value_gradient(stats,delta,rho,beta)
    jb,gb,_=ce.evaluate(delta,rho,beta)
    nd=float(np.linalg.norm(gd)); nb=float(np.linalg.norm(gb))
    return {"JD":jd,"JB":jb,"gradient_D_frobenius":nd,"gradient_B_frobenius":nb,
       "D_suboptimality_bound":nd*nd/(2*regularizer),
       "B_suboptimality_bound":nb*nb/(2*regularizer),"lambda":regularizer,
       "norm":"Frobenius","floating_diagnostic_not_interval_certificate":True}

def eligible(record,parent_cal):
    adaptation=record["calibration"]["adaptation"]
    protection=record["calibration"]["protection"]
    return bool(record["fit"]["converged"] and
       adaptation["nll"]<=parent_cal["adaptation"]["nll"]-1e-4 and
       protection["mean_kl_parent_to_candidate"]<=0.01 and
       protection["nll_increase"]<=0.01 and protection["top1_changes"]<=1)

def run(args):
    started=time.perf_counter()
    set_threads()
    sources=verify_sources(args.source_manifest)
    inputs=input_manifest(args.inputs,args.input_manifest_sha256)
    out=pathlib.Path(args.out); out.mkdir(parents=True,exist_ok=False)
    loaded={}
    for name in ("adaptation_train","protection_train","adaptation_calibration","protection_calibration"):
        loaded[name]=load_split(args.inputs,inputs,name)
    model,model_meta=load_model(args)
    observer=Observer(model)
    classes=np.unique(loaded["adaptation_train"]["labels"])
    identity=ParentIdentity(model,classes)
    feature_started=time.perf_counter()
    observations=acquire_training(observer,loaded["adaptation_train"],classes)
    protected=np.concatenate([h for _,h,_ in observer.batches(loaded["protection_train"]["contexts"],"training_protection")])
    calibration={}
    parent_cal={}
    for role in ("adaptation","protection"):
        h,z=observer.collect(loaded[role+"_calibration"]["contexts"],"calibration_"+role)
        calibration[role]={"hidden":h,"logits":z,"labels":loaded[role+"_calibration"]["labels"]}
        parent_cal[role],_=measures(z,calibration[role]["labels"])
    common_feature_seconds=time.perf_counter()-feature_started
    serialization_started=time.perf_counter()
    observation_sha=save_npz(out/"TRAINING_OBSERVATIONS.npz",**observations,protected_hidden=protected,
      classes=classes,labels=loaded["adaptation_train"]["labels"])
    calibration_sha=save_npz(out/"CALIBRATION_OBSERVATIONS.npz",
      adaptation_hidden=calibration["adaptation"]["hidden"],adaptation_logits=calibration["adaptation"]["logits"],
      protection_hidden=calibration["protection"]["hidden"],protection_logits=calibration["protection"]["logits"])
    shared_serialization_seconds=time.perf_counter()-serialization_started
    stats_started=time.perf_counter()
    stats=statistics(observations["hidden"],protected,loaded["adaptation_train"]["labels"],
                     observations["maximum_logits"],observations["own_logits"])
    ce=CrossEntropy(stats,observations["class_logits"],observations["rest_logsumexp"])
    parent_oracle=ce.verify_parent(observations["parent_nll"],observations["parent_gradient"])
    common_statistics_seconds=time.perf_counter()-stats_started
    create_json(out/"PREFIT_OBSERVATIONS.json",{"sources":sources,"model":model_meta,
       "input_manifest_sha256":args.input_manifest_sha256,"observer_counts":observer.counts,
       "training_observations_sha256":observation_sha,"calibration_observations_sha256":calibration_sha,
       "writable_classes":classes.tolist(),"parent_calibration":parent_cal,"zero_update_oracle":parent_oracle,
       "no_final_test_loaded":True,"common_feature_seconds":common_feature_seconds,
       "common_statistics_seconds":common_statistics_seconds})
    schedule=[(method,rho,beta) for rho in RHOS for beta in BETAS for method in ("D","B")]
    np.random.default_rng(SEED).shuffle(schedule)
    records=[]
    method_costs={"D":0.0,"B":0.0}

    for ordinal,(method,rho,beta) in enumerate(schedule):
        key=method+"_rho"+format(rho,".0e")+"_beta"+str(beta)
        candidate_started=time.perf_counter()
        record={"id":key,"method":method,"rho":rho,"beta":beta,"eligible":False,
                "fit":{"converged":False}}
        try:
            fit_started=time.perf_counter()
            if method=="D":
                a,r,regularizer=system(stats,rho,beta)
                delta,fit_report=direct(a,r)
            else:
                delta,fit_report=ce.fit(rho,beta)
            record["fit_seconds"]=time.perf_counter()-fit_started
            record["fit"]=fit_report
            if not np.isfinite(delta).all():
                record["nonfinite_fit_report"]=repr(fit_report)
                raise ValueError("nonfinite candidate update")
            record["postfit_objective_evaluations"]=0
            check_started=time.perf_counter()
            record["postfit_objective_evaluations"]+=1
            record["ideal_diagnostics"]=diagnostics(stats,ce,delta,rho,beta)
            record["diagnostic_seconds"]=time.perf_counter()-check_started
            with identity.install(delta) as (installed,installation):
                record["installation"]=installation
                check_started=time.perf_counter()
                record["postfit_objective_evaluations"]+=1
                record["installed_diagnostics"]=diagnostics(stats,ce,installed,rho,beta)
                record["diagnostic_seconds"]+=time.perf_counter()-check_started
                record["calibration"]={}
                calibration_started=time.perf_counter()
                for role in ("adaptation","protection"):
                    data=calibration[role]
                    logits,seconds=readout(model,data["hidden"])
                    result,_=measures(logits,data["labels"],
                       data["logits"] if role=="protection" else None)
                    result["actual_head_seconds"]=seconds
                    record["calibration"][role]=result
                record["calibration_seconds"]=time.perf_counter()-calibration_started
                record["eligible"]=eligible(record,parent_cal)
            if method=="B":
                record["total_B_candidate_objective_evaluations"]=fit_report["global_fit_evaluations"]+record["postfit_objective_evaluations"]
                if record["total_B_candidate_objective_evaluations"]>10000:
                    raise ValueError("total candidate CE budget exceeded")
            artifact=out/(key+".npz")
            record["artifact"]={"file":artifact.name,"sha256":save_npz(artifact,
              delta=delta,installed_delta=installed,classes=classes)}
        except (RuntimeError,ValueError,np.linalg.LinAlgError) as error:
            record["failure"]=type(error).__name__+": "+str(error)
            record["traceback"]=traceback.format_exc()
            record["eligible"]=False
            record["fit"]["converged"]=False
            identity.check_parent()
        record.setdefault("fit_seconds",time.perf_counter()-fit_started)
        if method=="B" and "global_fit_evaluations" in record["fit"]:
            record["total_B_candidate_objective_evaluations"]=record["fit"]["global_fit_evaluations"]+record.get("postfit_objective_evaluations",0)
        record["candidate_total_seconds"]=time.perf_counter()-candidate_started
        method_costs[method]+=record["candidate_total_seconds"]
        create_json(out/(key+".json"),record)
        record["report_sha256"]=sha(out/(key+".json"))
        records.append(record)
        print(json.dumps({"candidate_complete":ordinal+1,"planned_candidates":18,
           "id":key,"converged":record["fit"]["converged"],"eligible":record["eligible"],
           "seconds":record["candidate_total_seconds"]}),flush=True)

    chosen={}
    for method in ("D","B"):
        candidates=[r for r in records if r["method"]==method and r["eligible"]]
        candidates.sort(key=lambda r:(r["calibration"]["adaptation"]["nll"],
          r["installation"]["installed_delta_frobenius"],-r["rho"],-r["beta"]))
        chosen[method]=candidates[0]["id"] if candidates else "parent"
    cross=[]
    for rho in RHOS:
        for beta in BETAS:
            pair={r["method"]:r for r in records if r["rho"]==rho and r["beta"]==beta and "artifact" in r}
            if set(pair)!={"D","B"}:
                cross.append({"rho":rho,"beta":beta,"available":False})
                continue
            for mode in ("ideal","installed"):
                d=pair["D"][mode+"_diagnostics"]; b=pair["B"][mode+"_diagnostics"]
                gap_d=d["JD"]-b["JD"]-d["D_suboptimality_bound"]
                gap_b=b["JB"]-d["JB"]-b["B_suboptimality_bound"]
                tolerance=1e-10*max(1.0,abs(d["JD"]),abs(b["JD"]),abs(d["JB"]),abs(b["JB"]))
                cross.append({"rho":rho,"beta":beta,"mode":mode,"available":True,
                  "JD_D":d["JD"],"JD_B":b["JD"],"JB_D":d["JB"],"JB_B":b["JB"],
                  "D_bound":d["D_suboptimality_bound"],"B_bound":b["B_suboptimality_bound"],
                  "D_cross_bound_residual":gap_d,"B_cross_bound_residual":gap_b,
                  "floating_comparison_tolerance":tolerance,
                  "cross_bounds_pass":bool(gap_d<=tolerance and gap_b<=tolerance),
                  "not_interval_certificate":True})
    diagnostic_started=time.perf_counter()
    selected_d=next((r for r in records if r["id"]==chosen["D"]),None)
    rho,beta=(selected_d["rho"],selected_d["beta"]) if selected_d else (1e-3,16)
    formation_started=time.perf_counter()
    a,r,regularizer=system(stats,rho,beta)
    formation_seconds=time.perf_counter()-formation_started
    rng=np.random.default_rng(SEED)
    timings=[]
    for repetition in range(15):
        order=list(rng.permutation(("D","C")))
        row={"repetition":repetition,"order":order}
        for method in order:
            tick=time.perf_counter()
            if method=="D":
                d_delta,d_report=direct(a,r)
                report=d_report
            else:
                c_delta,c_report=pcg(a,r)
                report=c_report
            row[method]={"seconds":time.perf_counter()-tick,"converged":report["converged"],
                         "relative_gradient":report["relative_gradient"]}
        timings.append(row)

    diagnostic_calibration={}
    diagnostic_updates={}
    for method,delta in (("D_diag",d_delta),("C",c_delta)):
        with identity.install(delta) as (installed,installation):
            diagnostic_updates[method]=installed.copy()
            values={}
            for role in ("adaptation","protection"):
                data=calibration[role]
                z,_=readout(model,data["hidden"])
                values[role]={"top1":np.argmax(z,axis=1),"logits":z}
            diagnostic_calibration[method]=values
            if method=="C":
                c_installation=installation
    control={"rho":rho,"beta":beta,"D_selected_parent":chosen["D"]=="parent",
       "comparison_reference":"same-hyperparameter D_diag","lambda":regularizer,
       "matrix_formation_seconds":formation_seconds,"matrix_sha256":array_sha(a),
       "rhs_sha256":array_sha(r),"condition_number_2":float(np.linalg.cond(a)),
       "direct":d_report,"cg":c_report,"paired_timings":timings,
       "all_paired_solves_converged":all(row[m]["converged"] for row in timings for m in ("D","C")),
       "direct_median_seconds":float(np.median([row["D"]["seconds"] for row in timings])),
       "cg_median_seconds":float(np.median([row["C"]["seconds"] for row in timings])),
       "fp64_delta_frobenius_difference":float(np.linalg.norm(c_delta-d_delta)),
       "installed_delta_frobenius_difference":float(np.linalg.norm(diagnostic_updates["C"]-diagnostic_updates["D_diag"])),
       "calibration_prediction_comparison":{},"installation":c_installation}
    for role in ("adaptation","protection"):
        d=diagnostic_calibration["D_diag"][role]; c=diagnostic_calibration["C"][role]
        control["calibration_prediction_comparison"][role]={
           "top1_changes":int(np.sum(d["top1"]!=c["top1"])),
           "maximum_abs_logit_difference":float(np.max(np.abs(d["logits"].astype(np.float64)-c["logits"])))}
    control["artifact"]={"file":"C_diagnostic.npz","sha256":save_npz(out/"C_diagnostic.npz",
      delta=c_delta,installed_delta=diagnostic_updates["C"],classes=classes,reference_D_delta=d_delta)}
    control["total_control_seconds"]=time.perf_counter()-diagnostic_started
    create_json(out/"NUMERICAL_CONTROL.json",control)
    create_json(out/"CROSS_OBJECTIVE_CHECKS.json",cross)
    all_b_converged=all(r["fit"]["converged"] for r in records if r["method"]=="B")
    all_d_converged=all(r["fit"]["converged"] for r in records if r["method"]=="D")
    selection={"profile":PROFILE,"protocol_blob":PROTOCOL_GIT_BLOB,"sources":sources,
       "input_manifest_sha256":args.input_manifest_sha256,"model":model_meta,
       "classes":classes.tolist(),"chosen":chosen,"records":records,"parent_calibration":parent_cal,
       "control":control,"all_cross_bounds_pass":len(cross)==18 and all(row.get("cross_bounds_pass",False) for row in cross),
       "search_cost_scope":"Search plus shared features excludes environment/preparation, model load, final evaluation, and numerical-control timings; these are reported separately.",
       "all_nine_B_converged":all_b_converged,"all_nine_D_converged":all_d_converged,
       "common_feature_seconds":common_feature_seconds,"common_statistics_seconds":common_statistics_seconds,
       "shared_observation_serialization_seconds":shared_serialization_seconds,
       "method_search_seconds":method_costs,
       "method_total_with_shared_features_seconds":{m:v+common_feature_seconds+common_statistics_seconds+shared_serialization_seconds for m,v in method_costs.items()},
       "observer_counts":observer.counts,"training_observations_sha256":observation_sha,
       "calibration_observations_sha256":calibration_sha,
       "cross_checks_sha256":sha(out/"CROSS_OBJECTIVE_CHECKS.json"),
       "control_report_sha256":sha(out/"NUMERICAL_CONTROL.json"),
       "total_fit_worker_seconds":time.perf_counter()-started,"no_final_test_loaded":True,
       "created_before_any_final_test_acquisition":True}
    identity.check_parent()
    if verify_sources(args.source_manifest)!=sources:
        raise ValueError("sources changed during fitting")
    create_json(out/"SELECTION_FROZEN.json",selection)
    print(json.dumps({"selection_frozen_sha256":sha(out/"SELECTION_FROZEN.json"),
      "chosen":chosen,"all_nine_B_converged":all_b_converged,"no_final_test_loaded":True}),flush=True)

if __name__=="__main__":
    run(common_parser(__doc__).parse_args())
