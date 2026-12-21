"""Post-test, train/dev-only convergence controls. Never reads official test."""
import argparse,hashlib,json,sys,time
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
import scipy
ROOT=Path(__file__).resolve().parent
opened=[]
def audit(event,args):
    if event=="open" and isinstance(args[0],(str,bytes)):
        path=Path(args[0])
        if path.parent==ROOT:
            if path.name=="pendigits.tes" or path.name.startswith("TEST_"):
                raise PermissionError("Official-test artifacts are forbidden in this post-test control")
            opened.append(path.name)
sys.addaudithook(audit)
sys.path.insert(0,str(ROOT))
import study
OPTIONS={"gtol":1e-10,"ftol":1e-15,"maxiter":20000,"maxfun":50000,"maxls":50,"maxcor":40}
ACCEPT_GRAD=1e-8
ACCEPT_GAP=1e-9
CPU_SECONDS_PER_ARM=120.
def write(name,data):study.write(ROOT/name,data)
def prep():
    study.protocol_check()
    assert (ROOT/"FREEZE.json").exists()
    protocol={"schema":"hcsn.fixed-body.posttest-convergence.v1",
      "phase":"POST_TEST_FIT_DEV_ONLY","prior_primary_protocol_sha256":study.sha(ROOT/"PROTOCOL.json"),
      "original_14_test_arms_unchanged":True,"prior_test_has_been_evaluated":True,
      "no_test_reopening_or_new_test_scores":True,
      "scope":"Resolve incomplete fixed-step Adam convergence on the already specified quadratic; cannot claim a new blind test",
      "inputs":["train.npz","split.npz","FIT_DEV.json","PARITY.json","trained_raw.hcsnq","trained_anchored_folded.hcsnq","*.dev_features.npy"],
      "objective":"Exactly original J(delta), same previously selected lambda per checkpoint/mask",
      "labels":"fit rows only in optimizer; development used for reporting, no selection",
      "method":"L-BFGS-B, unconstrained full-batch analytic gradient, delta starts zero; diagonal Hessian scaling from fit features only",
      "preconditioner":"delta=diag(1/sqrt(diag(H)))*u, u starts zero; objective and original-coordinate ridge penalty unchanged",
      "options":OPTIONS,"cpu_seconds_per_arm":CPU_SECONDS_PER_ARM,
      "acceptance":{"normalized_original_coordinate_gradient_l2":ACCEPT_GRAD,"quadratic_gap_over_max_1_Jridge":ACCEPT_GAP},
      "quadratic_gap":"0.5*sum((delta-delta_ridge)*(H@(delta-delta_ridge))); evaluated stably, no residual constant cancellation",
      "fixed_secondary":"Preconditioned conjugate-gradient from zero on same gradient/Hessian, <=512 iterations, normalized residual 1e-12, <=120 CPU sec; independently checks the same quadratic optimum, no test scoring",
      "new_candidates":"6 L-BFGS-B and 6 CG fit/dev-only controls. No replacing original 14 arms.",
      "resource":"rog 1 CPU, nice10,1GiB; measured feature and optimizer times",
      "runtime":{"numpy":np.__version__,"scipy":scipy.__version__},
      "source_sha256":study.sha(__file__)}
    write("POSTTEST_CONVERGENCE_PROTOCOL.json",protocol)
    print(json.dumps({"preregistered":True,"protocol_sha256":study.sha(ROOT/"POSTTEST_CONVERGENCE_PROTOCOL.json")}),flush=True)
def cg_solve(h,rhs):
    start=time.process_time();d=np.zeros_like(rhs);r=rhs.copy();z=r/np.diag(h)[:,None];p=z.copy();rz=float(np.sum(r*z));iterations=0
    threshold=1e-12*max(1.,float(np.linalg.norm(rhs)))
    while np.linalg.norm(r)>threshold and iterations<512:
        if time.process_time()-start>CPU_SECONDS_PER_ARM:raise TimeoutError("CG CPU cap")
        hp=h@p;den=float(np.sum(p*hp))
        if den<=0:raise ArithmeticError("CG lost SPD curvature")
        alpha=rz/den;d+=alpha*p;r-=alpha*hp
        # Recompute the actual gradient periodically to prevent recursive residual drift.
        if (iterations+1)%16==0:r=rhs-h@d
        z=r/np.diag(h)[:,None];new_rz=float(np.sum(r*z))
        if rz==0:break
        p=z+(new_rz/rz)*p;rz=new_rz;iterations+=1
    return d,{"iterations":iterations,"cpu_seconds":time.process_time()-start}
def run():
    p=study.read(ROOT/"POSTTEST_CONVERGENCE_PROTOCOL.json");assert p["source_sha256"]==study.sha(__file__)
    study.protocol_check()
    write("POSTTEST_CONVERGENCE_ATTEMPT.json",{"protocol_sha256":study.sha(ROOT/"POSTTEST_CONVERGENCE_PROTOCOL.json"),"time_unix":time.time(),"test_read_forbidden":True})
    rows,fit,dev=study.data();old=study.read(ROOT/"FIT_DEV.json");parity=study.read(ROOT/"PARITY.json")
    oracle=study.module("hcsn_convergence_oracle",ROOT/"numpy_oracle.py");fmt=study.module("hcsn_convergence_format",ROOT/"model_format.py")
    results={}
    for name in study.MODELS:
        original=(ROOT/(name+".hcsnq")).read_bytes();params=fmt.decode(original)
        phi,timing=study.features(oracle,params,rows[fit],name+" posttest fit-only features")
        np.save(ROOT/(name+".fit_features.npy"),phi)
        dev_path=ROOT/(name+".dev_features.npy");assert study.sha(dev_path)==parity["models"][name]["features_sha256"]
        phid=np.load(dev_path,allow_pickle=False)
        a=np.column_stack((phi,np.ones(len(phi))));b=np.column_stack((phid,np.ones(len(phid))))
        theta0=np.vstack((params["readout"],params["offset"][None]));y=rows[fit,-1].astype(np.int64);yd=rows[dev,-1].astype(np.int64);residual=np.eye(10)[y]-a@theta0
        arms={}
        for mask,indices in study.MASKS.items():
            lam=old[name]["selection"][mask]["lambda"];x=a[:,indices];n=len(x);h=x.T@x/n+lam*np.eye(len(indices));rhs=x.T@residual/n
            direct=np.linalg.solve(h,rhs);s=1/np.sqrt(np.diag(h));start_cpu=time.process_time();start_wall=time.perf_counter();calls=0
            def fun(flat):
                nonlocal calls
                if time.process_time()-start_cpu>CPU_SECONDS_PER_ARM:raise TimeoutError("L-BFGS-B CPU cap")
                u=flat.reshape(rhs.shape);d=s[:,None]*u;g=h@d-rhs
                calls+=1
                return float(.5*np.sum(d*(h@d))-np.sum(rhs*d)),(s[:,None]*g).ravel()
            outcome=minimize(fun,np.zeros(rhs.size),jac=True,method="L-BFGS-B",options=OPTIONS)
            lbfgs_delta=s[:,None]*outcome.x.reshape(rhs.shape)
            lbfgs_timing={"cpu_seconds":time.process_time()-start_cpu,"wall_seconds":time.perf_counter()-start_wall,"iterations":int(outcome.nit),"function_gradient_calls":calls,"scipy_success":bool(outcome.success),"scipy_message":str(outcome.message)}
            cg_delta,cg_timing=cg_solve(h,rhs)
            def objective(d):return float(np.sum((x@d-residual)**2)/(2*n)+lam*np.sum(d*d)/2)
            direct_obj=objective(direct);mask_results={"lambda":lam,"ridge_objective":direct_obj,"hessian_condition":float(np.linalg.cond(h))}
            for method,d,diag in (("lbfgsb",lbfgs_delta,lbfgs_timing),("gradient_cg",cg_delta,cg_timing)):
                error=d-direct;gap=float(.5*np.sum(error*(h@error)));gradient=float(np.linalg.norm(h@d-rhs));ng=gradient/max(1.,float(np.linalg.norm(rhs)))
                certified=(np.isfinite(d).all() and ng<=ACCEPT_GRAD and gap<=ACCEPT_GAP*max(1.,direct_obj))
                theta=theta0.copy();theta[indices]+=d;ref=theta0.copy();ref[indices]+=direct
                new={k:v.copy() for k,v in params.items()};new["readout"]=theta[:8];new["offset"]=theta[8];encoded=fmt.encode(new)
                assert encoded[:806]==original[:806]
                path=ROOT/(name+"__posttest_"+method+"_"+mask+".hcsnq");path.write_bytes(encoded)
                mask_results[method]={**diag,"certified_converged":bool(certified),"objective":objective(d),"objective_gap_stable":gap,"gradient_l2":gradient,"normalized_gradient":ng,
                "delta_difference_l2_to_ridge":float(np.linalg.norm(error)),"development_max_logit_difference_to_ridge":float(np.max(np.abs(b@(theta-ref)))),
                "fit":study.metric(a@theta,y),"development":study.metric(b@theta,yd),"candidate_sha256":study.sha(path),"candidate":path.name}
            arms[mask]=mask_results
            print(json.dumps({"posttest_convergence":name,"mask":mask,"lbfgsb_converged":mask_results["lbfgsb"]["certified_converged"],"cg_converged":mask_results["gradient_cg"]["certified_converged"],"lbfgsb_gap":mask_results["lbfgsb"]["objective_gap_stable"],"cg_gap":mask_results["gradient_cg"]["objective_gap_stable"]}),flush=True)
        results[name]={"feature_cost":timing,"arms":arms}
    write("POSTTEST_CONVERGENCE_RESULT.json",{"phase":"POST_TEST_FIT_DEV_ONLY","test_reopened":False,"source_sha256":study.sha(__file__),"protocol_sha256":study.sha(ROOT/"POSTTEST_CONVERGENCE_PROTOCOL.json"),"root_files_opened":sorted(set(opened)),"results":results})
    print(json.dumps({"posttest_fit_dev_complete":True,"test_reopened":False,"result_sha256":study.sha(ROOT/"POSTTEST_CONVERGENCE_RESULT.json")}),flush=True)
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("stage",choices=("prepare","run"));args=parser.parse_args()
    {"prepare":prep,"run":run}[args.stage]()
