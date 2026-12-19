"""Frozen algebra qualification; off-training inputs test an identity, not generalization."""
import argparse,hashlib,json,platform,time,traceback
from pathlib import Path
import numpy as np
import risk_preserving_encoder as op

def dump(p,v):p.write_text(json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
def ident(p):
    b=p.read_bytes()
    return {"file":p.name,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def maxabs(a):return float(np.max(abs(a))) if np.size(a) else 0.

def main(args):
    root=Path(__file__).resolve().parent;mf=root/"ENCODER_SOURCE_FREEZE.json"
    if hashlib.sha256(mf.read_bytes()).hexdigest()!=args.expect_manifest:raise ValueError("Manifest identity differs")
    manifest=json.loads(mf.read_text())
    if any(ident(root/i["file"])!=i for i in manifest["files"]):raise ValueError("Frozen source differs")
    cfg=json.loads((root/"encoder_protocol_v1.json").read_text())
    if platform.python_version()!=cfg["python"] or np.__version__!=cfg["numpy"]:raise ValueError("Runtime differs")
    if len(args.publication)!=40 or any(c not in "0123456789abcdef" for c in args.publication):raise ValueError("Publication commit required")
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    start=time.perf_counter();checks=[];counts={"forward":0,"vjp":0,"edit_solve":0}
    dump(out/"execution_start.json",{"manifest":args.expect_manifest,"publication":args.publication,"protocol":cfg})
    def check(name,passed,**extra):checks.append({"name":name,"passed":bool(passed),**extra})
    def forward(B,D,X):
        counts["forward"]+=1
        return op.forward(B,D,X)["log_channels"]
    try:
        rng=np.random.default_rng(cfg["seed"]);tol=cfg["algebra_atol"];summaries=[]
        for name,d,n,m,protected,gamma,target in cfg["cases"]:
            folder=out/name;folder.mkdir();key=name+":"
            X=.5*rng.standard_normal((d,n));B=.15*rng.standard_normal((m,d));D=.2*rng.standard_normal((m,d))
            Q=np.eye(d)[:,protected];Rtrue=.1*rng.standard_normal((m,d));Rtrue[:,protected]=0.
            T=Rtrue@X if target=="reachable" else .1*rng.standard_normal((m,n))
            if target=="duplicate":
                X=np.array([[1.,1.,0.],[0.,0.,1.]])
                T=np.array([[.2,-.2,0.],[-.1,.1,0.]])
            if target=="protected":
                X=np.eye(2);T=np.array([[.2,0.],[-.1,0.]])
            off=.5*rng.standard_normal((d,cfg["off_training_algebra_inputs"]))
            cot=rng.standard_normal((m,n,2))
            np.savez_compressed(folder/"input.npz",X=X,B=B,D=D,Q=Q,T=T,Rtrue=Rtrue,off=off,cotangent=cot)
            before=forward(B,D,X)
            np.savez_compressed(folder/"base_train.npz",channels=before)
            off_before=forward(B,D,off)
            np.savez_compressed(folder/"base_off_inputs.npz",channels=off_before)
            counts["edit_solve"]+=1;edit=op.solve_log_call_edit(X,T,Q,ridge=gamma)
            np.savez_compressed(folder/"raw_solve.npz",**{k:v for k,v in edit.items() if isinstance(v,np.ndarray)})
            dump(folder/"raw_solve.json",{k:v for k,v in edit.items() if not isinstance(v,np.ndarray)})
            R=edit["R"];Dnew=op.apply_edit(D,R);after=forward(B,Dnew,X);off_after=forward(B,Dnew,off)
            np.savez_compressed(folder/"edit.npz",**{k:v for k,v in edit.items() if isinstance(v,np.ndarray)},
                                Dnew=Dnew,before=before,after=after,off_before=off_before,off_after=off_after)
            check(key+"train_risk_invariant",np.array_equal(before[...,1],after[...,1]))
            check(key+"off_input_risk_invariant",np.array_equal(off_before[...,1],off_after[...,1]))
            error=max(maxabs(after[...,0]-before[...,0]-R@X),maxabs(off_after[...,0]-off_before[...,0]-R@off))
            check(key+"exact_call_shift",error<=tol,error=error)
            check(key+"protection",maxabs(edit["protection_residual"])<=tol,error=maxabs(edit["protection_residual"]))
            check(key+"normal_equation",maxabs(edit["projected_normal_residual"])<=tol,error=maxabs(edit["projected_normal_residual"]))
            if target=="reachable":
                check(key+"exact_target_reached",edit["exact_fit_within_tolerance"])
                check(key+"known_minimum_norm_solution",maxabs(R-Rtrue)<=tol,error=maxabs(R-Rtrue))
            if target in ("duplicate","protected") or name=="all_protected":
                check(key+"conflicting_exact_target_rejected",not edit["exact_fit_within_tolerance"],
                      target_residual=maxabs(edit["target_residual"]))
            if name in ("ridge_primal","ridge_dual"):check(key+"intended_solver",edit["method"]==name)
            if Q.shape[1]:
                pb=forward(B,D,Q);pa=forward(B,Dnew,Q)
                np.savez_compressed(folder/"protected.npz",before=pb,after=pa)
                check(key+"protected_both_channels",maxabs(pb-pa)<=tol,error=maxabs(pb-pa))
            perturb=.03*rng.standard_normal((3,m,d))@edit["projector"];actual=[];expected=[]
            for e in perturb:
                actual.append(float(np.sum(((R+e)@X-T)**2)+gamma*np.sum((R+e)**2)-edit["objective"]))
                expected.append(float(np.sum((e@X)**2)+gamma*np.sum(e**2)))
            actual=np.array(actual);expected=np.array(expected)
            np.savez_compressed(folder/"quadratic_optimality.npz",perturbations=perturb,actual=actual,expected=expected)
            check(key+"quadratic_objective_identity",maxabs(actual-expected)<=tol,error=maxabs(actual-expected))
            steps=np.array(cfg["path_steps"])
            path=np.array([forward(B,op.apply_edit(D,R,t),X) for t in steps])
            np.savez_compressed(folder/"paired_path.npz",steps=steps,channels=path)
            check(key+"sampled_paired_risk_path",np.array_equal(path[...,1],np.broadcast_to(before[...,1],path[...,1].shape)))
            error=maxabs(path[...,0]-(before[None,...,0]+steps[:,None,None]*(R@X)[None,...]))
            check(key+"linear_call_path",error<=tol,error=error)
            changed=forward(B+.07*np.ones_like(B),D,off)
            np.savez_compressed(folder/"changed_B_control.npz",Bchanged=B+.07*np.ones_like(B),channels=changed)
            change=maxabs(changed[...,1]-off_before[...,1])
            check(key+"changing_B_changes_risk",change>=cfg["negative_B_change_min"],change=change)
            counts["vjp"]+=1;grad=op.vjp(B,D,X,cot);np.savez_compressed(folder/"vjp.npz",**grad)
            for variable in ("B","D","X"):
                base={"B":B,"D":D,"X":X};direction=rng.standard_normal(base[variable].shape)
                direction/=np.linalg.norm(direction);analytic=float(np.sum(grad[variable]*direction))
                for k,h in enumerate(cfg["fd_steps"]):
                    plus={a:b.copy() for a,b in base.items()};minus={a:b.copy() for a,b in base.items()}
                    plus[variable]+=h*direction;minus[variable]-=h*direction
                    yp=forward(**plus);ym=forward(**minus);fd=float(np.sum(cot*(yp-ym))/(2*h))
                    limit=cfg["fd_atol"]+cfg["fd_rtol"]*abs(analytic)
                    np.savez_compressed(folder/("fd_"+variable.lower()+"_"+str(k)+".npz"),direction=direction,
                                        step=np.array(h),plus=yp,minus=ym,analytic=np.array(analytic),fd=np.array(fd))
                    check(key+"vjp_"+variable+"_"+str(k),abs(fd-analytic)<=limit,error=abs(fd-analytic),limit=limit)
            summary={k:v for k,v in edit.items() if not isinstance(v,np.ndarray)}
            summary.update({"name":name,"failed_checks":sum(not c["passed"] for c in checks if c["name"].startswith(key))})
            dump(folder/"summary.json",summary);summaries.append(summary)
        trunc=cfg["truncation_control"]
        Xt=np.diag(trunc["X_diagonal"]);Tt=np.array(trunc["target"])
        counts["edit_solve"]+=1;et=op.solve_log_call_edit(Xt,Tt,ridge=0.)
        known=np.array([[0.,1.e14]])
        known_objective=float(np.sum((known@Xt-Tt)**2))
        np.savez_compressed(out/"truncation_control.npz",X=Xt,T=Tt,R=et["R"],
            singular_values=et["singular_values"],cutoff=np.array(et["singular_cutoff"]),
            retained_rank=np.array(et["retained_rank"]),known_exact_R=known,
            returned_objective=np.array(et["objective"]),known_objective=np.array(known_objective))
        check("truncation:declared_rank",et["retained_rank"]==trunc["retained_rank"])
        check("truncation:fit_failure_is_not_infeasibility",not et["exact_fit_within_tolerance"] and maxabs(known@Xt-Tt)<=tol)
        check("truncation:original_problem_optimum_not_claimed",et["objective"]>known_objective+.5)
        pathdir=out/"general_path";pathdir.mkdir()
        B0=np.array([[-4.,-1.,0.],[1.,3.,-.25]])
        B1=np.array([[4.,2.,.5],[-3.,3.,.8]])
        D0=np.array([[.2,-.4,.6],[-1.,.5,.2]])
        D1=np.array([[-.3,.7,-.2],[.5,-.6,.1]])
        X=np.eye(3);steps=np.array(cfg["path_steps"])
        channels=np.array([forward((1-t)*B0+t*B1,(1-t)*D0+t*D1,X) for t in steps])
        chord=(1-steps[:,None,None])*channels[0,...,0]+steps[:,None,None]*channels[-1,...,0]
        deficit=channels[...,0]-chord;bound=steps[:,None,None]*(1-steps[:,None,None])*(B1-B0)**2
        low=np.minimum(channels[0,...,1],channels[-1,...,1]);high=np.maximum(channels[0,...,1],channels[-1,...,1])
        np.savez_compressed(pathdir/"arrays.npz",B0=B0,B1=B1,D0=D0,D1=D1,X=X,steps=steps,
                            channels=channels,deficit=deficit,bound=bound)
        check("general_path:call_concavity_bound",np.all(deficit>=-tol) and np.all(deficit<=bound+tol),
              min_deficit=float(deficit.min()),max_excess=float(np.max(deficit-bound)))
        check("general_path:risk_endpoint_interval",np.all(channels[...,1]>=low-tol) and np.all(channels[...,1]<=high+tol))
        check("general_path:q_inverse_one_lipschitz",np.all(abs(B1-B0)<=abs(channels[-1,...,1]-channels[0,...,1])+tol))
        controls={
          "nonorthogonal_Q":lambda:op.solve_log_call_edit(np.eye(2),np.eye(2),np.array([[1.],[1.]])),
          "negative_ridge":lambda:op.solve_log_call_edit(np.eye(2),np.eye(2),ridge=-.1),
          "target_shape":lambda:op.solve_log_call_edit(np.eye(2),np.ones((2,3))),
          "encoder_shape":lambda:op.forward(np.ones((2,3)),np.ones((2,2)),np.eye(3)),
          "cotangent_shape":lambda:op.vjp(np.eye(2),np.eye(2),np.eye(2),np.ones((2,2))),
          "invalid_step":lambda:op.apply_edit(np.eye(2),np.eye(2),1.1),
          "overflowing_log_state":lambda:op.forward(np.array([[1000.]]),np.zeros((1,1)),np.ones((1,1))),
          "nonfinite_input":lambda:op.forward(np.eye(2),np.eye(2),np.array([[np.nan,0.],[0.,1.]]))}
        outcomes=[]
        for name,call in controls.items():
            try:call()
            except ValueError as e:outcomes.append({"name":name,"rejected":True,"type":type(e).__name__,"message":str(e)})
            else:outcomes.append({"name":name,"rejected":False})
            check("domain:"+name,outcomes[-1]["rejected"])
        dump(out/"domain_controls.json",outcomes)
        check("all_frozen_controls",len(outcomes)==cfg["domain_control_count"])
        check("source_unchanged",all(ident(root/i["file"])==i for i in manifest["files"]))
        files=[ident(p)|{"file":str(p.relative_to(out))} for p in sorted(out.rglob("*")) if p.is_file()]
        result={"schema":"hcsn.qvi.risk-preserving-encoder.result.v1","passed":all(c["passed"] for c in checks),
                "checks":checks,"checks_total":len(checks),"checks_failed":sum(not c["passed"] for c in checks),
                "cases":summaries,"call_counts":counts,"scope":cfg["scope"],"files_before_summary":files,
                "call_counts_scope":"Qualified wrapper calls only; each VJP internally recomputes forward once. Domain controls are listed separately.",
                "publication":args.publication,"manifest_sha256":args.expect_manifest,
                "wall_before_summary_seconds":time.perf_counter()-start}
        dump(out/"summary.json",result)
        receipt={"passed":result["passed"],"checks":len(checks),"failed":result["checks_failed"],
                 "wall_including_summary_seconds":time.perf_counter()-start,"manifest_sha256":args.expect_manifest}
        dump(out/"execution_receipt.json",receipt);print(json.dumps(receipt));return 0 if result["passed"] else 1
    except Exception as e:
        dump(out/"failure.json",{"exception":type(e).__name__,"message":str(e),"traceback":traceback.format_exc(),
             "wall_seconds":time.perf_counter()-start,"call_counts":counts,"checks":checks})
        raise

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--expect-manifest",required=True);p.add_argument("--publication",required=True)
    p.add_argument("--output",required=True,type=Path)
    raise SystemExit(main(p.parse_args()))


