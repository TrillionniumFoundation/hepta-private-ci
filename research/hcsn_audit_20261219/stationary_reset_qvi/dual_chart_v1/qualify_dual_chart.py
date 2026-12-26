"""Frozen dual-chart qualification. Writes all original arrays before summaries."""
import argparse
import hashlib
import json
import platform
import time
import sys
import traceback
from pathlib import Path
import numpy as np
import scipy
from dual_chart import forward,inverse,realize_stationary_parameters,ChartDomainError
import stationary_reset_qvi as qvi

ROOT=Path(__file__).resolve().parent

def digest(path):
    data=path.read_bytes()
    return {"file":path.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def dump(path,value):
    with path.open("x",encoding="utf-8") as stream:
        json.dump(value,stream,indent=2,ensure_ascii=False,allow_nan=False)
        stream.write("\n")

def run(output,expected):
    manifest_path=ROOT/"SOURCE_FREEZE.json"
    if hashlib.sha256(manifest_path.read_bytes()).hexdigest()!=expected:
        raise ValueError("Manifest identity differs")
    manifest=json.loads(manifest_path.read_text())
    before=[digest(ROOT/x["file"]) for x in manifest["files"]]
    if before!=manifest["files"]:
        raise ValueError("Frozen source identity differs")
    cfg=json.loads((ROOT/"protocol.json").read_text())
    output.mkdir(exist_ok=False,parents=True)
    started=time.perf_counter()
    dump(output/"started.json",{"manifest_sha256":expected,"python":platform.python_version(),
         "numpy":np.__version__,"scipy":scipy.__version__,"new_scientific_run":True})
    z,lam=np.meshgrid(cfg["z_grid"],cfg["decay_grid"],indexing="ij")
    z=z.ravel();lam=lam.ravel();s=z/lam
    coordinates=np.stack((np.log(s),np.log(lam)),axis=-1)
    base=forward(coordinates)
    np.savez_compressed(output/"base.npz",**base)
    back=inverse(base["channels"])
    np.savez_compressed(output/"inverse.npz",**back)
    checks=[]
    def check(name,passed,**details):
        checks.append({"check":name,"passed":bool(passed),**details})
    def close(name,actual,reference,atol,rtol=0):
        actual,reference=np.asarray(actual),np.asarray(reference)
        valid=actual.shape==reference.shape and np.isfinite(actual).all() and np.isfinite(reference).all()
        error=abs(actual-reference) if valid else np.array([np.inf])
        bound=atol+rtol*abs(reference)
        check(name,valid and np.all(error<=bound),
              max_absolute_error=float(np.max(error)),
              max_error_fraction=float(np.max(error/bound)) if valid else None)
    tol=cfg["tolerances"]
    close("coordinates_roundtrip",back["log_coordinates"],coordinates,tol["roundtrip_atol"],tol["roundtrip_rtol"])
    close("channels_roundtrip",back["replayed_channels"],base["channels"],tol["roundtrip_atol"],tol["roundtrip_rtol"])
    identity=back["jacobian"]@base["jacobian"]
    close("inverse_jacobian_product",identity,np.broadcast_to(np.eye(2),identity.shape),tol["jacobian_inverse_atol"])
    determinants=np.linalg.det(base["jacobian"])
    close("forward_determinant_identity",determinants,base["determinant"],1e-13,1e-10)
    check("strict_active_full_rank",np.all(determinants<0))
    check("relu_uniform_error_bound",np.all((s-base["channels"][:,0]>=-1e-12)&(s-base["channels"][:,0]<=1/lam+1e-12)))
    forward_checks=inverse_checks=0
    for mode,relative_steps in (("forward",cfg["forward_relative_steps"]),("inverse",cfg["inverse_slack_steps"])):
        source=coordinates if mode=="forward" else base["channels"]
        analytic=base["jacobian"] if mode=="forward" else back["jacobian"]
        function=forward if mode=="forward" else inverse
        key="channels" if mode=="forward" else "log_coordinates"
        for column in range(2):
            scale=(np.maximum(1,abs(source[:,column])) if mode=="forward"
                   else source[:,0] if column==0 else np.minimum(source[:,1],1-source[:,1]))
            for j,relative in enumerate(relative_steps):
                step=relative*scale
                plus=source.copy();minus=source.copy()
                plus[:,column]+=step;minus[:,column]-=step
                plus_out=function(plus)[key];minus_out=function(minus)[key]
                numerical=(plus_out-minus_out)/(2*step[:,None])
                reference=analytic[:,:,column]
                np.savez_compressed(output/f"{mode}_column_{column}_step_{j}.npz",
                    source=source,plus_input=plus,minus_input=minus,plus_output=plus_out,
                    minus_output=minus_out,step=step,numerical=numerical,analytic=reference)
                for i in range(len(z)):
                    close(f"{mode}_fd_point_{i}_column_{column}_step_{j}",
                          numerical[i],reference[i],tol[mode+"_fd_atol"],tol[mode+"_fd_rtol"])
                    if mode=="forward":forward_checks+=1
                    else:inverse_checks+=1
    physical=[]
    for i in range(len(z)):
        p=realize_stationary_parameters(float(s[i]),float(lam[i]),**cfg["physical_realization"])
        solved=qvi.boundary(p)
        evaluated=qvi.evaluate([cfg["physical_realization"]["state"]],solved)
        actual=np.array([evaluated["surplus"][0],evaluated["smooth_risk"][0]])
        physical.append({"point":i,"parameters":p,"boundary":solved["boundary"],
                         "decay_rate":solved["lambda"],"reset_gap":solved["reset_gap"],
                         "channels":actual.tolist(),"root_residual":solved["root_residual"]})
        dump(output/f"stationary_physical_point_{i:02d}.json",physical[-1])
        close(f"stationary_physical_channels_{i}",actual,base["channels"][i],tol["physical_atol"],tol["physical_rtol"])
        close(f"stationary_physical_boundary_{i}",solved["boundary"],cfg["physical_realization"]["state"]-s[i],tol["physical_atol"],tol["physical_rtol"])
        close(f"stationary_physical_decay_{i}",solved["lambda"],lam[i],tol["physical_atol"],tol["physical_rtol"])
        close(f"stationary_positive_reset_gap_{i}",solved["reset_gap"],cfg["physical_realization"]["reset_gap"],tol["physical_atol"],tol["physical_rtol"])
    dump(output/"stationary_physical_realizations.json",physical)
    controls=[]
    for item in cfg["controls"]:
        function=forward if item["mode"]=="forward" else inverse
        try:
            function(np.asarray(item["value"],dtype=float))
            row={"id":item["id"],"passed":False,"reason":"Unexpected acceptance"}
        except ChartDomainError as e:
            row={"id":item["id"],"passed":True,"reason":str(e)}
        controls.append(row);check("control_"+row["id"],row["passed"],reason=row["reason"])
    dump(output/"domain_controls.json",controls)
    linear=cfg["fixed_linear_example"]
    X=np.asarray(linear["X"],dtype=float);Q=np.asarray(linear["Q"],dtype=float)
    P=np.eye(X.shape[0])-Q@Q.T;S=P@X;K=np.linalg.pinv(S)
    reachability=[]
    for label,R in (("feasible",np.asarray(linear["feasible_delta"],dtype=float)@X),
                    ("infeasible",np.asarray(linear["infeasible_residual"],dtype=float))):
        target=forward(R.T)["channels"]
        recovered=inverse(target)["log_coordinates"].T
        delta=recovered@K
        replay=delta@X
        residual=float(np.max(abs(replay-recovered)))
        protection=float(np.max(abs(delta@Q)))
        reachable=residual<=tol["linear_reachability_atol"] and protection<=tol["linear_reachability_atol"]
        np.savez_compressed(output/f"linear_{label}.npz",X=X,Q=Q,P=P,S=S,K=K,R=R,
            targets=target,recovered=recovered,delta=delta,replay=replay)
        check("linear_"+label+"_reachability",reachable==(label=="feasible"),
              maximum_residual=residual,maximum_protected_change=protection)
        reachability.append({"label":label,"reachable":reachable,"maximum_residual":residual,
                             "maximum_protected_change":protection})
    after=[digest(ROOT/x["file"]) for x in manifest["files"]]
    check("source_unchanged",before==after)
    report={"schema":"hcsn.qvi-dual-chart.results.v1","passed":all(c["passed"] for c in checks),
        "chart_points":len(z),"forward_fd_checks":forward_checks,"inverse_fd_checks":inverse_checks,
        "checks":checks,"check_count":len(checks),"failed_checks":[c for c in checks if not c["passed"]],
        "physical_realizations":physical,"domain_controls":controls,"linear_reachability":reachability,
        "files_before_summary":[digest(p) for p in sorted(output.iterdir()) if p.is_file()],
        "elapsed_before_summary_seconds":time.perf_counter()-started,
        "training_performed":False,"scientific_source_files":before}
    dump(output/"summary.json",report)
    return {"passed":report["passed"],"chart_points":len(z),"forward_fd_checks":forward_checks,
            "inverse_fd_checks":inverse_checks,"check_count":len(checks),"failed_checks":report["failed_checks"],
            "linear_reachability":reachability,"elapsed_after_summary_seconds":time.perf_counter()-started}

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--manifest-sha256",required=True);args=ap.parse_args()
    if args.output.exists():
        ap.error("Output already exists; refusing to modify prior evidence")
    try:
        result=run(args.output,args.manifest_sha256)
    except Exception as exc:
        failure={"schema":"hcsn.qvi-dual-chart.failure.v1",
                 "type":type(exc).__name__,"message":str(exc),
                 "traceback":traceback.format_exc(),
                 "expected_manifest_sha256":args.manifest_sha256,
                 "started_record_present":(args.output/"started.json").exists()}
        try:
            args.output.mkdir(parents=True,exist_ok=True)
            dump(args.output/"failure.json",failure)
        except Exception as persistence_error:
            print("Could not persist failure.json: "+repr(persistence_error),file=sys.stderr)
        sys.stderr.write(failure["traceback"])
        raise SystemExit(1)
    print(json.dumps(result,ensure_ascii=False,allow_nan=False))
    raise SystemExit(0 if result["passed"] else 1)

