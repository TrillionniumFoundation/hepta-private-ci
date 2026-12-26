"""Independent saved-array algebra; no original imports, Lambert W or root solve."""
import argparse
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np
CHECKS=[]

def digest(path):
    data=path.read_bytes()
    return {"file":path.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def check(name,passed,**details):
    CHECKS.append({"check":name,"passed":bool(passed),**details})

def close(name,actual,expected,atol=2e-12,rtol=2e-12):
    actual,expected=np.asarray(actual),np.asarray(expected)
    valid=actual.shape==expected.shape and np.isfinite(actual).all() and np.isfinite(expected).all()
    error=np.abs(actual-expected) if valid else None
    allowance=atol+rtol*np.abs(expected)
    check(name,valid and np.all(error<=allowance),
          maximum_absolute_error=float(np.max(error)) if valid and error.size else 0.,
          maximum_allowance_fraction=float(np.max(error/allowance)) if valid and error.size else None)

def arrays(path):
    with np.load(path,allow_pickle=False) as data:
        return {key:data[key].copy() for key in data.files}

def kernel(value):
    with localcontext() as context:
        context.prec=60
        z=Decimal.from_float(float(value));e=(-z).exp()
        return float(z+e-1),float(1-(1+z)*e),float(e)

def algebra(coordinates):
    coordinates=np.asarray(coordinates,dtype=float)
    s=np.exp(coordinates[...,0]);lam=np.exp(coordinates[...,1]);z=s*lam
    evaluated=np.asarray([kernel(value) for value in z.ravel()])
    f,tail,e=(evaluated[:,i].reshape(z.shape) for i in range(3))
    call=f/lam;put=(1+z)*e
    physical=np.empty(z.shape+(2,2))
    physical[...,0,0]=1-e;physical[...,0,1]=tail/(lam*lam)
    physical[...,1,0]=-lam*z*e;physical[...,1,1]=-s*z*e
    jacobian=physical*np.stack((s,lam),axis=-1)[...,None,:]
    determinant=-z*z*e*call
    inverse=np.empty_like(jacobian)
    inverse[...,0,0]=jacobian[...,1,1]/determinant
    inverse[...,0,1]=-jacobian[...,0,1]/determinant
    inverse[...,1,0]=-jacobian[...,1,0]/determinant
    inverse[...,1,1]=jacobian[...,0,0]/determinant
    return {"margin":s,"decay_rate":lam,"z":z,"channels":np.stack((call,put),axis=-1),
            "jacobian":jacobian,"physical_jacobian":physical,"determinant":determinant,
            "inverse_jacobian":inverse}

def mathematically_invalid(spec):
    values=np.asarray(spec["value"],dtype=float)
    if values.ndim<1 or values.shape[-1]!=2 or not np.isfinite(values).all(): return True
    if spec["mode"]=="inverse":
        call,put=values[...,0],values[...,1]
        return bool(np.any(call<=0) or np.any(put<21*math.exp(-20)) or np.any(put>1.01*math.exp(-.01)))
    with np.errstate(over="ignore",under="ignore",invalid="ignore"):
        scales=np.exp(values);z=scales[...,0]*scales[...,1]
    return bool(not np.isfinite(scales).all() or not np.isfinite(z).all()
                or np.any(scales<=0) or np.any(z<.01) or np.any(z>20))

def review(root):
    results=root/"results_v1"
    protocol=json.loads((root/"protocol.json").read_text());tol=protocol["tolerances"]
    manifest=json.loads((root/"SOURCE_FREEZE.json").read_text())
    summary=json.loads((results/"summary.json").read_text())
    started=json.loads((results/"started.json").read_text())
    check("manifest_matches_started",digest(root/"SOURCE_FREEZE.json")["sha256"]==started["manifest_sha256"])
    for entry in manifest["files"]:
        check("frozen_source_"+entry["file"],digest(root/entry["file"])==entry)
    check("original_sources_match",summary["scientific_source_files"]==manifest["files"])
    for entry in summary["files_before_summary"]:
        check("original_hash_"+entry["file"],digest(results/entry["file"])==entry)
    expected={entry["file"] for entry in summary["files_before_summary"]}|{"summary.json"}
    check("complete_result_inventory",expected=={p.name for p in results.iterdir() if p.is_file()})
    check("original_270_checks",len(summary["checks"])==summary["check_count"]==270)
    check("original_checks_pass",all(row["passed"] for row in summary["checks"])
          and summary["passed"] and not summary["failed_checks"])
    check("no_original_training",summary["training_performed"] is False)
    base=arrays(results/"base.npz");back=arrays(results/"inverse.npz")
    zg,lg=np.meshgrid(protocol["z_grid"],protocol["decay_grid"],indexing="ij")
    z,lam=zg.ravel(),lg.ravel();source=np.column_stack((np.log(z/lam),np.log(lam)))
    close("predeclared_coordinates",base["log_coordinates"],source)
    check("predeclared_21_points",len(source)==summary["chart_points"]==21)
    own=algebra(source)
    for key in ("margin","decay_rate","z","channels","jacobian","determinant"):
        close("independent_forward_"+key,base[key],own[key])
    close("physical_determinant",np.linalg.det(own["physical_jacobian"]),
          -own["z"]*np.exp(-own["z"])*own["channels"][:,0])
    close("saved_determinant",np.linalg.det(base["jacobian"]),base["determinant"])
    check("strict_rank",np.all(own["determinant"]<0))
    inv=algebra(back["log_coordinates"])
    for key in ("margin","decay_rate","z"):
        close("saved_inverse_"+key,back[key],inv[key])
    close("inverse_input",back["channels"],base["channels"])
    close("inverse_coordinates",back["log_coordinates"],source,tol["roundtrip_atol"],tol["roundtrip_rtol"])
    close("inverse_replay",back["replayed_channels"],inv["channels"])
    close("inverse_replay_residual",back["replay_residual"],back["replayed_channels"]-back["channels"])
    close("inverse_jacobian",back["jacobian"],inv["inverse_jacobian"])
    close("jacobian_product",back["jacobian"]@base["jacobian"],
          np.broadcast_to(np.eye(2),base["jacobian"].shape),tol["jacobian_inverse_atol"],0)
    w=back["lambert_w_minus_one"]
    check("lower_real_branch",np.isfinite(w).all() and np.all(w < -1))
    close("Lambert_defining_equation",w*np.exp(w),-back["channels"][:,1]/math.e)
    close("Lambert_z",back["z"],-1-w)
    f=np.asarray([kernel(value)[0] for value in back["z"]])
    close("inverse_decay_algebra",back["decay_rate"],f/back["channels"][:,0])
    close("inverse_margin_algebra",back["margin"],back["z"]/back["decay_rate"])
    diff=own["margin"]-own["channels"][:,0]
    check("relu_21_active_points",np.all(diff>=-2e-12) and np.all(diff<=1/lam+2e-12))

    fd_counts={"forward":0,"inverse":0}
    original_checks={item["check"]:item for item in summary["checks"]}
    for mode in ("forward","inverse"):
        data_source=source if mode=="forward" else base["channels"]
        reference=own["jacobian"] if mode=="forward" else inv["inverse_jacobian"]
        steps=protocol["forward_relative_steps" if mode=="forward" else "inverse_slack_steps"]
        for column in range(2):
            for index,relative in enumerate(steps):
                name=f"{mode}_column_{column}_step_{index}"
                saved=arrays(results/(name+".npz"))
                scale=(np.maximum(1,np.abs(data_source[:,column])) if mode=="forward"
                       else data_source[:,0] if column==0
                       else np.minimum(data_source[:,1],1-data_source[:,1]))
                step=relative*scale;plus=data_source.copy();minus=data_source.copy()
                plus[:,column]+=step;minus[:,column]-=step
                for key,value in (("source",data_source),("step",step),
                                  ("plus_input",plus),("minus_input",minus)):
                    close(name+"_"+key,saved[key],value)
                if mode=="forward":
                    close(name+"_plus_algebra",saved["plus_output"],algebra(plus)["channels"])
                    close(name+"_minus_algebra",saved["minus_output"],algebra(minus)["channels"])
                else:
                    close(name+"_plus_inverse",algebra(saved["plus_output"])["channels"],plus,1e-12,1e-10)
                    close(name+"_minus_inverse",algebra(saved["minus_output"])["channels"],minus,1e-12,1e-10)
                numerical=(saved["plus_output"]-saved["minus_output"])/(2*step[:,None])
                close(name+"_saved_numerical",saved["numerical"],numerical)
                close(name+"_saved_analytic",saved["analytic"],reference[:,:,column])
                for point in range(len(source)):
                    original_name=f"{mode}_fd_point_{point}_column_{column}_step_{index}"
                    close(original_name+"_independent",numerical[point],reference[point,:,column],
                          tol[mode+"_fd_atol"],tol[mode+"_fd_rtol"])
                    error=float(np.max(np.abs(numerical[point]-saved["analytic"][point])))
                    close(original_name+"_original_error",original_checks[original_name]["max_absolute_error"],
                          error,2e-13,2e-12)
                    fd_counts[mode]+=1
    check("forward_fd_count",fd_counts["forward"]==summary["forward_fd_checks"]==84)
    check("inverse_fd_count",fd_counts["inverse"]==summary["inverse_fd_checks"]==84)

    physical=json.loads((results/"stationary_physical_realizations.json").read_text())
    check("physical_count",len(physical)==21)
    physical_residuals=[]
    for index,row in enumerate(physical):
        check(f"physical_{index}_individual",json.loads(
            (results/f"stationary_physical_point_{index:02d}.json").read_text())==row)
        p=row["parameters"]
        mu,sigma,rho,r,H,c,a,K=(p[key] for key in ("drift","diffusion","discount",
            "refractory","reset_level","reward_center","reward_slope","event_cost"))
        b,decay=row["boundary"],row["decay_rate"]
        state=protocol["physical_realization"]["state"];gap=H-b
        q=math.exp(-rho*r);y=decay*gap
        chi=1+decay*((1-q)*(H-c+mu/rho)+rho*K/a)
        characteristic=.5*sigma*sigma*decay*decay-mu*decay-rho
        root_residual=y+q*math.exp(-y)-chi
        vb=(a/rho)*(b-c+sigma*sigma*decay/(2*rho))
        vh=vb+a*kernel(y)[0]/(rho*decay)
        matching=vb+K-q*vh
        zs=decay*(state-b);fs,_,es=kernel(zs)
        channels=np.array([a*fs/(rho*decay),(1+zs)*es]);value=vb+channels[0]
        generator=(mu*(a/rho)*(1-es)+.5*sigma*sigma*(a/rho)*decay*es
                   -rho*value+a*(state-c))
        for name,residual in (("characteristic",characteristic),("root",root_residual),
                               ("value_matching",matching),("generator",generator)):
            close(f"physical_{index}_{name}",residual,0.,1e-10,0)
        close(f"physical_{index}_saved_root",row["root_residual"],root_residual,1e-10,0)
        for name,actual,expected in (("channels",row["channels"],channels),
                ("dual_chart",channels,base["channels"][index]),
                ("boundary",b,state-own["margin"][index]),
                ("decay",decay,lam[index]),
                ("gap",gap,protocol["physical_realization"]["reset_gap"])):
            close(f"physical_{index}_{name}",actual,expected,tol["physical_atol"],tol["physical_rtol"])
        check(f"physical_{index}_strict_continuation",state>b and H>b and -K+q*vh-value<0)
        physical_residuals.append({"point":index,"characteristic":characteristic,
            "root":root_residual,"value_matching":matching,"generator":generator})

    controls=json.loads((results/"domain_controls.json").read_text())
    check("nine_recorded_rejections",len(controls)==len(protocol["controls"])==9)
    check("controls_match_summary",controls==summary["domain_controls"])
    for specification,row in zip(protocol["controls"],controls):
        check("control_"+specification["id"],row["id"]==specification["id"]
              and row["passed"] and bool(row["reason"]) and mathematically_invalid(specification))

    linear_results=[];fixture=protocol["fixed_linear_example"]
    for label in ("feasible","infeasible"):
        saved=arrays(results/f"linear_{label}.npz")
        X,Q=np.asarray(fixture["X"]),np.asarray(fixture["Q"])
        P=np.eye(X.shape[0])-Q@Q.T;S=P@X
        K=np.array([[0.,0.],[0.,.5],[0.,.5]])
        R=(np.asarray(fixture["feasible_delta"])@X if label=="feasible"
           else np.asarray(fixture["infeasible_residual"]))
        for key,expected in (("X",X),("Q",Q),("P",P),("S",S),("K",K),("R",R)):
            close("linear_"+label+"_"+key,saved[key],expected)
        for name,actual,expected in (("SKS",S@K@S,S),("KSK",K@S@K,K),
                ("symmetric_SK",(S@K).T,S@K),("symmetric_KS",(K@S).T,K@S),
                ("protected_K",K@Q,np.zeros((3,1)))):
            close("linear_"+label+"_"+name,actual,expected)
        close("linear_"+label+"_targets",saved["targets"],algebra(R.T)["channels"])
        close("linear_"+label+"_recovered",saved["recovered"],R,tol["roundtrip_atol"],tol["roundtrip_rtol"])
        close("linear_"+label+"_inverse_replay",algebra(saved["recovered"].T)["channels"],saved["targets"])
        delta=saved["recovered"]@K;replay=delta@X
        close("linear_"+label+"_delta",saved["delta"],delta)
        close("linear_"+label+"_replay",saved["replay"],replay)
        residual=float(np.max(np.abs(replay-saved["recovered"])))
        protection=float(np.max(np.abs(delta@Q)))
        rowspace=float(np.max(np.abs(saved["recovered"]@K@S-saved["recovered"])))
        close("linear_"+label+"_rowspace_matches_replay",residual,rowspace)
        reachable=residual<=tol["linear_reachability_atol"] and protection<=tol["linear_reachability_atol"]
        check("linear_"+label+"_expected_reachability",reachable==(label=="feasible"))
        original=next(row for row in summary["linear_reachability"] if row["label"]==label)
        close("linear_"+label+"_original_residual",original["maximum_residual"],residual)
        close("linear_"+label+"_original_protection",original["maximum_protected_change"],protection)
        check("linear_"+label+"_original_reachability",original["reachable"]==reachable)
        linear_results.append({"label":label,"reachable":reachable,"residual":residual,
            "protected_change":protection,"rowspace_residual":rowspace})
    return {"original_check_count":summary["check_count"],"fd_counts":fd_counts,
            "physical_residuals":physical_residuals,"linear_reachability":linear_results,
            "original_elapsed_before_summary_seconds":summary["elapsed_before_summary_seconds"],
            "scope":"Saved-array algebra only. Control inputs checked against domain; original functions never called."}

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--root",type=Path,required=True)
    args=parser.parse_args();root=args.root.resolve();destination=root/"independent_review_v1"
    destination.mkdir(exist_ok=True);report_path=destination/"INDEPENDENT_RAW_REVIEW.json"
    if report_path.exists(): raise RuntimeError("Review output exists; do not overwrite")
    paths=[p for p in root.iterdir() if p.is_file()]
    paths += [p for p in (root/"results_v1").iterdir() if p.is_file()]
    before={str(p.relative_to(root)):digest(p) for p in sorted(paths)}
    started=time.perf_counter();details={}
    try:
        details=review(root)
    except Exception as error:
        check("review_completed",False,exception=type(error).__name__,reason=str(error))
        import traceback
        (destination/"review_exception.txt").write_text(traceback.format_exc())
    after={str(p.relative_to(root)):digest(p) for p in sorted(paths)}
    check("every_original_source_and_result_unchanged",before==after)
    failed=[row for row in CHECKS if not row["passed"]]
    report={"schema":"hcsn.qvi-dual-chart.independent-raw-review.v1",
        "publication_commit":"c078af226ca2ad3a8a82214e63ebb6018edff6bd",
        "reviewer":digest(Path(__file__)),"passed":not failed,"checks_total":len(CHECKS),
        "checks_failed":len(failed),"failed_checks":failed,"checks":CHECKS,
        "original_files_read":before,"unchanged_original_files":len(before),
        "original_modules_imported":False,"lambert_w_calls":0,"boundary_root_solves":0,
        "training_runs":0,"scientific_qualification_reruns":0,"details":details,
        "review_wall_before_report_seconds":time.perf_counter()-started}
    with report_path.open("x",encoding="utf-8") as handle:
        json.dump(report,handle,indent=2,ensure_ascii=False,allow_nan=False);handle.write("\n")
    print(json.dumps({key:report[key] for key in ("passed","checks_total","checks_failed",
        "failed_checks","unchanged_original_files","review_wall_before_report_seconds")},ensure_ascii=False))
    return 0 if not failed else 1

if __name__=="__main__":
    raise SystemExit(main())
